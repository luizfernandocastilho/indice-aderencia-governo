"""make rotina: ``python -m iag.rotina [--forcar] [--congelar]``.

Sai com código 1 se a execução falhar (o registro fica em dados/rotina/).
"""

import logging
import sys

from iag.rotina.executar import rodar

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
args = set(sys.argv[1:])
e = rodar(forcar="--forcar" in args, congelar=True if "--congelar" in args else None)
print(f"situação: {e.status}")
if e.mensagem:
    print(e.mensagem)
if e.depois:
    print("contagens:", e.depois)
    print("mudaram de faixa:", len(e.mudancas_faixa))
sys.exit(1 if e.status == "falha" else 0)
