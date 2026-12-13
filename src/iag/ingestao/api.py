"""Coleta na API de Dados Abertos da Câmara para a bronze (T03).

Cada resposta é guardada como veio (JSONB) em bronze.api_<recurso>, com a chave
consultada e a data. No máximo 5 requisições por segundo (limite global entre
as threads), 5 tentativas com espera crescente (2, 4, 8 e 16 s). Uma chave já coletada não é
pedida de novo, a não ser com ``atualizar=True``.
"""

from __future__ import annotations

import json
import logging
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

import requests
from sqlalchemy import Engine, text

log = logging.getLogger(__name__)

URL_API = "https://dadosabertos.camara.leg.br/api/v2"
REQ_POR_SEGUNDO = 5
TENTATIVAS = 5  # a API derruba conexões com frequência; mais tentativas que nos CSVs


class Limitador:
    """Garante no máximo ``taxa`` requisições por segundo entre todas as threads."""

    def __init__(self, taxa: float = REQ_POR_SEGUNDO):
        self.intervalo = 1.0 / taxa
        self.proximo = 0.0
        self.trava = threading.Lock()

    def esperar(self) -> None:
        with self.trava:
            agora = time.monotonic()
            espera = self.proximo - agora
            self.proximo = max(agora, self.proximo) + self.intervalo
        if espera > 0:
            time.sleep(espera)


_limitador = Limitador()
_sessao = threading.local()


def _get(caminho: str, params: dict | None = None) -> dict | None:
    """GET com tentativas. Devolve o JSON, ou None em 404."""
    if not hasattr(_sessao, "s"):
        _sessao.s = requests.Session()
        _sessao.s.headers["Accept"] = "application/json"
    url = f"{URL_API}/{caminho}"
    ultimo: Exception | None = None
    for i in range(1, TENTATIVAS + 1):
        _limitador.esperar()
        try:
            r = _sessao.s.get(url, params=params, timeout=(15, 60))
            if r.status_code == 404:
                return None
            if r.status_code == 429 or r.status_code >= 500:
                raise requests.HTTPError(f"HTTP {r.status_code}")
            r.raise_for_status()
            return r.json()
        except (requests.RequestException, ValueError) as erro:
            ultimo = erro
            log.warning("tentativa %d/%d falhou em %s %s: %s", i, TENTATIVAS, url, params, erro)
            if i < TENTATIVAS:
                time.sleep(2.0 * 2 ** (i - 1))
    raise RuntimeError(f"falha na API: {url} {params}") from ultimo


def _criar_tabela(con, tabela: str) -> None:
    con.execute(
        text(
            f"""CREATE TABLE IF NOT EXISTS bronze.{tabela} (
                chave       text PRIMARY KEY,
                url         text NOT NULL,
                encontrado  boolean NOT NULL,
                resposta    jsonb,
                baixado_em  timestamptz NOT NULL
            )"""
        )
    )


def _todas_as_paginas(caminho: str, params: dict) -> list:
    dados: list = []
    pagina = 1
    while True:
        r = _get(caminho, {**params, "pagina": pagina, "itens": 100})
        if r is None:
            break
        dados.extend(r["dados"])
        if not any(l["rel"] == "next" for l in r.get("links", [])):
            break
        pagina += 1
    return dados


def coletar(
    engine: Engine,
    tabela: str,
    chaves: list[str],
    caminho: str,
    paginado: bool = False,
    params: dict | None = None,
    atualizar: bool = False,
    threads: int = 3,
) -> int:
    """Coleta ``caminho.format(chave=...)`` para cada chave e grava em bronze.<tabela>.

    Respostas paginadas são juntadas numa lista só (campo ``dados``).
    Devolve o número de chaves coletadas nesta chamada.
    """
    with engine.begin() as con:
        _criar_tabela(con, tabela)
        feitas = set() if atualizar else set(
            con.execute(text(f"SELECT chave FROM bronze.{tabela}")).scalars()
        )
    pendentes = [c for c in dict.fromkeys(chaves) if c not in feitas]
    log.info("bronze.%s: %d chaves pendentes de %d", tabela, len(pendentes), len(chaves))

    def uma(chave: str):
        cam = caminho.format(chave=chave)
        if paginado:
            dados = _todas_as_paginas(cam, params or {})
            resp = {"dados": dados}
            achou = True
        else:
            resp = _get(cam, params)
            achou = resp is not None
        return chave, f"{URL_API}/{cam}", achou, resp

    feitos = 0
    with ThreadPoolExecutor(max_workers=threads) as pool:
        for chave, url, achou, resp in pool.map(uma, pendentes):
            with engine.begin() as con:
                con.execute(
                    text(
                        f"""INSERT INTO bronze.{tabela} (chave, url, encontrado, resposta, baixado_em)
                            VALUES (:c, :u, :e, CAST(:r AS jsonb), :b)
                            ON CONFLICT (chave) DO UPDATE SET url = EXCLUDED.url,
                              encontrado = EXCLUDED.encontrado, resposta = EXCLUDED.resposta,
                              baixado_em = EXCLUDED.baixado_em"""
                    ),
                    {"c": chave, "u": url, "e": achou, "r": json.dumps(resp, ensure_ascii=False),
                     "b": datetime.now(timezone.utc)},
                )
            feitos += 1
            if feitos % 100 == 0:
                log.info("bronze.%s: %d/%d", tabela, feitos, len(pendentes))
    return feitos


def coletar_t03(engine: Engine, atualizar: bool = False) -> dict:
    """Tudo o que a T03 precisa da API."""
    res = {}
    res["api_deputados"] = coletar(
        engine, "api_deputados", ["57"], "deputados", paginado=True,
        params={"idLegislatura": 57}, atualizar=atualizar,
    )
    res["api_lideres"] = coletar(
        engine, "api_lideres", ["57"], "legislaturas/{chave}/lideres", paginado=True, atualizar=atualizar,
    )
    with engine.connect() as con:
        ids_api = con.execute(
            text("SELECT DISTINCT d->>'id' FROM bronze.api_deputados, jsonb_array_elements(resposta->'dados') d")
        ).scalars().all()
        ids_votos = con.execute(text("SELECT DISTINCT deputado_id FROM bronze.votacoes_votos")).scalars().all()
        props = con.execute(
            text(
                """SELECT DISTINCT p.proposicao_id FROM bronze.votacoes_proposicoes p
                   JOIN prata.votacoes v ON v.id_votacao = p."idVotacao" """
            )
        ).scalars().all()
    deputados = sorted(set(ids_api) | set(ids_votos), key=int)
    res["api_deputados_historico"] = coletar(
        engine, "api_deputados_historico", deputados, "deputados/{chave}/historico", atualizar=atualizar,
    )
    props = sorted(props, key=int)
    res["api_proposicoes"] = coletar(engine, "api_proposicoes", props, "proposicoes/{chave}", atualizar=atualizar)
    res["api_proposicoes_autores"] = coletar(
        engine, "api_proposicoes_autores", props, "proposicoes/{chave}/autores", atualizar=atualizar
    )
    res["api_proposicoes_tramitacoes"] = coletar(
        engine, "api_proposicoes_tramitacoes", props, "proposicoes/{chave}/tramitacoes", atualizar=atualizar
    )
    return res


if __name__ == "__main__":
    from iag.db import motor

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    print(coletar_t03(motor()))
