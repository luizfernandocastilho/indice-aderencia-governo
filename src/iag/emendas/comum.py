"""Caminhos, leitura do CSV da CGU e funções usadas por todo o módulo de emendas."""

from __future__ import annotations

import re
import unicodedata
from pathlib import Path

import pandas as pd

RAIZ = Path(__file__).resolve().parents[3]
BRUTOS = RAIZ / "dados" / "brutos" / "emendas"
SAIDA = RAIZ / "dados" / "emendas"

TIPO_FINALIDADE = "Emenda Individual - Transferências com Finalidade Definida"
TIPO_ESPECIAL = "Emenda Individual - Transferências Especiais"
ANOS = (2023, 2024, 2025, 2026)
# O orçamento de 2023 foi emendado em 2022, pela legislatura anterior; por isso fica à parte.
PERIODOS = {"2023": (2023,), "2024-2026": (2024, 2025, 2026)}

UF_SIGLA = {
    "ACRE": "AC", "ALAGOAS": "AL", "AMAPÁ": "AP", "AMAZONAS": "AM", "BAHIA": "BA", "CEARÁ": "CE",
    "DISTRITO FEDERAL": "DF", "ESPÍRITO SANTO": "ES", "GOIÁS": "GO", "MARANHÃO": "MA", "MATO GROSSO": "MT",
    "MATO GROSSO DO SUL": "MS", "MINAS GERAIS": "MG", "PARÁ": "PA", "PARAÍBA": "PB", "PARANÁ": "PR",
    "PERNAMBUCO": "PE", "PIAUÍ": "PI", "RIO DE JANEIRO": "RJ", "RIO GRANDE DO NORTE": "RN",
    "RIO GRANDE DO SUL": "RS", "RONDÔNIA": "RO", "RORAIMA": "RR", "SANTA CATARINA": "SC", "SÃO PAULO": "SP",
    "SERGIPE": "SE", "TOCANTINS": "TO",
}
SEM_LUGAR = ("Sem informação", "Múltiplo")  # valores de UF e Município que não identificam o lugar

COLUNAS_CGU = {
    "Código da Emenda": "codigo_emenda", "Ano da Emenda": "ano", "Tipo de Emenda": "tipo",
    "Código do Autor da Emenda": "codigo_autor", "Nome do Autor da Emenda": "nome_autor",
    "Localidade de aplicação do recurso": "localidade", "Município": "municipio", "UF": "uf_emenda",
    "Nome Função": "funcao", "Código Ação": "codigo_acao", "Valor Empenhado": "empenhado", "Valor Liquidado": "liquidado",
    "Valor Pago": "pago", "Valor Restos A Pagar Pagos": "rap_pagos",
}
VALORES = ["empenhado", "liquidado", "pago", "rap_pagos"]

_HERANCA = re.compile(r"\s*\(EX-PARLAMENTAR\s+([^,)]+).*$", re.IGNORECASE | re.DOTALL)


def normalizar(nome: str | None) -> str:
    """Maiúsculas, sem acentos nem pontuação, espaços únicos e sem o prefixo "DEP."."""
    if not isinstance(nome, str):
        return ""
    ascii_ = unicodedata.normalize("NFKD", nome).encode("ascii", "ignore").decode().upper()
    return " ".join(re.sub(r"[^A-Z0-9]+", " ", ascii_).split()).removeprefix("DEP ")


def separar_heranca(nome: str) -> tuple[str, str]:
    """Separa "FULANO (EX-PARLAMENTAR SICRANO, ...)" em ("FULANO", "SICRANO")."""
    achado = _HERANCA.search(nome)
    if not achado:
        return nome.strip(), ""
    return nome[: achado.start()].strip(), achado.group(1).strip()


def razao(parte: pd.Series, todo: pd.Series) -> pd.Series:
    """parte / todo; vazio quando o todo é zero (ex.: taxa de execução sem empenho)."""
    return parte / todo.where(todo != 0)


def ler_cgu(caminho: Path = BRUTOS / "cgu" / "extraido" / "EmendasParlamentares.csv") -> pd.DataFrame:
    """Emendas individuais de 2023 a 2026 do Portal da Transparência (uma linha por emenda × localidade × ação)."""
    d = pd.read_csv(caminho, sep=";", encoding="latin-1", dtype=str, keep_default_na=False)
    d = d.rename(columns=COLUNAS_CGU)[list(COLUNAS_CGU.values())]
    d["ano"] = d["ano"].astype(int)
    d = d[d["tipo"].isin([TIPO_FINALIDADE, TIPO_ESPECIAL]) & d["ano"].isin(ANOS)].reset_index(drop=True)
    for c in VALORES:
        d[c] = d[c].str.replace(".", "", regex=False).str.replace(",", ".", regex=False).astype(float)
    desconhecidas = set(d["uf_emenda"]) - set(UF_SIGLA) - set(SEM_LUGAR)
    if desconhecidas:
        raise ValueError(f"UF desconhecida no CSV da CGU: {sorted(desconhecidas)}")
    d["uf_emenda"] = d["uf_emenda"].map(UF_SIGLA).fillna("")
    d["municipio"] = d["municipio"].where(~d["municipio"].isin(SEM_LUGAR), "")
    return d


def gravar(df: pd.DataFrame, nome: str) -> Path:
    SAIDA.mkdir(parents=True, exist_ok=True)
    caminho = SAIDA / nome
    df.to_csv(caminho, index=False)
    return caminho
