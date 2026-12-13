# T06 · Faixas de leitura por quebras naturais

Gerado em 11/12/2026. Base: IAG ponderado da 57ª legislatura (até 31/12/2026; dados até 10/12/2026) dos 630 deputados com amostra suficiente.

## Recomendação e decisão

São **5 faixas por Jenks, com GVF de 0,977**. A menor faixa tem 9,4% dos deputados, então as duas regras do plano são cumpridas: GVF acima de 0,9 e nenhuma faixa abaixo de 5%. Como a recomendação é 5, não houve mudança de método a submeter ao Luiz.

| Faixa | IAG ponderado | Deputados | % | Mediana na faixa |
|---|---|---|---|---|
| oposição | menor que 24,7 | 125 | 19,8 | 11,6 |
| oposicionista moderado | 24,7 a menos de 50,2 | 59 | 9,4 | 36,2 |
| independente | 50,2 a menos de 71,8 | 81 | 12,9 | 64,8 |
| alinhado | 71,8 a menos de 87,6 | 209 | 33,2 | 80,3 |
| governista | 87,6 ou mais | 156 | 24,8 | 96,5 |

A mediana da Câmara (76,4) cai na faixa "alinhado".

**Como os cortes foram arredondados.** O Jenks devolve como quebra o maior valor de cada classe (24,24; 49,61; 71,68; 87,51). Para publicar números legíveis, cada corte é o ponto médio entre o maior valor de uma classe e o menor da seguinte, arredondado a uma casa. Os quatro cortes caem dentro dos vãos entre deputados, então a classificação é exatamente a do Jenks. A regra é: faixa *i* quando corte(*i*−1) ≤ IAG < corte(*i*).

**Versão dos parâmetros:** 1.0, de 11/12/2026. Os cortes estão em `src/iag/parametros.py` (`CORTES_FAIXAS`) e em `ouro.parametros`, que agora tem as colunas `versao` e `data`. Ficam fixos até o fim da legislatura.

![Histograma do IAG ponderado com os cortes](T06-histograma-faixas.png)

## Opções comparadas

| Opção | Cortes | GVF | Deputados por faixa | Menor faixa |
|---|---|---|---|---|
| Jenks 3 | 43,8 · 79,5 | 0,919 | 174 · 185 · 271 | 27,6% |
| Jenks 4 | 26,3 · 57,0 · 83,0 | 0,960 | 127 · 69 · 212 · 222 | 11,0% |
| **Jenks 5** | **24,7 · 50,2 · 71,8 · 87,6** | **0,977** | **125 · 59 · 81 · 209 · 156** | **9,4%** |
| Jenks 6 | 24,7 · 48,9 · 67,9 · 79,7 · 90,5 | 0,984 | 125 · 58 · 59 · 119 · 140 · 129 | 9,2% |
| Jenks 7 | 21,5 · 38,0 · 54,8 · 69,8 · 80,5 · 91,0 | 0,988 | 118 · 40 · 35 · 60 · 121 · 133 · 123 | 5,6% |
| Quintis | 25,9 · 69,6 · 80,9 · 90,7 | 0,951 | 126 · 126 · 128 · 125 · 125 | 19,8% |

Leitura:

- Todas as opções de Jenks passam nas duas regras. O ganho de GVF depois de 5 classes é pequeno (+0,007 com 6), e 6 classes partiriam a massa de 70 a 100 em três sem um motivo substantivo.
- Os quintis têm GVF menor (0,951) e juntam no mesmo grupo deputados de 26 e de 69. A distribuição não é uniforme, e por isso os quintis servem mal aqui.
- O corte de baixo (24,7) é o mesmo em Jenks 5 e Jenks 6: a fronteira da oposição é estável.

## Partidos por faixa (legislatura, partido atual)

| Partido | oposição | oposicionista moderado | independente | alinhado | governista |
|---|---|---|---|---|---|
| PT | 0 | 0 | 0 | 1 | 74 |
| PCdoB | 0 | 0 | 0 | 0 | 11 |
| PV | 0 | 0 | 0 | 0 | 6 |
| REDE | 0 | 0 | 0 | 1 | 5 |
| PSB | 0 | 0 | 0 | 6 | 12 |
| PDT | 0 | 0 | 1 | 4 | 8 |
| PSOL | 0 | 0 | 0 | 13 | 2 |
| AVANTE | 0 | 0 | 0 | 5 | 1 |
| MDB | 3 | 5 | 6 | 25 | 8 |
| PSD | 2 | 6 | 13 | 30 | 11 |
| SOLIDARIEDADE | 0 | 1 | 2 | 4 | 1 |
| UNIÃO | 5 | 6 | 17 | 30 | 5 |
| PP | 10 | 10 | 7 | 32 | 2 |
| PODE | 4 | 5 | 7 | 15 | 4 |
| REPUBLICANOS | 3 | 6 | 15 | 30 | 4 |
| PSDB | 2 | 1 | 5 | 9 | 0 |
| CIDADANIA | 0 | 1 | 1 | 1 | 0 |
| PRD | 0 | 2 | 1 | 1 | 0 |
| PL | 90 | 16 | 5 | 2 | 2 |
| NOVO | 5 | 0 | 0 | 0 | 0 |
| MISSÃO | 1 | 0 | 0 | 0 | 0 |
| Sem partido | 0 | 0 | 1 | 0 | 0 |

- **O PSOL fica quase todo em "alinhado"** (13 de 15), não em "governista". Ele vota com o governo nas matérias de mérito, mas diverge em parte das votações disputadas.
- **Os partidos do centro** (MDB, PSD, UNIÃO, PP, PODE, REPUBLICANOS) se espalham pelas cinco faixas, com a maior parte em "alinhado".
- **O PL** tem 90 de 115 deputados em "oposição" e 4 entre "alinhado" e "governista".

A lista completa, deputado a deputado, com faixa, nota e intervalo, está em `T06-deputados-por-faixa.csv`. É um arquivo de dados: vai para a pasta do projeto, não para o Git.

## Faixas por ano (mesmos cortes, só amostra suficiente)

| Ano | oposição | oposicionista moderado | independente | alinhado | governista |
|---|---|---|---|---|---|
| 2023 | 99 | 39 | 65 | 158 | 178 |
| 2024 | 120 | 52 | 52 | 176 | 154 |
| 2025 | 121 | 43 | 103 | 141 | 127 |
| 2026 | 111 | 46 | 47 | 157 | 175 |

Em 2025, "independente" quase dobra (103) e "governista" encolhe. É o mesmo movimento da queda da mediana vista na T05, e é um ponto para a T07 checar.

## Cuidado para o painel (T08)

Em 240 dos 630 deputados (38%), o intervalo bootstrap de 95% atravessa pelo menos um corte. Para esses deputados, a faixa é a leitura mais provável, mas não é certa. Sugiro que o painel e a ficha mostrem o intervalo junto da faixa, com um aviso do tipo "perto do limite entre as faixas X e Y".

## Arquivos

- `src/iag/calculo/faixas.py`: reproduz a análise. O alvo `make faixas` gera as opções, a tabela por partido e o histograma, sem mudar os cortes.
- `ouro.iag.faixa` e `ouro.iag_publicacao.faixa`: a faixa de cada deputado em cada período. Na visão de publicação ela fica vazia quando a amostra é insuficiente.
- `tests/test_calculo.py`: limites das faixas, GVF e cortes gravados com versão. Suíte: 86 testes passando.
