"""Testes da velocidade de pagamento das emendas Pix (Transferegov), com arquivos mínimos escritos à mão."""

import json

import numpy as np
import pandas as pd

from iag.emendas import parametros as pe
from iag.emendas import velocidade as v

ANO = pe.ANOS_FECHADOS[0]


def _jsonl(pasta, nome, linhas):
    (pasta / f"{nome}.jsonl").write_text("\n".join(json.dumps(x) for x in linhas), encoding="utf-8")


def _fonte(pasta):
    _jsonl(pasta, "plano_acao_especial", [
        {"id_plano_acao": 1, "ano_plano_acao": ANO, "numero_emenda_parlamentar_plano_acao": f"{ANO}00010001", "numero_conta_plano_acao": "x"},
        {"id_plano_acao": 2, "ano_plano_acao": ANO, "numero_emenda_parlamentar_plano_acao": f"{ANO}00020001"}])
    _jsonl(pasta, "empenho_especial", [
        {"id_empenho": 10, "id_plano_acao": 1, "descricao_situacao_empenho": "Enviado", "data_emissao_empenho": f"{ANO}-05-01"},
        {"id_empenho": 11, "id_plano_acao": 2, "descricao_situacao_empenho": "Enviado", "data_emissao_empenho": f"{ANO}-05-01"},
        {"id_empenho": 12, "id_plano_acao": 2, "descricao_situacao_empenho": "Minuta de Empenho", "data_emissao_empenho": f"{ANO}-05-01"}])
    _jsonl(pasta, "documento_habil_especial", [
        {"id_dh": 100, "id_empenho": 10, "descricao_situacao_dh": "Enviado com Sucesso", "valor_dh": 300.0, "valor_rateio_dh": 300.0},
        {"id_dh": 101, "id_empenho": 10, "descricao_situacao_dh": "Enviado com Sucesso", "valor_dh": 100.0, "valor_rateio_dh": None},
        {"id_dh": 102, "id_empenho": 11, "descricao_situacao_dh": "Enviado com Sucesso", "valor_dh": 50.0, "valor_rateio_dh": 50.0},
        {"id_dh": 103, "id_empenho": 12, "descricao_situacao_dh": "Minuta de DH", "valor_dh": 999.0, "valor_rateio_dh": 999.0}])
    _jsonl(pasta, "ordem_pagamento_ordem_bancaria_especial", [
        {"id_dh": 100, "data_emissao_ob": f"{ANO}-05-11"}, {"id_dh": 101, "data_emissao_ob": f"{ANO}-07-30"}])


def test_pagamentos_ligam_documento_empenho_ordem_e_emenda(tmp_path):
    _fonte(tmp_path)
    p = v.pagamentos_pix(tmp_path).set_index("id_dh")
    assert set(p.index) == {100, 101, 102}  # minutas fora
    assert p.loc[100, "dias"] == 10 and p.loc[101, "dias"] == 90 and np.isnan(p.loc[102, "dias"])
    assert p.loc[101, "valor"] == 100.0  # sem rateio, usa o valor do documento
    assert p.loc[100, "codigo_emenda"] == f"{ANO}00010001"


def test_por_deputado_mediana_ponderada_e_prazo(tmp_path):
    _fonte(tmp_path)
    dados = pd.DataFrame({"codigo_emenda": [f"{ANO}00010001", f"{ANO}00020001"], "id_deputado": [7.0, 8.0], "herdada_de": ["", "X"]})
    r = v.por_deputado(v.pagamentos_pix(tmp_path), dados).set_index(["periodo", "id_deputado"])
    assert r.loc[(str(ANO), 7), "dias_pix_mediana"] == 10  # 300 de 400 em 10 dias
    assert r.loc[(str(ANO), 7), "pct_pix_ate_30_dias"] == 75.0
    assert (str(ANO), 8) not in r.index  # herdada fica fora


def test_mediana_ponderada():
    assert v.mediana_ponderada(pd.Series([1.0, 2.0, 100.0]), pd.Series([1.0, 1.0, 5.0])) == 100.0
    assert np.isnan(v.mediana_ponderada(pd.Series([np.nan]), pd.Series([1.0])))
