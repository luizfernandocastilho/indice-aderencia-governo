"""Gera a base aberta: ``python -m iag.publicacao [pasta]``."""

import logging
import sys
from pathlib import Path

from iag.publicacao.exportar import PASTA_PADRAO, exportar

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
destino = Path(sys.argv[1]) if len(sys.argv) > 1 else PASTA_PADRAO
print(exportar(destino))
