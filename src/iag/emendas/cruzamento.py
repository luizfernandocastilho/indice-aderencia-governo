"""Cruzamento exploratório das emendas de 2024–2026 com o IAG ponderado da legislatura.

Só descrição: nada aqui permite dizer que uma coisa causa a outra.
"""

from __future__ import annotations

from pathlib import Path

import matplotlib
import pandas as pd
from scipy.stats import spearmanr

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from iag.emendas.comum import RAIZ, razao  # noqa: E402
from iag.painel.dados import CORES_FAIXAS  # noqa: E402
from iag.parametros import CORTES_FAIXAS, NOMES_FAIXAS  # noqa: E402

METRICAS = {
    "taxa_execucao": "pago ÷ empenhado",
    "pago_total": "pago + restos a pagar pagos (R$)",
    "pct_pago_no_ano": "pago no próprio ano ÷ pago total",
    "taxa_execucao_fd": "pago ÷ empenhado, finalidade definida",
    "taxa_execucao_esp": "pago ÷ empenhado, especiais",
}


def ler_iag() -> tuple[pd.DataFrame, Path]:
    """IAG da legislatura na base aberta mais recente que existir."""
    for versao in ("atual", "v1"):
        caminho = RAIZ / "dados" / "publicacao" / versao / "iag_deputados.csv"
        if caminho.exists():
            d = pd.read_csv(caminho)
            return d[d["periodo"] == "legislatura"], caminho
    raise FileNotFoundError("falta dados/publicacao/atual ou v1; rode make publicar")


def juntar(emendas: pd.DataFrame, iag: pd.DataFrame) -> pd.DataFrame:
    """Deputados com amostra suficiente no IAG e alguma emenda própria empenhada."""
    colunas = [c for c in ("id_deputado", "partido_atual", "iag_ponderado", "faixa") if c in iag]
    r = emendas[emendas["empenhado"] > 0].merge(iag.loc[iag["amostra_suficiente"], colunas], on="id_deputado")
    r["pct_pago_no_ano"] = razao(r["pago"], r["pago_total"])
    return r


def correlacoes(recortes: dict[str, pd.DataFrame]) -> pd.DataFrame:
    linhas = []
    for recorte, d in recortes.items():
        for metrica, descricao in METRICAS.items():
            v = d[["iag_ponderado", metrica]].dropna()
            constante = v[metrica].nunique() < 2  # ex.: 2026 ainda não tem restos a pagar
            rho, p = (None, None) if constante else spearmanr(v["iag_ponderado"], v[metrica])
            linhas.append((recorte, metrica, descricao, len(v), rho, p))
    return pd.DataFrame(linhas, columns=["recorte", "metrica", "descricao", "n", "rho_spearman", "p_valor"])


def por_faixa(recortes: dict[str, pd.DataFrame]) -> pd.DataFrame:
    partes = []
    for recorte, d in recortes.items():
        g = d.groupby("faixa")
        r = pd.DataFrame({"n": g.size(), "iag_mediano": g["iag_ponderado"].median()})
        for m in METRICAS:
            r[f"{m}_media"], r[f"{m}_mediana"] = g[m].mean(), g[m].median()
        r["taxa_execucao_agregada"] = razao(g["pago"].sum(), g["empenhado"].sum())
        r["pct_especiais_no_empenhado"] = 100 * razao(g["empenhado_esp"].sum(), g["empenhado"].sum())
        r = r.reindex(NOMES_FAIXAS).rename_axis("faixa").reset_index()
        r.insert(0, "recorte", recorte)
        partes.append(r)
    r = pd.concat(partes, ignore_index=True)
    return r.round({c: 2 if c.startswith(("pago_total", "iag", "pct_esp")) else 4 for c in r.columns[3:]})


def grafico(d: pd.DataFrame, rho: float, caminho: Path) -> None:
    """Dispersão IAG x taxa de execução; a cor repete a faixa, que também está escrita no alto."""
    plt.rcParams["font.family"] = ["Helvetica Neue", "Arial", "DejaVu Sans"]
    fig, ax = plt.subplots(figsize=(10, 6.2), dpi=200)
    for faixa in NOMES_FAIXAS:
        f = d[d["faixa"] == faixa]
        ax.scatter(f["iag_ponderado"], 100 * f["taxa_execucao"], s=34, color=CORES_FAIXAS[faixa],
                   edgecolors="white", linewidths=0.8, zorder=3)
        mediana = 100 * f["taxa_execucao"].median()
        ax.hlines(mediana, f["iag_ponderado"].min(), f["iag_ponderado"].max(), color="#191919", lw=2, zorder=4)
    limites = (0, *CORTES_FAIXAS, 100)
    for corte in CORTES_FAIXAS:
        ax.axvline(corte, color="#c2c2c2", lw=0.8, zorder=1)
    for faixa, a, b in zip(NOMES_FAIXAS, limites, limites[1:]):
        n = int((d["faixa"] == faixa).sum())
        ax.text((a + b) / 2, 102, f"{faixa.replace(' moderado', chr(10) + 'moderado')}\nn = {n}", ha="center",
                va="bottom", fontsize=9, color="#191919")
    ax.set(xlim=(0, 100), ylim=(0, 101), xlabel="IAG ponderado da legislatura (0 a 100)",
           ylabel="Pago ÷ empenhado, emendas de 2024 a 2026 (%)")
    ax.grid(axis="y", color="#e7e7e7", lw=0.8, zorder=0)
    ax.spines[["top", "right", "left"]].set_visible(False)
    ax.spines["bottom"].set_color("#c2c2c2")
    ax.tick_params(colors="#666666", length=0)
    ax.xaxis.label.set_color("#666666")
    ax.yaxis.label.set_color("#666666")
    fig.suptitle("Alinhamento ao governo e execução das emendas individuais", x=0.07, y=0.985, ha="left",
                 fontsize=14, fontweight="bold", color="#191919")
    sinal = f"{rho:.2f}".replace(".", ",").replace("-", "−")
    fig.text(0.07, 0.915, f"Cada ponto é um deputado ({len(d)}); traço preto = mediana da faixa. "
             f"Correlação de Spearman: {sinal}. Descritivo, não indica causa.", fontsize=9.5, color="#666666")
    fig.text(0.07, 0.012, "Fontes: Portal da Transparência (CGU) e Dados Abertos da Câmara. "
             "Sem emendas herdadas de ex-parlamentares.", fontsize=8, color="#666666")
    fig.subplots_adjust(left=0.07, right=0.98, top=0.80, bottom=0.11)
    fig.savefig(caminho)
    plt.close(fig)
