"""Indicadores de execução das emendas por deputado e ano e por deputado e período.

Emendas herdadas de ex-parlamentares ficam em colunas próprias (sufixo _herdado) e nunca somam.
Uma emenda (código) pode ter linhas dos dois tipos: n_emendas_fd + n_emendas_esp pode passar de n_emendas.
"""

from __future__ import annotations

import pandas as pd

from iag.emendas.comum import PERIODOS, TIPO_ESPECIAL, TIPO_FINALIDADE, VALORES, razao

TIPOS = {"_fd": TIPO_FINALIDADE, "_esp": TIPO_ESPECIAL}
DEPUTADO = ["id_deputado", "nome_deputado", "uf"]


def _somar(dados: pd.DataFrame, chave: list[str], sufixo: str = "") -> pd.DataFrame:
    g = dados.groupby(chave)
    r = g[VALORES].sum().round(2)
    r.insert(0, "n_emendas", g["codigo_emenda"].nunique())
    r["taxa_execucao"] = razao(r["pago"], r["empenhado"])
    r["pago_total"] = (r["pago"] + r["rap_pagos"]).round(2)
    return r.add_suffix(sufixo)


def _completar(dados: pd.DataFrame, chave: list[str]) -> pd.DataFrame:
    """Totais, totais por tipo e herdadas, uma linha por chave."""
    proprias, herdadas = dados[dados["herdada_de"] == ""], dados[dados["herdada_de"] != ""]
    partes = [_somar(proprias, chave)]
    partes += [_somar(proprias[proprias["tipo"] == tipo], chave, sufixo) for sufixo, tipo in TIPOS.items()]
    h = _somar(herdadas, chave).drop(columns="taxa_execucao")
    partes.append(h.rename(columns={c: "n_emendas_herdadas" if c == "n_emendas" else f"{c}_herdado" for c in h}))
    r = pd.concat(partes, axis=1).sort_index()
    for c in r.columns:
        if c.startswith("n_emendas"):
            r[c] = r[c].fillna(0).astype(int)
        elif not c.startswith("taxa"):
            r[c] = r[c].fillna(0.0)
        else:
            r[c] = r[c].round(6)
    return r


def por_ano(dados: pd.DataFrame) -> pd.DataFrame:
    """Uma linha por deputado e ano da emenda."""
    ligados = dados[dados["id_deputado"].notna()]
    return _completar(ligados, DEPUTADO + ["ano"]).reset_index()


def _pct(parte: pd.Series, todo: pd.Series) -> pd.Series:
    return (100 * razao(parte.reindex(todo.index, fill_value=0.0), todo)).round(2)


def _distribuicao(proprias: pd.DataFrame) -> pd.DataFrame:
    """Função, municípios e lugar, em % do valor empenhado."""
    total = proprias.groupby("id_deputado")["empenhado"].sum()

    def soma(filtro: pd.Series) -> pd.Series:
        return proprias[filtro].groupby("id_deputado")["empenhado"].sum()

    r = pd.DataFrame(index=total.index)
    funcoes = proprias.groupby(["id_deputado", "funcao"])["empenhado"].sum().reset_index()
    funcoes = funcoes[funcoes["empenhado"] > 0].sort_values(["id_deputado", "empenhado", "funcao"],
                                                            ascending=[True, False, True])
    funcoes["posicao"] = funcoes.groupby("id_deputado").cumcount() + 1
    for n in (1, 2, 3):
        f = funcoes[funcoes["posicao"] == n].set_index("id_deputado")
        r[f"funcao_{n}"] = f["funcao"].reindex(r.index)
        r[f"funcao_{n}_pct"] = (100 * razao(f["empenhado"].reindex(r.index), total)).round(2)
    com_municipio = proprias[proprias["municipio"] != ""]
    r["n_municipios"] = (com_municipio["municipio"] + "/" + com_municipio["uf_emenda"]).groupby(
        com_municipio["id_deputado"]).nunique().reindex(r.index, fill_value=0)
    r["pct_no_estado"] = _pct(soma(proprias["uf_emenda"] == proprias["uf"]), total)
    r["pct_nacional"] = _pct(soma(proprias["localidade"].str.casefold() == "nacional"), total)
    r["pct_sem_municipio"] = _pct(soma(proprias["municipio"] == ""), total)
    return r


def por_deputado(dados: pd.DataFrame) -> pd.DataFrame:
    """Uma linha por deputado e período (2024–2026 juntos; 2023 à parte)."""
    ligados = dados[dados["id_deputado"].notna()]
    partes = []
    for periodo, anos in PERIODOS.items():
        d = ligados[ligados["ano"].isin(anos)]
        if d.empty:
            continue
        proprias = d[d["herdada_de"] == ""]
        r = _completar(d, DEPUTADO).reset_index()
        n_anos = proprias.groupby("id_deputado")["ano"].nunique()
        r.insert(3, "periodo", periodo)
        r.insert(4, "n_anos_com_emenda", r["id_deputado"].map(n_anos).fillna(0).astype(int))
        partes.append(r.merge(_distribuicao(proprias), on="id_deputado", how="left"))
    r = pd.concat(partes, ignore_index=True)
    r["n_municipios"] = r["n_municipios"].fillna(0).astype(int)
    return r
