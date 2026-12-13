"""Testes da validação (T07)."""

import pandas as pd
import pytest
from sqlalchemy import text

from iag.db import motor
from iag.validacao import validacao as v


def test_media_ponderada_por_deputado():
    df = pd.DataFrame({"id_deputado": [1, 1, 2], "c": [1.0, 0.0, 1.0], "w": [3.0, 1.0, 2.0]})
    r = v._media(df, "c", "w")
    assert r[1] == 75 and r[2] == 100
    assert v._media(df, "c")[1] == 50


@pytest.fixture(scope="module")
def engine():
    return motor()


@pytest.mark.banco
def test_recalculo_da_sensibilidade_reproduz_o_oficial(engine):
    # sensibilidade() confere internamente que a versão "oficial" recalculada é a de ouro.iag
    sens, resumo = v.sensibilidade(v.linhas(engine), v.oficial(engine))
    assert len(resumo) == 4 and (resumo["spearman"] > 0.8).all()
    assert sens["faixa_oficial"].notna().all()


@pytest.mark.banco
def test_tabela_de_avisos(engine):
    with engine.connect() as c:
        n = c.execute(text(
            "SELECT count(*) FROM ouro.validacao_sensibilidade WHERE aviso_sensibilidade <> "
            "(faixa_b_sem_requerimentos <> faixa_oficial OR faixa_c_requerimentos_peso_1 <> faixa_oficial)"
        )).scalar()
    assert n == 0
