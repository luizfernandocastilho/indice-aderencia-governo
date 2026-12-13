"""Camada ouro (T04): ouro.parametros e ouro.deputado_votacao.

ouro.deputado_votacao tem uma linha por deputado em exercício e votação elegível
(nominal, Plenário, orientação do Governo SIM ou NAO).

Quem entra em cada votação:
- todo deputado que votou nela (o voto registrado prevalece sobre o histórico);
- todo deputado em exercício no instante da votação (``dataHoraRegistro``), pelo
  prata.deputados_historico, que não votou: voto AUSENTE.

Codificação (decisões de método, ver instruções do projeto):
- concorda = 1 se o voto é igual à orientação, ou OBSTRUCAO com orientação NAO;
  0 se contrário, ABSTENCAO, ou OBSTRUCAO com orientação SIM; nulo para AUSENTE e ART17;
- entra_iag: votos SIM, NAO, ABSTENCAO e OBSTRUCAO;
- entra_presenca: tudo menos ART17 (AUSENTE conta 0 na presença);
- peso_disputa = 1 − |(Sim − Não) / (Sim + Não)| do placar da votação;
- peso_relevancia = 0,5 para requerimento procedimental (sempre); senão 2 para
  PEC, MPV, iniciativa do Executivo ou urgência presidencial pedida até a data;
  senão 1;
- peso_final = peso_disputa × peso_relevancia.
"""

from __future__ import annotations

import logging

from sqlalchemy import Engine, text

from iag import parametros as p

log = logging.getLogger(__name__)

# Expressões SQL dos pesos, usadas na carga e nos testes (mesmo código).
SQL_PESO_DISPUTA = (
    "CASE WHEN coalesce({sim}, 0) + coalesce({nao}, 0) > 0 "
    "THEN 1 - abs(({sim} - {nao})::numeric / ({sim} + {nao})) END"
)
SQL_PESO_RELEVANCIA = (
    "CASE WHEN {procedimental} THEN :peso_procedimental "
    "WHEN {tipo} = ANY(:tipos_alta) OR {executivo} OR ({urgencia} AND :urgencia_conta) THEN :peso_alta "
    "ELSE :peso_padrao END"
)


def params_pesos() -> dict:
    return {
        "peso_procedimental": p.PESO_RELEVANCIA_PROCEDIMENTAL,
        "peso_alta": p.PESO_RELEVANCIA_ALTA,
        "peso_padrao": p.PESO_RELEVANCIA_PADRAO,
        "tipos_alta": list(p.TIPOS_RELEVANCIA_ALTA),
        "urgencia_conta": p.URGENCIA_PRESIDENCIAL_RELEVANCIA_ALTA,
    }


SQL_BASE = """
DROP TABLE IF EXISTS ouro.deputado_votacao CASCADE;
CREATE TABLE ouro.deputado_votacao AS
WITH eleg AS (
    SELECT v.id_votacao, v.data, v.ano, b."dataHoraRegistro"::timestamp AS data_hora,
           o.orientacao AS orientacao_governo, v.placar_sim, v.placar_nao,
           v.tipo_materia, v.eh_requerimento, v.requerimento_procedimental,
           coalesce(pr.iniciativa_executivo, false) AS iniciativa_executivo,
           coalesce(u.urgencia_presidencial_pedida, false) AS urgencia_presidencial
    FROM prata.votacoes v
    JOIN prata.orientacao_governo o USING (id_votacao)
    JOIN bronze.votacoes b ON b.id = v.id_votacao
    LEFT JOIN prata.proposicoes pr ON pr.id_proposicao = v.id_proposicao
    LEFT JOIN prata.votacao_urgencia u USING (id_votacao)
    WHERE o.orientacao IN ('SIM', 'NAO')
),
votantes AS (
    SELECT e.id_votacao, w.id_deputado, w.voto, w.partido, w.uf
    FROM eleg e JOIN prata.votos w USING (id_votacao)
),
ausentes AS (
    SELECT e.id_votacao, h.id_deputado, 'AUSENTE'::text AS voto, h.partido, h.uf
    FROM eleg e
    JOIN prata.deputados_historico h
      ON h.em_exercicio AND e.data_hora >= h.inicio AND e.data_hora < h.fim
    WHERE NOT EXISTS (SELECT 1 FROM prata.votos w
                      WHERE w.id_votacao = e.id_votacao AND w.id_deputado = h.id_deputado)
),
linhas AS (SELECT * FROM votantes UNION ALL SELECT * FROM ausentes)
SELECT l.id_deputado, l.id_votacao, e.data, e.ano,
       CASE WHEN e.data < :inicio_mandato_novo THEN '2023-2026' ELSE '2027-2030' END AS mandato_presidencial,
       l.partido AS partido_epoca, l.uf,
       e.orientacao_governo, l.voto,
       CASE WHEN l.voto IN ('AUSENTE', 'ART17') THEN NULL
            WHEN l.voto = e.orientacao_governo THEN 1
            WHEN l.voto = 'OBSTRUCAO' AND e.orientacao_governo = 'NAO' THEN 1
            ELSE 0 END AS concorda,
       l.voto IN ('SIM', 'NAO', 'ABSTENCAO', 'OBSTRUCAO') AS entra_iag,
       l.voto <> 'ART17' AS entra_presenca,
       ({disputa})::numeric(6, 5) AS peso_disputa,
       ({relevancia})::numeric(4, 2) AS peso_relevancia,
       (({disputa}) * ({relevancia}))::numeric(7, 5) AS peso_final,
       e.tipo_materia, e.eh_requerimento, e.requerimento_procedimental,
       e.iniciativa_executivo, e.urgencia_presidencial
FROM linhas l JOIN eleg e USING (id_votacao);
ALTER TABLE ouro.deputado_votacao ADD PRIMARY KEY (id_deputado, id_votacao);
CREATE INDEX ON ouro.deputado_votacao (id_votacao);
CREATE INDEX ON ouro.deputado_votacao (ano)
""".replace(
    "{disputa}", SQL_PESO_DISPUTA.format(sim="e.placar_sim", nao="e.placar_nao")
).replace(
    "{relevancia}",
    SQL_PESO_RELEVANCIA.format(
        procedimental="(e.eh_requerimento AND e.requerimento_procedimental)",
        tipo="e.tipo_materia",
        executivo="e.iniciativa_executivo",
        urgencia="e.urgencia_presidencial",
    ),
)


def gravar_parametros(con) -> None:
    """Espelha src/iag/parametros.py em ouro.parametros (chave, valor, descrição, versão, data)."""
    linhas = [
        ("legislatura", p.LEGISLATURA, "Legislatura do IAG"),
        ("data_inicio", p.DATA_INICIO, "Início do período"),
        ("data_fim", p.DATA_FIM, "Fim do período"),
        ("inicio_novo_mandato_presidencial", p.INICIO_NOVO_MANDATO_PRESIDENCIAL, "Votações antes e depois não se somam"),
        ("bancada_governo", p.BANCADA_GOVERNO, "Bancada de referência"),
        ("bancada_checagem", p.BANCADA_CHECAGEM, "Bancada só para checagem"),
        ("peso_relevancia_alta", p.PESO_RELEVANCIA_ALTA, "PEC, MPV, iniciativa do Executivo, urgência presidencial"),
        ("peso_relevancia_procedimental", p.PESO_RELEVANCIA_PROCEDIMENTAL, "Requerimento procedimental (sempre)"),
        ("peso_relevancia_padrao", p.PESO_RELEVANCIA_PADRAO, "Demais votações"),
        ("tipos_relevancia_alta", ",".join(p.TIPOS_RELEVANCIA_ALTA), "Tipos com peso alto"),
        ("urgencia_presidencial_relevancia_alta", p.URGENCIA_PRESIDENCIAL_RELEVANCIA_ALTA, "Decisão de 11/12/2026"),
        ("amostra_minima_absoluta", p.AMOSTRA_MINIMA_ABSOLUTA, "Votações elegíveis mínimas"),
        ("amostra_minima_proporcao", p.AMOSTRA_MINIMA_PROPORCAO, "Ou esta fração das elegíveis"),
        ("mediana_so_amostra_suficiente", p.MEDIANA_SO_AMOSTRA_SUFICIENTE, "IAG relativo"),
        ("numero_faixas", p.NUMERO_FAIXAS, "Faixas por Jenks"),
        ("nomes_faixas", ",".join(p.NOMES_FAIXAS), "Da menor para o maior alinhamento"),
        ("cortes_faixas", "" if p.CORTES_FAIXAS is None else ",".join(map(str, p.CORTES_FAIXAS)), "Fixados na T06"),
        ("nivel_confianca", p.NIVEL_CONFIANCA, "Intervalos"),
        ("repeticoes_bootstrap", p.REPETICOES_BOOTSTRAP, "Bootstrap do IAG ponderado"),
        ("janela_movel_meses", p.JANELA_MOVEL_MESES, "Série móvel"),
        ("variacoes_aviso", ",".join(p.VARIACOES_AVISO), "Aviso se muda de faixa numa destas variações (T07)"),
        ("versao_parametros", p.VERSAO_PARAMETROS, "Versão do conjunto de parâmetros"),
    ]
    con.execute(text("DROP TABLE IF EXISTS ouro.parametros CASCADE"))
    con.execute(
        text(
            "CREATE TABLE ouro.parametros (chave text PRIMARY KEY, valor text NOT NULL, descricao text,"
            " versao text NOT NULL, data date NOT NULL)"
        )
    )
    con.execute(
        text("INSERT INTO ouro.parametros VALUES (:c, :v, :d, :ver, :dt)"),
        [
            {"c": c, "v": str(v), "d": d, "ver": p.VERSAO_PARAMETROS, "dt": p.DATA_PARAMETROS}
            for c, v, d in linhas
        ],
    )


def construir(engine: Engine) -> dict:
    params = {**params_pesos(), "inicio_mandato_novo": p.INICIO_NOVO_MANDATO_PRESIDENCIAL}
    with engine.begin() as con:
        gravar_parametros(con)
        for comando in SQL_BASE.split(";\n"):
            if comando.strip():
                con.execute(text(comando), {k: v for k, v in params.items() if f":{k}" in comando})
        con.execute(text("GRANT SELECT ON ALL TABLES IN SCHEMA ouro TO iag_leitor"))
        n = con.execute(text("SELECT count(*), count(DISTINCT id_votacao) FROM ouro.deputado_votacao")).one()
    log.info("ouro.deputado_votacao: %d linhas, %d votações", n[0], n[1])
    return {"linhas": n[0], "votacoes": n[1]}
