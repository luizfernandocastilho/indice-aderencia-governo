SHELL := /bin/bash
UV ?= uv
COMPOSE := docker compose
# O macOS marca os .pth da .venv como ocultos e o Python 3.12 os ignora;
# por isso o pacote é achado via PYTHONPATH.
export PYTHONPATH := $(CURDIR)/src

.PHONY: setup env banco esperar-banco esquemas ingest transform calc faixas validate app painel-estatico pages publicar conferir rotina congelar emendas test parar

## setup: cria o .env (se faltar), instala Python 3.12 e dependências e sobe o banco
setup: env
	$(UV) sync --python 3.12
	$(MAKE) banco

## env: gera .env a partir de .env.exemplo com senhas aleatórias
env:
	@if [ ! -f .env ]; then \
		s1=$$(openssl rand -hex 16); s2=$$(openssl rand -hex 16); \
		sed -e "s/troque-esta-senha-tambem/$$s2/g" -e "s/troque-esta-senha/$$s1/g" .env.exemplo > .env; \
		echo ".env criado com senhas aleatórias"; \
	fi

## banco: sobe o PostgreSQL 16 e espera ficar saudável
banco:
	$(COMPOSE) up -d db
	$(MAKE) esperar-banco

esperar-banco:
	@for i in $$(seq 1 60); do \
		s=$$(docker inspect -f '{{.State.Health.Status}}' iag-postgres 2>/dev/null); \
		[ "$$s" = healthy ] && echo "banco pronto" && exit 0; sleep 2; \
	done; echo "banco não ficou pronto"; exit 1

## esquemas: reaplica esquemas e papel de leitura num banco já existente
esquemas:
	set -a; source .env; set +a; \
	$(COMPOSE) exec -T db psql -v ON_ERROR_STOP=1 -U $$POSTGRES_USER -d $$POSTGRES_DB \
		-v senha_leitor="$$IAG_LEITOR_SENHA" -f /iag-sql/esquemas.sql

ingest:
	$(UV) run python -m iag.ingestao

transform:
	$(UV) run python -m iag.prata
	$(UV) run python -m iag.ouro

calc:
	$(UV) run python -m iag.calculo

faixas:  ## reproduz a análise da T06 (não muda os cortes)
	$(UV) run python -m iag.calculo.faixas

validate:
	$(UV) run python -m iag.validacao

app:  ## painel em http://localhost:8501
	$(UV) run streamlit run src/iag/painel/app.py

painel-estatico:  ## gera dados/publicacao/painel (index.html + dados.json)
	$(UV) run python -m iag.painel.estatico

pages:  ## envia dados/publicacao/painel ao GitHub Pages (branch gh-pages, com CNAME)
	$(UV) run python -m iag.painel.pages

publicar:  ## gera a base aberta em dados/publicacao/atual (CSVs + dicionário, versão 1.0+AAAAMMDD)
	$(UV) run python -m iag.publicacao

rotina:  ## atualização semanal: baixa, recalcula se mudou, testa, publica e registra em dados/rotina
	./scripts/rotina.sh

congelar:  ## carga final e versão congelada em dados/publicacao/final (a partir de 1/2/2027)
	./scripts/rotina.sh --congelar

conferir:  ## confere 5 deputados sorteados entre base aberta, painel e recálculo
	$(UV) run python -m iag.publicacao.conferencia

emendas:  ## módulo de emendas (dados brutos: scripts/baixar_emendas.sh); saídas em dados/emendas
	$(UV) run python -m iag.emendas

## test: roda os testes (os marcados "banco" precisam do PostgreSQL de pé)
test:
	$(UV) run pytest -q

parar:
	$(COMPOSE) stop db
