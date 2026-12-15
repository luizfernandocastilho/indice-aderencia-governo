"""Testes do Índice de Execução das Emendas (IEE), com dados mínimos escritos à mão."""

import numpy as np
import pandas as pd

from iag.emendas import iee
from iag.emendas import parametros as pe
from iag.emendas.comum import TIPO_ESPECIAL, TIPO_FINALIDADE


def _emendas():
    # deputado 1: obra (ação A, paga 50%) + Pix (paga 100%); deputado 2: só obra (ação A, paga 25%)
    linhas = [
        (1, "e1", TIPO_FINALIDADE, "A", 100.0, 50.0), (1, "e2", TIPO_ESPECIAL, "P", 100.0, 100.0),
        (2, "e3", TIPO_FINALIDADE, "A", 200.0, 50.0), (3, "e4", TIPO_FINALIDADE, "A", 10.0, 10.0),
    ]
    d = pd.DataFrame(linhas, columns=["id_deputado", "codigo_emenda", "tipo", "codigo_acao", "empenhado", "pago"])
    d["ano"], d["rap_pagos"], d["herdada_de"] = 2025, 0.0, ""
    herdada = d.iloc[[0]].assign(codigo_emenda="h1", herdada_de="FULANO", pago=0.0)
    return pd.concat([d, herdada], ignore_index=True)


def test_iee_esperado_relativo_e_amostra():
    r = iee.calcular(_emendas()).set_index(["periodo", "id_deputado"])
    a = r.loc["2025"]
    # taxa da ação A = (50 + 50 + 10) / (100 + 200 + 10); ação P = 100%
    taxa_a = 110 / 310
    assert a.loc[1, "iee"] == 75.0 and a.loc[2, "iee"] == 25.0
    assert np.isclose(a.loc[1, "iee_esperado"], round(100 * (100 * taxa_a + 100) / 200, 2))
    assert np.isclose(a.loc[2, "iee_relativo"], round(25 - 100 * taxa_a, 2), atol=0.01)
    assert a.loc[1, "pct_pix"] == 50.0 and a.loc[1, "n_emendas"] == 2  # herdada fora
    # cota = mediana do empenhado (10, 200, 200) = 200; 10 < 25% de 200: sem nota
    assert not a.loc[3, "amostra_suficiente"] and pd.isna(a.loc[3, "iee"]) and pd.isna(a.loc[3, "faixa"])
    assert bool(r.loc[("legislatura", 1), "provisorio"]) == (pe.ANO_ABERTO in pe.ANOS_IEE)


def test_faixa_corte_vai_para_cima():
    f = iee.faixa(pd.Series([0.0, pe.CORTES_FAIXAS_IEE[0], 99.0, None]))
    assert list(f[:3]) == [pe.NOMES_FAIXAS_IEE[0], pe.NOMES_FAIXAS_IEE[1], pe.NOMES_FAIXAS_IEE[-1]] and pd.isna(f[3])


def test_mes_da_metade_do_pago():
    g = pd.DataFrame({"mes_pagamento": [3, 7, 12], "valor": [10.0, 30.0, 60.0]})
    assert iee._mes_metade(g) == 12
    g["valor"] = [10.0, 45.0, 45.0]
    assert iee._mes_metade(g) == 7


def test_jenks_separa_grupos_obvios():
    assert iee.cortes_jenks(np.array([1, 2, 3, 50, 51, 52, 98, 99, 100.0]), k=3) == [50.0, 98.0]
