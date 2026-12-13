"""Camada prata das votações (T02): prata.votacoes, prata.orientacao_governo e prata.votos.

Regras de limpeza (documentadas no relatório T02):
- só Plenário (siglaOrgao = 'PLEN'), só votações com votos individuais, dentro do
  período de parametros.py;
- votação secreta (todos os votos individuais em branco) fica fora;
- proposição principal: se a votação tem uma proposição, é ela; se tem duas e uma
  é REQ, REC ou RPD, vale a outra (a matéria de fundo); se ainda houver empate,
  vale a que tem o mesmo id do prefixo de idVotacao, e por último a de menor id;
- tipo_materia vem do tipo da proposição principal (PDC conta como PDL); se a
  principal for um requerimento, REQUERIMENTO;
- orientação do Governo: Sim → SIM, Não → NAO, Obstrução → NAO, Liberado →
  LIBERADO; vazio ou sem linha do Governo → SEM_ORIENTACAO. Igual para a Maioria
  (só referência);
- voto: Sim → SIM, Não → NAO, Abstenção → ABSTENCAO, Obstrução → OBSTRUCAO,
  Artigo 17 → ART17. Valor fora disso interrompe a carga.
"""

from __future__ import annotations

import logging
import re

import pandas as pd
from sqlalchemy import Engine, text

from iag import parametros as p
from iag.prata.requerimentos import classificar

log = logging.getLogger(__name__)

TIPOS_MATERIA = ("PEC", "MPV", "PL", "PLP", "PDL", "REQUERIMENTO", "OUTRO")
TIPOS_REQUERIMENTO = ("REQ", "REC", "RPD")
VOCAB_ORIENTACAO = ("SIM", "NAO", "LIBERADO", "SEM_ORIENTACAO")
VOCAB_VOTO = ("SIM", "NAO", "ABSTENCAO", "OBSTRUCAO", "ART17")

SQL_CANDIDATAS = """
WITH votos AS (
    SELECT "idVotacao" AS id,
           count(*) AS n_votos,
           count(*) FILTER (WHERE coalesce(voto, '') = '') AS n_brancos
    FROM bronze.votacoes_votos GROUP BY 1
)
SELECT v.id, v.data::date AS data, v.descricao,
       nullif(v."votosSim", '')::int AS placar_sim,
       nullif(v."votosNao", '')::int AS placar_nao,
       nullif(v."votosOutros", '')::int AS placar_outros,
       v."ultimaAberturaVotacao_descricao" AS ultima_abertura,
       v."ultimaApresentacaoProposicao_descricao" AS ultima_apresentacao,
       w.n_votos, w.n_brancos
FROM bronze.votacoes v
JOIN votos w ON w.id = v.id
WHERE v."siglaOrgao" = 'PLEN'
  AND v.data::date BETWEEN :inicio AND :fim
"""

SQL_PROPOSICOES = """
SELECT DISTINCT ON ("idVotacao", proposicao_id)
       "idVotacao" AS id, proposicao_id, "proposicao_siglaTipo" AS sigla,
       proposicao_ementa AS ementa
FROM bronze.votacoes_proposicoes
"""

DDL = """
DROP TABLE IF EXISTS prata.votos CASCADE;
DROP TABLE IF EXISTS prata.orientacao_governo CASCADE;
DROP TABLE IF EXISTS prata.votacoes CASCADE;

CREATE TABLE prata.votacoes (
    id_votacao        text PRIMARY KEY,
    data              date NOT NULL,
    ano               integer NOT NULL,
    descricao         text,
    placar_sim        integer,
    placar_nao        integer,
    placar_outros     integer,
    id_proposicao     text,
    sigla_proposicao  text,
    tipo_materia      text NOT NULL CHECK (tipo_materia IN ('PEC','MPV','PL','PLP','PDL','REQUERIMENTO','OUTRO')),
    eh_requerimento   boolean NOT NULL,
    requerimento_subtipo text,
    requerimento_procedimental boolean NOT NULL,
    requerimento_regra text,
    requerimento_fonte text
);

CREATE TABLE prata.orientacao_governo (
    id_votacao          text PRIMARY KEY REFERENCES prata.votacoes,
    orientacao          text NOT NULL CHECK (orientacao IN ('SIM','NAO','LIBERADO','SEM_ORIENTACAO')),
    orientacao_original text,
    orientacao_maioria  text NOT NULL CHECK (orientacao_maioria IN ('SIM','NAO','LIBERADO','SEM_ORIENTACAO')),
    orientacao_maioria_original text
);

CREATE TABLE prata.votos (
    id_votacao     text NOT NULL REFERENCES prata.votacoes,
    id_deputado    bigint NOT NULL,
    nome_deputado  text,
    partido        text,
    uf             text,
    voto           text NOT NULL CHECK (voto IN ('SIM','NAO','ABSTENCAO','OBSTRUCAO','ART17')),
    voto_original  text NOT NULL,
    data_hora_voto timestamp,
    PRIMARY KEY (id_votacao, id_deputado)
);
"""

SQL_ORIENTACAO = """
INSERT INTO prata.orientacao_governo
SELECT v.id_votacao,
       CASE g.orientacao WHEN 'Sim' THEN 'SIM' WHEN 'Não' THEN 'NAO'
            WHEN 'Obstrução' THEN 'NAO' WHEN 'Liberado' THEN 'LIBERADO'
            ELSE 'SEM_ORIENTACAO' END,
       g.orientacao,
       CASE m.orientacao WHEN 'Sim' THEN 'SIM' WHEN 'Não' THEN 'NAO'
            WHEN 'Obstrução' THEN 'NAO' WHEN 'Liberado' THEN 'LIBERADO'
            ELSE 'SEM_ORIENTACAO' END,
       m.orientacao
FROM prata.votacoes v
LEFT JOIN bronze.votacoes_orientacoes g
       ON g."idVotacao" = v.id_votacao AND g."siglaBancada" = :governo
LEFT JOIN bronze.votacoes_orientacoes m
       ON m."idVotacao" = v.id_votacao AND m."siglaBancada" = :maioria
"""

SQL_VOTOS = """
INSERT INTO prata.votos
SELECT w."idVotacao", w.deputado_id::bigint, w.deputado_nome,
       w."deputado_siglaPartido", w."deputado_siglaUf",
       CASE w.voto WHEN 'Sim' THEN 'SIM' WHEN 'Não' THEN 'NAO'
            WHEN 'Abstenção' THEN 'ABSTENCAO' WHEN 'Obstrução' THEN 'OBSTRUCAO'
            WHEN 'Artigo 17' THEN 'ART17' END,
       w.voto,
       nullif(w."dataHoraVoto", '')::timestamp
FROM bronze.votacoes_votos w
JOIN prata.votacoes v ON v.id_votacao = w."idVotacao"
"""

_REQ_AUX = re.compile(r"requerimento|\bRPD\b|\bREQ\b|recurso|destaque", re.IGNORECASE)


def _tipo_materia(sigla: str | None) -> str:
    if sigla is None:
        return "OUTRO"
    if sigla == "PDC":
        return "PDL"
    if sigla in ("PEC", "MPV", "PL", "PLP", "PDL"):
        return sigla
    if sigla in TIPOS_REQUERIMENTO:
        return "REQUERIMENTO"
    return "OUTRO"


def escolher_principal(id_votacao: str, props: pd.DataFrame) -> pd.Series | None:
    """Aplica a regra da proposição principal (ver docstring do módulo)."""
    if props.empty:
        return None
    if len(props) == 1:
        return props.iloc[0]
    fundo = props[~props["sigla"].isin(TIPOS_REQUERIMENTO)]
    candidatas = fundo if not fundo.empty else props
    if len(candidatas) == 1:
        return candidatas.iloc[0]
    prefixo = id_votacao.split("-")[0]
    mesmo = candidatas[candidatas["proposicao_id"] == prefixo]
    if not mesmo.empty:
        return mesmo.iloc[0]
    return candidatas.sort_values("proposicao_id", key=lambda s: s.astype(int)).iloc[0]


def montar_votacoes(engine: Engine) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Devolve (votacoes, secretas) já classificadas, sem gravar."""
    with engine.connect() as con:
        cand = pd.read_sql(
            text(SQL_CANDIDATAS), con, params={"inicio": p.DATA_INICIO, "fim": p.DATA_FIM}
        )
        props = pd.read_sql(text(SQL_PROPOSICOES), con)
    secretas = cand[cand["n_brancos"] == cand["n_votos"]].copy()
    parciais = cand[(cand["n_brancos"] > 0) & (cand["n_brancos"] < cand["n_votos"])]
    if not parciais.empty:
        raise ValueError(f"votações com parte dos votos em branco: {list(parciais['id'])}")
    cand = cand[cand["n_brancos"] == 0].copy()

    por_votacao = {k: g for k, g in props.groupby("id")}
    linhas = []
    for r in cand.itertuples(index=False):
        grupo = por_votacao.get(r.id, props.iloc[0:0])
        principal = escolher_principal(r.id, grupo)
        sigla = None if principal is None else principal["sigla"]
        ementas_req = [e for s, e in zip(grupo["sigla"], grupo["ementa"]) if s in TIPOS_REQUERIMENTO and e]
        aux = [t for t in (r.ultima_abertura, r.ultima_apresentacao) if t and _REQ_AUX.search(t)]
        c = classificar(r.descricao, *aux, *ementas_req)
        linhas.append(
            {
                "id_votacao": r.id,
                "data": r.data,
                "ano": r.data.year,
                "descricao": r.descricao,
                "placar_sim": r.placar_sim,
                "placar_nao": r.placar_nao,
                "placar_outros": r.placar_outros,
                "id_proposicao": None if principal is None else principal["proposicao_id"],
                "sigla_proposicao": sigla,
                "tipo_materia": _tipo_materia(sigla),
                "eh_requerimento": c.eh_requerimento,
                "requerimento_subtipo": c.subtipo,
                "requerimento_procedimental": c.procedimental,
                "requerimento_regra": c.regra,
                "requerimento_fonte": c.fonte,
            }
        )
    return pd.DataFrame(linhas), secretas


def construir(engine: Engine) -> dict:
    votacoes, secretas = montar_votacoes(engine)
    with engine.begin() as con:
        for comando in DDL.split(";"):
            if comando.strip():
                con.execute(text(comando))
        votacoes.to_sql("votacoes", con, schema="prata", if_exists="append", index=False)
        con.execute(text(SQL_ORIENTACAO), {"governo": p.BANCADA_GOVERNO, "maioria": p.BANCADA_CHECAGEM})
        fora = con.execute(
            text(
                """SELECT DISTINCT w.voto FROM bronze.votacoes_votos w
                   JOIN prata.votacoes v ON v.id_votacao = w."idVotacao"
                   WHERE w.voto NOT IN ('Sim','Não','Abstenção','Obstrução','Artigo 17')"""
            )
        ).scalars().all()
        if fora:
            raise ValueError(f"voto fora do vocabulário: {fora}")
        con.execute(text(SQL_VOTOS))
        con.execute(text("CREATE INDEX ON prata.votos (id_deputado)"))
        con.execute(text("GRANT SELECT ON ALL TABLES IN SCHEMA prata TO iag_leitor"))
    log.info("prata.votacoes: %d votações; %d secretas fora", len(votacoes), len(secretas))
    return {"votacoes": len(votacoes), "secretas": list(secretas["id"])}
