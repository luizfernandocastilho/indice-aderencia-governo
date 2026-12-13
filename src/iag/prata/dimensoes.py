"""Dimensões da camada prata (T03): deputados, exercício, líderes, proposições e ministros.

Fontes: bronze.deputados (CSV) e as respostas da API guardadas em bronze.api_*
por ``iag.ingestao.api``.

Regras (documentadas no relatório T03):
- períodos do histórico: cada evento de /deputados/{id}/historico abre um estado
  que vale até o evento seguinte do mesmo deputado. Eventos sem ``situacao``
  ("Nome no início da legislatura") só atualizam nome e partido e herdam a
  situação anterior. Os períodos são recortados ao período do IAG;
- em exercício = situação 'Exercício';
- iniciativa do Executivo = algum autor com codTipo 30000 ("Órgão do Poder
  Executivo"), na API ou no CSV de autores;
- urgência presidencial: regime 'Urgência (Art. 64, CF)' numa tramitação
  registrada até a data da votação (``urgencia_presidencial_pedida``). Também
  sai o regime vigente na data (``urgencia_presidencial_vigente``), só para
  referência;
- ministros: períodos de licença com status '... Ministro de Estado'.
"""

from __future__ import annotations

import logging
from datetime import datetime, time

from sqlalchemy import Engine, text

from iag import parametros as p

log = logging.getLogger(__name__)

COD_TIPO_EXECUTIVO = 30000
REGIME_URGENCIA_PRESIDENCIAL = "Urgência (Art. 64, CF)"
BANCADAS_LIDERANCA = {
    "Governo na CD": "GOVERNO",
    "Maioria na CD": "MAIORIA",
    "Minoria na CD": "MINORIA",
    "Oposição na CD": "OPOSICAO",
}

SQL = r"""
DROP TABLE IF EXISTS prata.deputados CASCADE;
DROP TABLE IF EXISTS prata.deputados_historico CASCADE;
DROP TABLE IF EXISTS prata.lideres CASCADE;
DROP TABLE IF EXISTS prata.proposicoes CASCADE;
DROP TABLE IF EXISTS prata.proposicoes_autores CASCADE;
DROP TABLE IF EXISTS prata.votacao_urgencia CASCADE;
DROP TABLE IF EXISTS prata.ministros CASCADE;

-- Deputados da legislatura 57 (API) e todos os que votaram, com dados do CSV.
CREATE TABLE prata.deputados AS
WITH api AS (
    SELECT DISTINCT ON ((d->>'id')::bigint)
           (d->>'id')::bigint AS id_deputado, d->>'nome' AS nome_parlamentar,
           d->>'siglaUf' AS uf
    FROM bronze.api_deputados, jsonb_array_elements(resposta->'dados') d
    ORDER BY (d->>'id')::bigint
),
votantes AS (
    SELECT DISTINCT ON (deputado_id::bigint) deputado_id::bigint AS id_deputado,
           deputado_nome AS nome_parlamentar, "deputado_siglaUf" AS uf
    FROM bronze.votacoes_votos ORDER BY deputado_id::bigint, "dataHoraVoto" DESC
),
csv AS (
    SELECT split_part(uri, '/', -1)::bigint AS id_deputado, "nomeCivil" AS nome_civil,
           "siglaSexo" AS sexo, "dataNascimento" AS data_nascimento
    FROM bronze.deputados
)
SELECT coalesce(a.id_deputado, v.id_deputado) AS id_deputado,
       coalesce(a.nome_parlamentar, v.nome_parlamentar) AS nome_parlamentar,
       c.nome_civil, c.sexo, nullif(c.data_nascimento, '')::date AS data_nascimento,
       coalesce(a.uf, v.uf) AS uf,
       a.id_deputado IS NOT NULL AS na_lista_leg57
FROM api a FULL JOIN votantes v ON v.id_deputado = a.id_deputado
LEFT JOIN csv c ON c.id_deputado = coalesce(a.id_deputado, v.id_deputado);
ALTER TABLE prata.deputados ADD PRIMARY KEY (id_deputado);

-- Períodos do histórico.
CREATE TABLE prata.deputados_historico AS
WITH ev AS (
    SELECT h.chave::bigint AS id_deputado, e."dataHora"::timestamp AS inicio,
           e."idLegislatura" AS id_legislatura, nullif(e.situacao, '') AS situacao_evento,
           nullif(e."condicaoEleitoral", '') AS condicao_evento,
           e."siglaPartido" AS partido, e."siglaUf" AS uf, e."descricaoStatus" AS descricao_status,
           ord
    FROM bronze.api_deputados_historico h,
         ROWS FROM (jsonb_to_recordset(h.resposta->'dados')
           AS ("dataHora" text, "idLegislatura" int, situacao text, "condicaoEleitoral" text,
               "siglaPartido" text, "siglaUf" text, "descricaoStatus" text))
           WITH ORDINALITY AS e("dataHora", "idLegislatura", situacao, "condicaoEleitoral",
                                "siglaPartido", "siglaUf", "descricaoStatus", ord)
    WHERE h.encontrado
),
grp AS (
    SELECT *, count(situacao_evento) OVER w AS g
    FROM ev WINDOW w AS (PARTITION BY id_deputado ORDER BY inicio, ord)
),
herdado AS (
    SELECT *, first_value(situacao_evento) OVER (PARTITION BY id_deputado, g ORDER BY inicio, ord) AS situacao,
              first_value(condicao_evento) OVER (PARTITION BY id_deputado, g ORDER BY inicio, ord) AS condicao_eleitoral
    FROM grp
),
periodos AS (
    SELECT id_deputado, id_legislatura, inicio,
           lead(inicio) OVER (PARTITION BY id_deputado ORDER BY inicio, ord) AS fim,
           situacao, condicao_eleitoral, partido, uf, descricao_status, ord
    FROM herdado
)
SELECT id_deputado,
       row_number() OVER (PARTITION BY id_deputado ORDER BY inicio, ord) AS seq,
       id_legislatura,
       greatest(inicio, :inicio_periodo) AS inicio,
       least(coalesce(fim, :fim_periodo), :fim_periodo) AS fim,
       situacao, condicao_eleitoral, partido, uf, descricao_status,
       situacao = 'Exercício' AS em_exercicio
FROM periodos
WHERE coalesce(fim, 'infinity') > :inicio_periodo AND inicio < :fim_periodo
  AND coalesce(fim, 'infinity') > inicio;
CREATE INDEX ON prata.deputados_historico (id_deputado, inicio, fim);

-- Líderes do Governo, Maioria, Minoria e Oposição.
CREATE TABLE prata.lideres AS
SELECT (d->'parlamentar'->>'id')::bigint AS id_deputado,
       d->'parlamentar'->>'nome' AS nome,
       d->'parlamentar'->>'siglaPartido' AS partido,
       CASE d->'bancada'->>'nome'
            WHEN 'Governo na CD' THEN 'GOVERNO' WHEN 'Maioria na CD' THEN 'MAIORIA'
            WHEN 'Minoria na CD' THEN 'MINORIA' WHEN 'Oposição na CD' THEN 'OPOSICAO' END AS bancada,
       d->>'titulo' AS titulo,
       (d->>'dataInicio')::date AS inicio,
       nullif(d->>'dataFim', '')::date AS fim
FROM bronze.api_lideres, jsonb_array_elements(resposta->'dados') d
WHERE d->'bancada'->>'nome' IN ('Governo na CD', 'Maioria na CD', 'Minoria na CD', 'Oposição na CD');

-- Autores das proposições votadas (API; o CSV completa quando a API não achou).
CREATE TABLE prata.proposicoes_autores AS
SELECT a.chave AS id_proposicao, (x->>'ordemAssinatura')::int AS ordem,
       x->>'nome' AS nome, x->>'tipo' AS tipo, (x->>'codTipo')::int AS cod_tipo,
       (x->>'proponente')::int = 1 AS proponente,
       nullif(split_part(x->>'uri', '/deputados/', 2), '')::bigint AS id_deputado,
       'api' AS fonte
FROM bronze.api_proposicoes_autores a, jsonb_array_elements(a.resposta->'dados') x
WHERE a.encontrado;
INSERT INTO prata.proposicoes_autores
SELECT DISTINCT c."idProposicao", nullif(c."ordemAssinatura", '')::int, c."nomeAutor", c."tipoAutor",
       nullif(c."codTipoAutor", '')::int, c.proponente = '1',
       nullif(c."idDeputadoAutor", '')::bigint, 'csv'
FROM bronze.proposicoes_autores c
WHERE c."idProposicao" IN (SELECT chave FROM bronze.api_proposicoes WHERE NOT encontrado OR chave NOT IN
                           (SELECT chave FROM bronze.api_proposicoes_autores WHERE encontrado));

-- Proposições votadas.
CREATE TABLE prata.proposicoes AS
SELECT p.chave AS id_proposicao,
       p.resposta->'dados'->>'siglaTipo' AS sigla_tipo,
       (p.resposta->'dados'->>'numero')::int AS numero,
       (p.resposta->'dados'->>'ano')::int AS ano,
       p.resposta->'dados'->>'ementa' AS ementa,
       (p.resposta->'dados'->>'dataApresentacao')::timestamp AS data_apresentacao,
       p.resposta->'dados'->'statusProposicao'->>'regime' AS regime_atual,
       (SELECT string_agg(a.nome || ' (' || a.tipo || ')', '; ' ORDER BY a.ordem)
          FROM prata.proposicoes_autores a WHERE a.id_proposicao = p.chave) AS autores,
       EXISTS (SELECT 1 FROM prata.proposicoes_autores a
               WHERE a.id_proposicao = p.chave AND a.cod_tipo = :cod_executivo) AS iniciativa_executivo,
       EXISTS (SELECT 1 FROM bronze.api_proposicoes_tramitacoes t, jsonb_array_elements(t.resposta->'dados') x
               WHERE t.chave = p.chave AND x->>'regime' = :regime_urgencia) AS urgencia_presidencial_alguma_vez
FROM bronze.api_proposicoes p
WHERE p.encontrado;
ALTER TABLE prata.proposicoes ADD PRIMARY KEY (id_proposicao);

-- Urgência presidencial na data de cada votação, pela proposição principal.
CREATE TABLE prata.votacao_urgencia AS
WITH tram AS (
    SELECT t.chave AS id_proposicao, (x->>'dataHora')::timestamp AS data_hora,
           (x->>'sequencia')::int AS seq, x->>'regime' AS regime
    FROM bronze.api_proposicoes_tramitacoes t, jsonb_array_elements(t.resposta->'dados') x
    WHERE t.encontrado
)
SELECT v.id_votacao, v.id_proposicao,
       EXISTS (SELECT 1 FROM tram t WHERE t.id_proposicao = v.id_proposicao
               AND t.regime = :regime_urgencia AND t.data_hora::date <= v.data) AS urgencia_presidencial_pedida,
       coalesce((SELECT t.regime = :regime_urgencia FROM tram t
                 WHERE t.id_proposicao = v.id_proposicao AND t.data_hora::date <= v.data
                   AND t.regime IS NOT NULL AND t.regime <> ''
                 ORDER BY t.data_hora DESC, t.seq DESC LIMIT 1), false) AS urgencia_presidencial_vigente
FROM prata.votacoes v;
ALTER TABLE prata.votacao_urgencia ADD PRIMARY KEY (id_votacao);

-- Deputados licenciados para ser ministros de Estado.
CREATE TABLE prata.ministros AS
SELECT h.id_deputado, d.nome_parlamentar, h.inicio, h.fim, h.partido, h.descricao_status
FROM prata.deputados_historico h JOIN prata.deputados d USING (id_deputado)
WHERE h.descricao_status ILIKE '%Ministro de Estado%';
"""


def _comandos(sql: str) -> list[str]:
    """Divide o script em comandos, tirando linhas só de comentário."""
    saida = []
    for bloco in sql.split(";\n"):
        linhas = [l for l in bloco.splitlines() if not l.strip().startswith("--")]
        comando = "\n".join(linhas).strip()
        if comando:
            saida.append(comando)
    return saida


def construir(engine: Engine) -> dict:
    params = {
        "inicio_periodo": datetime.combine(p.DATA_INICIO, time(0, 0)),
        "fim_periodo": datetime.combine(p.DATA_FIM, time(23, 59, 59)),
        "cod_executivo": COD_TIPO_EXECUTIVO,
        "regime_urgencia": REGIME_URGENCIA_PRESIDENCIAL,
    }
    with engine.begin() as con:
        for comando in _comandos(SQL):
            con.execute(text(comando), {k: v for k, v in params.items() if f":{k}" in comando})
        con.execute(text("GRANT SELECT ON ALL TABLES IN SCHEMA prata TO iag_leitor"))
        contagens = {
            t: con.execute(text(f"SELECT count(*) FROM prata.{t}")).scalar()
            for t in ("deputados", "deputados_historico", "lideres", "proposicoes",
                      "proposicoes_autores", "votacao_urgencia", "ministros")
        }
    log.info("dimensões: %s", contagens)
    return contagens
