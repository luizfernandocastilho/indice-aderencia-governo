"""Testes da ouro.deputado_votacao (T04)."""

import pytest
from sqlalchemy import text

from iag.db import motor
from iag.ouro.base import SQL_PESO_DISPUTA, SQL_PESO_RELEVANCIA, params_pesos

# Cinco votações FICTÍCIAS da seção "Fórmula e exemplo" da proposta
# (governo orientou Sim). Não são dados da Câmara.
EXEMPLO = [
    # nome, tipo, sim, não, procedimental, executivo, peso esperado
    ("V1", "PEC", 320, 180, False, False, 1.44),
    ("V2", "PL", 450, 20, False, False, 0.085),
    ("V3", "MPV", 260, 230, False, False, 1.878),
    ("V4", "PL", 270, 200, True, False, 0.426),
    ("V5", "PL", 300, 150, False, False, 0.667),
]


@pytest.fixture(scope="module")
def engine():
    return motor()


@pytest.mark.banco
def test_pesos_do_exemplo_ficticio(engine):
    valores = ", ".join(
        f"('{n}', '{t}', {s}, {nao}, {str(pr).lower()}, {str(ex).lower()}, false)"
        for n, t, s, nao, pr, ex, _ in EXEMPLO
    )
    disputa = SQL_PESO_DISPUTA.format(sim="sim", nao="nao")
    relev = SQL_PESO_RELEVANCIA.format(procedimental="proc", tipo="tipo", executivo="exec", urgencia="urg")
    sql = (
        f"SELECT nome, round((({disputa}) * ({relev}))::numeric, 3) AS peso "
        f"FROM (VALUES {valores}) AS v(nome, tipo, sim, nao, proc, exec, urg) ORDER BY nome"
    )
    with engine.connect() as con:
        obtidos = dict(con.execute(text(sql), params_pesos()).all())
    for n, *_, esperado in EXEMPLO:
        assert float(obtidos[n]) == pytest.approx(esperado, abs=0.001), n


@pytest.mark.banco
def test_iag_do_exemplo_ficticio(engine):
    # Deputado do exemplo: Sim, Sim, Não, Sim, Ausente → ponderado 51, simples 75.
    pesos = [1.44, 0.085, 1.878, 0.426]
    concorda = [1, 1, 0, 1]
    assert round(100 * sum(w * c for w, c in zip(pesos, concorda)) / sum(pesos)) == 51
    assert 100 * sum(concorda) / len(concorda) == 75


@pytest.fixture(scope="module")
def con(engine):
    with engine.connect() as c:
        if c.execute(text("SELECT to_regclass('ouro.deputado_votacao')")).scalar() is None:
            pytest.skip("ouro.deputado_votacao ainda não gerada")
        yield c


def _um(con, sql):
    return con.execute(text(sql)).scalar()


pytestmark = pytest.mark.banco


def test_sem_linha_duplicada(con):
    assert _um(con, "SELECT count(*) - count(DISTINCT (id_deputado, id_votacao)) FROM ouro.deputado_votacao") == 0


def test_ausente_sempre_em_exercicio(con):
    assert _um(
        con,
        """SELECT count(*) FROM ouro.deputado_votacao d
           JOIN bronze.votacoes b ON b.id = d.id_votacao
           WHERE d.voto = 'AUSENTE' AND NOT EXISTS (
             SELECT 1 FROM prata.deputados_historico h
             WHERE h.id_deputado = d.id_deputado AND h.em_exercicio
               AND b."dataHoraRegistro"::timestamp >= h.inicio AND b."dataHoraRegistro"::timestamp < h.fim)""",
    ) == 0


def test_votante_fora_de_exercicio_so_nos_casos_conhecidos(con):
    # Voto dado no dia de uma licença ou saída registrada antes da votação
    # (ver relatório T03): o voto prevalece. Conferido em 11/12/2026.
    n = _um(
        con,
        """SELECT count(*) FROM ouro.deputado_votacao d
           WHERE d.voto <> 'AUSENTE' AND NOT EXISTS (
             SELECT 1 FROM prata.deputados_historico h
             WHERE h.id_deputado = d.id_deputado AND h.em_exercicio
               AND h.inicio < d.data + 1 AND h.fim > d.data)""",
    )
    assert n <= 30


def test_so_orientacao_sim_ou_nao(con):
    assert _um(con, "SELECT count(*) FROM ouro.deputado_votacao WHERE orientacao_governo NOT IN ('SIM','NAO')") == 0
    assert _um(
        con,
        """SELECT count(*) FROM prata.orientacao_governo o
           WHERE o.orientacao NOT IN ('SIM','NAO')
             AND o.id_votacao IN (SELECT id_votacao FROM ouro.deputado_votacao)""",
    ) == 0


def test_codificacao(con):
    regras = {
        "voto = 'AUSENTE' AND (concorda IS NOT NULL OR entra_iag OR NOT entra_presenca)": 0,
        "voto = 'ART17' AND (concorda IS NOT NULL OR entra_iag OR entra_presenca)": 0,
        "voto = 'ABSTENCAO' AND concorda <> 0": 0,
        "voto = 'OBSTRUCAO' AND orientacao_governo = 'NAO' AND concorda <> 1": 0,
        "voto = 'OBSTRUCAO' AND orientacao_governo = 'SIM' AND concorda <> 0": 0,
        "voto IN ('SIM','NAO') AND concorda <> (voto = orientacao_governo)::int": 0,
        "eh_requerimento AND requerimento_procedimental AND peso_relevancia <> 0.5": 0,
        "abs(peso_final - peso_disputa * peso_relevancia) > 0.0001": 0,
        "mandato_presidencial <> '2023-2026'": 0,
    }
    for cond, esperado in regras.items():
        assert _um(con, f"SELECT count(*) FROM ouro.deputado_votacao WHERE {cond}") == esperado, cond


def test_parametros_espelhados(con):
    assert _um(con, "SELECT valor FROM ouro.parametros WHERE chave = 'peso_relevancia_procedimental'") == "0.5"
