"""make transform (parte prata): votações (T02) e dimensões (T03)."""

import logging

from iag.db import motor
from iag.prata import dimensoes, votacoes

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

engine = motor()
print(votacoes.construir(engine))
print(dimensoes.construir(engine))
