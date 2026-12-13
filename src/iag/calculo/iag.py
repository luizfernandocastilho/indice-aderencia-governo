"""Cálculo do IAG por deputado e período (T05): ouro.iag, ouro.iag_partido, ouro.iag_trocas.

Períodos (coluna ``periodo``):
- ``ano:AAAA``: cada ano civil (2027 só com janeiro, mandato presidencial seguinte);
- ``legislatura``: 1/2/2023 a 31/12/2026 (sem janeiro de 2027, outro mandato);
- ``movel:AAAA-MM``: janela de 12 meses que fecha no mês indicado, sem atravessar
  a troca de mandato presidencial (1/1/2027).

Nenhum período mistura mandatos presidenciais (teste em tests/test_calculo.py).
O intervalo bootstrap sai para anos e legislatura; nas janelas móveis sai só o
de Wilson (custo de cálculo; decisão da T05).
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import date

import numpy as np
import pandas as pd
from sqlalchemy import Engine, text

from iag import parametros as p
from iag.calculo import medidas as m

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class Periodo:
    nome: str
    tipo: str  # ano | legislatura | movel
    inicio: date
    fim: date
    bootstrap: bool


def _fim_do_mes(a: int, mes: int) -> date:
    return (pd.Timestamp(a, mes, 1) + pd.offsets.MonthEnd(0)).date()


def periodos(ultima_data: date) -> list[Periodo]:
    novo = p.INICIO_NOVO_MANDATO_PRESIDENCIAL
    lista: list[Periodo] = []
    for a in range(p.DATA_INICIO.year, ultima_data.year + 1):
        ini = max(date(a, 1, 1), p.DATA_INICIO)
        fim = min(date(a, 12, 31), p.DATA_FIM)
        lista.append(Periodo(f"ano:{a}", "ano", ini, fim, True))
    lista.append(Periodo("legislatura", "legislatura", p.DATA_INICIO, date(novo.year - 1, 12, 31), True))
    mes = pd.Timestamp(p.DATA_INICIO.year, p.DATA_INICIO.month, 1)
    while mes.date() <= ultima_data:
        fim = _fim_do_mes(mes.year, mes.month)
        ini = (mes - pd.DateOffset(months=p.JANELA_MOVEL_MESES - 1)).date()
        ini = max(ini, p.DATA_INICIO)
        if fim >= novo:  # a janela não atravessa a troca de mandato
            ini = max(ini, novo)
        lista.append(Periodo(f"movel:{mes:%Y-%m}", "movel", ini, fim, False))
        mes += pd.DateOffset(months=1)
    return lista


SQL_LINHAS = """
SELECT d.id_deputado, d.id_votacao, d.data, d.partido_epoca, d.voto, d.concorda,
       d.entra_iag, d.entra_presenca, d.peso_final::float AS peso_final
FROM ouro.deputado_votacao d
"""


def _medidas_grupo(g: pd.DataFrame, n_eleg: int, semente: list[int], com_bootstrap: bool) -> dict:
    iag = g[g["entra_iag"]]
    c = iag["concorda"].to_numpy(dtype=float)
    w = iag["peso_final"].to_numpy(dtype=float)
    pres = g[g["entra_presenca"]]["concorda"].fillna(0).to_numpy(dtype=float)
    n = len(c)
    k = int(c.sum())
    wl, wh = m.wilson(k, n)
    bl, bh = m.bootstrap_ponderado(c, w, semente) if com_bootstrap else (None, None)
    return {
        "iag_ponderado": m.iag_ponderado(c, w),
        "iag_simples": m.iag_simples(c),
        "presenca_posicao": m.presenca_posicao(pres),
        "n_votacoes": n,
        "n_presenca": len(pres),
        "n_ausencias": int((g["voto"] == "AUSENTE").sum()),
        "n_elegiveis_periodo": n_eleg,
        "soma_pesos": float(w.sum()),
        "wilson_inf": wl,
        "wilson_sup": wh,
        "bootstrap_inf": bl,
        "bootstrap_sup": bh,
        "amostra_suficiente": m.amostra_suficiente(n, n_eleg),
    }


def calcular(linhas: pd.DataFrame, lista: list[Periodo], chave_extra: str | None = None) -> pd.DataFrame:
    """Calcula as medidas para cada período e deputado (e ``chave_extra``, se houver)."""
    saida = []
    datas = pd.to_datetime(linhas["data"]).dt.date
    for i, per in enumerate(lista):
        sel = linhas[(datas >= per.inicio) & (datas <= per.fim)]
        if sel.empty:
            continue
        n_eleg = sel["id_votacao"].nunique()
        chaves = ["id_deputado"] + ([chave_extra] if chave_extra else [])
        for k, g in sel.groupby(chaves, sort=False):
            k = k if isinstance(k, tuple) else (k,)
            semente = [p.SEMENTE_BOOTSTRAP, i, int(k[0])]
            reg = {"periodo": per.nome, "tipo_periodo": per.tipo, "inicio": per.inicio, "fim": per.fim}
            reg.update(dict(zip(chaves, k)))
            reg.update(_medidas_grupo(g, n_eleg, semente, per.bootstrap and chave_extra is None))
            saida.append(reg)
    df = pd.DataFrame(saida)
    return df


def com_relativo(df: pd.DataFrame) -> pd.DataFrame:
    """IAG relativo = ponderado − mediana da Câmara no período (só amostra suficiente)."""
    base = df[df["amostra_suficiente"]] if p.MEDIANA_SO_AMOSTRA_SUFICIENTE else df
    med = base.groupby("periodo")["iag_ponderado"].median().rename("mediana_camara")
    df = df.join(med, on="periodo")
    df["iag_relativo"] = df["iag_ponderado"] - df["mediana_camara"]
    return df


def trocas(linhas: pd.DataFrame) -> pd.DataFrame:
    """IAG antes e depois de cada troca de partido, na legislatura (até 31/12/2026)."""
    fim = date(p.INICIO_NOVO_MANDATO_PRESIDENCIAL.year - 1, 12, 31)
    l = linhas[pd.to_datetime(linhas["data"]).dt.date <= fim].sort_values(["id_deputado", "data", "id_votacao"])
    l = l[l["partido_epoca"].notna()]
    l["bloco"] = (l["partido_epoca"] != l.groupby("id_deputado")["partido_epoca"].shift()).cumsum()
    segs = []
    for (dep, bloco), g in l.groupby(["id_deputado", "bloco"], sort=False):
        iag = g[g["entra_iag"]]
        c = iag["concorda"].to_numpy(dtype=float)
        w = iag["peso_final"].to_numpy(dtype=float)
        segs.append(
            {
                "id_deputado": dep, "bloco": bloco, "partido": g["partido_epoca"].iloc[0],
                "inicio": g["data"].min(), "fim": g["data"].max(), "n_votacoes": len(c),
                "iag_ponderado": m.iag_ponderado(c, w), "iag_simples": m.iag_simples(c),
            }
        )
    s = pd.DataFrame(segs).sort_values(["id_deputado", "inicio"])
    s["prox"] = s.groupby("id_deputado").cumcount()
    a = s.copy()
    b = s.copy()
    b["prox"] -= 1
    t = a.merge(b, on=["id_deputado", "prox"], suffixes=("_antes", "_depois"))
    t = t.rename(columns={"inicio_depois": "data_troca"})
    cols = [
        "id_deputado", "partido_antes", "partido_depois", "data_troca",
        "inicio_antes", "fim_antes", "n_votacoes_antes", "iag_ponderado_antes", "iag_simples_antes",
        "fim_depois", "n_votacoes_depois", "iag_ponderado_depois", "iag_simples_depois",
    ]
    t = t[cols]
    t["amostra_suficiente_antes"] = t["n_votacoes_antes"] >= p.AMOSTRA_MINIMA_ABSOLUTA
    t["amostra_suficiente_depois"] = t["n_votacoes_depois"] >= p.AMOSTRA_MINIMA_ABSOLUTA
    return t


def construir(engine: Engine) -> dict:
    with engine.connect() as con:
        linhas = pd.read_sql(text(SQL_LINHAS), con)
        nomes = pd.read_sql(text("SELECT id_deputado, nome_parlamentar, uf FROM prata.deputados"), con)
    linhas["concorda"] = linhas["concorda"].astype("float")
    ultima = pd.to_datetime(linhas["data"]).max().date()
    lista = periodos(ultima)

    iag = com_relativo(calcular(linhas, lista))
    iag["faixa"] = iag["iag_ponderado"].map(m.faixa)
    # Partido de referência do deputado no período: o das suas linhas mais recentes.
    ref = linhas.sort_values("data").groupby("id_deputado")["partido_epoca"].last().rename("partido_atual")
    iag = iag.join(ref, on="id_deputado").merge(nomes, on="id_deputado", how="left")

    lista_partido = [x for x in lista if x.tipo in ("ano", "legislatura")]
    por_partido = calcular(linhas, lista_partido, chave_extra="partido_epoca")
    suf = por_partido[por_partido["amostra_suficiente"]]
    iag_partido = (
        suf.groupby(["periodo", "partido_epoca"])
        .agg(
            n_deputados=("id_deputado", "nunique"),
            mediana_iag_ponderado=("iag_ponderado", "median"),
            mediana_iag_simples=("iag_simples", "median"),
            mediana_presenca=("presenca_posicao", "median"),
        )
        .reset_index()
    )
    tr = trocas(linhas).merge(nomes[["id_deputado", "nome_parlamentar"]], on="id_deputado", how="left")

    with engine.begin() as con:
        con.execute(text("DROP VIEW IF EXISTS ouro.iag_publicacao"))
        for nome in ("iag", "iag_partido", "iag_trocas"):
            con.execute(text(f"DROP TABLE IF EXISTS ouro.{nome} CASCADE"))
    iag.to_sql("iag", engine, schema="ouro", index=False, chunksize=2000, method="multi")
    iag_partido.to_sql("iag_partido", engine, schema="ouro", index=False)
    tr.to_sql("iag_trocas", engine, schema="ouro", index=False)
    with engine.begin() as con:
        con.execute(text("ALTER TABLE ouro.iag ADD PRIMARY KEY (periodo, id_deputado)"))
        con.execute(
            text(
                """CREATE VIEW ouro.iag_publicacao AS
                   SELECT periodo, tipo_periodo, inicio, fim, id_deputado, nome_parlamentar, uf, partido_atual,
                          n_votacoes, n_elegiveis_periodo, amostra_suficiente,
                          CASE WHEN amostra_suficiente THEN iag_ponderado END AS iag_ponderado,
                          CASE WHEN amostra_suficiente THEN iag_simples END AS iag_simples,
                          CASE WHEN amostra_suficiente THEN presenca_posicao END AS presenca_posicao,
                          CASE WHEN amostra_suficiente THEN iag_relativo END AS iag_relativo,
                          CASE WHEN amostra_suficiente THEN faixa END AS faixa,
                          CASE WHEN amostra_suficiente THEN wilson_inf END AS wilson_inf,
                          CASE WHEN amostra_suficiente THEN wilson_sup END AS wilson_sup,
                          CASE WHEN amostra_suficiente THEN bootstrap_inf END AS bootstrap_inf,
                          CASE WHEN amostra_suficiente THEN bootstrap_sup END AS bootstrap_sup,
                          CASE WHEN amostra_suficiente THEN NULL ELSE 'amostra insuficiente' END AS aviso
                   FROM ouro.iag"""
            )
        )
        con.execute(text("GRANT SELECT ON ALL TABLES IN SCHEMA ouro TO iag_leitor"))
    res = {"iag": len(iag), "periodos": iag["periodo"].nunique(), "iag_partido": len(iag_partido), "trocas": len(tr)}
    log.info("cálculo: %s", res)
    return res
