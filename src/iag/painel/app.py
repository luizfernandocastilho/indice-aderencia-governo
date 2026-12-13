"""Painel do IAG (T08). Rode com ``make app``; lê só o esquema ouro, como iag_leitor."""

from __future__ import annotations

import altair as alt
import pandas as pd
import streamlit as st

from iag import parametros as p
from iag.painel import dados as d

st.set_page_config(page_title="IAG · Índice de Alinhamento ao Governo", layout="wide")

ESCALA = alt.Scale(domain=list(d.CORES_FAIXAS), range=list(d.CORES_FAIXAS.values()))


@st.cache_resource
def _engine():
    return d.engine_leitor()


@st.cache_data(ttl=3600)
def _periodos():
    return d.periodos(_engine())


@st.cache_data(ttl=3600)
def _tabela(periodo: str):
    return d.tabela(_engine(), periodo)


@st.cache_data(ttl=3600)
def _atualizacao():
    return d.atualizacao(_engine())


def _rotulo(per: str) -> str:
    if per == "legislatura":
        return "Legislatura (fev/2023 a dez/2026)"
    if per.startswith("ano:"):
        return f"Ano {per[4:]}"
    a, m = per[6:].split("-")
    return f"12 meses até {m}/{a}"


def _fmt(x, casas=1):
    return "" if pd.isna(x) else f"{x:.{casas}f}".replace(".", ",")


def rodape():
    a = _atualizacao()
    st.divider()
    st.caption(
        f"Dados abertos da Câmara dos Deputados. Última votação na base: "
        f"{pd.Timestamp(a['ultima_votacao']):%d/%m/%Y}; última carga: {pd.Timestamp(a['ultima_carga']):%d/%m/%Y}. "
        f"Parâmetros versão {a['versao_parametros']}. "
        f"[Nota metodológica]({d.NOTA_METODOLOGICA_URL}) · [Código e base aberta]({d.REPOSITORIO_URL}) · "
        f"DOI [{d.DOI}](https://doi.org/{d.DOI})"
    )


# --------------------------------------------------------------------------- filtros

per = _periodos()
opcoes = (
    ["legislatura"]
    + per.loc[per.tipo_periodo == "ano", "periodo"].tolist()[::-1]
    + per.loc[per.tipo_periodo == "movel", "periodo"].tolist()[::-1]
)
with st.sidebar:
    st.header("Filtros")
    qp = st.query_params
    ini = opcoes.index(qp["periodo"]) if qp.get("periodo") in opcoes else 0
    periodo = st.selectbox("Período", opcoes, index=ini, format_func=_rotulo)
    t = _tabela(periodo)
    partidos = st.multiselect("Partido (atual)", sorted(t["partido_atual"].dropna().unique()), placeholder="Todos")
    ufs = st.multiselect("UF", sorted(t["uf"].dropna().unique()), placeholder="Todos")
    faixas = st.multiselect("Faixa", list(d.CORES_FAIXAS), placeholder="Todos")
    mostrar_insuf = st.checkbox("Incluir deputados sem amostra suficiente", value=True)
    st.caption(
        "Faixas: " + " · ".join(
            f"{n} {'< ' + _fmt(c) if i == 0 else ('≥ ' + _fmt(p.CORTES_FAIXAS[-1]) if i == 4 else _fmt(p.CORTES_FAIXAS[i-1]) + '–' + _fmt(c))}"
            for i, (n, c) in enumerate(zip(p.NOMES_FAIXAS, [*p.CORTES_FAIXAS, 100]))
        )
    )

f = t.copy()
if partidos:
    f = f[f["partido_atual"].isin(partidos)]
if ufs:
    f = f[f["uf"].isin(ufs)]
if faixas:
    f = f[f["faixa"].isin(faixas)]
if not mostrar_insuf:
    f = f[f["amostra_suficiente"]]

aba_geral, aba_ficha, aba_sobre = st.tabs(["Deputados", "Ficha do deputado", "Como ler"])

# --------------------------------------------------------------------------- tela principal

with aba_geral:
    st.title("IAG · Índice de Alinhamento ao Governo")
    st.write(
        "Com que frequência cada deputado federal votou como o Líder do Governo orientou, "
        "nas votações nominais do Plenário (0 a 100). A nota principal é o IAG ponderado."
    )
    st.markdown(f"**{_rotulo(periodo)}**")
    c2, c3, c4 = st.columns(3)
    c2.metric("Deputados", f"{len(f)} de {len(t)}")
    c3.metric("Mediana da Câmara", _fmt(t["mediana_camara"].iloc[0]) if len(t) else "")
    c4.metric("Votações elegíveis", int(t["n_elegiveis_periodo"].max()) if len(t) else 0)

    suf = f[f["amostra_suficiente"]].copy()
    if len(suf):
        suf["posicao"] = range(1, len(suf) + 1)
        dicas = [
            alt.Tooltip("nome_parlamentar:N", title="Deputado"),
            alt.Tooltip("partido_atual:N", title="Partido"),
            alt.Tooltip("uf:N", title="UF"),
            alt.Tooltip("iag_ponderado:Q", title="IAG ponderado", format=".1f"),
            alt.Tooltip("ic_inf:Q", title="Intervalo, de", format=".1f"),
            alt.Tooltip("ic_sup:Q", title="Intervalo, até", format=".1f"),
            alt.Tooltip("n_votacoes:Q", title="Votações"),
        ]
        cor = alt.Color("faixa:N", scale=ESCALA, legend=alt.Legend(orient="top", title=None))
        nota = alt.Scale(domain=[0, 100])
        cortes = alt.Chart(pd.DataFrame({"c": p.CORTES_FAIXAS})).mark_rule(strokeDash=[3, 3], color="#999")
        if len(suf) <= 60:  # poucos: um deputado por linha, com o nome
            eixo = alt.Y("nome_parlamentar:N", sort=alt.SortField("iag_ponderado", order="descending"), title=None)
            base = alt.Chart(suf).encode(y=eixo)
            graf = (
                base.mark_rule(opacity=0.6).encode(x=alt.X("ic_inf:Q", scale=nota, title="IAG ponderado e intervalo de 95%"),
                                                   x2="ic_sup:Q", color=cor)
                + base.mark_circle(size=60, opacity=1).encode(x="iag_ponderado:Q", color=cor, tooltip=dicas)
                + cortes.encode(x="c:Q")
            ).properties(height=max(22 * len(suf), 120))
        else:  # muitos: deputados em ordem no eixo horizontal
            base = alt.Chart(suf).encode(x=alt.X("posicao:Q", title="Deputados, do maior para o menor IAG ponderado",
                                                 axis=alt.Axis(labels=False, ticks=False, grid=False)))
            graf = (
                base.mark_rule(opacity=0.35).encode(y=alt.Y("ic_inf:Q", scale=nota, title="IAG ponderado"),
                                                    y2="ic_sup:Q", color=cor)
                + base.mark_circle(size=14, opacity=1).encode(y="iag_ponderado:Q", color=cor, tooltip=dicas)
                + cortes.encode(y="c:Q")
            ).properties(height=380)
        st.altair_chart(graf, width="stretch")
        st.caption("Ponto: IAG ponderado. Linha: intervalo de 95%. Tracejado: limites das faixas.")

    mostrar = f.assign(
        intervalo=[f"{_fmt(a)}–{_fmt(b)}" if pd.notna(a) else "" for a, b in zip(f["ic_inf"], f["ic_sup"])]
    )[
        ["url_foto", "nome_parlamentar", "partido_atual", "uf", "iag_ponderado", "intervalo", "iag_simples",
         "presenca_posicao", "faixa", "n_votacoes", "avisos"]
    ].rename(
        columns={
            "url_foto": "Foto",
            "nome_parlamentar": "Deputado",
            "partido_atual": "Partido",
            "uf": "UF",
            "iag_ponderado": "IAG ponderado",
            "intervalo": "Intervalo 95%",
            "iag_simples": "IAG simples",
            "presenca_posicao": "Presença na posição",
            "faixa": "Faixa",
            "n_votacoes": "Votações",
            "avisos": "Avisos",
        }
    )
    st.dataframe(
        mostrar,
        hide_index=True,
        width="stretch",
        column_config={
            "Foto": st.column_config.ImageColumn("Foto", width="small"),
            "IAG ponderado": st.column_config.NumberColumn(format="%.1f"),
            "IAG simples": st.column_config.NumberColumn(format="%.1f"),
            "Presença na posição": st.column_config.NumberColumn(format="%.1f"),
        },
    )
    st.download_button(
        "Baixar esta tabela (CSV)", mostrar.drop(columns="Foto").to_csv(index=False).encode("utf-8"), f"iag-{periodo}.csv", "text/csv"
    )

# --------------------------------------------------------------------------- ficha

with aba_ficha:
    nomes = t.sort_values("nome_parlamentar")[["id_deputado", "nome_parlamentar", "partido_atual", "uf"]]
    ids = nomes["id_deputado"].tolist()
    pedido = st.query_params.get("deputado")
    escolha = st.selectbox(
        "Deputado",
        ids,
        index=ids.index(int(pedido)) if pedido and pedido.isdigit() and int(pedido) in ids else 0,
        format_func=lambda i: "{} ({}-{})".format(*nomes.set_index("id_deputado").loc[i]),
    )
    linha = t[t["id_deputado"] == escolha].iloc[0]
    eng = _engine()
    col_foto, col_nome = st.columns([1, 9], vertical_alignment="center")
    if isinstance(linha.get("url_foto"), str) and linha["url_foto"]:
        col_foto.image(linha["url_foto"], width=90)
    col_nome.subheader(f"{linha['nome_parlamentar']} · {linha['partido_atual']}-{linha['uf']}")
    if not linha["amostra_suficiente"]:
        st.warning(f"Sem nota em {_rotulo(periodo)}: {linha['avisos']}.")
    else:
        cor_faixa = d.CORES_FAIXAS[linha["faixa"]]
        st.markdown(
            f'Faixa: <span style="background:{cor_faixa};color:white;padding:2px 8px;border-radius:4px">'
            f'{linha["faixa"]}</span>',
            unsafe_allow_html=True,
        )
        k1, k3, k4 = st.columns(3)
        k1.metric("IAG ponderado", _fmt(linha["iag_ponderado"]), f"{_fmt(linha['iag_relativo'])} vs. mediana",
                  delta_color="off")
        k3.metric("IAG simples", _fmt(linha["iag_simples"]))
        k4.metric("Presença na posição", _fmt(linha["presenca_posicao"]))
        st.caption(
            f"Intervalo de 95%: {_fmt(linha['ic_inf'])} a {_fmt(linha['ic_sup'])}; "
            f"{linha['n_votacoes']} votações elegíveis em que votou."
            + (f" Aviso: {linha['avisos']}." if linha["avisos"] else "")
        )

    serie = d.serie_movel(eng, int(escolha))
    serie["fim"] = pd.to_datetime(serie["fim"])
    s_dep = serie[serie["amostra_suficiente"]]
    longa = pd.concat(
        [
            s_dep.assign(serie="Deputado", valor=s_dep["iag_ponderado"]),
            serie.assign(serie="Mediana do partido atual", valor=serie["mediana_partido"]),
            serie.assign(serie="Mediana da Câmara", valor=serie["mediana_camara"]),
        ]
    )[["fim", "serie", "valor"]]
    linhas_ch = alt.Chart(longa).mark_line(point=True).encode(
        x=alt.X("fim:T", title="Janela de 12 meses que termina em", axis=alt.Axis(format="%m/%Y")),
        y=alt.Y("valor:Q", scale=alt.Scale(domain=[0, 100]), title="IAG ponderado"),
        color=alt.Color("serie:N", scale=alt.Scale(domain=["Deputado", "Mediana do partido atual", "Mediana da Câmara"],
                                                    range=["#222222", "#5ab4ac", "#bbbbbb"]),
                        legend=alt.Legend(orient="top", title=None)),
    )
    camadas = [linhas_ch]
    mi = d.ministro(eng, int(escolha))
    if len(mi):
        mi = mi.assign(fim=mi["fim"].fillna(pd.Timestamp(p.DATA_FIM)), rotulo="ministro")
        camadas.insert(0, alt.Chart(mi).mark_rect(opacity=0.15, color="#8c510a").encode(x="inicio:T", x2="fim:T"))
    tr = d.trocas(eng, int(escolha))
    if len(tr):
        tr["rotulo"] = tr["partido_antes"] + " → " + tr["partido_depois"]
        camadas.append(alt.Chart(tr).mark_rule(strokeDash=[4, 3], color="#555").encode(x="data_troca:T"))
        camadas.append(alt.Chart(tr).mark_text(angle=270, dx=-30, dy=-6, fontSize=10, color="#555")
                       .encode(x="data_troca:T", y=alt.value(10), text="rotulo:N"))
    st.altair_chart(alt.layer(*camadas).properties(height=320), width="stretch")
    notas = []
    if len(mi):
        notas.append("faixa sombreada: período como ministro (fora da Câmara)")
    if len(tr):
        notas.append("linha tracejada: troca de partido")
    notas.append("pontos só com amostra suficiente na janela")
    st.caption("; ".join(notas).capitalize() + ".")

    if len(tr):
        st.markdown("**Trocas de partido**")
        st.dataframe(
            tr.rename(columns={"data_troca": "Data", "partido_antes": "De", "partido_depois": "Para",
                               "n_votacoes_antes": "Votações antes", "iag_ponderado_antes": "IAG antes",
                               "n_votacoes_depois": "Votações depois", "iag_ponderado_depois": "IAG depois"})
            .drop(columns="rotulo"),
            hide_index=True,
        )

    st.markdown(f"**Votações em que divergiu do governo** · {_rotulo(periodo)}, mais disputadas primeiro")
    pr = per.set_index("periodo").loc[periodo]
    dv = d.divergencias(eng, int(escolha), pr["inicio"], pr["fim"])
    if dv.empty:
        st.write("Nenhuma divergência no período.")
    else:
        st.dataframe(
            dv[["data", "sigla_proposicao", "descricao", "orientacao_governo", "voto", "placar_sim", "placar_nao",
                "disputa", "link"]].rename(
                columns={"data": "Data", "sigla_proposicao": "Matéria", "descricao": "Descrição",
                         "orientacao_governo": "Governo", "voto": "Voto", "placar_sim": "Sim", "placar_nao": "Não",
                         "disputa": "Disputa", "link": "Câmara"}
            ),
            hide_index=True,
            width="stretch",
            column_config={"Câmara": st.column_config.LinkColumn(display_text="abrir"),
                           "Disputa": st.column_config.NumberColumn(format="%.2f")},
        )

# --------------------------------------------------------------------------- como ler

with aba_sobre:
    st.markdown(
        f"""
**O que é.** O IAG mede, de 0 a 100, com que frequência o deputado votou como o Líder do Governo na Câmara
orientou, nas votações nominais do Plenário em que o governo orientou Sim ou Não. Escopo: 57ª legislatura.

**Três números.**
- *IAG ponderado* (nota principal): votações disputadas e mais relevantes (PEC, MPV, iniciativa do Executivo)
  pesam mais; requerimentos procedimentais pesam metade.
- *IAG simples*: todas as votações com o mesmo peso.
- *Presença na posição*: a ausência conta contra. As outras duas medidas deixam a ausência fora.

**Faixas.** Cortes por quebras naturais (Jenks) sobre a legislatura, fixos até o fim do mandato:
{", ".join(f"{n}" for n in p.NOMES_FAIXAS)}. O ponto mostra a nota; a linha, o intervalo de 95%.

**Avisos.** Sem nota quando o deputado votou em menos de {p.AMOSTRA_MINIMA_ABSOLUTA} votações elegíveis
(ou 25% delas). "Faixa muda com outro peso para os requerimentos" vem da análise de sensibilidade da
validação: excluídos os requerimentos, ou com peso 1, o deputado cairia em outra faixa.

**Partido.** O índice é do parlamentar. Cada voto carrega o partido da época; os filtros usam o partido atual.
"""
    )

rodape()
