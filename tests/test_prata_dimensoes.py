"""Testes das dimensões da prata (T03). Rodam sobre o banco real."""

import pytest
from sqlalchemy import text

from iag.db import motor

pytestmark = pytest.mark.banco

# Cada voto contra os períodos de exercício do histórico, no dia do voto.
# O histórico registra saídas e licenças com data e hora, às vezes à meia-noite
# do próprio dia ou com data retroativa; por isso o casamento é por dia: vale o
# período de exercício que cobre qualquer momento do dia do voto.
SQL_CASAMENTO = """
SELECT w.id_votacao, w.id_deputado, w.data_hora_voto,
       count(h.*) AS periodos_exercicio
FROM prata.votos w
LEFT JOIN prata.deputados_historico h
       ON h.id_deputado = w.id_deputado AND h.em_exercicio
      AND h.inicio < w.data_hora_voto::date + 1 AND h.fim > w.data_hora_voto::date
GROUP BY 1, 2, 3
"""

# Votos de deputados que o histórico dá como licenciados no dia (licença com
# início à meia-noite ou retroativo). Conferidos em 11/12/2026: 30 votos de
# 6 deputados. O voto registrado prevalece (ver relatório T03).
LIMITE_VOTOS_EM_LICENCA = 30


@pytest.fixture(scope="module")
def con():
    with motor().connect() as c:
        if c.execute(text("SELECT to_regclass('prata.deputados_historico')")).scalar() is None:
            pytest.skip("dimensões ainda não geradas (make transform)")
        yield c


def _um(con, sql):
    return con.execute(text(sql)).scalar()


def test_todo_votante_esta_em_deputados(con):
    assert _um(
        con, "SELECT count(DISTINCT id_deputado) FROM prata.votos WHERE id_deputado NOT IN (SELECT id_deputado FROM prata.deputados)"
    ) == 0


def test_todo_votante_tem_historico(con):
    assert _um(
        con,
        "SELECT count(DISTINCT id_deputado) FROM prata.votos WHERE id_deputado NOT IN (SELECT id_deputado FROM prata.deputados_historico)",
    ) == 0


def test_periodos_nao_se_sobrepoem(con):
    assert _um(
        con,
        """SELECT count(*) FROM prata.deputados_historico a JOIN prata.deputados_historico b
           ON a.id_deputado = b.id_deputado AND a.seq < b.seq AND a.inicio < b.fim AND b.inicio < a.fim""",
    ) == 0


def test_cada_voto_casa_com_periodo_de_exercicio_no_dia(con):
    sem = _um(con, f"SELECT count(*) FROM ({SQL_CASAMENTO}) x WHERE periodos_exercicio = 0")
    assert sem <= LIMITE_VOTOS_EM_LICENCA, f"{sem} votos sem período de exercício no dia"


def test_no_maximo_um_periodo_de_exercicio_por_instante(con):
    assert _um(
        con,
        """SELECT count(*) FROM prata.votos w JOIN prata.deputados_historico h
           ON h.id_deputado = w.id_deputado AND h.em_exercicio
          AND w.data_hora_voto >= h.inicio AND w.data_hora_voto < h.fim
           GROUP BY w.id_votacao, w.id_deputado HAVING count(*) > 1 LIMIT 1""",
    ) is None


def test_votacao_proposicao_tem_autoria(con):
    assert _um(
        con,
        """SELECT count(*) FROM prata.proposicoes p
           WHERE NOT EXISTS (SELECT 1 FROM prata.proposicoes_autores a WHERE a.id_proposicao = p.id_proposicao)""",
    ) == 0


def test_toda_proposicao_principal_esta_em_proposicoes(con):
    assert _um(
        con,
        "SELECT count(*) FROM prata.votacoes WHERE id_proposicao IS NOT NULL AND id_proposicao NOT IN (SELECT id_proposicao FROM prata.proposicoes)",
    ) == 0


def test_mpv_e_do_executivo(con):
    assert _um(con, "SELECT count(*) FROM prata.proposicoes WHERE sigla_tipo = 'MPV' AND NOT iniciativa_executivo") == 0


def test_lider_do_governo_unico_por_data(con):
    assert _um(
        con,
        """SELECT count(*) FROM prata.lideres a JOIN prata.lideres b
           ON a.bancada = 'GOVERNO' AND b.bancada = 'GOVERNO' AND a.titulo = 'Líder' AND b.titulo = 'Líder'
          AND a.id_deputado < b.id_deputado
          AND a.inicio < coalesce(b.fim, 'infinity') AND b.inicio < coalesce(a.fim, 'infinity')""",
    ) == 0
