"""Índice de Execução das Emendas (IEE), por deputado e ano do orçamento (proposta E02).

IEE = pago no próprio ano ÷ empenhado × 100, só com emendas individuais próprias (sem herdadas).
IEE esperado = mesma conta, trocando o pago de cada emenda pelo que se pagaria com a taxa de todas
as emendas próprias dos deputados com a mesma ação orçamentária, ano e tipo. IEE relativo = IEE − esperado.
Ao lado: parte em Pix, mês em que se chegou à metade do pago no ano, destino (municípios, maior
município, entidades privadas), a partir do arquivo "Por favorecido" da CGU.

Uso: ``python -m iag.emendas.iee --faixas`` recalcula os cortes de Jenks nos anos fechados.
"""

from __future__ import annotations

import sys

import numpy as np
import pandas as pd

from iag.emendas import parametros as pe
from iag.emendas.comum import BRUTOS, TIPO_ESPECIAL, razao

PERIODO_LEGISLATURA = "legislatura"
ARQUIVO_FAVORECIDOS = BRUTOS / "cgu" / "extraido" / "EmendasParlamentares_PorFavorecido.csv"
COLUNAS_FAVORECIDOS = {
    "Código da Emenda": "codigo_emenda", "Código do Autor da Emenda": "codigo_autor",
    "Nome do Autor da Emenda": "nome_autor", "Tipo de Emenda": "tipo", "Ano/Mês": "ano_mes",
    "Código do Favorecido": "codigo_favorecido", "Natureza Jurídica": "natureza",
    "UF Favorecido": "uf_favorecido", "Município Favorecido": "municipio_favorecido", "Valor Recebido": "valor",
}


def proprias(dados: pd.DataFrame) -> pd.DataFrame:
    """Emendas próprias de deputados ligados, nos anos do IEE (``dados`` = ligacao.juntar)."""
    d = dados[dados["id_deputado"].notna() & (dados["herdada_de"] == "") & dados["ano"].isin(pe.ANOS_IEE)].copy()
    d["id_deputado"] = d["id_deputado"].astype(int)
    return d


def faixa(iee: pd.Series, cortes=pe.CORTES_FAIXAS_IEE) -> pd.Series:
    """Nome da faixa; o corte pertence à faixa de cima, como no IAG."""
    k = np.digitize(iee.to_numpy(dtype=float), cortes)
    return pd.Series([pe.NOMES_FAIXAS_IEE[i] for i in k], index=iee.index).where(iee.notna())


def _notas(t: pd.DataFrame, cota: pd.Series) -> pd.DataFrame:
    t["iee"] = (100 * razao(t["pago"], t["empenhado"])).round(2)
    t["iee_esperado"] = (100 * razao(t["pago_esperado"], t["empenhado"])).round(2)
    t["iee_relativo"] = (t["iee"] - t["iee_esperado"]).round(2)
    t["pct_pix"] = (100 * razao(t["empenhado_pix"], t["empenhado"])).round(2)
    t["cota"] = cota.round(2)
    t["amostra_suficiente"] = t["empenhado"] >= pe.AMOSTRA_MINIMA_COTA * t["cota"]
    for c in ("iee", "iee_esperado", "iee_relativo"):
        t[c] = t[c].where(t["amostra_suficiente"])
    t["faixa"] = faixa(t["iee"])
    return t


def calcular(dados: pd.DataFrame) -> pd.DataFrame:
    """Uma linha por deputado e período ("2024", "2025", "2026" e "legislatura")."""
    d = proprias(dados)
    chave = list(pe.CHAVE_ESPERADO)
    taxa = d.groupby(chave)["pago"].transform("sum") / d.groupby(chave)["empenhado"].transform("sum")
    d["pago_esperado"] = d["empenhado"] * taxa.fillna(0.0)
    d["empenhado_pix"] = d["empenhado"].where(d["tipo"] == TIPO_ESPECIAL, 0.0)
    somas = ["empenhado", "pago", "rap_pagos", "pago_esperado", "empenhado_pix"]

    por_ano = d.groupby(["id_deputado", "ano"]).agg(n_emendas=("codigo_emenda", "nunique"),
                                                     **{c: (c, "sum") for c in somas}).reset_index()
    cota_ano = por_ano[por_ano["empenhado"] > 0].groupby("ano")["empenhado"].median()
    anos = _notas(por_ano, por_ano["ano"].map(cota_ano))
    anos["periodo"] = anos["ano"].astype(str)
    anos["provisorio"] = anos["ano"] == pe.ANO_ABERTO

    leg = d.groupby("id_deputado").agg(n_emendas=("codigo_emenda", "nunique"), **{c: (c, "sum") for c in somas})
    leg["n_anos"] = por_ano.groupby("id_deputado")["ano"].nunique()
    leg = _notas(leg.reset_index(), pd.Series(cota_ano.sum(), index=range(len(leg))))
    leg["periodo"] = PERIODO_LEGISLATURA
    leg["provisorio"] = pe.ANO_ABERTO in pe.ANOS_IEE
    r = pd.concat([anos.drop(columns="ano"), leg], ignore_index=True)
    r["n_anos"] = r["n_anos"].fillna(1).astype(int)
    for c in ("empenhado", "pago", "rap_pagos", "pago_esperado", "empenhado_pix"):
        r[c] = r[c].round(2)
    frente = ["id_deputado", "periodo", "provisorio", "amostra_suficiente", "iee", "iee_esperado", "iee_relativo",
              "faixa", "n_emendas", "n_anos", "empenhado", "pago", "rap_pagos", "pago_esperado", "pct_pix", "cota"]
    return r[frente + [c for c in r if c not in frente]].sort_values(["periodo", "id_deputado"]).reset_index(drop=True)


def ler_favorecidos(caminho=ARQUIVO_FAVORECIDOS) -> pd.DataFrame:
    """Pagamentos das emendas individuais dos anos do IEE, por favorecido e mês."""
    f = pd.read_csv(caminho, sep=";", encoding="latin-1", dtype=str, keep_default_na=False,
                    usecols=list(COLUNAS_FAVORECIDOS)).rename(columns=COLUNAS_FAVORECIDOS)
    f["ano"] = pd.to_numeric(f["codigo_emenda"].str[:4], errors="coerce")
    f = f[f["tipo"].str.startswith("Emenda Individual") & f["ano"].isin(pe.ANOS_IEE)].copy()
    f["ano"] = f["ano"].astype(int)
    f["valor"] = f["valor"].str.replace(".", "", regex=False).str.replace(",", ".", regex=False).astype(float)
    f["ano_pagamento"] = f["ano_mes"].str[:4].astype(int)
    f["mes_pagamento"] = f["ano_mes"].str[4:6].astype(int)
    return f.reset_index(drop=True)


def _mes_metade(g: pd.DataFrame) -> float:
    """Primeiro mês em que o pago acumulado no ano chega à metade do pago no ano."""
    m = g.groupby("mes_pagamento")["valor"].sum().sort_index().cumsum()
    return float(m.index[np.argmax(m.to_numpy() >= m.iloc[-1] / 2)]) if len(m) and m.iloc[-1] > 0 else np.nan


def destino(favorecidos: pd.DataFrame, ligacao: pd.DataFrame) -> pd.DataFrame:
    """Velocidade e destino por deputado e período, com os pagamentos de emendas próprias."""
    chave = ["codigo_autor", "nome_autor"]
    f = favorecidos.merge(ligacao[chave + ["id_deputado", "herdada_de"]], on=chave, how="left", validate="many_to_one")
    f["id_deputado"] = pd.to_numeric(f["id_deputado"], errors="coerce")
    f = f[f["id_deputado"].notna() & (f["herdada_de"].fillna("") == "")].copy()
    f["id_deputado"] = f["id_deputado"].astype(int)
    raiz = f["codigo_favorecido"].str[:8]
    f["intermediario"] = raiz.isin(pe.CNPJ_INTERMEDIARIOS)
    f["privada"] = f["natureza"].isin(pe.NATUREZAS_PRIVADAS) | (f["natureza"] == "") & (f["codigo_favorecido"].str.len() == 11)
    f["lugar"] = f["municipio_favorecido"] + "/" + f["uf_favorecido"]
    f["ano_emenda"] = f["ano"]  # cópia: a coluna do agrupamento não chega a resumo()

    def resumo(g: pd.DataFrame) -> pd.Series:
        no_ano = g[g["ano_pagamento"] == g["ano_emenda"]]
        final = g[~g["intermediario"] & (g["municipio_favorecido"] != "")]
        por_lugar = final.groupby("lugar")["valor"].sum()
        total = g["valor"].sum()
        return pd.Series({
            "mes_metade_pago": _mes_metade(no_ano),
            "n_municipios": int(por_lugar.size),
            "pct_maior_municipio": round(100 * por_lugar.max() / por_lugar.sum(), 2) if por_lugar.sum() > 0 else np.nan,
            "maior_municipio": por_lugar.idxmax() if por_lugar.sum() > 0 else "",
            "pct_intermediario": round(100 * g.loc[g["intermediario"], "valor"].sum() / total, 2) if total > 0 else np.nan,
            "pct_privadas": round(100 * g.loc[g["privada"], "valor"].sum() / total, 2) if total > 0 else np.nan,
            "pago_favorecidos": round(total, 2),
        })

    anos = f.groupby(["id_deputado", "ano"]).apply(resumo, include_groups=False).reset_index()
    anos["periodo"] = anos.pop("ano").astype(str)
    leg = f.groupby("id_deputado").apply(resumo, include_groups=False).reset_index()
    leg["periodo"] = PERIODO_LEGISLATURA
    leg["mes_metade_pago"] = np.nan  # o mês só faz sentido dentro de um ano
    return pd.concat([anos, leg], ignore_index=True)


def juntar_iag(iee: pd.DataFrame, iag: pd.DataFrame) -> pd.DataFrame:
    """IEE com o IAG ponderado e a faixa do IAG da legislatura (só amostra suficiente no IAG)."""
    colunas = ["id_deputado", "iag_ponderado", "faixa"]
    i = iag.loc[iag["amostra_suficiente"], colunas].rename(columns={"faixa": "faixa_iag"})
    return iee.merge(i, on="id_deputado", how="left")


def cortes_jenks(valores: np.ndarray, k: int = 5) -> list[float]:
    """Limites inferiores das classes 2..k pela otimização de Fisher-Jenks."""
    x = np.sort(np.asarray(valores, dtype=float))
    n = len(x)
    cs, cs2 = np.concatenate([[0], np.cumsum(x)]), np.concatenate([[0], np.cumsum(x * x)])
    custo = np.full((k + 1, n + 1), np.inf)
    corte = np.zeros((k + 1, n + 1), dtype=int)
    custo[0, 0] = 0
    for c in range(1, k + 1):
        for j in range(c, n + 1):
            i = np.arange(c - 1, j)
            s1 = cs[j] - cs[i]
            v = custo[c - 1, i] + cs2[j] - cs2[i] - s1 * s1 / (j - i)
            t = int(np.argmin(v))
            custo[c, j], corte[c, j] = v[t], i[t]
    limites, j = [], n
    for c in range(k, 1, -1):
        j = corte[c, j]
        limites.append(float(x[j]))
    return sorted(round(v, 1) for v in limites)


if __name__ == "__main__" and "--faixas" in sys.argv:
    from iag.emendas import comum, ligacao

    tabela = pd.read_csv(comum.SAIDA / "ligacao_autores.csv", dtype={"codigo_autor": str}, keep_default_na=False)
    tabela["id_deputado"] = pd.to_numeric(tabela["id_deputado"], errors="coerce")
    r = calcular(ligacao.juntar(comum.ler_cgu(), tabela))
    base = r[r["periodo"].isin([str(a) for a in pe.ANOS_FECHADOS]) & r["amostra_suficiente"]]
    print(f"{len(base)} deputados-ano; cortes de Jenks: {cortes_jenks(base['iee'].to_numpy())}")
    print(f"em uso em parametros.py: {list(pe.CORTES_FAIXAS_IEE)}")
