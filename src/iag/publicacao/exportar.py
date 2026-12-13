"""Exporta a base aberta do IAG em CSV, com dicionário de dados.

Arquivos (UTF-8, separador vírgula, decimal com ponto, datas ISO):

- ``iag_deputados.csv``: resultados por deputado e recorte (anos, legislatura e janelas móveis);
- ``iag_partidos.csv``: medianas por partido da época de cada voto;
- ``votacoes.csv``: as votações elegíveis, com proposição, placar, orientação e pesos;
- ``deputado_votacao.csv``: uma linha por deputado e votação elegível;
- ``dicionario_dados.md``: colunas, licença, fonte, versão e hash dos dados de origem.

Nenhum número é recalculado aqui: tudo sai das tabelas e visões do esquema ouro.
"""

from __future__ import annotations

import hashlib
import logging
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import pandas as pd
from sqlalchemy import Engine, text

from iag import parametros as p
from iag.db import RAIZ, motor

log = logging.getLogger(__name__)

VERSAO_BASE = "1.0"
# A rotina regrava a base a cada semana com dados novos. Ela vai para dados/publicacao/atual, com a versão
# "1.0+AAAAMMDD" (data da última votação), e nunca sobrescreve uma versão já lançada (como a 1.0 da release v1.0.0).
PASTA_PADRAO = RAIZ / "dados" / "publicacao" / "atual"
LICENCA = "Creative Commons Atribuição 4.0 Internacional (CC BY 4.0), https://creativecommons.org/licenses/by/4.0/deed.pt-br"
FONTE = "Câmara dos Deputados, Dados Abertos (https://dadosabertos.camara.leg.br)"


@dataclass(frozen=True)
class Coluna:
    nome: str
    tipo: str
    descricao: str


SQL_DEPUTADOS = """
SELECT pub.periodo, pub.tipo_periodo, pub.inicio, pub.fim,
       pub.id_deputado, pub.nome_parlamentar, pub.partido_atual, pub.uf,
       pub.n_elegiveis_periodo, pub.n_votacoes, i.n_presenca, i.n_ausencias,
       pub.amostra_suficiente,
       pub.iag_ponderado, pub.bootstrap_inf, pub.bootstrap_sup,
       pub.iag_simples, pub.wilson_inf, pub.wilson_sup,
       pub.presenca_posicao,
       i.mediana_camara, pub.iag_relativo, pub.faixa,
       CASE WHEN pub.periodo = 'legislatura' AND pub.amostra_suficiente
            THEN COALESCE(s.aviso_sensibilidade, false) END AS aviso_sensibilidade,
       pub.aviso AS aviso_amostra
FROM ouro.iag_publicacao pub
JOIN ouro.iag i USING (periodo, id_deputado)
LEFT JOIN ouro.validacao_sensibilidade s ON s.id_deputado = pub.id_deputado
ORDER BY CASE pub.tipo_periodo WHEN 'legislatura' THEN 0 WHEN 'ano' THEN 1 ELSE 2 END,
         pub.fim, pub.iag_ponderado DESC NULLS LAST, pub.nome_parlamentar
"""

SQL_PARTIDOS = """
SELECT periodo, partido_epoca, n_deputados,
       mediana_iag_ponderado, mediana_iag_simples, mediana_presenca
FROM ouro.iag_partido
ORDER BY periodo, mediana_iag_ponderado DESC NULLS LAST
"""

SQL_VOTACOES = """
SELECT DISTINCT ON (d.id_votacao)
       d.id_votacao, d.data, d.ano, d.mandato_presidencial,
       v.id_proposicao,
       COALESCE(pr.sigla_tipo || ' ' || pr.numero || '/' || pr.ano, v.sigla_proposicao) AS proposicao,
       d.tipo_materia,
       d.eh_requerimento, d.requerimento_procedimental, v.requerimento_subtipo,
       d.iniciativa_executivo, d.urgencia_presidencial,
       v.placar_sim, v.placar_nao, v.placar_outros,
       d.orientacao_governo, o.orientacao_original AS orientacao_governo_original,
       d.peso_disputa, d.peso_relevancia, d.peso_final,
       v.descricao
FROM ouro.deputado_votacao d
JOIN prata.votacoes v USING (id_votacao)
JOIN prata.orientacao_governo o USING (id_votacao)
LEFT JOIN prata.proposicoes pr ON pr.id_proposicao = v.id_proposicao
ORDER BY d.id_votacao
"""

SQL_DEPUTADO_VOTACAO = """
SELECT d.id_deputado, d.id_votacao, d.data, d.ano, d.mandato_presidencial,
       d.partido_epoca, d.uf, d.tipo_materia, d.orientacao_governo, d.voto,
       d.concorda, d.entra_iag, d.entra_presenca,
       d.peso_disputa, d.peso_relevancia, d.peso_final
FROM ouro.deputado_votacao d
ORDER BY d.data, d.id_votacao, d.id_deputado
"""

COLUNAS: dict[str, list[Coluna]] = {
    "iag_deputados.csv": [
        Coluna("periodo", "texto", "Recorte: `legislatura` (1/2/2023 a 31/12/2026), `ano:AAAA` ou `movel:AAAA-MM` (12 meses que terminam no mês indicado)."),
        Coluna("tipo_periodo", "texto", "`legislatura`, `ano` ou `movel`."),
        Coluna("inicio", "data", "Primeiro dia do recorte."),
        Coluna("fim", "data", "Último dia do recorte. Nenhum recorte passa de 31/12/2026: votações a partir de 1/1/2027 são de outro mandato presidencial."),
        Coluna("id_deputado", "inteiro", "Identificador do deputado na Câmara (o índice é do parlamentar, não do partido)."),
        Coluna("nome_parlamentar", "texto", "Nome parlamentar."),
        Coluna("partido_atual", "texto", "Partido do deputado no último voto registrado na base, igual em todos os recortes (os cálculos por partido usam o partido da época de cada voto)."),
        Coluna("uf", "texto", "UF do deputado no cadastro da Câmara."),
        Coluna("n_elegiveis_periodo", "inteiro", "Votações elegíveis no recorte (nominais do Plenário com orientação do governo Sim ou Não)."),
        Coluna("n_votacoes", "inteiro", "Votações elegíveis em que o deputado votou (Sim, Não, Abstenção ou Obstrução). Base do IAG."),
        Coluna("n_presenca", "inteiro", "Votações elegíveis em que o deputado estava em exercício (votou ou faltou), sem Art. 17. Base do índice de presença."),
        Coluna("n_ausencias", "inteiro", "Votações elegíveis em que o deputado estava em exercício e não votou."),
        Coluna("amostra_suficiente", "booleano", "Verdadeiro se `n_votacoes` ≥ 30 ou ≥ 25% de `n_elegiveis_periodo`. Se falso, as notas ficam vazias."),
        Coluna("iag_ponderado", "decimal 0–100", "Nota principal: concordância com o governo ponderada por disputa × relevância."),
        Coluna("bootstrap_inf", "decimal 0–100", "Limite inferior do intervalo de 95% do IAG ponderado (bootstrap percentil, 1.000 reamostragens). Só para anos e legislatura."),
        Coluna("bootstrap_sup", "decimal 0–100", "Limite superior do intervalo de 95% do IAG ponderado."),
        Coluna("iag_simples", "decimal 0–100", "Concordância com o governo com peso 1 em todas as votações."),
        Coluna("wilson_inf", "decimal 0–100", "Limite inferior do intervalo de Wilson 95% do IAG simples."),
        Coluna("wilson_sup", "decimal 0–100", "Limite superior do intervalo de Wilson 95% do IAG simples."),
        Coluna("presenca_posicao", "decimal 0–100", "Índice de presença na posição: como o IAG simples, mas a ausência em exercício conta 0."),
        Coluna("mediana_camara", "decimal 0–100", "Mediana do IAG ponderado da Câmara no recorte, só entre deputados com amostra suficiente."),
        Coluna("iag_relativo", "decimal", "IAG ponderado − mediana da Câmara no recorte."),
        Coluna("faixa", "texto", "Faixa de leitura pelo IAG ponderado: oposição (< 24,7), oposicionista moderado (24,7 a < 50,2), independente (50,2 a < 71,8), alinhado (71,8 a < 87,6), governista (≥ 87,6)."),
        Coluna("aviso_sensibilidade", "booleano", "Só na legislatura: verdadeiro se a faixa muda quando os requerimentos procedimentais são excluídos ou recebem relevância 1 (validação T07)."),
        Coluna("aviso_amostra", "texto", "`amostra insuficiente` quando a amostra mínima não é cumprida; vazio nos demais casos."),
    ],
    "iag_partidos.csv": [
        Coluna("periodo", "texto", "Recorte, como em `iag_deputados.csv`."),
        Coluna("partido_epoca", "texto", "Partido do deputado na data de cada voto."),
        Coluna("n_deputados", "inteiro", "Deputados que, votando por esse partido no recorte, cumprem a amostra mínima (30 votações ou 25%)."),
        Coluna("mediana_iag_ponderado", "decimal 0–100", "Mediana do IAG ponderado desses deputados, calculado só com os votos dados por esse partido."),
        Coluna("mediana_iag_simples", "decimal 0–100", "Mediana do IAG simples, mesma base."),
        Coluna("mediana_presenca", "decimal 0–100", "Mediana do índice de presença na posição, mesma base."),
    ],
    "votacoes.csv": [
        Coluna("id_votacao", "texto", "Identificador da votação na Câmara (`idVotacao`, formato NNNNNNN-NN)."),
        Coluna("data", "data", "Data da votação."),
        Coluna("ano", "inteiro", "Ano da votação."),
        Coluna("mandato_presidencial", "texto", "Mandato presidencial da votação (`2023-2026`). Mandatos diferentes nunca se somam."),
        Coluna("id_proposicao", "inteiro", "Proposição principal votada (matéria de fundo quando a votação é de requerimento)."),
        Coluna("proposicao", "texto", "Tipo, número e ano da proposição principal (ex.: PL 1234/2023)."),
        Coluna("tipo_materia", "texto", "PEC, MPV, PL, PLP, PDL, REQUERIMENTO ou OUTRO."),
        Coluna("eh_requerimento", "booleano", "Verdadeiro se o que se votou foi um requerimento, preferência, recurso, destaque ou inclusão, e não o texto da matéria."),
        Coluna("requerimento_procedimental", "booleano", "Requerimento de tramitação (recebe relevância 0,5)."),
        Coluna("requerimento_subtipo", "texto", "Tipo de requerimento identificado (URGENCIA, PREFERENCIA etc.; NAO_ESPECIFICADO quando a fonte não diz)."),
        Coluna("iniciativa_executivo", "booleano", "Proposição de autoria do Poder Executivo."),
        Coluna("urgencia_presidencial", "booleano", "Urgência pedida pelo Presidente da República (art. 64 da Constituição) em vigor até a data."),
        Coluna("placar_sim", "inteiro", "Votos Sim."),
        Coluna("placar_nao", "inteiro", "Votos Não."),
        Coluna("placar_outros", "inteiro", "Abstenção, Obstrução e Art. 17."),
        Coluna("orientacao_governo", "texto", "SIM ou NAO (Obstrução do governo é tratada como NAO)."),
        Coluna("orientacao_governo_original", "texto", "Orientação como publicada pela Câmara (Sim, Não, Obstrução)."),
        Coluna("peso_disputa", "decimal 0–1", "1 − |(Sim − Não)/(Sim + Não)|."),
        Coluna("peso_relevancia", "decimal", "2 (PEC, MPV, iniciativa do Executivo ou urgência presidencial), 0,5 (requerimento procedimental) ou 1."),
        Coluna("peso_final", "decimal 0–2", "peso_disputa × peso_relevancia."),
        Coluna("descricao", "texto", "Descrição da votação publicada pela Câmara."),
    ],
    "deputado_votacao.csv": [
        Coluna("id_deputado", "inteiro", "Identificador do deputado na Câmara."),
        Coluna("id_votacao", "texto", "Identificador da votação (liga com `votacoes.csv`)."),
        Coluna("data", "data", "Data da votação."),
        Coluna("ano", "inteiro", "Ano da votação."),
        Coluna("mandato_presidencial", "texto", "Mandato presidencial da votação."),
        Coluna("partido_epoca", "texto", "Partido do deputado na data da votação."),
        Coluna("uf", "texto", "UF do deputado na data da votação."),
        Coluna("tipo_materia", "texto", "Tipo de matéria, como em `votacoes.csv`."),
        Coluna("orientacao_governo", "texto", "SIM ou NAO."),
        Coluna("voto", "texto", "SIM, NAO, ABSTENCAO, OBSTRUCAO, ART17 ou AUSENTE (em exercício e sem voto registrado)."),
        Coluna("concorda", "inteiro 0/1", "1 se votou como o governo orientou (ou obstruiu quando o governo orientou Não); 0 se votou contra, se absteve ou obstruiu quando o governo orientou Sim; vazio para AUSENTE e ART17."),
        Coluna("entra_iag", "booleano", "A linha entra no IAG (SIM, NAO, ABSTENCAO, OBSTRUCAO)."),
        Coluna("entra_presenca", "booleano", "A linha entra no índice de presença (tudo menos ART17; AUSENTE vale 0)."),
        Coluna("peso_disputa", "decimal 0–1", "Peso de disputa da votação."),
        Coluna("peso_relevancia", "decimal", "Peso de relevância da votação."),
        Coluna("peso_final", "decimal 0–2", "Peso final da votação."),
    ],
}

SQL_POR_ARQUIVO = {
    "iag_deputados.csv": SQL_DEPUTADOS,
    "iag_partidos.csv": SQL_PARTIDOS,
    "votacoes.csv": SQL_VOTACOES,
    "deputado_votacao.csv": SQL_DEPUTADO_VOTACAO,
}


def _sha256(caminho: Path) -> str:
    h = hashlib.sha256()
    with caminho.open("rb") as f:
        for bloco in iter(lambda: f.read(1 << 20), b""):
            h.update(bloco)
    return h.hexdigest()


def cargas_origem(engine: Engine) -> pd.DataFrame:
    """Última carga de cada arquivo da Câmara, com o SHA-256 do arquivo baixado.

    Conta tanto a primeira carga (``carregado``) quanto as atualizações (``substituido``), que trocam o
    arquivo no bronze. Uma carga ``sem_mudanca`` tem o mesmo SHA-256 da última dessas, por isso basta esta.
    """
    with engine.connect() as con:
        return pd.read_sql(
            text(
                """SELECT DISTINCT ON (conjunto, ano) conjunto, ano, status, linhas, sha256, url, baixado_em
                   FROM bronze._log_cargas
                   WHERE status IN ('carregado', 'substituido') AND sha256 IS NOT NULL
                   ORDER BY conjunto, ano, id DESC"""
            ),
            con,
        )


def versao_da_base(dados_ate: date | None) -> str:
    """Versão de uma base regerada: ``1.0+AAAAMMDD``, pela data da última votação."""
    return f"{VERSAO_BASE}+{dados_ate:%Y%m%d}" if dados_ate else VERSAO_BASE


def hash_origem(cargas: pd.DataFrame) -> str:
    """Hash único dos dados de origem: SHA-256 da lista ordenada `conjunto;ano;sha256`."""
    linhas = sorted(f"{c};{'' if pd.isna(a) else int(a)};{s}" for c, a, s in zip(cargas["conjunto"], cargas["ano"], cargas["sha256"]))
    return hashlib.sha256("\n".join(linhas).encode()).hexdigest()


def _formatar(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    for col in df.select_dtypes("float").columns:
        df[col] = df[col].round(4)
    return df


def _dicionario(meta: dict, cargas: pd.DataFrame, arquivos: dict[str, dict]) -> str:
    l = [
        "# IAG · Base aberta · dicionário de dados",
        "",
        "Índice de Alinhamento ao Governo (IAG): com que frequência cada deputado federal votou como o Líder do Governo",
        "na Câmara orientou, nas votações nominais do Plenário da 57ª legislatura.",
        "",
        "| Item | Valor |",
        "|---|---|",
        f"| Versão da base | {meta['versao_base']} |",
        f"| Versão dos parâmetros do método | {meta['versao_parametros']} ({meta['data_parametros']}) |",
        f"| Data da geração | {meta['data_geracao']} |",
        f"| Votações até | {meta['dados_ate']} |",
        f"| Licença | {LICENCA} |",
        f"| Fonte | {FONTE} |",
        f"| Hash dos dados de origem (SHA-256) | `{meta['hash_origem']}` |",
        "",
        "**Como citar.** Índice de Alinhamento ao Governo (IAG): deputados federais, 57ª legislatura. "
        f"Versão {meta['versao_base']}, {meta['data_geracao']}. Dados: Câmara dos Deputados, Dados Abertos. Licença CC BY 4.0.",
        "",
        "**Formato.** CSV em UTF-8 (sem BOM), separador vírgula, aspas duplas quando necessário, decimal com ponto,",
        "datas no formato AAAA-MM-DD, booleanos `True`/`False`, célula vazia para valor ausente. Notas de 0 a 100.",
        "Deputados com amostra insuficiente aparecem com as notas vazias e `aviso_amostra = amostra insuficiente`.",
        "",
        "## Arquivos",
        "",
        "| Arquivo | Linhas | SHA-256 |",
        "|---|---:|---|",
    ]
    for nome, info in arquivos.items():
        l.append(f"| `{nome}` | {info['linhas']:,} | `{info['sha256']}` |".replace(",", "."))
    for nome, cols in COLUNAS.items():
        l += ["", f"## `{nome}`", "", "| Coluna | Tipo | Descrição |", "|---|---|---|"]
        l += [f"| `{c.nome}` | {c.tipo} | {c.descricao} |" for c in cols]
    l += [
        "",
        "## Dados de origem",
        "",
        "Arquivos anuais da Câmara usados na carga, com o SHA-256 do arquivo baixado. O hash dos dados de origem",
        "acima é o SHA-256 da lista ordenada `conjunto;ano;sha256` destas linhas. Deputados, histórico, líderes e",
        "autores de proposições anteriores a 2023 vêm da API (`/api/v2`), que não tem arquivo com hash.",
        "",
        "| Conjunto | Ano | Linhas | SHA-256 | Baixado em (UTC) |",
        "|---|---|---:|---|---|",
    ]
    for r in cargas.itertuples():
        ano = "" if pd.isna(r.ano) else int(r.ano)
        l.append(f"| {r.conjunto} | {ano} | {int(r.linhas):,} | `{r.sha256}` | {pd.Timestamp(r.baixado_em):%Y-%m-%d %H:%M} |".replace(",", "."))
    l += ["", "Nota metodológica completa: ver o link publicado com a base.", ""]
    return "\n".join(l)


def exportar(destino: Path = PASTA_PADRAO, engine: Engine | None = None, versao: str | None = None) -> dict:
    """Gera os CSVs e o dicionário em ``destino``; devolve contagens e hashes.

    Sem ``versao``, usa ``versao_da_base`` (``1.0+AAAAMMDD``), para que duas bases diferentes nunca
    tenham o mesmo número de versão.
    """
    engine = engine or motor()
    destino.mkdir(parents=True, exist_ok=True)
    arquivos: dict[str, dict] = {}
    with engine.connect() as con:
        for nome, sql in SQL_POR_ARQUIVO.items():
            df = _formatar(pd.read_sql(text(sql), con))
            esperadas = [c.nome for c in COLUNAS[nome]]
            if list(df.columns) != esperadas:
                raise RuntimeError(f"{nome}: colunas {list(df.columns)} diferentes do dicionário {esperadas}")
            caminho = destino / nome
            df.to_csv(caminho, index=False, encoding="utf-8", lineterminator="\n")
            arquivos[nome] = {"linhas": len(df), "sha256": _sha256(caminho)}
            log.info("%s: %d linhas", nome, len(df))
        dados_ate = con.execute(text("SELECT max(data) FROM ouro.deputado_votacao")).scalar()
    cargas = cargas_origem(engine)
    meta = {
        "versao_base": versao or versao_da_base(dados_ate),
        "versao_parametros": p.VERSAO_PARAMETROS,
        "data_parametros": p.DATA_PARAMETROS.isoformat(),
        "data_geracao": date.today().isoformat(),
        "dados_ate": dados_ate.isoformat() if dados_ate else "",
        "hash_origem": hash_origem(cargas),
    }
    (destino / "dicionario_dados.md").write_text(_dicionario(meta, cargas, arquivos), encoding="utf-8")
    return {"pasta": str(destino), **meta, "arquivos": arquivos}
