#!/bin/bash
# Rotina semanal do IAG (T10). Garante o Docker e o banco de pé e roda python -m iag.rotina.
# Uso: scripts/rotina.sh [--forcar] [--congelar]
set -uo pipefail
cd "$(dirname "$0")/.."
mkdir -p dados/rotina
LOG="dados/rotina/rotina.log"
exec > >(tee -a "$LOG") 2>&1
echo "=== $(date '+%Y-%m-%d %H:%M:%S %Z') início"

if ! docker info >/dev/null 2>&1; then
  echo "Docker parado: abrindo o Docker Desktop"
  open -ga Docker 2>/dev/null || true
  for i in $(seq 1 60); do docker info >/dev/null 2>&1 && break; sleep 5; done
fi
if ! docker info >/dev/null 2>&1 || ! make -s banco; then
  msg="Docker ou PostgreSQL indisponível; a rotina não rodou."
  echo "$msg"
  printf '{"inicio": "%s", "status": "falha", "etapa": "banco", "mensagem": "%s"}\n' "$(date -Iseconds)" "$msg" >> dados/rotina/execucoes.jsonl
  osascript -e "display notification \"$msg\" with title \"IAG: a rotina falhou\"" >/dev/null 2>&1 || true
  exit 1
fi

PYTHONPATH="$PWD/src" uv run python -m iag.rotina "$@"
status=$?
echo "=== $(date '+%Y-%m-%d %H:%M:%S %Z') fim (código $status)"
exit $status
