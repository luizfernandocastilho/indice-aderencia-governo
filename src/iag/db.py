"""Conexão com o PostgreSQL do IAG, lida de IAG_DB_URL no .env."""

import os
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import Engine, create_engine

RAIZ = Path(__file__).resolve().parents[2]


def url_banco() -> str:
    """Devolve IAG_DB_URL, lendo o .env da raiz do repositório se preciso."""
    load_dotenv(RAIZ / ".env")
    url = os.environ.get("IAG_DB_URL")
    if not url:
        raise RuntimeError(
            "IAG_DB_URL não definida. Copie .env.exemplo para .env e preencha."
        )
    return url


def url_leitor() -> str:
    """Devolve IAG_DB_URL_LEITOR (usuário só de leitura, usado pelo painel)."""
    load_dotenv(RAIZ / ".env")
    url = os.environ.get("IAG_DB_URL_LEITOR")
    if not url:
        raise RuntimeError("IAG_DB_URL_LEITOR não definida no .env.")
    return url


def motor(url: str | None = None) -> Engine:
    """Cria o Engine do SQLAlchemy (driver psycopg 3)."""
    return create_engine(url or url_banco(), pool_pre_ping=True)
