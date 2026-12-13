"""Testes da T00: parâmetros do método e banco com os esquemas."""

from datetime import date

import pytest
from sqlalchemy import text

from iag import parametros as p
from iag.db import motor


def test_periodo_da_legislatura():
    assert p.DATA_INICIO == date(2023, 2, 1)
    assert p.DATA_FIM == date(2027, 1, 31)
    assert p.DATA_INICIO < p.INICIO_NOVO_MANDATO_PRESIDENCIAL <= p.DATA_FIM


def test_pesos_de_relevancia():
    assert p.PESO_RELEVANCIA_ALTA == 2.0
    assert p.PESO_RELEVANCIA_PROCEDIMENTAL == 0.5
    assert p.PESO_RELEVANCIA_PADRAO == 1.0


def test_amostra_minima_e_faixas():
    assert p.AMOSTRA_MINIMA_ABSOLUTA == 30
    assert p.AMOSTRA_MINIMA_PROPORCAO == 0.25
    assert p.NUMERO_FAIXAS == len(p.NOMES_FAIXAS) == 5


@pytest.mark.banco
def test_banco_tem_esquemas_e_papel_leitor():
    with motor().connect() as con:
        versao = con.execute(text("SHOW server_version")).scalar()
        assert versao.startswith("16")
        esquemas = set(
            con.execute(
                text("SELECT schema_name FROM information_schema.schemata")
            ).scalars()
        )
        assert {"bronze", "prata", "ouro"} <= esquemas
        assert con.execute(
            text("SELECT 1 FROM pg_roles WHERE rolname = 'iag_leitor'")
        ).scalar() == 1


def test_decisoes_de_11_12():
    assert p.URGENCIA_PRESIDENCIAL_RELEVANCIA_ALTA is True
    assert p.MEDIANA_SO_AMOSTRA_SUFICIENTE is True
