"""Validação do IAG (T07): validade de face, comparação externa, sensibilidade e auditoria.

Nada aqui muda o método: as variações da sensibilidade são só recálculos para
comparação, e os ajustes recomendados ficam no relatório para decisão do Luiz.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from scipy.stats import pearsonr, spearmanr  # noqa: E402
from sqlalchemy import Engine, text  # noqa: E402

from iag import parametros as p  # noqa: E402
from iag.calculo import medidas as m  # noqa: E402

log = logging.getLogger(__name__)

FIM_LEGISLATURA = date(p.INICIO_NOVO_MANDATO_PRESIDENCIAL.year - 1, 12, 31)
SEMENTE_AUDITORIA = 20261211  # sorteio da auditoria amostral (T07)
LIMITE_DIFERENCA = 5.0  # pontos: diferenças acima disso são explicadas no relatório

SQL_LINHAS = """
SELECT d.id_deputado, d.id_votacao, d.data, d.partido_epoca, d.orientacao_governo, d.voto,
       d.concorda, d.entra_iag, d.entra_presenca, d.peso_disputa::float AS peso_disputa,
       d.peso_relevancia::float AS peso_relevancia, d.peso_final::float AS peso_final,
       d.eh_requerimento, d.requerimento_procedimental
FROM ouro.deputado_votacao d
"""


def linhas(engine: Engine) -> pd.DataFrame:
    with engine.connect() as con:
        df = pd.read_sql(text(SQL_LINHAS), con)
    df["data"] = pd.to_datetime(df["data"]).dt.date
    df["concorda"] = df["concorda"].astype("float")
    return df


def oficial(engine: Engine, periodo: str = "legislatura") -> pd.DataFrame:
    with engine.connect() as con:
        return pd.read_sql(
            text("SELECT * FROM ouro.iag WHERE periodo = :p"), con, params={"p": periodo}
        )


def _media(df: pd.DataFrame, valor: str, peso: str | None = None) -> pd.Series:
    """100 × soma(peso × valor) / soma(peso), por deputado."""
    w = df[peso] if peso else pd.Series(1.0, index=df.index)
    num = (w * df[valor]).groupby(df["id_deputado"]).sum()
    den = w.groupby(df["id_deputado"]).sum()
    return 100 * num / den


# --------------------------------------------------------------------------- 1. face


def face(engine: Engine, iag: pd.DataFrame) -> pd.DataFrame:
    with engine.connect() as con:
        lid = pd.read_sql(
            text(
                """SELECT bancada, nome, id_deputado, partido, inicio, fim FROM prata.lideres
                   WHERE titulo = 'Líder' AND bancada IN ('GOVERNO', 'OPOSICAO', 'MINORIA')
                   ORDER BY bancada, inicio"""
            ),
            con,
        )
    suf = iag[iag["amostra_suficiente"]].copy()
    suf["percentil"] = 100 * suf["iag_ponderado"].rank(pct=True)
    return lid.merge(
        suf[["id_deputado", "iag_ponderado", "iag_simples", "percentil", "faixa", "n_votacoes"]],
        on="id_deputado",
        how="left",
    )


# --------------------------------------------------------------------------- 2. externa


@dataclass
class Radar:
    por_deputado: pd.DataFrame
    correlacoes: pd.DataFrame
    por_ano: pd.DataFrame
    por_partido: pd.DataFrame
    camara: pd.DataFrame


def _medidas_externas(l: pd.DataFrame, inicio: date, fim: date) -> pd.DataFrame:
    sel = l[(l["data"] >= inicio) & (l["data"] <= fim)].copy()
    pres = sel[sel["entra_presenca"]].copy()
    pres["c0"] = pres["concorda"].fillna(0)
    # Regra do Radar: só o voto igual à orientação conta a favor (obstrução sempre contra).
    pres["c_radar"] = (pres["voto"] == pres["orientacao_governo"]).astype(float)
    iag = sel[sel["entra_iag"]]
    return pd.DataFrame(
        {
            "presenca_simples": _media(pres, "c0"),
            "presenca_regra_radar": _media(pres, "c_radar"),
            "iag_simples": _media(iag, "concorda"),
            "iag_ponderado": _media(iag, "concorda", "peso_final"),
            "n_nosso": pres.groupby("id_deputado").size(),
            "a_favor_nosso_radar": pres.groupby("id_deputado")["c_radar"].sum(),
            "n_iag": iag.groupby("id_deputado").size(),
            "a_favor_iag": iag.groupby("id_deputado")["concorda"].sum(),
        }
    )


def radar(l: pd.DataFrame, caminho: Path) -> Radar:
    r = pd.read_csv(caminho, sep=";")
    r["radar"] = 100 * r["afavor"] / r["n"]
    nos = _medidas_externas(l, p.DATA_INICIO, date(2025, 12, 31))
    dep = r.merge(nos, left_on="id_camara", right_index=True, how="left")
    comp = dep.dropna(subset=["presenca_simples"])
    comp = comp[comp["n"] >= p.AMOSTRA_MINIMA_ABSOLUTA]
    corr = []
    for col in ("presenca_regra_radar", "presenca_simples", "iag_simples", "iag_ponderado"):
        dif = comp[col] - comp["radar"]
        corr.append(
            {
                "medida": col,
                "pearson": pearsonr(comp["radar"], comp[col])[0],
                "spearman": spearmanr(comp["radar"], comp[col])[0],
                "diferenca_media": dif.mean(),
                "diferenca_absoluta_media": dif.abs().mean(),
                "acima_de_5": int((dif.abs() > LIMITE_DIFERENCA).sum()),
                "deputados": len(comp),
            }
        )
    anos = []
    for a in (2023, 2024, 2025):
        na = _medidas_externas(l, max(date(a, 1, 1), p.DATA_INICIO), date(a, 12, 31))
        ra = r[r[f"n_{a}"] >= p.AMOSTRA_MINIMA_ABSOLUTA].copy()
        ra["radar"] = 100 * ra[f"afavor_{a}"] / ra[f"n_{a}"]
        x = ra.merge(na, left_on="id_camara", right_index=True).dropna(subset=["presenca_regra_radar"])
        anos.append(
            {
                "ano": a,
                "deputados": len(x),
                "pearson_iag_simples": pearsonr(x["radar"], x["iag_simples"])[0],
                "spearman_iag_simples": spearmanr(x["radar"], x["iag_simples"])[0],
                "diferenca_media_iag_simples": (x["iag_simples"] - x["radar"]).mean(),
                "pearson_presenca": pearsonr(x["radar"], x["presenca_regra_radar"])[0],
                "radar_camara": 100 * x[f"afavor_{a}"].sum() / x[f"n_{a}"].sum(),
                "nosso_iag_simples_camara": 100 * x["a_favor_iag"].sum() / x["n_iag"].sum(),
                "nossa_presenca_camara": 100 * x["a_favor_nosso_radar"].sum() / x["n_nosso"].sum(),
            }
        )
    part = (
        comp.groupby("partido")
        .agg(
            deputados=("id_camara", "size"),
            radar_afavor=("afavor", "sum"),
            radar_n=("n", "sum"),
            nosso_afavor=("a_favor_iag", "sum"),
            nosso_n=("n_iag", "sum"),
            mediana_iag_ponderado=("iag_ponderado", "median"),
        )
        .assign(
            radar=lambda d: 100 * d.radar_afavor / d.radar_n,
            nosso_iag_simples=lambda d: 100 * d.nosso_afavor / d.nosso_n,
        )
        .assign(diferenca=lambda d: d.nosso_iag_simples - d.radar)
        .sort_values("radar", ascending=False)
    )
    camara = pd.DataFrame(
        [
            {
                "recorte": "2023 a 2025, deputados comparados",
                "radar": 100 * comp["afavor"].sum() / comp["n"].sum(),
                "nosso_iag_simples": 100 * comp["a_favor_iag"].sum() / comp["n_iag"].sum(),
                "nossa_presenca_radar": 100 * comp["a_favor_nosso_radar"].sum() / comp["n_nosso"].sum(),
                "radar_votos_deputado": comp["n"].sum(),
                "nossos_votos_iag": comp["n_iag"].sum(),
                "nossas_oportunidades_presenca": comp["n_nosso"].sum(),
            }
        ]
    )
    return Radar(dep, pd.DataFrame(corr), pd.DataFrame(anos), part, camara)


def tendencia(l: pd.DataFrame) -> pd.DataFrame:
    """Presença na posição agregada (regra do Radar) e IAG agregado, por semestre."""
    pres = l[l["entra_presenca"]].copy()
    pres["c_radar"] = (pres["voto"] == pres["orientacao_governo"]).astype(float)
    d = pd.to_datetime(pres["data"])
    pres["semestre"] = d.dt.year.astype(str) + "-S" + ((d.dt.month > 6) + 1).astype(str)
    iag = l[l["entra_iag"]].copy()
    di = pd.to_datetime(iag["data"])
    iag["semestre"] = di.dt.year.astype(str) + "-S" + ((di.dt.month > 6) + 1).astype(str)
    a = pres.groupby("semestre").agg(votacoes=("id_votacao", "nunique"), presenca_radar=("c_radar", "mean"))
    b = iag.groupby("semestre")["concorda"].mean().rename("iag_simples_agregado")
    t = a.join(b)
    t[["presenca_radar", "iag_simples_agregado"]] *= 100
    return t


# --------------------------------------------------------------------------- 3. sensibilidade


VARIACOES = {
    "a_sem_pesos": "sem pesos (IAG simples)",
    "b_sem_requerimentos": "requerimentos excluídos",
    "c_requerimentos_peso_1": "requerimentos procedimentais com relevância 1",
    "d_ausencia_contra": "ausência contando contra (ponderado)",
}


def sensibilidade(l: pd.DataFrame, iag: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    leg = l[l["data"] <= FIM_LEGISLATURA].copy()
    it = leg[leg["entra_iag"]].copy()
    it["peso_c"] = it["peso_disputa"] * np.where(it["requerimento_procedimental"], 1.0, it["peso_relevancia"])
    pres = leg[leg["entra_presenca"]].copy()
    pres["c0"] = pres["concorda"].fillna(0)
    v = pd.DataFrame(
        {
            "oficial": _media(it, "concorda", "peso_final"),
            "a_sem_pesos": _media(it, "concorda"),
            "b_sem_requerimentos": _media(it[~it["eh_requerimento"]], "concorda", "peso_final"),
            "c_requerimentos_peso_1": _media(it, "concorda", "peso_c"),
            "d_ausencia_contra": _media(pres, "c0", "peso_final"),
        }
    )
    suf = iag[iag["amostra_suficiente"]].set_index("id_deputado")
    v = v.loc[v.index.intersection(suf.index)]
    assert np.allclose(v["oficial"], suf.loc[v.index, "iag_ponderado"]), "recálculo difere do oficial"
    for col in v.columns:
        v[f"faixa_{col}"] = v[col].map(m.faixa)
    v["mudancas_de_faixa"] = sum((v[f"faixa_{c}"] != v["faixa_oficial"]).astype(int) for c in VARIACOES)
    v = v.join(suf[["nome_parlamentar", "partido_atual", "uf", "n_votacoes"]])
    resumo = []
    for c, nome in VARIACOES.items():
        resumo.append(
            {
                "variacao": nome,
                "spearman": spearmanr(v["oficial"], v[c])[0],
                "diferenca_media": (v[c] - v["oficial"]).mean(),
                "mudam_de_faixa": int((v[f"faixa_{c}"] != v["faixa_oficial"]).sum()),
            }
        )
    return v, pd.DataFrame(resumo)


# --------------------------------------------------------------------------- 4. auditoria


SQL_AUDITORIA = """
SELECT v.id_votacao, v.data, v.sigla_proposicao, v.id_proposicao, v.descricao, v.tipo_materia,
       v.eh_requerimento, v.requerimento_subtipo, v.requerimento_procedimental, v.placar_sim, v.placar_nao, v.placar_outros,
       o.orientacao, o.orientacao_original, b."idEvento" AS id_evento
FROM prata.votacoes v
JOIN prata.orientacao_governo o USING (id_votacao)
LEFT JOIN bronze.votacoes b ON b.id = v.id_votacao
WHERE v.id_votacao = ANY(:ids)
"""


def auditoria(engine: Engine, l: pd.DataFrame, destino: Path) -> pd.DataFrame:
    rng = np.random.default_rng(SEMENTE_AUDITORIA)
    elegiveis = np.sort(l.loc[l["entra_iag"], "id_votacao"].unique())
    ids = list(rng.choice(elegiveis, size=20, replace=False))
    with engine.connect() as con:
        vot = pd.read_sql(text(SQL_AUDITORIA), con, params={"ids": ids})
        nomes = pd.read_sql(text("SELECT id_deputado, nome_parlamentar FROM prata.deputados"), con)
    pesos = l[l["id_votacao"].isin(ids)].groupby("id_votacao")[["peso_disputa", "peso_relevancia", "peso_final"]].first()
    vot = vot.join(pesos, on="id_votacao").sort_values("data").reset_index(drop=True)
    vot.insert(0, "n", range(1, len(vot) + 1))
    vot["link_evento_camara"] = vot["id_evento"].map(
        lambda e: f"https://www.camara.leg.br/evento-legislativo/{int(e)}" if pd.notna(e) else ""
    )
    vot["link_proposicao"] = vot["id_proposicao"].map(
        lambda i: f"https://www.camara.leg.br/propostas-legislativas/{i}" if pd.notna(i) and i else ""
    )
    vot["link_api_votos"] = "https://dadosabertos.camara.leg.br/api/v2/votacoes/" + vot["id_votacao"] + "/votos"
    vot["link_api_orientacoes"] = (
        "https://dadosabertos.camara.leg.br/api/v2/votacoes/" + vot["id_votacao"] + "/orientacoes"
    )
    for col in ("orientacao_confere (S/N)", "placar_confere (S/N)", "observacao"):
        vot[col] = ""

    votos = []
    for _, row in vot.iterrows():
        g = l[(l["id_votacao"] == row["id_votacao"]) & (l["voto"] != "AUSENTE")].sort_values("id_deputado")
        idx = rng.choice(len(g), size=min(5, len(g)), replace=False)
        amostra = g.iloc[np.sort(idx)].merge(nomes, on="id_deputado", how="left")
        for _, v in amostra.iterrows():
            votos.append(
                {
                    "n_votacao": row["n"],
                    "id_votacao": row["id_votacao"],
                    "data": row["data"],
                    "id_deputado": v["id_deputado"],
                    "deputado": v["nome_parlamentar"],
                    "partido_epoca": v["partido_epoca"],
                    "voto_registrado": v["voto"],
                    "orientacao_governo": row["orientacao"],
                    "codificacao_iag": "" if pd.isna(v["concorda"]) else int(v["concorda"]),
                    "entra_iag": bool(v["entra_iag"]),
                    "link_api_votos": row["link_api_votos"],
                    "voto_confere (S/N)": "",
                    "codificacao_confere (S/N)": "",
                    "observacao": "",
                }
            )
    votos = pd.DataFrame(votos)
    leia = pd.DataFrame(
        {
            "Como conferir": [
                "Auditoria amostral da T07: 20 votações elegíveis sorteadas com semente fixa "
                f"({SEMENTE_AUDITORIA}) e 5 votos registrados de cada (ausentes fora do sorteio).",
                "Aba Votações: confira a orientação do governo e o placar no link do evento ou da API "
                "e marque S ou N nas colunas de conferência.",
                "Aba Votos: confira o voto de cada deputado e a codificação: 1 quando o voto é igual à "
                "orientação; abstenção 0; obstrução 1 se o governo orientou Não e 0 se orientou Sim; "
                "Art. 17 fica fora (vazio).",
                "Peso final = disputa × relevância; disputa = 1 − |(Sim − Não)/(Sim + Não)|.",
                "Dados da Câmara dos Deputados (dados abertos); planilha gerada pelo repositório indice-aderencia-governo.",
            ]
        }
    )
    destino.parent.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(destino, engine="openpyxl") as xw:
        leia.to_excel(xw, sheet_name="Leia-me", index=False)
        vot.to_excel(xw, sheet_name="Votações", index=False)
        votos.to_excel(xw, sheet_name="Votos", index=False)
        for ws in xw.book.worksheets:
            ws.freeze_panes = "A2"
            for col in ws.columns:
                largura = max(len(str(c.value or "")) for c in col[:60])
                ws.column_dimensions[col[0].column_letter].width = min(max(10, largura + 2), 70)
    return vot


# --------------------------------------------------------------------------- gráficos


def grafico_radar(dep: pd.DataFrame, destino: Path) -> None:
    d = dep.dropna(subset=["presenca_regra_radar"])
    d = d[d["n"] >= p.AMOSTRA_MINIMA_ABSOLUTA]
    fig, axs = plt.subplots(1, 2, figsize=(10, 4.6), dpi=150, sharey=True)
    for ax, col, tit in (
        (axs[0], "iag_simples", "IAG simples"),
        (axs[1], "presenca_regra_radar", "Presença na posição"),
    ):
        ax.scatter(d[col], d["radar"], s=8, alpha=0.6, color="#2166ac", lw=0)
        ax.plot([0, 100], [0, 100], color="#888", lw=0.8, ls="--")
        ax.set_xlim(0, 100)
        ax.set_ylim(0, 100)
        ax.set_xlabel(f"{tit}, fev/2023 a dez/2025")
        ax.set_title(f"r = {pearsonr(d['radar'], d[col])[0]:.3f}".replace(".", ","), fontsize=9)
        ax.spines[["top", "right"]].set_visible(False)
    axs[0].set_ylabel("Radar do Congresso, 2023 a 2025 (%)")
    fig.suptitle(f"{len(d)} deputados com 30 ou mais votações no Radar", fontsize=10)
    fig.tight_layout()
    fig.savefig(destino, bbox_inches="tight")
    plt.close(fig)


def grafico_sensibilidade(v: pd.DataFrame, destino: Path) -> None:
    fig, axs = plt.subplots(1, 4, figsize=(14, 3.8), dpi=150, sharex=True, sharey=True)
    for ax, (c, nome) in zip(axs, VARIACOES.items()):
        ax.scatter(v["oficial"], v[c], s=5, alpha=0.5, color="#4d4d4d", lw=0)
        ax.plot([0, 100], [0, 100], color="#b2182b", lw=0.8, ls="--")
        for corte in p.CORTES_FAIXAS:
            ax.axvline(corte, color="#ccc", lw=0.6)
            ax.axhline(corte, color="#ccc", lw=0.6)
        ax.set_title(f"({c[0]}) {nome}", fontsize=8)
        ax.set_xlim(0, 100)
        ax.set_ylim(0, 100)
        ax.set_xlabel("IAG oficial")
        ax.spines[["top", "right"]].set_visible(False)
    axs[0].set_ylabel("Variação")
    fig.tight_layout()
    fig.savefig(destino, bbox_inches="tight")
    plt.close(fig)


def grafico_tendencia(engine: Engine, destino: Path) -> None:
    with engine.connect() as con:
        s = pd.read_sql(
            text(
                """SELECT fim, max(mediana_camara) AS mediana FROM ouro.iag
                   WHERE tipo_periodo = 'movel' GROUP BY fim ORDER BY fim"""
            ),
            con,
        )
    fig, ax = plt.subplots(figsize=(9, 3.8), dpi=150)
    ax.plot(pd.to_datetime(s["fim"]), s["mediana"], color="#2166ac", lw=1.6)
    ax.set_ylim(50, 100)
    ax.set_ylabel("Mediana da Câmara, IAG ponderado")
    ax.set_title("Janela móvel de 12 meses (fecha no mês indicado)", fontsize=9)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(destino, bbox_inches="tight")
    plt.close(fig)


def aviso(v: pd.DataFrame) -> pd.Series:
    """Muda de faixa em alguma das variações de p.VARIACOES_AVISO (decisão de 11/12/2026)."""
    return pd.concat([v[f"faixa_{c}"] != v["faixa_oficial"] for c in p.VARIACOES_AVISO], axis=1).any(axis=1)


def gravar_sensibilidade(engine: Engine, v: pd.DataFrame) -> int:
    """Grava ouro.validacao_sensibilidade; aviso_sensibilidade segue p.VARIACOES_AVISO."""
    t = v.reset_index().rename(columns={"index": "id_deputado"})
    t["aviso_sensibilidade"] = aviso(t)
    with engine.begin() as con:
        con.execute(text("DROP TABLE IF EXISTS ouro.validacao_sensibilidade"))
    t.to_sql("validacao_sensibilidade", engine, schema="ouro", index=False)
    with engine.begin() as con:
        con.execute(text("ALTER TABLE ouro.validacao_sensibilidade ADD PRIMARY KEY (id_deputado)"))
        con.execute(text("GRANT SELECT ON ALL TABLES IN SCHEMA ouro TO iag_leitor"))
    return int(t["aviso_sensibilidade"].sum())
