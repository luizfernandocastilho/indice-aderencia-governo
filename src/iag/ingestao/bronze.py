"""Ingestão bronze: baixa os CSVs da Câmara e grava sem alteração no PostgreSQL.

Regras (T01):
- cada arquivo vai para bronze.<tabela>, com todas as colunas como texto e as
  colunas extras _ano_arquivo, _baixado_em e _sha256;
- o CSV original é guardado compactado em dados/brutos/ (fora do Git);
- carga idempotente: se o último hash carregado para (conjunto, ano) for o
  mesmo, não recarrega; se mudou, substitui as linhas daquele ano;
- toda tentativa fica em bronze._log_cargas;
- 3 tentativas com espera crescente em erro de rede; separador e encoding
  detectados e registrados.
"""

from __future__ import annotations

import csv
import gzip
import hashlib
import io
import logging
import re
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

import requests
from sqlalchemy import Engine, text

from iag.db import RAIZ

log = logging.getLogger(__name__)

URL_BASE = "https://dadosabertos.camara.leg.br/arquivos"
CONJUNTOS_ANUAIS = (
    "votacoes",
    "votacoesOrientacoes",
    "votacoesVotos",
    "votacoesObjetos",
    "votacoesProposicoes",
    "proposicoes",
    "proposicoesAutores",
)
CONJUNTOS_SEM_ANO = ("deputados",)
ANOS = (2023, 2024, 2025, 2026, 2027)
PASTA_BRUTOS = RAIZ / "dados" / "brutos"
TENTATIVAS = 3
ESPERA_INICIAL_S = 2.0


class ArquivoInexistente(Exception):
    """A Câmara respondeu 404: o arquivo ainda não existe (ex.: 2027)."""


@dataclass
class Formato:
    encoding: str
    separador: str
    tem_bom: bool


@dataclass
class ResultadoCarga:
    conjunto: str
    ano: int | None
    status: str  # carregado | substituido | sem_mudanca | inexistente
    linhas: int | None = None
    sha256: str | None = None


def nome_tabela(conjunto: str) -> str:
    """votacoesOrientacoes -> votacoes_orientacoes."""
    return re.sub(r"(?<!^)(?=[A-Z])", "_", conjunto).lower()


def url_arquivo(conjunto: str, ano: int | None) -> str:
    sufixo = f"-{ano}" if ano is not None else ""
    return f"{URL_BASE}/{conjunto}/csv/{conjunto}{sufixo}.csv"


def baixar(url: str, tentativas: int = TENTATIVAS, espera: float = ESPERA_INICIAL_S) -> bytes:
    """Baixa o arquivo inteiro, com tentativas e espera crescente (2, 4 s...).

    O servidor da Câmara costuma cortar a conexão no meio de arquivos grandes.
    Quando a conexão cai depois de trazer bytes, a próxima requisição retoma
    do ponto em que parou (cabeçalho Range) e não conta como tentativa perdida;
    só conta tentativa quando nenhum byte novo chega.
    """
    partes = bytearray()
    total: int | None = None
    falhas = 0
    ultimo_erro: Exception | None = None
    while falhas < tentativas:
        cabecalhos = {"Range": f"bytes={len(partes)}-"} if partes else {}
        antes = len(partes)
        try:
            with requests.get(url, headers=cabecalhos, stream=True, timeout=(15, 120)) as r:
                if r.status_code == 404:
                    raise ArquivoInexistente(url)
                r.raise_for_status()
                if partes and r.status_code != 206:
                    partes.clear()  # servidor ignorou o Range: recomeça
                if total is None and r.status_code == 200:
                    tamanho = r.headers.get("Content-Length")
                    total = int(tamanho) if tamanho else None
                for bloco in r.iter_content(64 * 1024):
                    partes.extend(bloco)
            if total is None or len(partes) == total:
                return bytes(partes)
            raise requests.ConnectionError(f"recebidos {len(partes)} de {total} bytes")
        except ArquivoInexistente:
            raise
        except requests.RequestException as erro:
            ultimo_erro = erro
            if len(partes) > antes:
                log.info("conexão caiu em %s após %d bytes; retomando", url, len(partes))
                continue
            falhas += 1
            log.warning("tentativa %d/%d falhou em %s: %s", falhas, tentativas, url, erro)
            if falhas < tentativas:
                time.sleep(espera * 2 ** (falhas - 1))
    raise RuntimeError(f"falha ao baixar {url} após {tentativas} tentativas") from ultimo_erro


def detectar_formato(conteudo: bytes) -> Formato:
    """Detecta encoding (UTF-8 com ou sem BOM, senão latin-1) e separador."""
    tem_bom = conteudo.startswith(b"\xef\xbb\xbf")
    try:
        conteudo.decode("utf-8")
        encoding = "utf-8"
    except UnicodeDecodeError:
        encoding = "latin-1"
    cabecalho = conteudo[: 64 * 1024].decode(encoding, errors="replace").lstrip("﻿")
    primeira = cabecalho.splitlines()[0] if cabecalho else ""
    contagens = {s: primeira.count(s) for s in (";", ",", "\t", "|")}
    separador = max(contagens, key=contagens.get)
    if contagens[separador] == 0:
        raise ValueError("não foi possível detectar o separador")
    return Formato(encoding=encoding, separador=separador, tem_bom=tem_bom)


def decodificar(conteudo: bytes, formato: Formato) -> str:
    texto = conteudo.decode(formato.encoding)
    return texto.lstrip("﻿")


def guardar_bruto(conjunto: str, ano: int | None, conteudo: bytes, sha: str, pasta: Path) -> Path:
    pasta.mkdir(parents=True, exist_ok=True)
    sufixo = f"-{ano}" if ano is not None else ""
    destino = pasta / f"{conjunto}{sufixo}-{sha[:12]}.csv.gz"
    if not destino.exists():
        with gzip.open(destino, "wb") as f:
            f.write(conteudo)
    return destino


def criar_log(con, esquema: str) -> None:
    con.execute(text(f"CREATE SCHEMA IF NOT EXISTS {esquema}"))
    con.execute(
        text(
            f"""
            CREATE TABLE IF NOT EXISTS {esquema}._log_cargas (
                id           bigserial PRIMARY KEY,
                conjunto     text NOT NULL,
                ano          integer,
                tabela       text NOT NULL,
                status       text NOT NULL,
                linhas       bigint,
                sha256       text,
                bytes        bigint,
                encoding     text,
                separador    text,
                tem_bom      boolean,
                colunas      text[],
                url          text NOT NULL,
                arquivo      text,
                baixado_em   timestamptz NOT NULL,
                registrado_em timestamptz NOT NULL DEFAULT now()
            )
            """
        )
    )


def ultimo_hash(con, esquema: str, conjunto: str, ano: int | None) -> str | None:
    return con.execute(
        text(
            f"""
            SELECT sha256 FROM {esquema}._log_cargas
            WHERE conjunto = :c AND ano IS NOT DISTINCT FROM :a
              AND status IN ('carregado', 'substituido')
            ORDER BY id DESC LIMIT 1
            """
        ),
        {"c": conjunto, "a": ano},
    ).scalar()


def _ident(nome: str) -> str:
    return '"' + nome.replace('"', '""') + '"'


def _garantir_tabela(con, esquema: str, tabela: str, colunas: list[str]) -> None:
    """Cria a tabela (tudo texto) ou acrescenta colunas novas que o arquivo trouxer."""
    defs = ", ".join(f"{_ident(c)} text" for c in colunas)
    con.execute(
        text(
            f"CREATE TABLE IF NOT EXISTS {esquema}.{tabela} ({defs}, "
            "_ano_arquivo integer, _baixado_em timestamptz, _sha256 text)"
        )
    )
    existentes = set(
        con.execute(
            text(
                "SELECT column_name FROM information_schema.columns "
                "WHERE table_schema = :e AND table_name = :t"
            ),
            {"e": esquema, "t": tabela},
        ).scalars()
    )
    for c in colunas:
        if c not in existentes:
            con.execute(text(f"ALTER TABLE {esquema}.{tabela} ADD COLUMN {_ident(c)} text"))


def carregar_conteudo(
    engine: Engine,
    conjunto: str,
    ano: int | None,
    conteudo: bytes,
    url: str,
    baixado_em: datetime,
    esquema: str = "bronze",
    pasta_brutos: Path = PASTA_BRUTOS,
) -> ResultadoCarga:
    """Grava um arquivo já baixado. Idempotente pelo hash SHA-256."""
    sha = hashlib.sha256(conteudo).hexdigest()
    tabela = nome_tabela(conjunto)
    formato = detectar_formato(conteudo)
    texto = decodificar(conteudo, formato)
    leitor = csv.reader(io.StringIO(texto), delimiter=formato.separador)
    colunas = next(leitor)
    if len(set(colunas)) != len(colunas):
        raise ValueError(f"{conjunto}-{ano}: colunas repetidas no cabeçalho")

    with engine.begin() as con:
        criar_log(con, esquema)
        anterior = ultimo_hash(con, esquema, conjunto, ano)
        base_log = {
            "c": conjunto, "a": ano, "t": tabela, "sha": sha, "b": len(conteudo),
            "enc": formato.encoding, "sep": formato.separador, "bom": formato.tem_bom,
            "cols": colunas, "u": url, "bx": baixado_em,
        }
        if anterior == sha:
            _registrar(con, esquema, {**base_log, "s": "sem_mudanca", "l": None, "arq": None})
            return ResultadoCarga(conjunto, ano, "sem_mudanca", None, sha)

        arquivo = guardar_bruto(conjunto, ano, conteudo, sha, pasta_brutos)
        _garantir_tabela(con, esquema, tabela, colunas)
        if anterior is not None:
            con.execute(
                text(f"DELETE FROM {esquema}.{tabela} WHERE _ano_arquivo IS NOT DISTINCT FROM :a"),
                {"a": ano},
            )

        lista = ", ".join(_ident(c) for c in colunas)
        raw = con.connection.dbapi_connection
        with raw.cursor() as cur:
            cur.execute("CREATE TEMP TABLE _carga (" + ", ".join(f"{_ident(c)} text" for c in colunas) + ") ON COMMIT DROP")
            copia = (
                f"COPY _carga ({lista}) FROM STDIN WITH (FORMAT csv, HEADER true, "
                f"DELIMITER '{formato.separador}', QUOTE '\"')"
            )
            with cur.copy(copia) as cp:
                corpo = texto.encode("utf-8")
                for i in range(0, len(corpo), 1 << 20):
                    cp.write(corpo[i : i + (1 << 20)])
            cur.execute(
                f"INSERT INTO {esquema}.{tabela} ({lista}, _ano_arquivo, _baixado_em, _sha256) "
                f"SELECT {lista}, %s, %s, %s FROM _carga",
                (ano, baixado_em, sha),
            )
            linhas = cur.rowcount

        status = "substituido" if anterior is not None else "carregado"
        _registrar(con, esquema, {**base_log, "s": status, "l": linhas, "arq": str(arquivo)})
    log.info("%s-%s: %s, %d linhas", conjunto, ano, status, linhas)
    return ResultadoCarga(conjunto, ano, status, linhas, sha)


def _registrar(con, esquema: str, p: dict) -> None:
    con.execute(
        text(
            f"""
            INSERT INTO {esquema}._log_cargas
              (conjunto, ano, tabela, status, linhas, sha256, bytes, encoding,
               separador, tem_bom, colunas, url, arquivo, baixado_em)
            VALUES (:c, :a, :t, :s, :l, :sha, :b, :enc, :sep, :bom, :cols, :u, :arq, :bx)
            """
        ),
        p,
    )


def registrar_inexistente(engine: Engine, conjunto: str, ano: int | None, url: str, esquema: str = "bronze") -> ResultadoCarga:
    with engine.begin() as con:
        criar_log(con, esquema)
        _registrar(
            con, esquema,
            {"c": conjunto, "a": ano, "t": nome_tabela(conjunto), "s": "inexistente", "l": None,
             "sha": None, "b": None, "enc": None, "sep": None, "bom": None, "cols": None,
             "u": url, "arq": None, "bx": datetime.now(timezone.utc)},
        )
    log.info("%s-%s: arquivo inexistente na fonte", conjunto, ano)
    return ResultadoCarga(conjunto, ano, "inexistente")


def ingerir(engine: Engine, conjunto: str, ano: int | None, esquema: str = "bronze") -> ResultadoCarga:
    url = url_arquivo(conjunto, ano)
    try:
        conteudo = baixar(url)
    except ArquivoInexistente:
        return registrar_inexistente(engine, conjunto, ano, url, esquema)
    return carregar_conteudo(engine, conjunto, ano, conteudo, url, datetime.now(timezone.utc), esquema)


def ingerir_tudo(engine: Engine, anos=ANOS, conjuntos=CONJUNTOS_ANUAIS) -> list[ResultadoCarga]:
    resultados = [ingerir(engine, c, a) for c in conjuntos for a in anos]
    resultados += [ingerir(engine, c, None) for c in CONJUNTOS_SEM_ANO]
    return resultados
