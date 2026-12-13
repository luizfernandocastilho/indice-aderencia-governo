"""make transform (parte ouro): ouro.parametros e ouro.deputado_votacao (T04)."""

import logging

from iag.db import motor
from iag.ouro import base, visoes

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

eng = motor()
print(base.construir(eng))
print("visões do painel:", visoes.criar(eng))
