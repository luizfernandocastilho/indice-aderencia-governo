# indice-aderencia-governo

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25155487.svg)](https://doi.org/10.5281/zenodo.25155487)

**IAG (Índice de Alinhamento ao Governo)**: mede, de 0 a 100, com que frequência cada deputado federal votou como o Líder do Governo na Câmara orientou, nas votações nominais do Plenário da 57ª legislatura (1/2/2023 a 31/1/2027). Usa só dados abertos da Câmara (https://dadosabertos.camara.leg.br).

## Em resumo

- **Referência do governo:** a orientação da bancada "Governo" (Líder do Governo na Câmara).
- **Votações que entram:** nominais do Plenário em que o governo orientou Sim ou Não (obstrução do governo conta como Não).
- **Nota principal:** IAG ponderado pela disputa do placar e pela relevância da matéria. Saem ao lado o IAG simples e o índice de presença na posição.
- **Leitura:** cinco faixas fixas durante a legislatura (governista, alinhado, independente, oposicionista moderado, oposição), sempre com o intervalo de confiança.
- **Amostra mínima:** 30 votações elegíveis ou 25% delas; abaixo disso o deputado aparece como "amostra insuficiente".

O método completo está na nota metodológica 1.0. Os relatórios de cada etapa ficam em [`relatorios/`](relatorios/).

## Dados abertos

A base gerada (um CSV por deputado e votação, agregados por deputado e por partido, lista de votações e dicionário de dados) sai com `make publicar` (e com a rotina semanal) em `dados/publicacao/atual`, com a versão `1.0+AAAAMMDD` (data da última votação). Os CSVs não ficam no Git: as versões fechadas, como a 1.0, são distribuídas como anexos das versões (Releases) do repositório. Cada versão traz a data de corte e o hash SHA-256 dos arquivos de origem da Câmara.

## Licença e citação

- Código: [MIT](LICENSE).
- Base de dados, relatórios e nota metodológica: [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/deed.pt-br).
- Fonte dos dados: Câmara dos Deputados, Dados Abertos.

Para citar, use o arquivo [`CITATION.cff`](CITATION.cff) (o GitHub mostra o botão "Cite this repository"):

> CASTILHO, Luiz Fernando. *IAG: Índice de Alinhamento ao Governo na Câmara dos Deputados (57ª legislatura)*. Versão 1.0.1. Zenodo, 2026. DOI: [10.5281/zenodo.25160138](https://doi.org/10.5281/zenodo.25160138).

O DOI geral [10.5281/zenodo.25155487](https://doi.org/10.5281/zenodo.25155487) aponta sempre para a versão mais recente; a versão 1.0.0, com o nome antigo (Índice de Aderência ao Governo), tem o DOI [10.5281/zenodo.25155488](https://doi.org/10.5281/zenodo.25155488). O DOI cobre o código. A base 1.0 (votações até 10/12/2026) está nos anexos da [release v1.0.0](https://github.com/luizfernandocastilho/indice-aderencia-governo/releases/tag/v1.0.0), com `SHA256SUMS.txt` para conferência.

## Requisitos

- Docker Desktop (PostgreSQL 16 roda em contêiner)
- Git
- [uv](https://docs.astral.sh/uv/) (instala e gerencia o Python 3.12)
- `make` e `openssl` (já vêm no macOS)

## Como rodar

```bash
make setup   # cria .env com senhas aleatórias, instala Python 3.12 e dependências, sobe o banco
make test    # roda os testes (inclui checagem do banco)
```

O banco fica em `127.0.0.1:5440` (porta configurável em `IAG_DB_PORTA`), no contêiner `iag-postgres`, com volume persistente `iag_pgdata`. Na primeira subida ele cria os esquemas `bronze`, `prata` e `ouro` e o papel somente leitura `iag_leitor`, usado pelo painel. Para reaplicar os esquemas num banco já existente: `make esquemas`. Para parar o banco: `make parar`.

A conexão vem de `IAG_DB_URL` no `.env` (fora do Git). Modelo em `.env.exemplo`.

## Alvos do Makefile

| Alvo | O que faz | Task |
|------|-----------|------|
| `setup` | ambiente Python e banco | T00 |
| `ingest` | baixa os dados da Câmara para `bronze` | T01 |
| `transform` | gera `prata` e `ouro` | T02 a T04 |
| `calc` | calcula IAG, presença, intervalos e faixas | T05 e T06 |
| `validate` | validação | T07 |
| `app` | painel Streamlit | T08 |
| `painel-estatico` | painel estático (HTML + JSON) | T08 |
| `pages` | envia o painel estático ao GitHub Pages (https://iag.luizcastilho.com) | T10 |
| `publicar` | base aberta em CSV e dicionário de dados, em `dados/publicacao/atual` | T09 |
| `conferir` | confere 5 deputados sorteados entre base, painel e recálculo | T09 |
| `rotina` | atualização semanal (baixa, recalcula se mudou, testa, publica, registra) | T10 |
| `congelar` | carga final e versão congelada (a partir de 1/2/2027) | T10 |
| `test` | testes | todas |

## Organização

```
src/iag/
  parametros.py   # único lugar com os parâmetros do método
  db.py           # conexão (IAG_DB_URL)
  ingestao/ prata/ ouro/ calculo/ validacao/ painel/ publicacao/ rotina/
sql/              # esquemas e papel de leitura
tests/
notebooks/
relatorios/       # relatórios de cada task (Tnn-...)
dados/            # dados brutos e saídas (fora do Git), inclusive dados/publicacao/atual
```

## Rotina semanal e congelamento (T10)

**Quando.** Toda segunda-feira às 6h (Brasília), pela tarefa agendada do Claude `iag-rotina-semanal` (app Claude para desktop, aba de tarefas agendadas). A tarefa roda `make rotina` nesta pasta. Ela só roda com o app aberto e o computador ligado; se o app estiver fechado na hora, roda quando ele abrir.

**O que faz** (`scripts/rotina.sh` → `python -m iag.rotina`):

1. Abre o Docker Desktop, se estiver fechado, e sobe o PostgreSQL.
2. Baixa de novo os arquivos anuais do ano corrente (em janeiro e fevereiro, também os do ano anterior) e o de deputados. A carga bronze só recarrega um arquivo se o SHA-256 mudou.
3. Se nenhum arquivo de votações mudou (o caso do recesso, de 23/12 a 1/2), registra "sem_mudancas" e para.
4. Se mudou, refaz prata (com nova coleta na API de deputados, líderes, histórico e tramitações), ouro, o índice e a sensibilidade. **As faixas não são recalculadas:** os cortes vêm de `parametros.CORTES_FAIXAS` e `ouro.parametros`.
5. Roda os testes. Se algum falhar, **não publica**, registra "falha" e avisa: notificação do macOS e resumo da tarefa agendada.
6. Publica a base aberta em `dados/publicacao/atual` (versão `1.0+AAAAMMDD`; nunca sobrescreve uma versão lançada) e o painel estático em `dados/publicacao/painel`. O painel vai também para o GitHub Pages (branch `gh-pages`); se o envio falhar, a rotina não para: registra a falha e avisa. A base fica só no computador até virar uma release.

**Registros.** Ficam em `dados/rotina/`:

- `execucoes.jsonl`: uma linha por execução, com situação, etapa, contagens antes e depois, hash da origem e mudanças de faixa;
- `AAAA-MM-DD-HHMM.md`: o relatório legível de cada execução;
- `rotina.log`: a saída completa.

**Congelamento.** Em 1/2/2027, o dia seguinte ao fim da 57ª legislatura, roda a tarefa agendada única `iag-congelamento-final`, que chama `make congelar`. Ela faz:

- a carga final, mesmo sem mudança;
- a versão "57ª legislatura — final" em `dados/publicacao/final/`, com base, dicionário (data e hash) e painel;
- o marcador `dados/rotina/CONGELADO.json`, que impede qualquer nova execução;
- a desativação da tarefa semanal.

Depois disso, a tarefa republica o painel e lembra de copiar a versão final para `iag/publicacao/final/` do projeto (a cópia é manual) e de publicá-la como release.

A rotina de segunda, 1/2/2027 (6h), já roda como congelamento, porque a data chegou. A tarefa das 8h encontra a versão congelada e cuida da publicação e do desligamento.

**Duração.** A execução com mudança leva de 1 a 3 horas. A maior parte é a nova coleta na API da Câmara, que derruba conexões e força novas tentativas. Uma semana sem mudança leva cerca de 2 minutos.

**Rodar à mão.** `make rotina` roda a rotina normal. `./scripts/rotina.sh --forcar` recalcula mesmo sem mudança.

## Painel público (GitHub Pages)

O painel estático fica em **https://iag.luizcastilho.com** (endereço reserva: https://luizfernandocastilho.github.io/indice-aderencia-governo/). Ele é servido pelo GitHub Pages a partir do branch `gh-pages`, que guarda só o painel: `index.html`, `dados.json` (os mesmos números da base aberta), `CNAME` e `.nojekyll`. Nenhum dado bruto, credencial ou arquivo do `.env` vai para lá.

- `make painel-estatico pages` gera o painel a partir do banco e envia. Se nada mudou, não há commit.
- A cópia de trabalho do branch fica em `dados/gh-pages` (um `git worktree`, fora do Git do `main`). O envio usa o Git e as credenciais do próprio computador.
- O rodapé mostra a versão da base (`1.0+AAAAMMDD`, pela data da última votação), a versão dos parâmetros e as datas da última votação e da última carga.
- O domínio fica em `PAGES_DOMINIO`, em `src/iag/painel/dados.py`. Deixar vazio publica só no endereço `github.io`.
- No congelamento (1/2/2027), a rotina envia o painel da versão final.

Configuração feita uma vez: em Settings > Pages, fonte "Deploy from a branch", branch `gh-pages`, pasta `/`; domínio `iag.luizcastilho.com` e "Enforce HTTPS" marcado. No DNS de `luizcastilho.com`, um registro `CNAME` de `iag` para `luizfernandocastilho.github.io`.

## Regras

- Parâmetros do método só em `src/iag/parametros.py` (e, a partir da T04, em `ouro.parametros`).
- Dados não vão para o Git. Nada de dado inventado: se a fonte falhar, o processo para e diz o que falta.
- Uma branch e um PR por task (`tNN-nome`); merge só com OK do responsável.
