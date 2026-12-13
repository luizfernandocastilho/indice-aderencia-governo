"""make ingest: baixa todos os conjuntos da Câmara para o esquema bronze."""

import logging

from iag.db import motor
from iag.ingestao.bronze import ingerir_tudo

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

resultados = ingerir_tudo(motor())
for r in resultados:
    linhas = "" if r.linhas is None else f"{r.linhas:>10,}".replace(",", ".")
    print(f"{r.conjunto:22} {str(r.ano or '-'):5} {r.status:12} {linhas}")
