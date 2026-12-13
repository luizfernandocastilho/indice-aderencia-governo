"""Análise das faixas de leitura (T06): Jenks com 3 a 7 classes, quintis, GVF e histograma.

Os cortes adotados ficam em src/iag/parametros.py (CORTES_FAIXAS) e em ouro.parametros.
Este módulo só reproduz a análise que os justificou; não muda parâmetro nenhum.

Uso: ``python -m iag.calculo.faixas [pasta_de_saida]``
"""

from __future__ import annotations

import sys
from pathlib import Path

import jenkspy
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from sqlalchemy import Engine, text  # noqa: E402

from iag import parametros as p  # noqa: E402
from iag.db import motor  # noqa: E402

SQL = """
SELECT id_deputado, nome_parlamentar, partido_atual, iag_ponderado, faixa
FROM ouro.iag WHERE periodo = 'legislatura' AND amostra_suficiente
"""

CORES = ("#b2182b", "#ef8a62", "#bababa", "#67a9cf", "#2166ac")


def gvf(x: np.ndarray, cortes: list[float]) -> float:
    """Goodness of variance fit: 1 − soma das variâncias internas / variância total."""
    rotulo = np.searchsorted(np.asarray(cortes), x, side="right")
    sdam = float(((x - x.mean()) ** 2).sum())
    sdcm = sum(float(((x[rotulo == r] - x[rotulo == r].mean()) ** 2).sum()) for r in np.unique(rotulo))
    return 1 - sdcm / sdam


def cortes_entre_classes(x: np.ndarray, quebras: list[float]) -> list[float]:
    """Ponto médio, arredondado a 0,1, entre o maior valor de uma classe e o menor da seguinte."""
    x = np.sort(x)
    saida = []
    for b in quebras[1:-1]:
        i = int(np.searchsorted(x, b, side="right"))
        saida.append(round((x[i - 1] + x[i]) / 2, 1))
    return saida


def opcoes(x: np.ndarray) -> pd.DataFrame:
    linhas = []
    for k in range(3, 8):
        c = cortes_entre_classes(x, jenkspy.jenks_breaks(x, n_classes=k))
        linhas.append((f"Jenks {k}", c))
    q = [round(v, 1) for v in np.quantile(x, [0.2, 0.4, 0.6, 0.8])]
    linhas.append(("Quintis", q))
    reg = []
    for nome, c in linhas:
        cont = np.bincount(np.searchsorted(np.asarray(c), x, side="right"), minlength=len(c) + 1)
        reg.append(
            {
                "opcao": nome,
                "cortes": c,
                "gvf": gvf(x, c),
                "contagens": cont.tolist(),
                "menor_faixa_pct": 100 * cont.min() / len(x),
            }
        )
    return pd.DataFrame(reg)


def histograma(x: np.ndarray, destino: Path) -> None:
    cortes = list(p.CORTES_FAIXAS)
    limites = [0.0, *cortes, 100.0]
    fig, ax = plt.subplots(figsize=(9, 4.8), dpi=150)
    for i, nome in enumerate(p.NOMES_FAIXAS):
        ax.axvspan(limites[i], limites[i + 1], color=CORES[i], alpha=0.12, lw=0)
        n = int(((x >= limites[i]) & (x < limites[i + 1] if i < len(cortes) else x <= 100)).sum())
        ax.text((limites[i] + limites[i + 1]) / 2, 1.0, f"{nome}\n{n}", transform=ax.get_xaxis_transform(),
                ha="center", va="bottom", fontsize=8, color="#333")
    ax.hist(x, bins=np.arange(0, 102.5, 2.5), color="#4d4d4d", edgecolor="white", lw=0.5)
    for c in cortes:
        ax.axvline(c, color="#222", lw=1, ls="--")
        ax.text(c, 0.92, f" {c:.1f}".replace(".", ","), transform=ax.get_xaxis_transform(), fontsize=8)
    ax.set_xlim(0, 100)
    ax.set_xlabel("IAG ponderado (0 a 100)")
    ax.set_ylabel("Deputados")
    ax.spines[["top", "right"]].set_visible(False)
    fig.suptitle(f"IAG ponderado na 57ª legislatura (até 31/12/2026), {len(x)} deputados com amostra suficiente",
                 fontsize=10, y=1.02)
    fig.tight_layout()
    fig.savefig(destino, bbox_inches="tight")
    plt.close(fig)


def analisar(engine: Engine, pasta: Path) -> dict:
    with engine.connect() as con:
        df = pd.read_sql(text(SQL), con)
    x = df["iag_ponderado"].to_numpy(dtype=float)
    pasta.mkdir(parents=True, exist_ok=True)
    png = pasta / "T06-histograma-faixas.png"
    histograma(x, png)
    por_partido = pd.crosstab(df["partido_atual"], df["faixa"]).reindex(columns=list(p.NOMES_FAIXAS), fill_value=0)
    return {"opcoes": opcoes(x), "por_partido": por_partido, "deputados": df, "png": png}


if __name__ == "__main__":
    pasta = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("relatorios")
    r = analisar(motor(), pasta)
    pd.set_option("display.width", 200)
    print(r["opcoes"].to_string(index=False))
    print(r["por_partido"].to_string())
    print(r["png"])
