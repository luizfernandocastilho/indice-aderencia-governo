# T00 · Ambiente e teste de acesso à Câmara

Data: 11/12/2026, 11h14 (Brasília). Máquina: Mac (Apple Silicon), na pasta do repositório.

## Ferramentas

| Ferramenta | Versão | Observação |
|------------|--------|------------|
| Docker | 29.8.1 | Docker Desktop estava fechado; foi aberto pela task |
| Git | 2.54.0 | |
| uv | 0.11.19 | |
| Python | 3.12.13 | gerenciado pelo uv (o `python3` do sistema é 3.15 alfa e não é usado) |
| PostgreSQL | 16.14 | imagem `postgres:16`, contêiner `iag-postgres` |
| gh | logado como `luizfernandocastilho` | |

## Teste de rede (a partir do computador)

| Recurso | Resultado |
|---------|-----------|
| `GET arquivos/votacoesOrientacoes/csv/votacoesOrientacoes-2024.csv` (primeiros 2 KB, `Range`) | HTTP 206, 2.048 bytes, 0,18 s |
| `GET api/v2/legislaturas/57/lideres` | HTTP 200, 8,7 KB, 0,31 s |

O acesso funciona. Observações úteis para as próximas tasks, tiradas só dessas duas respostas:

- O CSV de orientações usa `;` como separador, aspas duplas e BOM UTF-8. Colunas: `idVotacao`, `uriVotacao`, `siglaOrgao`, `descricao`, `siglaBancada`, `uriBancada`, `orientacao`. Valores de bancada vistos na amostra: `Bl UniPpFdrPsdbCid...`, `Fdr PT-PCdoB-PV`, `Fdr PSOL-REDE`. A grafia da bancada do Governo no CSV fica para a T01.
- O endpoint de líderes é paginado (15 itens por página, 210 páginas no link `last`). Na primeira página, a bancada aparece como `Governo na CD`, com José Guimarães (id 141470), Líder, de 1/2/2023 a 14/4/2026. A lista completa de líderes do governo fica para a T03.

## Banco

`make setup` criou o `.env` com senhas aleatórias, instalou as dependências e subiu o PostgreSQL 16 em `127.0.0.1:5440`, com volume `iag_pgdata`. Esquemas criados: `bronze`, `prata`, `ouro`. Papel `iag_leitor` (somente leitura em `prata` e `ouro`) criado e testado com login.

## Testes

`make test`: 4 testes passaram (parâmetros do método e banco com esquemas e papel de leitura).
