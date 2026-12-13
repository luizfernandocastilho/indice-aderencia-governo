"""make calc: IAG, presença, intervalos (T05)."""

import logging

from iag.calculo import iag
from iag.db import motor

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

print(iag.construir(motor()))
