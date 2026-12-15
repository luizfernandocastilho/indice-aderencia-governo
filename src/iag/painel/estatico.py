"""Versão estática do painel (T08): index.html + dados.json, sem servidor.

Uso: ``python -m iag.painel.estatico [pasta]`` (padrão: dados/publicacao/painel).
A página (modelo em src/iag/painel/estatico.html) lê dados.json da mesma pasta.
Se existirem as saídas de ``make emendas``, o dados.json leva também a chave ``emendas``.
Os dados ficam fora do Git; a pasta inteira é o que se publica.
"""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sqlalchemy import text

from iag import parametros as p
from iag.painel import dados as d
from iag.painel import emendas as pe
from iag.publicacao.exportar import versao_da_base

MODELO = Path(__file__).with_name("estatico.html")
VOTOS = ["SIM", "NAO", "ABSTENCAO", "OBSTRUCAO"]


def _r(x, casas=1):
    return None if x is None or (isinstance(x, float) and np.isnan(x)) else round(float(x), casas)


def montar(engine, versao_base: str | None = None) -> dict:
    with engine.connect() as con:
        iag = pd.read_sql(text("SELECT * FROM ouro.iag ORDER BY periodo, id_deputado"), con)
        sens = pd.read_sql(text("SELECT id_deputado, aviso_sensibilidade FROM ouro.validacao_sensibilidade"), con)
        trocas = pd.read_sql(text("SELECT * FROM ouro.iag_trocas ORDER BY data_troca"), con)
        div = pd.read_sql(
            text(
                """SELECT d.id_deputado, d.id_votacao, d.voto FROM ouro.deputado_votacao d
                   WHERE d.entra_iag AND d.concorda = 0"""
            ),
            con,
        )
        vot = pd.read_sql(
            text(
                """SELECT v.id_votacao, v.data, v.sigla_proposicao, v.descricao, v.orientacao_governo,
                          v.placar_sim, v.placar_nao, v.id_evento, b.peso_disputa
                   FROM ouro.painel_votacoes v
                   JOIN (SELECT DISTINCT id_votacao, peso_disputa::float AS peso_disputa
                         FROM ouro.deputado_votacao WHERE entra_iag) b USING (id_votacao)
                   ORDER BY v.data, v.id_votacao"""
            ),
            con,
        )
        atual = pd.read_sql(text("SELECT * FROM ouro.painel_atualizacao"), con).iloc[0]
    fotos = d.fotos(engine)
    ministros = {i: d.ministro(engine, i) for i in sorted(pd.read_sql(
        text("SELECT DISTINCT id_deputado FROM ouro.painel_ministros"), engine)["id_deputado"])}

    deps = (
        iag.sort_values("fim").groupby("id_deputado")[["nome_parlamentar", "partido_atual", "uf"]].last().reset_index()
        .sort_values("nome_parlamentar").reset_index(drop=True)
    )
    idx = {int(i): k for k, i in enumerate(deps["id_deputado"])}
    faixa_idx = {n: k for k, n in enumerate(p.NOMES_FAIXAS)}
    aviso_sens = set(sens.loc[sens["aviso_sensibilidade"], "id_deputado"].astype(int))

    periodos = (
        iag.groupby(["periodo", "tipo_periodo", "inicio", "fim"])
        .agg(mediana=("mediana_camara", "max"), eleg=("n_elegiveis_periodo", "max"))
        .reset_index()
        .sort_values(["tipo_periodo", "fim"])
    )
    lista_periodos = []
    valores = {}
    medianas_partido = {}
    for per in periodos.itertuples():
        g = iag[iag["periodo"] == per.periodo]
        boot = g["bootstrap_inf"].notna().any()
        linhas = []
        for r in g.itertuples():
            inf = r.bootstrap_inf if boot else r.wilson_inf
            sup = r.bootstrap_sup if boot else r.wilson_sup
            linhas.append([
                idx[int(r.id_deputado)],
                _r(r.iag_ponderado), _r(r.iag_simples), _r(r.presenca_posicao), _r(inf), _r(sup),
                int(r.n_votacoes), faixa_idx.get(r.faixa, -1) if r.amostra_suficiente else -1,
                1 if r.amostra_suficiente else 0,
                1 if (per.periodo == "legislatura" and int(r.id_deputado) in aviso_sens) else 0,
                r.partido_atual,
            ])
        valores[per.periodo] = linhas
        suf = g[g["amostra_suficiente"]]
        medianas_partido[per.periodo] = {k: _r(v) for k, v in suf.groupby("partido_atual")["iag_ponderado"].median().items()}
        lista_periodos.append(
            {"p": per.periodo, "t": per.tipo_periodo, "i": str(per.inicio), "f": str(per.fim),
             "m": _r(per.mediana), "e": int(per.eleg)}
        )

    vot_idx = {v: k for k, v in enumerate(vot["id_votacao"])}
    votacoes = [
        [str(r.data), r.sigla_proposicao or "", (r.descricao or "")[:220], r.orientacao_governo,
         None if pd.isna(r.placar_sim) else int(r.placar_sim), None if pd.isna(r.placar_nao) else int(r.placar_nao),
         None if pd.isna(r.id_evento) else int(r.id_evento), r.id_votacao, _r(r.peso_disputa, 3)]
        for r in vot.itertuples()
    ]
    divergencias: dict[int, list] = {}
    for r in div.itertuples():
        divergencias.setdefault(idx[int(r.id_deputado)], []).append(
            [vot_idx[r.id_votacao], VOTOS.index(r.voto) if r.voto in VOTOS else -1]
        )

    return {
        "meta": {
            "ultima_votacao": str(atual["ultima_votacao"]),
            "ultima_carga": str(pd.Timestamp(atual["ultima_carga"]).date()),
            "versao": atual["versao_parametros"],
            "versao_base": versao_base or versao_da_base(pd.Timestamp(atual["ultima_votacao"]).date()),
            "cortes": list(p.CORTES_FAIXAS),
            "faixas": list(p.NOMES_FAIXAS),
            "cores": [d.CORES_FAIXAS[n] for n in p.NOMES_FAIXAS],
            "amostra_minima": p.AMOSTRA_MINIMA_ABSOLUTA,
            "nota": d.NOTA_METODOLOGICA_URL,
            "repositorio": d.REPOSITORIO_URL,
            "doi": d.DOI,
            "votos": VOTOS,
        },
        "periodos": lista_periodos,
        # [id, nome, partido atual, UF, URL da foto oficial ou null]
        "deputados": [[int(r.id_deputado), r.nome_parlamentar, r.partido_atual, r.uf, fotos.get(int(r.id_deputado))]
                      for r in deps.itertuples()],
        "valores": valores,
        "medianas_partido": medianas_partido,
        "trocas": [
            [idx[int(r.id_deputado)], str(r.data_troca), r.partido_antes, r.partido_depois,
             int(r.n_votacoes_antes), _r(r.iag_ponderado_antes), int(r.n_votacoes_depois), _r(r.iag_ponderado_depois)]
            for r in trocas.itertuples()
            if int(r.id_deputado) in idx
        ],
        "ministros": [
            [idx[i], str(pd.Timestamp(a).date()), None if pd.isna(b) else str(pd.Timestamp(b).date())]
            for i, m in ministros.items()
            if i in idx
            for a, b in m.itertuples(index=False)
        ],
        "votacoes": votacoes,
        "divergencias": divergencias,
    }


def gerar(pasta: Path, engine=None, versao_base: str | None = None) -> Path:
    engine = engine or d.engine_leitor()
    pasta.mkdir(parents=True, exist_ok=True)
    dados = montar(engine, versao_base)
    emendas = pe.montar(dados["deputados"])  # módulo separado; só entra se make emendas já rodou
    if emendas is not None:
        dados["emendas"] = emendas
    (pasta / "dados.json").write_text(json.dumps(dados, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    shutil.copyfile(MODELO, pasta / "index.html")
    return pasta


if __name__ == "__main__":
    destino = gerar(Path(sys.argv[1]) if len(sys.argv) > 1 else Path("dados/publicacao/painel"))
    for f in sorted(destino.iterdir()):
        print(f, f.stat().st_size)
