"""Testes de qualidade da prata das votações (T02). Rodam sobre o banco real."""

import pandas as pd
import pytest
from sqlalchemy import text

from iag import parametros as p
from iag.db import motor
from iag.prata.votacoes import VOCAB_ORIENTACAO, VOCAB_VOTO, escolher_principal

pytestmark = pytest.mark.banco


@pytest.fixture(scope="module")
def con():
    with motor().connect() as c:
        existe = c.execute(text("SELECT to_regclass('prata.votacoes')")).scalar()
        if existe is None:
            pytest.skip("prata.votacoes ainda não foi gerada (make transform)")
        yield c


def _um(con, sql):
    return con.execute(text(sql)).scalar()


def test_chaves_unicas(con):
    assert _um(con, "SELECT count(*) - count(DISTINCT id_votacao) FROM prata.votacoes") == 0
    assert _um(con, "SELECT count(*) - count(DISTINCT (id_votacao, id_deputado)) FROM prata.votos") == 0


def test_votos_no_vocabulario(con):
    valores = set(con.execute(text("SELECT DISTINCT voto FROM prata.votos")).scalars())
    assert valores <= set(VOCAB_VOTO)


def test_uma_orientacao_por_votacao(con):
    assert _um(con, "SELECT count(*) - count(DISTINCT id_votacao) FROM prata.orientacao_governo") == 0
    assert _um(con, "SELECT count(*) FROM prata.votacoes") == _um(con, "SELECT count(*) FROM prata.orientacao_governo")
    valores = set(con.execute(text("SELECT DISTINCT orientacao FROM prata.orientacao_governo")).scalars())
    assert valores <= set(VOCAB_ORIENTACAO)


def test_bronze_sem_orientacao_duplicada(con):
    assert _um(
        con,
        """SELECT count(*) FROM (SELECT "idVotacao" FROM bronze.votacoes_orientacoes
           WHERE "siglaBancada" = 'Governo' GROUP BY 1 HAVING count(*) > 1) x""",
    ) == 0


def test_so_plenario_nominal_no_periodo(con):
    assert _um(con, f"SELECT count(*) FROM prata.votacoes WHERE data < '{p.DATA_INICIO}' OR data > '{p.DATA_FIM}'") == 0
    assert _um(
        con,
        """SELECT count(*) FROM prata.votacoes v JOIN bronze.votacoes b ON b.id = v.id_votacao
           WHERE b."siglaOrgao" <> 'PLEN'""",
    ) == 0
    assert _um(
        con,
        "SELECT count(*) FROM prata.votacoes v WHERE NOT EXISTS (SELECT 1 FROM prata.votos w WHERE w.id_votacao = v.id_votacao)",
    ) == 0


def test_obstrucao_do_governo_vira_nao(con):
    assert _um(
        con, "SELECT count(*) FROM prata.orientacao_governo WHERE orientacao_original = 'Obstrução' AND orientacao <> 'NAO'"
    ) == 0


def test_placar_confere_com_votos(con):
    """Placar Sim e Não igual à contagem de votos (na carga de 11/12/2026 não houve divergência)."""
    divergentes = con.execute(text(SQL_DIVERGENCIAS)).all()
    assert divergentes == [], divergentes


SQL_DIVERGENCIAS = """
SELECT v.id_votacao, v.placar_sim, v.placar_nao,
       count(*) FILTER (WHERE w.voto = 'SIM') AS sim,
       count(*) FILTER (WHERE w.voto = 'NAO') AS nao
FROM prata.votacoes v JOIN prata.votos w USING (id_votacao)
GROUP BY 1, 2, 3
HAVING v.placar_sim IS DISTINCT FROM count(*) FILTER (WHERE w.voto = 'SIM')
    OR v.placar_nao IS DISTINCT FROM count(*) FILTER (WHERE w.voto = 'NAO')
"""


def test_regra_da_proposicao_principal():
    # Exemplo fictício: REQ de urgência + PL → vale o PL.
    props = pd.DataFrame(
        {"proposicao_id": ["2407112", "2300000"], "sigla": ["REQ", "PL"], "ementa": ["", ""]}
    )
    assert escolher_principal("2407112-7", props)["sigla"] == "PL"
    # Dois PL: vale o do prefixo de idVotacao.
    props2 = pd.DataFrame({"proposicao_id": ["10", "20"], "sigla": ["PL", "PL"], "ementa": ["", ""]})
    assert escolher_principal("20-1", props2)["proposicao_id"] == "20"
    assert escolher_principal("99-1", props2)["proposicao_id"] == "10"
