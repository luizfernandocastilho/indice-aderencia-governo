"""Testes do cálculo do IAG (T05)."""

from datetime import date

import numpy as np
import pytest
from sqlalchemy import text

from iag import parametros as p
from iag.calculo import medidas as m
from iag.calculo.iag import periodos
from iag.db import motor

# Exemplo FICTÍCIO da seção "Fórmula e exemplo" da proposta (não são dados da Câmara).
# Pesos finais de V1..V4; V5 o deputado faltou. Concordou em V1, V2 e V4; divergiu em V3.
PESOS = np.array([1.44, 0.085, 1.878, 0.426])
CONCORDA = np.array([1, 1, 0, 1], dtype=float)


def test_exemplo_da_proposta():
    assert round(m.iag_ponderado(CONCORDA, PESOS)) == 51
    assert round(m.iag_simples(CONCORDA)) == 75
    # presença: a ausência em V5 conta 0
    assert round(m.presenca_posicao(np.append(CONCORDA, 0))) == 60


def test_vazio_devolve_none():
    vazio = np.array([])
    assert m.iag_ponderado(vazio, vazio) is None
    assert m.iag_simples(vazio) is None
    assert m.wilson(0, 0) == (None, None)
    assert m.bootstrap_ponderado(vazio, vazio, [1]) == (None, None)


def test_wilson_contem_estimativa():
    for k, n in [(0, 10), (3, 4), (10, 10), (420, 600)]:
        inf, sup = m.wilson(k, n)
        assert 0 <= inf <= 100 * k / n <= sup <= 100


def test_bootstrap_reprodutivel_e_contem_estimativa():
    rng = np.random.default_rng(7)
    c = rng.integers(0, 2, 200).astype(float)
    w = rng.uniform(0.05, 2, 200)
    a = m.bootstrap_ponderado(c, w, [1, 2, 3])
    b = m.bootstrap_ponderado(c, w, [1, 2, 3])
    assert a == b
    assert a[0] <= m.iag_ponderado(c, w) <= a[1]


def test_amostra_minima():
    assert m.amostra_suficiente(30, 1000)
    assert not m.amostra_suficiente(29, 1000)
    assert m.amostra_suficiente(25, 100)  # 25% de 100
    assert not m.amostra_suficiente(24, 100)


def test_periodos_nao_misturam_mandatos():
    novo = p.INICIO_NOVO_MANDATO_PRESIDENCIAL
    for per in periodos(date(2027, 1, 31)):
        assert (per.inicio < novo) == (per.fim < novo), per
        assert per.inicio >= p.DATA_INICIO and per.fim <= p.DATA_FIM


def test_janela_movel_de_12_meses():
    lista = {x.nome: x for x in periodos(date(2026, 12, 31))}
    assert lista["movel:2024-06"].inicio == date(2023, 7, 1)
    assert lista["movel:2024-06"].fim == date(2024, 6, 30)
    assert lista["movel:2023-05"].inicio == p.DATA_INICIO
    assert lista["legislatura"].fim == date(2026, 12, 31)


@pytest.fixture(scope="module")
def engine():
    return motor()


@pytest.mark.banco
def test_intervalos_contem_estimativa(engine):
    with engine.connect() as c:
        fora = c.execute(text("""
            SELECT count(*) FROM ouro.iag
            WHERE iag_simples NOT BETWEEN wilson_inf - 1e-9 AND wilson_sup + 1e-9
               OR (bootstrap_inf IS NOT NULL
                   AND iag_ponderado NOT BETWEEN bootstrap_inf - 1e-9 AND bootstrap_sup + 1e-9)
        """)).scalar()
    assert fora == 0


@pytest.mark.banco
def test_mediana_relativa_so_amostra_suficiente(engine):
    with engine.connect() as c:
        dif = c.execute(text("""
            SELECT max(abs(i.mediana_camara - m.med)) FROM ouro.iag i
            JOIN (SELECT periodo, percentile_cont(0.5) WITHIN GROUP (ORDER BY iag_ponderado) med
                  FROM ouro.iag WHERE amostra_suficiente GROUP BY periodo) m USING (periodo)
        """)).scalar()
    assert dif < 1e-9


@pytest.mark.banco
def test_publicacao_esconde_amostra_insuficiente(engine):
    with engine.connect() as c:
        n = c.execute(text("""
            SELECT count(*) FROM ouro.iag_publicacao
            WHERE aviso = 'amostra insuficiente' AND iag_ponderado IS NOT NULL
        """)).scalar()
    assert n == 0


def test_faixas_nos_cortes():
    c = p.CORTES_FAIXAS
    assert list(c) == sorted(c) and len(c) == p.NUMERO_FAIXAS - 1
    assert m.faixa(0) == "oposição"
    assert m.faixa(c[0] - 0.01) == "oposição"
    assert m.faixa(c[0]) == "oposicionista moderado"
    assert m.faixa(c[2]) == "alinhado"
    assert m.faixa(c[3]) == "governista"
    assert m.faixa(100) == "governista"
    assert m.faixa(None) is None


def test_gvf_extremos():
    from iag.calculo.faixas import gvf

    x = np.array([1.0, 2.0, 98.0, 99.0])
    assert gvf(x, [50.0]) > 0.99
    assert gvf(x, [200.0]) == 0


@pytest.mark.banco
def test_cortes_gravados_com_versao(engine):
    with engine.connect() as c:
        valor, versao, data = c.execute(
            text("SELECT valor, versao, data FROM ouro.parametros WHERE chave = 'cortes_faixas'")
        ).one()
        sem_faixa = c.execute(
            text("SELECT count(*) FROM ouro.iag WHERE amostra_suficiente AND faixa IS NULL")
        ).scalar()
    assert valor == ",".join(map(str, p.CORTES_FAIXAS))
    assert versao == p.VERSAO_PARAMETROS and data == p.DATA_PARAMETROS
    assert sem_faixa == 0
