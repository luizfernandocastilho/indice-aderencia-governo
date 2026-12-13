"""Testes da ingestão bronze (T01).

Os CSVs aqui são EXEMPLOS FICTÍCIOS, só para testar o mecanismo; não são dados
da Câmara. Os testes de banco usam um esquema descartável, nunca o bronze.
"""

from datetime import datetime, timezone

import pytest
from sqlalchemy import text

from iag.db import motor
from iag.ingestao import bronze as b

ESQUEMA = "teste_bronze"
CSV_FICTICIO = '﻿"idVotacao";"siglaBancada";"orientacao"\n"1-1";"Governo";"Sim"\n"1-1";"Fdr X";"Não"\n'.encode()
CSV_FICTICIO_V2 = CSV_FICTICIO + '"2-1";"Governo";"Obstrução"\n'.encode()


def test_nome_tabela_e_url():
    assert b.nome_tabela("votacoesOrientacoes") == "votacoes_orientacoes"
    assert b.nome_tabela("deputados") == "deputados"
    assert b.url_arquivo("votacoes", 2024).endswith("/votacoes/csv/votacoes-2024.csv")
    assert b.url_arquivo("deputados", None).endswith("/deputados/csv/deputados.csv")


def test_detectar_formato():
    f = b.detectar_formato(CSV_FICTICIO)
    assert (f.encoding, f.separador, f.tem_bom) == ("utf-8", ";", True)
    f2 = b.detectar_formato("a,b\nç,1\n".encode("latin-1"))
    assert (f2.encoding, f2.separador, f2.tem_bom) == ("latin-1", ",", False)


def test_baixar_tenta_tres_vezes(monkeypatch):
    chamadas = []

    def falha(*a, **k):
        chamadas.append(1)
        raise b.requests.ConnectionError("sem rede")

    monkeypatch.setattr(b.requests, "get", falha)
    monkeypatch.setattr(b.time, "sleep", lambda s: None)
    with pytest.raises(RuntimeError):
        b.baixar("http://exemplo.invalido/x.csv")
    assert len(chamadas) == 3


@pytest.fixture
def engine():
    e = motor()
    with e.begin() as con:
        con.execute(text(f"DROP SCHEMA IF EXISTS {ESQUEMA} CASCADE"))
    yield e
    with e.begin() as con:
        con.execute(text(f"DROP SCHEMA IF EXISTS {ESQUEMA} CASCADE"))


def _carregar(engine, conteudo, tmp_path):
    return b.carregar_conteudo(
        engine, "votacoesOrientacoes", 2024, conteudo, "http://exemplo/x.csv",
        datetime(2026, 12, 11, tzinfo=timezone.utc), esquema=ESQUEMA, pasta_brutos=tmp_path,
    )


@pytest.mark.banco
def test_carga_idempotente_e_log(engine, tmp_path):
    r1 = _carregar(engine, CSV_FICTICIO, tmp_path)
    r2 = _carregar(engine, CSV_FICTICIO, tmp_path)
    assert (r1.status, r1.linhas) == ("carregado", 2)
    assert r2.status == "sem_mudanca"
    assert len(list(tmp_path.glob("*.csv.gz"))) == 1

    with engine.connect() as con:
        linhas = con.execute(text(f"SELECT * FROM {ESQUEMA}.votacoes_orientacoes ORDER BY 2")).mappings().all()
        log = con.execute(text(f"SELECT * FROM {ESQUEMA}._log_cargas ORDER BY id")).mappings().all()
    assert len(linhas) == 2
    assert linhas[1]["siglaBancada"] == "Governo" and linhas[1]["orientacao"] == "Sim"
    assert linhas[0]["_ano_arquivo"] == 2024 and linhas[0]["_sha256"] == r1.sha256
    assert [l["status"] for l in log] == ["carregado", "sem_mudanca"]
    assert log[0]["linhas"] == 2 and log[0]["separador"] == ";" and log[0]["tem_bom"]
    assert log[0]["colunas"] == ["idVotacao", "siglaBancada", "orientacao"]


@pytest.mark.banco
def test_hash_novo_substitui_o_ano(engine, tmp_path):
    _carregar(engine, CSV_FICTICIO, tmp_path)
    r = _carregar(engine, CSV_FICTICIO_V2, tmp_path)
    assert (r.status, r.linhas) == ("substituido", 3)
    with engine.connect() as con:
        n = con.execute(text(f"SELECT count(*) FROM {ESQUEMA}.votacoes_orientacoes")).scalar()
    assert n == 3


@pytest.mark.banco
def test_arquivo_inexistente_fica_no_log(engine):
    b.registrar_inexistente(engine, "votacoes", 2027, "http://exemplo/votacoes-2027.csv", esquema=ESQUEMA)
    with engine.connect() as con:
        s = con.execute(text(f"SELECT status FROM {ESQUEMA}._log_cargas")).scalar()
    assert s == "inexistente"


class _RespostaFalsa:
    """Resposta HTTP fictícia que entrega parte dos bytes e depois cai."""

    def __init__(self, status, corpo, total=None, cai=False):
        self.status_code, self._corpo, self._cai = status, corpo, cai
        self.headers = {"Content-Length": str(total)} if total else {}

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def raise_for_status(self):
        pass

    def iter_content(self, n):
        yield self._corpo
        if self._cai:
            raise b.requests.ConnectionError("conexão cortada")


def test_baixar_retoma_com_range(monkeypatch):
    pedidos = []
    respostas = [_RespostaFalsa(200, b"abc", total=6, cai=True), _RespostaFalsa(206, b"def")]

    def get(url, headers=None, **k):
        pedidos.append(headers or {})
        return respostas.pop(0)

    monkeypatch.setattr(b.requests, "get", get)
    assert b.baixar("http://exemplo/x.csv") == b"abcdef"
    assert pedidos == [{}, {"Range": "bytes=3-"}]
