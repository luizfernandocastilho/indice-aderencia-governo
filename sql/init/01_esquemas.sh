#!/bin/bash
# Roda só na primeira subida do volume (docker-entrypoint-initdb.d).
# Cria os esquemas bronze, prata e ouro e o papel somente leitura do painel.
# Para reaplicar num banco já existente, use: make esquemas
set -euo pipefail

psql -v ON_ERROR_STOP=1 \
     --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" \
     -v senha_leitor="$IAG_LEITOR_SENHA" \
     -f /iag-sql/esquemas.sql
