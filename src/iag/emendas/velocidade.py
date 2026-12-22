"""Velocidade de pagamento das emendas Pix (transferências especiais), em dias, pelo Transferegov.

Caminho: documento hábil (valor) → empenho (data de emissão, plano de ação) → ordem bancária
(data de emissão da OB, o registro mais próximo do pagamento) → plano de ação (número da emenda).
Só empenhos "Enviado" e documentos hábeis "Enviado com Sucesso"; minutas ficam fora.

Limite: na consulta de 15/12/2026 a API só trazia movimentos até 24/6/2026. Por isso o ano em
aberto (parametros.ANO_ABERTO) fica sem velocidade em dias. Para as emendas com finalidade definida
não há data de empenho no download aberto da CGU: para elas vale o mês da metade do pago (iee.py).
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from iag.emendas import parametros as pe
from iag.emendas.comum import BRUTOS

PASTA = BRUTOS / "transferegov"
PRAZO_DIAS = 30  # parte do valor com ordem bancária em até 30 dias do empenho


def _ler(pasta, nome: str, colunas: list[str]) -> pd.DataFrame:
    d = pd.read_json(pasta / f"{nome}.jsonl", lines=True, dtype=False)
    return d[colunas]


def pagamentos_pix(pasta=PASTA) -> pd.DataFrame:
    """Uma linha por documento hábil: emenda, ano, valor, data do empenho, data da OB e dias entre elas."""
    plano = _ler(pasta, "plano_acao_especial", ["id_plano_acao", "ano_plano_acao", "numero_emenda_parlamentar_plano_acao"])
    emp = _ler(pasta, "empenho_especial", ["id_empenho", "id_plano_acao", "descricao_situacao_empenho", "data_emissao_empenho"])
    dh = _ler(pasta, "documento_habil_especial", ["id_dh", "id_empenho", "descricao_situacao_dh", "valor_dh", "valor_rateio_dh"])
    ob = _ler(pasta, "ordem_pagamento_ordem_bancaria_especial", ["id_dh", "data_emissao_ob"])

    emp = emp[emp["descricao_situacao_empenho"] == "Enviado"].drop(columns="descricao_situacao_empenho")
    dh = dh[dh["descricao_situacao_dh"] == "Enviado com Sucesso"].drop(columns="descricao_situacao_dh")
    dh["valor"] = pd.to_numeric(dh["valor_rateio_dh"], errors="coerce").fillna(pd.to_numeric(dh["valor_dh"], errors="coerce"))
    ob = ob.groupby("id_dh", as_index=False)["data_emissao_ob"].min()  # uma OB por documento hábil

    d = (dh[["id_dh", "id_empenho", "valor"]]
         .merge(emp, on="id_empenho", how="inner", validate="many_to_one")
         .merge(ob, on="id_dh", how="left", validate="one_to_one")
         .merge(plano, on="id_plano_acao", how="inner", validate="many_to_one"))
    d["data_empenho"] = pd.to_datetime(d["data_emissao_empenho"])
    d["data_ob"] = pd.to_datetime(d["data_emissao_ob"])
    d["dias"] = (d["data_ob"] - d["data_empenho"]).dt.days
    d["codigo_emenda"] = d["numero_emenda_parlamentar_plano_acao"].astype(str).str.strip()
    d["ano"] = pd.to_numeric(d["ano_plano_acao"]).astype(int)
    return d[["codigo_emenda", "ano", "id_dh", "valor", "data_empenho", "data_ob", "dias"]]


def mediana_ponderada(valores: pd.Series, pesos: pd.Series) -> float:
    """Valor em que se acumula metade do peso (pesos não negativos)."""
    m = valores.notna() & pesos.notna() & (pesos > 0)
    if not m.any():
        return np.nan
    v, p = valores[m].to_numpy(dtype=float), pesos[m].to_numpy(dtype=float)
    ordem = np.argsort(v, kind="stable")
    acumulado = np.cumsum(p[ordem])
    return float(v[ordem][np.searchsorted(acumulado, acumulado[-1] / 2)])


def por_deputado(pagamentos: pd.DataFrame, dados: pd.DataFrame) -> pd.DataFrame:
    """Dias até a OB por deputado e período, só emendas Pix próprias e anos fechados.

    ``dados`` = ligacao.juntar (CGU com id do deputado): dá o dono de cada código de emenda.
    """
    donos = dados[dados["id_deputado"].notna() & (dados["herdada_de"] == "")][["codigo_emenda", "id_deputado"]]
    donos = donos.drop_duplicates("codigo_emenda").astype({"id_deputado": int})
    p = pagamentos[pagamentos["ano"].isin(pe.ANOS_IEE) & (pagamentos["ano"] != pe.ANO_ABERTO)]
    p = p.merge(donos, on="codigo_emenda", how="inner")

    def resumo(g: pd.DataFrame) -> pd.Series:
        total = g["valor"].sum()
        no_prazo = g.loc[g["dias"].notna() & (g["dias"] <= PRAZO_DIAS), "valor"].sum()
        return pd.Series({
            "dias_pix_mediana": mediana_ponderada(g["dias"], g["valor"]),
            "pct_pix_ate_30_dias": round(100 * no_prazo / total, 2) if total > 0 else np.nan,
        })

    anos = p.groupby(["id_deputado", "ano"]).apply(resumo, include_groups=False).reset_index()
    anos["periodo"] = anos.pop("ano").astype(str)
    leg = p.groupby("id_deputado").apply(resumo, include_groups=False).reset_index()
    leg["periodo"] = "legislatura"
    return pd.concat([anos, leg], ignore_index=True)
