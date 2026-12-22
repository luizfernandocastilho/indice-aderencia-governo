"""Transferências especiais no Transferegov: planos por autor e ano e conferência com a CGU.

Nenhuma saída leva banco, agência ou conta: a leitura já descarta esses campos.
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from iag.emendas import ligacao
from iag.emendas.comum import BRUTOS, TIPO_ESPECIAL

CAMPOS = {
    "codigo_parlamentar_emenda_plano_acao": "codigo_autor", "nome_parlamentar_emenda_plano_acao": "nome_autor",
    "ano_emenda_parlamentar_plano_acao": "ano", "cnpj_beneficiario_plano_acao": "beneficiario",
    "situacao_plano_acao": "situacao", "valor_custeio_plano_acao": "custeio",
    "valor_investimento_plano_acao": "investimento",
}
TOLERANCIA_REAIS = 1.0
TOLERANCIA_PCT = 1.5


def ler(caminho: Path = BRUTOS / "transferegov" / "plano_acao_especial.jsonl") -> pd.DataFrame:
    with caminho.open() as f:
        return pd.DataFrame([{c: r[c] for c in CAMPOS} for r in map(json.loads, f)])


def por_autor_ano(planos: pd.DataFrame) -> pd.DataFrame:
    """Planos de ação por código do parlamentar e ano da emenda."""
    d = planos[list(CAMPOS)].rename(columns=CAMPOS)
    d["ano"] = d["ano"].astype(int)
    d["valor"] = d["custeio"].fillna(0) + d["investimento"].fillna(0)
    d["impedido"] = d["situacao"].str.startswith("IMPEDIDO")
    d["valor_ok"] = d["valor"].where(~d["impedido"], 0.0)
    r = d.groupby(["codigo_autor", "ano"]).agg(
        nome_autor=("nome_autor", "first"), n_planos=("valor", "size"), valor_planos=("valor", "sum"),
        valor_sem_impedidos=("valor_ok", "sum"), n_beneficiarios=("beneficiario", "nunique"),
        n_impedidos=("impedido", "sum")).reset_index()
    r["pct_impedidos"] = (100 * r["n_impedidos"] / r["n_planos"]).round(2)
    return r.round({"valor_planos": 2, "valor_sem_impedidos": 2})


def ligar(resumo: pd.DataFrame, deputados: pd.DataFrame, senadores: pd.DataFrame,
          manual: pd.DataFrame | None = None) -> pd.DataFrame:
    """Liga pelo nome, com as mesmas regras da CGU. Sem UF de apoio: aqui não há nomes repetidos."""
    nomes = resumo.groupby(["codigo_autor", "nome_autor"])["ano"].agg(lambda a: tuple(sorted(set(a))))
    tabela = nomes.rename("anos").reset_index().assign(uf_emendas="")
    ligados = ligacao.ligar(tabela, deputados, senadores, manual)
    return resumo.merge(ligados[["codigo_autor", "nome_autor", "id_deputado", "nome_deputado", "uf", "tipo_autor"]],
                        on=["codigo_autor", "nome_autor"], how="left", validate="many_to_one")


def conferir(resumo: pd.DataFrame, emendas: pd.DataFrame) -> pd.DataFrame:
    """Planos não impedidos x Valor Empenhado das especiais na CGU, por código do autor e ano."""
    cgu = emendas[emendas["tipo"] == TIPO_ESPECIAL]
    cgu = cgu.assign(pago_cgu=cgu["pago"] + cgu["rap_pagos"]).groupby(["codigo_autor", "ano"]).agg(
        nome_cgu=("nome_autor", "first"), empenhado_cgu=("empenhado", "sum"), pago_cgu=("pago_cgu", "sum")).reset_index()
    r = resumo.merge(cgu, on=["codigo_autor", "ano"], how="outer", indicator="onde")
    r["onde"] = r["onde"].map({"both": "nas duas", "left_only": "só Transferegov", "right_only": "só CGU"})
    r["nome_autor"] = r["nome_autor"].fillna(r["nome_cgu"])
    valores = ["valor_planos", "valor_sem_impedidos", "empenhado_cgu", "pago_cgu"]
    r[valores] = r[valores].fillna(0.0).round(2)
    r["diferenca"] = (r["valor_sem_impedidos"] - r["empenhado_cgu"]).round(2)
    r["diferenca_pct"] = (100 * r["diferenca"] / r["empenhado_cgu"].where(r["empenhado_cgu"] != 0)).round(3)
    r["bate"] = r["diferenca"].abs() <= TOLERANCIA_REAIS
    r["bate_ate_1_5pct"] = r["bate"] | (r["diferenca_pct"].abs() <= TOLERANCIA_PCT)
    r["bate_com_pago"] = (r["valor_sem_impedidos"] - r["pago_cgu"]).abs() <= TOLERANCIA_REAIS
    return r[["codigo_autor", "nome_autor", "ano", "id_deputado", "tipo_autor", "onde", *valores, "diferenca",
              "diferenca_pct", "bate", "bate_ate_1_5pct", "bate_com_pago"]]


def resumir_conferencia(conf: pd.DataFrame) -> pd.DataFrame:
    def linha(d: pd.DataFrame) -> pd.Series:
        return pd.Series({
            "autores": len(d), "batem": d["bate"].sum(), "batem_ate_1_5pct": d["bate_ate_1_5pct"].sum(),
            "batem_com_pago": d["bate_com_pago"].sum(),
            "planos_mi": d["valor_planos"].sum() / 1e6, "sem_impedidos_mi": d["valor_sem_impedidos"].sum() / 1e6,
            "cgu_mi": d["empenhado_cgu"].sum() / 1e6, "pago_cgu_mi": d["pago_cgu"].sum() / 1e6, "diferenca_mi": d["diferenca"].sum() / 1e6})
    r = pd.DataFrame({str(ano): linha(d) for ano, d in conf.groupby("ano")} | {"total": linha(conf)}).T
    return r.astype({"autores": int, "batem": int, "batem_ate_1_5pct": int, "batem_com_pago": int}).rename_axis("ano").round(2)
