"""Emendas por habitante em cada município, com os autores (pedido do Luiz em 15/12/2026).

Valor: tudo o que o arquivo de pagamentos por favorecido da CGU registra como recebido, de
emendas dos orçamentos de 2024 a 2026 (individuais, de bancada e de comissão), por favorecidos
localizados no município: a prefeitura e seus fundos, consórcios e órgãos municipais, entidades
privadas e pessoas. Ficam fora, e são informados à parte: bancos mandatários (o pagamento não diz
o município final), órgãos estaduais (atendem o estado inteiro) e empresas e órgãos federais.

População: estimativa oficial do IBGE do ano mais recente (SIDRA, tabela 6579). O município da CGU
vem só com nome e UF; a ligação ao código do IBGE é feita pelo nome normalizado dentro da UF e,
para grafias diferentes e nomes antigos, pela tabela versionada municipios_nomes.csv.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from iag.emendas import parametros as pe
from iag.emendas.comum import BRUTOS, normalizar
from iag.emendas.iee import COLUNAS_FAVORECIDOS

IBGE = BRUTOS.parent / "ibge"
NOMES = Path(__file__).with_name("municipios_nomes.csv")  # grafias e nomes antigos usados pela CGU
TIPOS_AUTOR = {
    "Emenda Individual - Transferências com Finalidade Definida": "individual",
    "Emenda Individual - Transferências Especiais": "individual",
    "Emenda de Bancada": "bancada",
    "Emenda de Comissão": "comissão",
    "Emenda de Relator": "relator",
}
# Natureza jurídica do favorecido → esfera. O que não está aqui e tem CNPJ ou CPF conta como "privada".
ESFERAS = {
    "Município": "municipal", "Fundo Público da Administração Direta Municipal": "municipal",
    "Autarquia Municipal": "municipal", "Fundação Pública de Direito Público Municipal": "municipal",
    "Fundação Pública de Direito Privado Municipal": "municipal", "Órgão Público do Poder Executivo Municipal": "municipal",
    "Consórcio Público de Direito Público (Associação Pública)": "municipal",
    "Estado ou Distrito Federal": "estadual", "Fundo Público da Administração Direta Estadual ou do Distrito Federal": "estadual",
    "Autarquia Estadual ou do Distrito Federal": "estadual", "Órgão Público Autônomo Estadual ou do Distrito Federal": "estadual",
    "Órgão Público do Poder Executivo Estadual ou do Distrito Federal": "estadual",
    "Fundação Pública de Direito Público Estadual ou do Distrito Federal": "estadual",
    "Órgão Público do Poder Judiciário Estadual": "estadual",
    "Empresa Pública": "federal ou outra", "Organização Internacional": "federal ou outra",
    "Sem informação": "sem informação", "": "sem informação",
}
# Faixas de porte usadas pelo IBGE nas publicações sobre municípios (habitantes).
PORTES = (5_000, 10_000, 20_000, 50_000, 100_000, 500_000)
NOMES_PORTES = ("até 5 mil", "5 a 10 mil", "10 a 20 mil", "20 a 50 mil", "50 a 100 mil", "100 a 500 mil", "mais de 500 mil")


def ler_pagamentos(caminho: Path) -> pd.DataFrame:
    """Pagamentos de emendas dos anos do IEE (todos os tipos), por favorecido."""
    f = pd.read_csv(caminho, sep=";", encoding="latin-1", dtype=str, keep_default_na=False,
                    usecols=list(COLUNAS_FAVORECIDOS)).rename(columns=COLUNAS_FAVORECIDOS)
    f["ano"] = pd.to_numeric(f["codigo_emenda"].str[:4], errors="coerce")
    f = f[f["ano"].isin(pe.ANOS_IEE)].copy()
    f["valor"] = f["valor"].str.replace(".", "", regex=False).str.replace(",", ".", regex=False).astype(float)
    return f.reset_index(drop=True)


def esfera(f: pd.DataFrame) -> pd.Series:
    """municipal, privada, estadual, intermediário (banco mandatário), federal ou outra, sem informação."""
    e = f["natureza"].map(ESFERAS).fillna("privada")
    sem_natureza = f["natureza"].isin(["", "Sem informação"])
    pessoa = f["codigo_favorecido"].str.replace(r"\D", "", regex=True).str.len() == 11
    e = e.where(~(sem_natureza & pessoa), "privada")
    return e.where(~f["codigo_favorecido"].str[:8].isin(pe.CNPJ_INTERMEDIARIOS), "intermediário")


def ler_ibge(pasta: Path = IBGE) -> pd.DataFrame:
    """Código, nome, UF e população estimada mais recente de cada município."""
    municipios = json.loads((pasta / "municipios.json").read_text(encoding="utf-8"))
    linhas = []
    for m in municipios:
        uf = (m.get("microrregiao") or {}).get("mesorregiao", {}).get("UF", {}).get("sigla") \
            or (m.get("regiao-imediata") or {}).get("regiao-intermediaria", {}).get("UF", {}).get("sigla")
        linhas.append((int(m["id"]), m["nome"], uf))
    mun = pd.DataFrame(linhas, columns=["codigo_ibge", "municipio", "uf"])
    sidra = json.loads((pasta / "populacao_estimada.json").read_text(encoding="utf-8"))
    pop = pd.DataFrame(sidra[1:]).rename(columns={"D1C": "codigo_ibge", "V": "populacao", "D3N": "ano_populacao"})
    pop = pop[pd.to_numeric(pop["populacao"], errors="coerce").notna()]
    pop["codigo_ibge"] = pop["codigo_ibge"].astype(int)
    pop["populacao"] = pop["populacao"].astype(int)
    pop["ano_populacao"] = pop["ano_populacao"].astype(int)
    pop = pop[pop["ano_populacao"] == pop["ano_populacao"].max()]
    return mun.merge(pop[["codigo_ibge", "populacao", "ano_populacao"]], on="codigo_ibge", how="left", validate="one_to_one")


def chave(nome: pd.Series) -> pd.Series:
    """Nome de município comparável: sem acentos, hífens, apóstrofos nem espaços duplos."""
    return nome.map(normalizar).str.replace(r"\b(D|DO|DA|DE|DOS|DAS) ", "", regex=True).str.replace(" ", "", regex=False)


def ligar_municipios(pagamentos: pd.DataFrame, ibge: pd.DataFrame, nomes: pd.DataFrame | None = None) -> pd.DataFrame:
    """Acrescenta codigo_ibge aos pagamentos pelo nome normalizado dentro da UF."""
    ref = ibge.assign(k=chave(ibge["municipio"]))[["uf", "k", "codigo_ibge"]]
    duplicados = ref.duplicated(["uf", "k"], keep=False)
    if duplicados.any():
        raise ValueError(f"nomes de município ambíguos na mesma UF: {ref[duplicados].to_dict('records')}")
    p = pagamentos.assign(k=chave(pagamentos["municipio_favorecido"]))
    p = p.merge(ref, left_on=["uf_favorecido", "k"], right_on=["uf", "k"], how="left").drop(columns=["k", "uf"])
    nomes = pd.read_csv(NOMES, dtype={"codigo_ibge": int}) if nomes is None else nomes
    if not set(nomes["codigo_ibge"]) <= set(ibge["codigo_ibge"]):
        raise ValueError("municipios_nomes.csv tem código que não está na lista do IBGE")
    alias = p[["uf_favorecido", "municipio_favorecido"]].merge(
        nomes, left_on=["uf_favorecido", "municipio_favorecido"], right_on=["uf", "nome_cgu"], how="left")["codigo_ibge"]
    p["codigo_ibge"] = p["codigo_ibge"].fillna(pd.Series(alias.to_numpy(), index=p.index))
    return p


def autores(pagamentos: pd.DataFrame, ligacao: pd.DataFrame) -> pd.DataFrame:
    """Rótulo do autor de cada pagamento: deputado (com id), senador, bancada, comissão ou relator."""
    chave_autor = ["codigo_autor", "nome_autor"]
    lig = ligacao[chave_autor + ["id_deputado", "tipo_autor"]].drop_duplicates(chave_autor)
    p = pagamentos.merge(lig, on=chave_autor, how="left")
    tipo = p["tipo"].map(TIPOS_AUTOR).fillna("outro")
    individual = tipo == "individual"
    p["id_deputado"] = pd.to_numeric(p["id_deputado"], errors="coerce").where(individual)
    p["tipo_autor"] = np.where(individual, p["tipo_autor"].fillna("sem_casamento").replace("", "sem_casamento"), tipo)
    return p


def por_municipio(p: pd.DataFrame, ibge: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Valor por município e por habitante, pares município × autor e o resumo da cobertura."""
    p = p.assign(esfera=esfera(p))
    local = p[p["esfera"].isin(["municipal", "privada"]) & p["codigo_ibge"].notna()].copy()
    local["codigo_ibge"] = local["codigo_ibge"].astype(int)

    tipos = local.pivot_table(index="codigo_ibge", columns=local["tipo"].map(TIPOS_AUTOR).fillna("outro"),
                              values="valor", aggfunc="sum", fill_value=0.0)
    tipos = tipos.reindex(columns=["individual", "bancada", "comissão"], fill_value=0.0).add_prefix("valor_")
    m = ibge.set_index("codigo_ibge").join(local.groupby("codigo_ibge")["valor"].sum().rename("valor")).join(tipos)
    m = m.join(local.groupby("codigo_ibge")["nome_autor"].nunique().rename("n_autores"))
    m = m.join(local[local["esfera"] == "privada"].groupby("codigo_ibge")["valor"].sum().rename("valor_privadas"))
    for c in ("valor", "valor_individual", "valor_bancada", "valor_comissão", "valor_privadas"):
        m[c] = m[c].fillna(0.0).round(2)
    m["n_autores"] = m["n_autores"].fillna(0).astype(int)
    m["por_habitante"] = (m["valor"] / m["populacao"]).round(2)
    mediana = m.loc[m["valor"] > 0, "por_habitante"].median()
    m["indice_relativo"] = (100 * m["por_habitante"] / mediana).round(1)  # 100 = mediana dos municípios que receberam
    m["porte"] = pd.cut(m["populacao"], [0, *PORTES, np.inf], labels=NOMES_PORTES, right=False)

    pares = local.groupby(["codigo_ibge", "codigo_autor", "nome_autor", "tipo_autor"], dropna=False).agg(
        valor=("valor", "sum"), id_deputado=("id_deputado", "first")).reset_index()
    pares["valor"] = pares["valor"].round(2)
    pares["pct_municipio"] = (100 * pares["valor"] / pares["codigo_ibge"].map(m["valor"])).round(2)
    maior = pares.sort_values("valor", ascending=False).drop_duplicates("codigo_ibge").set_index("codigo_ibge")
    m["maior_autor"] = maior["nome_autor"]
    m["pct_maior_autor"] = maior["pct_municipio"]

    cobertura = p.assign(no_municipio=p["esfera"].isin(["municipal", "privada"]) & p["codigo_ibge"].notna(),
                         sem_codigo=p["esfera"].isin(["municipal", "privada"]) & p["codigo_ibge"].isna())
    resumo = cobertura.groupby("esfera").agg(valor=("valor", "sum"), sem_codigo=("sem_codigo", "sum"))
    resumo["valor_mi"] = (resumo.pop("valor") / 1e6).round(1)
    resumo["pct"] = (100 * resumo["valor_mi"] / resumo["valor_mi"].sum()).round(2)
    return m.reset_index(), pares, resumo.reset_index()
