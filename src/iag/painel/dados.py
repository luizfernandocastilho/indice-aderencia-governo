"""Leitura das tabelas ouro para o painel (T08). Usa só o usuário iag_leitor."""

from __future__ import annotations

import pandas as pd
from sqlalchemy import Engine, text

from iag import parametros as p
from iag.db import motor, url_leitor

# Escala divergente neutra (marrom–verde-azulado, ColorBrewer BrBG), sem cores partidárias
# e legível por quem tem daltonismo; o centro é cinza.
CORES_FAIXAS = {
    "oposição": "#8c510a",
    "oposicionista moderado": "#d8b365",
    "independente": "#a6a6a6",
    "alinhado": "#5ab4ac",
    "governista": "#01665e",
}
PROPOSTA_URL = "https://claude.ai/artifact/EPEhdKqPZBJAiQtjsTuN1i"
NOTA_METODOLOGICA_URL = "https://claude.ai/artifact/J4vh2MSyWX613HECMvJs9n"  # nota metodológica 1.0 (T09)
REPOSITORIO_URL = "https://github.com/luizfernandocastilho/indice-aderencia-governo"
DOI = "10.5281/zenodo.25155487"  # DOI geral no Zenodo (sempre a versão mais recente)
# Painel público: GitHub Pages servido do branch gh-pages, com subdomínio próprio (arquivo CNAME).
# Deixe PAGES_DOMINIO vazio para publicar só em luizfernandocastilho.github.io/indice-aderencia-governo.
PAGES_DOMINIO = "iag.luizcastilho.com"
PAGES_BRANCH = "gh-pages"


def engine_leitor() -> Engine:
    return motor(url_leitor())


def _q(engine: Engine, sql: str, **params) -> pd.DataFrame:
    with engine.connect() as con:
        return pd.read_sql(text(sql), con, params=params)


def periodos(engine: Engine) -> pd.DataFrame:
    return _q(
        engine,
        """SELECT DISTINCT periodo, tipo_periodo, inicio, fim FROM ouro.iag
           ORDER BY tipo_periodo, fim""",
    )


def tabela(engine: Engine, periodo: str) -> pd.DataFrame:
    """Uma linha por deputado no período, pronta para exibir (nota vazia se a amostra é insuficiente)."""
    df = _q(
        engine,
        """SELECT pub.*, i.mediana_camara, s.aviso_sensibilidade, f.url_foto
           FROM ouro.iag_publicacao pub
           JOIN ouro.iag i USING (periodo, id_deputado)
           LEFT JOIN ouro.painel_fotos f ON f.id_deputado = pub.id_deputado
           LEFT JOIN ouro.validacao_sensibilidade s
                  ON s.id_deputado = pub.id_deputado AND pub.periodo = 'legislatura'
           WHERE pub.periodo = :p""",
        p=periodo,
    )
    usa_boot = df["bootstrap_inf"].notna().any()
    df["ic_inf"] = df["bootstrap_inf"] if usa_boot else df["wilson_inf"]
    df["ic_sup"] = df["bootstrap_sup"] if usa_boot else df["wilson_sup"]
    df["aviso_sensibilidade"] = df["aviso_sensibilidade"].fillna(False).astype(bool)
    df["avisos"] = [
        _avisos(suf, n, sens) for suf, n, sens in zip(df["amostra_suficiente"], df["n_votacoes"], df["aviso_sensibilidade"])
    ]
    return df.sort_values("iag_ponderado", ascending=False, na_position="last").reset_index(drop=True)


def fotos(engine: Engine) -> dict[int, str]:
    """URL da foto oficial (API da Câmara) por id do deputado."""
    f = _q(engine, "SELECT id_deputado, url_foto FROM ouro.painel_fotos")
    return {int(i): u for i, u in zip(f["id_deputado"], f["url_foto"])}


def _avisos(suficiente: bool, n: int, sens: bool) -> str:
    if not suficiente:
        return f"amostra insuficiente: votou em {n} votações elegíveis (mínimo de {p.AMOSTRA_MINIMA_ABSOLUTA} ou 25%)"
    return "faixa muda com outro peso para os requerimentos" if sens else ""


def serie_movel(engine: Engine, id_deputado: int) -> pd.DataFrame:
    return _q(
        engine,
        """SELECT d.fim, d.iag_ponderado, d.wilson_inf, d.wilson_sup, d.amostra_suficiente, d.n_votacoes,
                  d.partido_atual, d.mediana_camara,
                  (SELECT percentile_cont(0.5) WITHIN GROUP (ORDER BY x.iag_ponderado)
                     FROM ouro.iag x
                    WHERE x.periodo = d.periodo AND x.amostra_suficiente
                      AND x.partido_atual = d.partido_atual) AS mediana_partido
           FROM ouro.iag d
           WHERE d.tipo_periodo = 'movel' AND d.id_deputado = :i
           ORDER BY d.fim""",
        i=id_deputado,
    )


def trocas(engine: Engine, id_deputado: int) -> pd.DataFrame:
    return _q(
        engine,
        """SELECT data_troca, partido_antes, partido_depois, n_votacoes_antes, iag_ponderado_antes,
                  n_votacoes_depois, iag_ponderado_depois
           FROM ouro.iag_trocas WHERE id_deputado = :i ORDER BY data_troca""",
        i=id_deputado,
    )


def ministro(engine: Engine, id_deputado: int) -> pd.DataFrame:
    """Períodos como ministro, com afastamentos seguidos fundidos num só."""
    m = _q(
        engine,
        "SELECT inicio, fim FROM ouro.painel_ministros WHERE id_deputado = :i ORDER BY inicio",
        i=id_deputado,
    )
    fundidos: list[list] = []
    for ini, fim in m.itertuples(index=False):
        if fundidos and fundidos[-1][1] is not None and pd.notna(fundidos[-1][1]) and ini <= fundidos[-1][1]:
            fundidos[-1][1] = fim
        else:
            fundidos.append([ini, fim])
    return pd.DataFrame(fundidos, columns=["inicio", "fim"])


def divergencias(engine: Engine, id_deputado: int, inicio, fim, limite: int = 50) -> pd.DataFrame:
    """Votações em que o deputado divergiu do governo, das mais disputadas para as menos."""
    df = _q(
        engine,
        """SELECT d.data, v.sigla_proposicao, v.descricao, d.orientacao_governo, d.voto,
                  d.peso_disputa::float AS disputa, d.peso_final::float AS peso,
                  v.placar_sim, v.placar_nao, v.id_evento, d.id_votacao, v.id_proposicao
           FROM ouro.deputado_votacao d
           JOIN ouro.painel_votacoes v USING (id_votacao)
           WHERE d.id_deputado = :i AND d.entra_iag AND d.concorda = 0
             AND d.data BETWEEN :a AND :b
           ORDER BY d.peso_disputa DESC, d.data DESC
           LIMIT :n""",
        i=id_deputado,
        a=inicio,
        b=fim,
        n=limite,
    )
    df["link"] = [
        f"https://www.camara.leg.br/evento-legislativo/{int(e)}"
        if pd.notna(e)
        else f"https://dadosabertos.camara.leg.br/api/v2/votacoes/{v}"
        for e, v in zip(df["id_evento"], df["id_votacao"])
    ]
    return df


def atualizacao(engine: Engine) -> dict:
    return _q(engine, "SELECT * FROM ouro.painel_atualizacao").iloc[0].to_dict()
