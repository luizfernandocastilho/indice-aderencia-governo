"""Testes da base aberta (T09)."""

import hashlib

import pandas as pd
import pytest
from sqlalchemy import text

from iag.db import motor
from iag.publicacao import exportar as ex


def test_hash_origem_nao_depende_da_ordem():
    a = pd.DataFrame({"conjunto": ["votacoes", "deputados"], "ano": [2023, None], "sha256": ["aa", "bb"]})
    esperado = hashlib.sha256("deputados;;bb\nvotacoes;2023;aa".encode()).hexdigest()
    assert ex.hash_origem(a) == esperado
    assert ex.hash_origem(a.iloc[::-1]) == esperado


def test_versao_da_base_leva_a_data_dos_dados():
    from datetime import date
    assert ex.versao_da_base(date(2026, 12, 11)) == "1.0+20261211"
    assert ex.versao_da_base(None) == "1.0"
    assert ex.PASTA_PADRAO.name == "atual"


@pytest.fixture(scope="module")
def base(tmp_path_factory):
    pasta = tmp_path_factory.mktemp("v1")
    return pasta, ex.exportar(pasta, motor())


@pytest.mark.banco
def test_arquivos_e_colunas_batem_com_o_dicionario(base):
    pasta, res = base
    for nome, cols in ex.COLUNAS.items():
        df = pd.read_csv(pasta / nome, nrows=5)
        assert list(df.columns) == [c.nome for c in cols]
        assert res["arquivos"][nome]["sha256"] == ex._sha256(pasta / nome)
    dic = (pasta / "dicionario_dados.md").read_text(encoding="utf-8")
    assert "CC BY 4.0" in dic and res["hash_origem"] in dic
    assert len(res["hash_origem"]) == 64


@pytest.mark.banco
def test_contagens_batem_com_o_ouro(base):
    pasta, res = base
    eng = motor()
    with eng.connect() as con:
        n_iag = con.execute(text("SELECT count(*) FROM ouro.iag")).scalar()
        n_dv = con.execute(text("SELECT count(*) FROM ouro.deputado_votacao")).scalar()
        n_vot = con.execute(text("SELECT count(DISTINCT id_votacao) FROM ouro.deputado_votacao")).scalar()
    assert res["arquivos"]["iag_deputados.csv"]["linhas"] == n_iag
    assert res["arquivos"]["deputado_votacao.csv"]["linhas"] == n_dv
    assert res["arquivos"]["votacoes.csv"]["linhas"] == n_vot


@pytest.mark.banco
def test_amostra_insuficiente_sem_nota(base):
    pasta, _ = base
    d = pd.read_csv(pasta / "iag_deputados.csv")
    ins = d[~d["amostra_suficiente"]]
    assert len(ins) > 0
    assert ins[["iag_ponderado", "iag_simples", "presenca_posicao", "faixa"]].isna().all().all()
    assert (ins["aviso_amostra"] == "amostra insuficiente").all()
    # o aviso de sensibilidade só existe na legislatura
    assert d.loc[d["periodo"] != "legislatura", "aviso_sensibilidade"].isna().all()
