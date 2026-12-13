# T05 · Cálculo do IAG

Gerado em 11/12/2026 com os dados de `ouro.deputado_votacao` (T04): 899 votações elegíveis, de 1/2/2023 a 10/12/2026.

## O que foi feito

- `src/iag/calculo/medidas.py`: funções puras do método.
  - IAG ponderado, IAG simples e índice de presença na posição.
  - Intervalo de Wilson 95% (simples) e bootstrap percentil 95% com 1.000 reamostragens e semente fixa (ponderado).
  - Regra de amostra mínima: 30 votações ou 25% das elegíveis do período.
- `src/iag/calculo/iag.py` grava:
  - `ouro.iag`: deputado × período, com as três medidas, intervalos, contagens, `amostra_suficiente`, `mediana_camara` e `iag_relativo`;
  - `ouro.iag_partido`: medianas por partido da época;
  - `ouro.iag_trocas`: IAG antes e depois de cada troca de partido;
  - a visão `ouro.iag_publicacao`, que esconde as notas de quem tem amostra insuficiente e mostra o aviso "amostra insuficiente" com o nome do deputado.
- Períodos calculados (51):
  - cada ano, 2023 a 2026;
  - a legislatura, de 1/2/2023 a 31/12/2026;
  - 46 janelas móveis de 12 meses, de `movel:2023-03` a `movel:2026-12`.
  - Nenhum período soma votações de mandatos presidenciais diferentes: janeiro de 2027 fica fora da legislatura e as janelas não atravessam 1/1/2027. Um teste confere isso.
- O bootstrap sai para anos e legislatura. Nas janelas móveis sai só o intervalo de Wilson, para manter o cálculo semanal em poucos minutos.
- A mediana da Câmara, usada no IAG relativo, considera só deputados com amostra suficiente (decisão do Luiz).
- `tests/test_calculo.py` cobre:
  - o exemplo fictício da proposta, que dá ponderado 51, simples 75 e presença 60;
  - intervalos que contêm a estimativa em todas as 28.781 linhas;
  - a mediana só com amostra suficiente;
  - a visão de publicação;
  - os limites dos períodos.
- Suíte completa: 83 testes passando.

## Resultados por período

| Período | Deputados | Com amostra suficiente | Votações elegíveis | Mediana da Câmara (ponderado) |
|---|---|---|---|---|
| 2023 | 555 | 539 | 238 | 79,7 |
| 2024 | 576 | 554 | 224 | 78,3 |
| 2025 | 553 | 535 | 319 | 71,9 |
| 2026 | 569 | 536 | 118 | 81,3 |
| Legislatura | 645 | 630 | 899 | 76,4 |

Distribuição na legislatura, entre os 630 deputados com amostra suficiente:

- Percentis do IAG ponderado: p10 = 12,0, p25 = 37,8, p50 = 76,4, p75 = 87,5, p90 = 97,5.
- Médias: ponderado 64,2 (desvio-padrão 30,7), simples 71,3, presença na posição 56,8.
- A correlação entre ponderado e simples é 0,994. O ordenamento quase não muda, mas o ponderado afasta mais os extremos.
- Histograma em faixas de 10 pontos, de 0–10 a 90–100: 41, 75, 19, 29, 20, 23, 47, 112, 131, 133.
- A distribuição é bimodal: um grupo pequeno de oposição abaixo de 20 e uma massa grande entre 70 e 100. Isso é o que a T06 vai cortar em faixas.

**Por que o ponderado da oposição é bem menor que o simples.** Sargento Fahur tem ponderado 5,4 e simples 20,5. Os votos em que a oposição acompanha o governo são, em geral, os de placar folgado. Esses votos têm peso de disputa baixo e pesam pouco no ponderado. É o efeito desenhado pelo método.

## Dez maiores e dez menores (legislatura, ponderado)

| Deputado | Partido atual | UF | Votações | Ponderado | Simples | IC 95% bootstrap |
|---|---|---|---|---|---|---|
| Elisangela Araujo | PT | BA | 88 | 99,9 | 98,9 | 99,8–100,0 |
| Florentino Neto | PT | PI | 764 | 99,3 | 99,1 | 98,6–99,8 |
| Lenir de Assis | PT | PR | 311 | 99,1 | 98,4 | 98,1–99,9 |
| José Guimarães | PT | CE | 723 | 99,0 | 98,8 | 98,3–99,6 |
| Rubens Otoni | PT | GO | 635 | 99,0 | 98,7 | 98,3–99,6 |
| Carol Dartora | PT | PR | 598 | 99,0 | 99,0 | 97,9–99,8 |
| Paulo Guedes | PT | MG | 814 | 99,0 | 98,8 | 98,3–99,6 |
| Padre João | PT | MG | 836 | 99,0 | 98,7 | 98,3–99,6 |
| Luiz Couto | PT | PB | 865 | 98,9 | 98,7 | 98,1–99,5 |
| Dilvanda Faro | PT | PA | 825 | 98,9 | 98,7 | 98,2–99,5 |

| Deputado | Partido atual | UF | Votações | Ponderado | Simples | IC 95% bootstrap |
|---|---|---|---|---|---|---|
| Coronel Tadeu | PL | SP | 45 | 4,0 | 8,9 | 0,0–10,6 |
| Sargento Fahur | PL | PR | 891 | 5,4 | 20,5 | 4,2–6,6 |
| Soldado Noelio | UNIÃO | CE | 32 | 5,9 | 25,0 | 1,8–12,9 |
| Julia Zanatta | PL | SC | 711 | 6,4 | 23,2 | 4,9–8,0 |
| Dra. Mayra Pinheiro | PL | CE | 68 | 6,7 | 26,5 | 3,1–11,6 |
| Evair Vieira de Melo | REPUBLICANOS | ES | 742 | 6,8 | 19,9 | 5,0–8,7 |
| Mauricio Marcon | PL | RS | 836 | 6,9 | 24,4 | 5,5–8,4 |
| Gustavo Gayer | PL | GO | 798 | 7,2 | 23,4 | 5,5–8,9 |
| Marcos Pollon | PL | MS | 811 | 7,2 | 24,2 | 5,7–9,1 |
| Zé Trovão | PL | SC | 803 | 7,3 | 24,8 | 5,8–8,7 |

Os extremos com poucas votações têm intervalos largos:

- Elisangela Araujo: 88 votações.
- Coronel Tadeu: 45 votações, intervalo de 0 a 10,6.
- Soldado Noelio: 32 votações.

O painel deve mostrar o intervalo ao lado da nota.

## Medianas por partido (legislatura, partido atual, só amostra suficiente)

| Partido | Deputados | Mediana | Mínimo | Máximo |
|---|---|---|---|---|
| PT | 75 | 98,1 | 87,1 | 99,9 |
| PCdoB | 11 | 96,6 | 93,5 | 98,2 |
| REDE | 6 | 95,2 | 85,5 | 98,7 |
| PV | 6 | 94,4 | 89,3 | 98,5 |
| PSB | 18 | 92,1 | 80,3 | 97,0 |
| PDT | 13 | 88,5 | 71,4 | 95,1 |
| AVANTE | 6 | 85,7 | 74,2 | 89,1 |
| PSOL | 15 | 84,7 | 76,4 | 89,6 |
| MDB | 47 | 80,4 | 9,2 | 95,2 |
| PSD | 62 | 78,7 | 18,7 | 94,9 |
| SOLIDARIEDADE | 8 | 75,8 | 34,8 | 95,0 |
| UNIÃO | 63 | 74,8 | 5,9 | 92,7 |
| PP | 61 | 74,8 | 8,1 | 95,4 |
| PODE | 35 | 74,0 | 8,6 | 91,4 |
| PSDB | 17 | 73,7 | 13,7 | 83,5 |
| REPUBLICANOS | 58 | 73,2 | 6,8 | 96,5 |
| CIDADANIA | 3 | 66,2 | 35,6 | 73,2 |
| PRD | 4 | 46,0 | 29,4 | 84,3 |
| PL | 115 | 12,6 | 4,0 | 92,5 |
| NOVO | 5 | 11,3 | 8,8 | 13,1 |

(MISSÃO e sem partido têm 1 deputado cada.)

- Os partidos do centro (MDB, PSD, UNIÃO, PP, PODE, REPUBLICANOS) vão de quase 0 a mais de 90 por dentro. A mediana do partido esconde muita variação, e por isso o índice é individual.
- Esta tabela usa o partido atual. Em `ouro.iag_partido`, as medianas usam o partido da época de cada voto, que é a regra do método.

## Deputados sem amostra suficiente na legislatura (15)

São os que votaram em menos de 30 votações elegíveis. Na legislatura, 25% das elegíveis daria 225, então vale o limite de 30. Eles aparecem em `ouro.iag_publicacao` com o aviso "amostra insuficiente" e sem nota.

| Deputado | Partido atual | UF | Votações elegíveis em que votou | Presenças possíveis |
|---|---|---|---|---|
| Jorge Araújo | PP | BA | 29 | 43 |
| Gorete Pereira | MDB | CE | 25 | 62 |
| Glaycon Franco | PSDB | MG | 23 | 25 |
| Naumi Amorim | PSD | CE | 22 | 23 |
| Ivan Junior | UNIÃO | MA | 20 | 29 |
| Gilmar Machado | PT | MG | 19 | 25 |
| Paulo Soares | PODE | SP | 17 | 20 |
| Cristiano Furlan | REDE | AP | 16 | 23 |
| Marcos Braz | PSDB | RJ | 16 | 18 |
| Marcelo Calero | PSD | RJ | 15 | 17 |
| José Carlos Araujo | DC | BA | 13 | 15 |
| Valdir Trindade | REPUBLICANOS | PB | 13 | 17 |
| Nivaldo Albuquerque | UNIÃO | AL | 6 | 8 |
| Santin Roveda | UNIÃO | PR | 6 | 17 |
| Moaceny Félix | MDB | CE | 2 | 2 |

Quase todos são suplentes que exerceram por pouco tempo. Por ano, os sem amostra são 16 (2023), 22 (2024), 18 (2025) e 33 (2026). A lista por período está em `ouro.iag_publicacao` com o filtro `aviso = 'amostra insuficiente'`.

## Trocas de partido

`ouro.iag_trocas` tem 195 trocas. Em 29 delas, com amostra suficiente antes e depois, o IAG ponderado mudou mais de 20 pontos. As maiores:

| Deputado | De → Para | Data | Antes (n) | Depois (n) |
|---|---|---|---|---|
| Professor Alcides | PL → PSDB | 7/4/2026 | 15,2 (647) | 68,9 (61) |
| Lafayette de Andrada | REPUBLICANOS → PL | 7/4/2026 | 63,4 (477) | 10,0 (43) |
| Fernando Rodolfo | PL → PRD | 7/4/2026 | 24,7 (598) | 76,9 (62) |
| Yury do Paredão | PL → sem partido | 31/10/2023 | 36,3 (46) | 87,9 (31) |
| Delegada Ione | AVANTE → PL | 19/5/2026 | 61,3 (640) | 12,1 (49) |
| Vinicius Carvalho | REPUBLICANOS → PL | 25/3/2026 | 73,7 (526) | 25,2 (61) |
| Jorge Goetten | PL → REPUBLICANOS | 3/7/2024 | 28,4 (287) | 75,4 (428) |
| Wellington Roberto | PL → PSD | 15/4/2026 | 22,4 (480) | 68,3 (47) |

- A janela partidária de 2026 (março e abril) concentra as trocas.
- O comportamento acompanha a nova sigla logo depois da troca.
- Como o índice é do parlamentar e cada voto carrega o partido da época, nada precisa ser recalculado.

## Pontos para a validação (T07)

- **Checagem externa.** Comparar a mediana da Câmara e a ordem dos partidos com as referências da T07a (Basômetro, Radar do Congresso).
- **Queda em 2025.** A mediana caiu para 71,9, com mais votações disputadas. Vale checar se coincide com os episódios de derrota do governo naquele ano.
- **Dados de 2026.** Vão até 10/12/2026; a atualização semanal completa o ano.
