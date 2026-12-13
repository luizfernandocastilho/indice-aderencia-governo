# T04 · Ouro: base deputado × votação com pesos

Gerado em 11/12/2026. Código: `src/iag/ouro/base.py` (`make transform`). Os parâmetros vêm de `src/iag/parametros.py` e estão espelhados em `ouro.parametros` (20 chaves).

## Resumo

- `ouro.deputado_votacao` tem **460.904 linhas**: uma por deputado em exercício e votação elegível, cobrindo **899 votações elegíveis** e 645 deputados.
- Votação elegível é a nominal do Plenário, no período, com orientação do Governo SIM ou NAO (Obstrução do Governo conta como NAO).
- Cada votação tem entre 510 e 514 linhas, com média de 513.
- **Ausência**: 93.986 linhas AUSENTE, ou 20,4% das linhas que entram no índice de presença.
- O teste com as cinco votações fictícias da proposta reproduz os pesos 1,44; 0,085; 1,878; 0,426; 0,667, e também o IAG ponderado 51 e o simples 75 do exemplo.

## Votações elegíveis e pesos por ano

| Ano | Votações elegíveis | Linhas | Ausência (%) | Peso de disputa médio | Peso final médio | Soma dos pesos |
|---|---:|---:|---:|---:|---:|---:|
| 2023 | 238 | 122.072 | 19,6 | 0,408 | 0,478 | 113,8 |
| 2024 | 224 | 114.881 | 20,3 | 0,430 | 0,395 | 88,5 |
| 2025 | 319 | 163.433 | 21,9 | 0,490 | 0,413 | 131,7 |
| 2026 | 118 | 60.518 | 18,1 | 0,466 | 0,386 | 45,5 |
| **Total** | **899** | **460.904** | **20,4** | **0,450** | **0,422** | **379,5** |

## Distribuição dos pesos (por votação)

| Peso | Mínimo | 1º quartil | Mediana | 3º quartil | Máximo |
|---|---:|---:|---:|---:|---:|
| Disputa | 0,000 | 0,235 | 0,518 | 0,619 | 1,000 |
| Final | 0,000 | 0,174 | 0,303 | 0,571 | 2,000 |

| Relevância | Votações | % das votações | Soma dos pesos finais | % do peso total |
|---|---:|---:|---:|---:|
| 0,5 (requerimento procedimental) | 432 | 48,1 | 100,0 | 26,3 |
| 1 | 279 | 31,0 | 130,2 | 34,3 |
| 2 | 188 | 20,9 | 149,3 | 39,4 |

Das 188 votações com peso 2, 104 são de PEC ou MPV, 149 de matéria de iniciativa do Executivo e 26 de matéria com urgência presidencial. Os grupos se sobrepõem, e todas as 26 com urgência também são do Executivo.

Há 150 votações com peso final abaixo de 0,1: são as quase unânimes, como as urgências aprovadas por 400 a 10. Votações unânimes (só Sim, ou só Não) têm peso de disputa 0 e, na prática, saem do IAG ponderado. Elas continuam no IAG simples e no índice de presença.

## Regras aplicadas

- **Quem entra** em cada votação:
  - quem votou nela;
  - quem estava em exercício no instante da votação (`dataHoraRegistro` da votação contra os períodos de `prata.deputados_historico`) e não votou, que recebe voto AUSENTE.
- **Ajuste de regra**: o plano falava em "deputados em exercício na data". Usei o instante da votação, porque o histórico registra saídas e posses com hora. Pelo dia inteiro, o titular que saiu às 15h e o suplente que entrou no lugar dele contariam os dois como ausentes na mesma votação.
- **O voto registrado prevalece.** Seis votações têm 514 linhas porque um deputado votou depois de uma saída já registrada no histórico (por exemplo Giacobo em 23/11/2026, Hildo Rocha em 11/2/2025 e Douglas Viegas), e o suplente já estava em exercício. São os casos listados na T03. Ficam como estão.
- **Codificação**:
  - `concorda` vale 1 quando o voto é igual à orientação ou é OBSTRUCAO com orientação NAO;
  - vale 0 quando o voto é contrário, ABSTENCAO ou OBSTRUCAO com orientação SIM;
  - fica nulo para AUSENTE e ART17;
  - `entra_iag` vale para SIM, NAO, ABSTENCAO e OBSTRUCAO;
  - `entra_presenca` vale para tudo menos ART17.
- **Pesos**:
  - `peso_disputa = 1 − |(Sim − Não)/(Sim + Não)|`, com o placar da votação;
  - `peso_relevancia` é 0,5 para requerimento procedimental (sempre); 2 para PEC, MPV, iniciativa do Executivo ou urgência presidencial pedida até a data; 1 para o resto;
  - `peso_final = disputa × relevância`.
- A coluna `mandato_presidencial` vale `2023-2026` para todas as linhas. Ela existe para impedir a soma com votações a partir de 1/1/2027.

## Testes (`tests/test_ouro_base.py`)

1. Os pesos do exemplo fictício saem pelas mesmas expressões SQL usadas na carga.
2. Não há linha duplicada.
3. Nenhum AUSENTE está fora de exercício. Votantes sem período de exercício no dia aparecem só nos casos conhecidos (30 ou menos).
4. Nenhuma votação sem orientação SIM ou NAO entra na base.
5. A codificação de cada tipo de voto e as regras de peso estão conferidas linha a linha.
