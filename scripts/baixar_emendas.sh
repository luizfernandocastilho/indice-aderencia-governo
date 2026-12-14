#!/bin/bash
# Baixa os dados brutos do módulo de emendas para dados/brutos/emendas.
# Uso: scripts/baixar_emendas.sh [pasta]
set -euo pipefail
cd "$(dirname "$0")/.."
DESTINO="${1:-dados/brutos/emendas}"
mkdir -p "$DESTINO"/{cgu/extraido,transferegov,camara,senado}
TEMP="$(mktemp -d)"
trap 'rm -rf "$TEMP"' EXIT
baixar() { curl -fsSL --retry 4 --retry-delay 5 --max-time 1200 "$@"; }

echo "CGU: emendas parlamentares (arquivo único, todos os anos)"
baixar -o "$TEMP/emendas.zip" https://portaldatransparencia.gov.br/download-de-dados/emendas-parlamentares/UNICO
unzip -tq "$TEMP/emendas.zip"
mv "$TEMP/emendas.zip" "$DESTINO/cgu/emendas-parlamentares.zip"
unzip -oq "$DESTINO/cgu/emendas-parlamentares.zip" -d "$DESTINO/cgu/extraido"

echo "Transferegov: planos de ação das transferências especiais, 2023 a 2026"
API=https://api.transferegov.gestao.gov.br/transferenciasespeciais
PAGINA=1000
: > "$TEMP/planos.jsonl"
baixar -H 'Accept: application/json' -o "$DESTINO/transferegov/openapi.json" "$API/"
for ano in 2023 2024 2025 2026; do
  inicio=0
  while :; do
    baixar -o "$TEMP/pagina.json" \
      "$API/plano_acao_especial?ano_plano_acao=eq.$ano&order=id_plano_acao.asc&limit=$PAGINA&offset=$inicio"
    n=$(python3 -c '
import json, sys
linhas = json.load(open(sys.argv[1]))
with open(sys.argv[2], "a") as f:
    f.writelines(json.dumps(x, ensure_ascii=False) + "\n" for x in linhas)
print(len(linhas))' "$TEMP/pagina.json" "$TEMP/planos.jsonl")
    inicio=$((inicio + n))
    [ "$n" -lt "$PAGINA" ] && break
  done
  echo "  $ano: $inicio planos"
done
mv "$TEMP/planos.jsonl" "$DESTINO/transferegov/plano_acao_especial.jsonl"

echo "Câmara: deputados da 57ª legislatura e cadastro com nome civil"
baixar -H 'Accept: application/json' -o "$DESTINO/camara/deputados-leg57-p1.json" \
  "https://dadosabertos.camara.leg.br/api/v2/deputados?idLegislatura=57&itens=1000&pagina=1"
baixar -o "$DESTINO/camara/deputados.csv" https://dadosabertos.camara.leg.br/arquivos/deputados/csv/deputados.csv

echo "Senado: senadores das legislaturas 56 e 57"
for leg in 56 57; do
  baixar -H 'Accept: application/json' -o "$DESTINO/senado/senadores-leg$leg.json" \
    "https://legis.senado.leg.br/dadosabertos/senador/lista/legislatura/$leg"
done
echo "Pronto: $DESTINO"
