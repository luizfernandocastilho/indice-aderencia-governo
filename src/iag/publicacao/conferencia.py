"""Conferência cruzada da publicação (T09): 5 deputados sorteados.

Para cada deputado sorteado (legislatura, amostra suficiente), recalcula do zero, só com
``deputado_votacao.csv``, o IAG ponderado, o IAG simples e o índice de presença, e compara com
``iag_deputados.csv`` e com os dados do painel estático (``dados.json``). A faixa é refeita com os
cortes publicados na nota. Uso: ``python -m iag.publicacao.conferencia``.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

from iag import parametros as p
from iag.db import RAIZ
from iag.publicacao.exportar import PASTA_PADRAO

SEMENTE = 20261211
PAINEL = RAIZ / "dados" / "publicacao" / "painel" / "dados.json"
TOLERANCIA = 0.05  # pontos; o painel arredonda a uma casa


def _faixa(v: float) -> str:
    return p.NOMES_FAIXAS[sum(v >= c for c in p.CORTES_FAIXAS)]


def conferir(pasta: Path = PASTA_PADRAO, painel: Path = PAINEL, n: int = 5) -> pd.DataFrame:
    dep = pd.read_csv(pasta / "iag_deputados.csv")
    leg = dep[(dep["periodo"] == "legislatura") & dep["amostra_suficiente"]]
    sorteio = leg.sample(n, random_state=SEMENTE)
    ids = set(sorteio["id_deputado"])

    dv = pd.read_csv(pasta / "deputado_votacao.csv", usecols=["id_deputado", "data", "concorda", "entra_iag", "entra_presenca", "peso_final"])
    dv = dv[dv["id_deputado"].isin(ids) & (dv["data"] <= "2026-12-31")]

    js = json.loads(painel.read_text(encoding="utf-8"))
    pos = {d[0]: k for k, d in enumerate(js["deputados"])}
    val = {linha[0]: linha for linha in js["valores"]["legislatura"]}

    linhas = []
    for r in sorteio.itertuples():
        g = dv[dv["id_deputado"] == r.id_deputado]
        iag = g[g["entra_iag"]]
        c, w = iag["concorda"].to_numpy(float), iag["peso_final"].to_numpy(float)
        pres = g[g["entra_presenca"]]["concorda"].fillna(0).to_numpy(float)
        rec = {
            "ponderado": 100 * (c * w).sum() / w.sum(),
            "simples": 100 * c.mean(),
            "presenca": 100 * pres.mean(),
        }
        pv = val[pos[r.id_deputado]]
        painel_v = {"ponderado": pv[1], "simples": pv[2], "presenca": pv[3]}
        csv_v = {"ponderado": r.iag_ponderado, "simples": r.iag_simples, "presenca": r.presenca_posicao}
        ok = all(abs(rec[k] - csv_v[k]) < TOLERANCIA and abs(painel_v[k] - csv_v[k]) < TOLERANCIA for k in rec)
        ok &= len(iag) == r.n_votacoes == pv[6]
        ok &= _faixa(rec["ponderado"]) == r.faixa == p.NOMES_FAIXAS[pv[7]]
        linhas.append({
            "deputado": f"{r.nome_parlamentar} ({r.partido_atual}-{r.uf})",
            "id": r.id_deputado,
            "votacoes": f"{len(iag)} / {r.n_votacoes} / {pv[6]}",
            "ponderado": f"{rec['ponderado']:.1f} / {csv_v['ponderado']:.1f} / {painel_v['ponderado']:.1f}",
            "simples": f"{rec['simples']:.1f} / {csv_v['simples']:.1f} / {painel_v['simples']:.1f}",
            "presenca": f"{rec['presenca']:.1f} / {csv_v['presenca']:.1f} / {painel_v['presenca']:.1f}",
            "faixa": f"{_faixa(rec['ponderado'])} / {r.faixa} / {p.NOMES_FAIXAS[pv[7]]}",
            "confere": "sim" if ok else "NÃO",
        })
    return pd.DataFrame(linhas)


def markdown(df: pd.DataFrame) -> str:
    l = ["| " + " | ".join(df.columns) + " |", "|" + "---|" * len(df.columns)]
    l += ["| " + " | ".join(str(v) for v in r) + " |" for r in df.itertuples(index=False)]
    return "\n".join(l)


if __name__ == "__main__":
    res = conferir()
    print(markdown(res))
    sys.exit(0 if (res["confere"] == "sim").all() else 1)
