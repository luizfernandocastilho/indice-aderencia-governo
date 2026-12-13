"""Visões da camada ouro para o painel (T08).

O painel lê só o esquema ouro com o usuário iag_leitor. Estas visões trazem da
prata (e da bronze da API) o que a ficha do deputado precisa: detalhes das votações,
períodos como ministro, a foto oficial e a data da última atualização.
"""

from sqlalchemy import Engine, text

VISOES = {
    "painel_votacoes": """
        SELECT v.id_votacao, v.data, v.sigla_proposicao, v.id_proposicao, v.descricao, v.tipo_materia,
               v.eh_requerimento, v.requerimento_subtipo, v.placar_sim, v.placar_nao, v.placar_outros,
               o.orientacao AS orientacao_governo, b."idEvento" AS id_evento
        FROM prata.votacoes v
        JOIN prata.orientacao_governo o USING (id_votacao)
        LEFT JOIN bronze.votacoes b ON b.id = v.id_votacao
    """,
    "painel_ministros": """
        SELECT id_deputado, nome_parlamentar, partido, inicio::date AS inicio, fim::date AS fim
        FROM prata.ministros
    """,
    # Foto oficial de cada deputado (campo urlFoto da API da Câmara, /deputados?idLegislatura=57)
    "painel_fotos": """
        SELECT DISTINCT ON ((d->>'id')::bigint)
               (d->>'id')::bigint AS id_deputado, d->>'urlFoto' AS url_foto
        FROM bronze.api_deputados, jsonb_array_elements(resposta->'dados') d
        WHERE coalesce(d->>'urlFoto', '') <> ''
        ORDER BY (d->>'id')::bigint, (d->>'idLegislatura')::int DESC NULLS LAST
    """,
    "painel_atualizacao": """
        SELECT (SELECT max(data) FROM ouro.deputado_votacao) AS ultima_votacao,
               (SELECT max(_baixado_em) FROM bronze.votacoes) AS ultima_carga,
               (SELECT valor FROM ouro.parametros WHERE chave = 'versao_parametros') AS versao_parametros
    """,
}


def criar(engine: Engine) -> list[str]:
    with engine.begin() as con:
        for nome, sql in VISOES.items():
            con.execute(text(f"DROP VIEW IF EXISTS ouro.{nome}"))
            con.execute(text(f"CREATE VIEW ouro.{nome} AS {sql}"))
        con.execute(text("GRANT SELECT ON ALL TABLES IN SCHEMA ouro TO iag_leitor"))
    return list(VISOES)
