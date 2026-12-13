# T02 · Prata: votações, orientações e votos

Gerado em 11/12/2026 a partir da bronze da T01. Código: `src/iag/prata/votacoes.py` e `src/iag/prata/requerimentos.py` (`make transform`).

## Resumo

- `prata.votacoes` tem **1.151 votações nominais do Plenário** entre 1/2/2023 e 10/12/2026: 300 em 2023, 273 em 2024, 428 em 2025 e 150 em 2026.
- `prata.orientacao_governo` traz uma linha por votação. São **899 votações com orientação do Governo SIM ou NAO** (as candidatas a elegíveis), 29 com LIBERADO e 223 SEM_ORIENTACAO.
- `prata.votos` reúne **467.285 votos**, com partido e UF da época e o voto no vocabulário fechado.
- **561 votações são de requerimento**, todas procedimentais. Delas, **432 estão entre as 899 elegíveis**, ou seja, 48% das votações elegíveis vão pesar 0,5.
- Testes de qualidade: chaves únicas, nenhum voto fora do vocabulário, uma orientação por votação e placar igual à contagem dos votos. Não houve divergência de placar em nenhuma das 1.151 votações: Sim e Não batem com os votos, e `votosOutros` bate com Abstenção + Obstrução + Art. 17.

## Regras de limpeza adotadas

1. **Escopo.** Entram as votações com `siglaOrgao = 'PLEN'`, com ao menos um voto individual e data dentro de `parametros.DATA_INICIO` a `DATA_FIM`.
2. **Votações secretas ficam fora**: são as votações em que todos os votos individuais estão em branco. Saíram `2576389-4` (29/10/2025) e `2645346-18` (2/9/2026; o Governo tinha orientado Sim). A carga para com erro se aparecer uma votação com só parte dos votos em branco.
3. **Orientação.** Sim vira SIM, Não vira NAO, **Obstrução vira NAO** e Liberado vira LIBERADO. Orientação vazia, ou ausência da linha do Governo, vira SEM_ORIENTACAO. A orientação da Maioria fica em `orientacao_maioria` só como referência, e o texto original fica em `orientacao_original`.
4. **Voto.** Sim vira SIM, Não vira NAO, Abstenção vira ABSTENCAO, Obstrução vira OBSTRUCAO e `Artigo 17` vira ART17. Qualquer outro valor interrompe a carga.
5. **Proposição principal**, decidida nesta task:
   - se a votação tem uma proposição em `votacoesProposicoes`, é ela;
   - se tem duas e uma é REQ, REC ou RPD, vale a outra, que é a matéria de fundo. Esse é o caso das 93 votações com duas proposições: urgência ou recurso mais o PL;
   - se ainda houver empate, vale a que tem o mesmo id do prefixo de `idVotacao`, e por último a de menor id.
6. **tipo_materia** sai do tipo da proposição principal: PEC, MPV, PL, PLP e PDL (PDC conta como PDL); REQ, REC e RPD viram REQUERIMENTO; o resto vira OUTRO (PRC 12, MSC 4, REP 3, SAP 2, CMC 1). Por isso uma urgência para um PL tem `tipo_materia = PL` e `eh_requerimento = true`. Na T04 o requerimento procedimental leva peso 0,5 sempre, como manda o método.

## Requerimentos: regras adotadas (`src/iag/prata/requerimentos.py`)

- **É requerimento** quando a `descricao` da votação diz que se aprovou ou rejeitou *o Requerimento*, *a Preferência*, *o Recurso*, *o Destaque* ou *a inclusão*. São instrumentos de tramitação, não o texto da matéria. "Mantido o texto", emendas, substitutivos e redação final não são requerimento.
- **O subtipo** vem da primeira regra que casar, na ordem: descrição, última abertura de votação, última apresentação (só quando falam de requerimento) e ementa do REQ, RPD ou REC ligado. Os subtipos possíveis são URGENCIA, RETIRADA_DE_PAUTA, ALTERACAO_DA_PAUTA, ADIAMENTO, ENCERRAMENTO_DE_DISCUSSAO, ENCERRAMENTO_DE_ENCAMINHAMENTO, VOTACAO_NOMINAL, VERIFICACAO, VOTACAO_POR_PARTES, QUEBRA_DE_INTERSTICIO, PREFERENCIA, RECURSO, DESTAQUE, INCLUSAO_NA_ORDEM_DO_DIA, RETIRADA_DE_TRAMITACAO, DESARQUIVAMENTO, APENSACAO, MOCAO, CONVOCACAO, INFORMACAO, CPI e SESSAO_SOLENE. A coluna `requerimento_fonte` diz de onde veio o subtipo (`descricao` ou `auxiliar`), e `requerimento_regra` guarda o trecho que casou.
- **Procedimental**: todo requerimento conta como procedimental, exceto moção, convocação, informação, CPI e sessão solene, que tratam de mérito. Nenhum desses apareceu nas votações nominais do Plenário.
- **Sem tipo identificado** (276 votações) conta como procedimental. O arquivo da Câmara muitas vezes diz só "Rejeitado o Requerimento", e nem a API (`/votacoes/{id}`) traz o tipo. Como essas votações nominais de requerimento no Plenário são de tramitação, a decisão não muda o peso, que é 0,5 em qualquer caso.
- Os testes estão em `tests/test_requerimentos.py`, com um caso por regra (22 regras) e casos negativos.

## Contagens

### Por ano e orientação do Governo

| ano   |   LIBERADO |   NAO |   SEM_ORIENTACAO |   SIM |   TOTAL |   ELEGIVEIS (SIM+NAO) |
|:------|-----------:|------:|-----------------:|------:|--------:|----------------------:|
| 2023  |         12 |    93 |               50 |   145 |     300 |                   238 |
| 2024  |          7 |    90 |               42 |   134 |     273 |                   224 |
| 2025  |         10 |   137 |               99 |   182 |     428 |                   319 |
| 2026  |          0 |    42 |               32 |    76 |     150 |                   118 |
| Total |         29 |   362 |              223 |   537 |    1151 |                   899 |

### Por tipo de matéria (proposição principal)

| tipo_materia   |   total |   elegiveis |   requerimentos |
|:---------------|--------:|------------:|----------------:|
| PL             |     718 |         552 |             406 |
| PLP            |     182 |         159 |              57 |
| PEC            |     109 |          67 |              32 |
| MPV            |      76 |          71 |              22 |
| PDL            |      43 |          38 |              29 |
| OUTRO          |      22 |          11 |              14 |
| REQUERIMENTO   |       1 |           1 |               1 |

### Requerimentos por subtipo

| subtipo                  | procedimental   |   total |   pela_descricao |   por_texto_auxiliar |   elegiveis |
|:-------------------------|:----------------|--------:|-----------------:|---------------------:|------------:|
| NAO_ESPECIFICADO         | True            |     276 |                0 |                    0 |         216 |
| URGENCIA                 | True            |     213 |              208 |                    5 |         161 |
| APENSACAO                | True            |      18 |                0 |                   18 |          15 |
| RECURSO                  | True            |      13 |               12 |                    1 |           9 |
| PREFERENCIA              | True            |      12 |               12 |                    0 |          10 |
| INCLUSAO_NA_ORDEM_DO_DIA | True            |       8 |                1 |                    7 |           7 |
| QUEBRA_DE_INTERSTICIO    | True            |       7 |                7 |                    0 |           2 |
| DESTAQUE                 | True            |       4 |                2 |                    2 |           3 |
| DESARQUIVAMENTO          | True            |       4 |                0 |                    4 |           3 |
| ALTERACAO_DA_PAUTA       | True            |       3 |                0 |                    3 |           3 |
| VOTACAO_NOMINAL          | True            |       3 |                0 |                    3 |           3 |

### Orientação do Governo × Maioria

| governo        | maioria        |   n |
|:---------------|:---------------|----:|
| SIM            | SIM            | 441 |
| NAO            | NAO            | 260 |
| SEM_ORIENTACAO | SEM_ORIENTACAO | 119 |
| SIM            | SEM_ORIENTACAO |  79 |
| NAO            | SEM_ORIENTACAO |  71 |
| SEM_ORIENTACAO | SIM            |  50 |
| SEM_ORIENTACAO | NAO            |  36 |
| NAO            | LIBERADO       |  29 |
| SEM_ORIENTACAO | LIBERADO       |  18 |
| SIM            | LIBERADO       |  17 |
| LIBERADO       | LIBERADO       |  16 |
| LIBERADO       | SEM_ORIENTACAO |   8 |
| LIBERADO       | NAO            |   3 |
| LIBERADO       | SIM            |   2 |
| NAO            | SIM            |   2 |

### Votos individuais

| voto      |      n |
|:----------|-------:|
| SIM       | 278015 |
| NAO       | 181728 |
| OBSTRUCAO |   5335 |
| ABSTENCAO |   1139 |
| ART17     |   1068 |

### Amostra de 30 classificações para conferência

Sorteio estratificado (semente 42): 20 votações classificadas como requerimento e 10 como matéria.

| id_votacao   | data       | descricao                                                                                  | req   | subtipo          | fonte     | trecho    |
|:-------------|:-----------|:-------------------------------------------------------------------------------------------|:------|:-----------------|:----------|:----------|
| 2377675-8    | 2023-08-29 | Aprovado o Requerimento de Urgência (Art. 155 do RICD). Sim: 425; não: 1; total: 426.      | True  | URGENCIA         | descricao | Urgência  |
| 2309053-176  | 2023-10-03 | Rejeitadas as Emendas do Senado Federal de nºs 4, 9, 10, 15, 24, 25, 28, 29, 35, 38, 42 (a | False |                  |           |           |
| 2376169-40   | 2023-10-31 | Rejeitado o Requerimento. Sim: 81; não: 234; total: 315.                                   | True  | APENSACAO        | auxiliar  | Apensação |
| 2381043-35   | 2023-11-22 | Rejeitado o Requerimento. Sim: 132; não: 260; abstenção: 1; total: 393.                    | True  | NAO_ESPECIFICADO |           |           |
| 2384692-38   | 2023-12-15 | Rejeitada a Emenda de Comissão nº 26. Sim: 56; não:336; abstenção: 2; total: 394.          | False |                  |           |           |
| 2367548-7    | 2024-02-20 | Aprovado o Requerimento de Urgência (Art. 155 do RICD). Sim: 442; não: 2; total: 444.      | True  | URGENCIA         | descricao | Urgência  |
| 2415411-9    | 2024-02-27 | Aprovado o Requerimento de Urgência (Art. 155 do RICD). Sim: 339; não: 82; abstenção: 1; t | True  | URGENCIA         | descricao | Urgência  |
| 2421056-8    | 2024-03-19 | Aprovado o Requerimento de Urgência (Art. 155 do RICD). Sim: 302; não: 82; abstenção: 1; t | True  | URGENCIA         | descricao | Urgência  |
| 2269745-88   | 2024-03-20 | Mantido o texto. Sim: 382; não: 21; abstenção: 5; total: 408.                              | False |                  |           |           |
| 2401881-9    | 2024-04-16 | Aprovado o Requerimento de Urgência (Art. 155 do RICD). Sim: 293; não: 111; abstenção: 1;  | True  | URGENCIA         | descricao | Urgência  |
| 2431153-7    | 2024-05-07 | Aprovado o Requerimento. Sim: 325; não: 128; abstenção: 1; total: 454.                     | True  | NAO_ESPECIFICADO |           |           |
| 2431748-8    | 2024-05-21 | Aprovado o Requerimento de Urgência (Art. 155 do RICD). Sim: 361; total: 361.              | True  | URGENCIA         | descricao | Urgência  |
| 2422697-83   | 2024-05-28 | Rejeitada a Emenda de Plenário n° 7. Sim: 187; não: 202; abstenção: 1; total: 390.         | False |                  |           |           |
| 2473389-68   | 2024-12-17 | Rejeitada a Emenda de Plenário n° 38. Sim: 59; Não: 385; Abstenção: 1; Total: 445.         | False |                  |           |           |
| 2463712-40   | 2025-02-25 | Aprovada a Subemenda Substitutiva Global ao Projeto de Lei Complementar nº 167, de 2024, a | False |                  |           |           |
| 2481257-34   | 2025-05-22 | Rejeitado o Requerimento. Sim: 94; Não: 278; Total: 372.                                   | True  | NAO_ESPECIFICADO |           |           |
| 2233324-106  | 2025-05-26 | Mantido o texto. Sim: 233; Não: 174; Abstenção: 3; Total: 410.                             | False |                  |           |           |
| 2355104-96   | 2025-05-27 | Rejeitado o Requerimento.                                                                  | True  | NAO_ESPECIFICADO |           |           |
| 2471177-41   | 2025-06-10 | Rejeitado o Requerimento. Sim: 104; Não: 307; Total: 411.                                  | True  | NAO_ESPECIFICADO |           |           |
| 2543003-8    | 2025-08-12 | Aprovado o Requerimento de Urgência (Art. 155 do RICD). Sim: 323; Não: 123; Total: 446.    | True  | URGENCIA         | descricao | Urgência  |
| 2556109-8    | 2025-09-10 | Aprovado o Requerimento de Urgência (Art. 155 do RICD). Sim: 300; Não: 99; Total: 399.     | True  | URGENCIA         | descricao | Urgência  |
| 2520670-66   | 2025-12-16 | Mantido o texto. Sim: 286; Não: 116; Total: 402.                                           | False |                  |           |           |
| 589982-124   | 2026-03-02 | Rejeitada a Emenda de Plenário ao Substitutivo. Sim: 194; Não: 207; Abstenção: 3; Total: 4 | False |                  |           |           |
| 2578879-27   | 2026-03-03 | Rejeitado o Requerimento. Sim: 157; Não: 272; Abstenção: 3; Total: 432.                    | True  | NAO_ESPECIFICADO |           |           |
| 2581785-8    | 2026-03-17 | Aprovado o Requerimento de Urgência (Art. 155 do RICD). Sim: 343; Não: 78; Total: 421.     | True  | URGENCIA         | descricao | Urgência  |
| 2610645-5    | 2026-03-18 | Rejeitado o Recurso nº 6/2026 contra parecer terminativo da Comissão de Constituição e Jus | True  | RECURSO          | descricao | Recurso   |
| 2368697-43   | 2026-04-22 | Rejeitado o Requerimento. Sim: 120; Não: 270; Total: 390.                                  | True  | NAO_ESPECIFICADO |           |           |
| 2191208-67   | 2026-05-12 | Aprovada a Subemenda Substitutiva Global ao Projeto de Lei nº 488, de 2019, adotada pelo r | False |                  |           |           |
| 2586587-30   | 2026-05-21 | Rejeitado o Requerimento. Sim: 94; Não: 228; Total: 322.                                   | True  | NAO_ESPECIFICADO |           |           |
| 2655708-8    | 2026-11-23 | Aprovado o Requerimento de Urgência (Art. 155 do RICD). Sim: 318; Não: 135; Abstenção: 6;  | True  | URGENCIA         | descricao | Urgência  |

Na amostra, todos os 20 casos marcados como requerimento são de fato votações de requerimento, e nenhum dos 10 de matéria é. O subtipo, quando sai do texto auxiliar (37 casos, por exemplo APENSACAO), é um indício e não uma certeza: a "última apresentação" é o último documento apresentado antes da votação, que pode não ser o que foi votado. Isso não muda o peso.

## Problemas encontrados

- **Votações secretas** com votos em branco no arquivo de votos (2 casos). Foram tiradas.
- **Tipo do requerimento ausente** em 276 votações (49% dos requerimentos). Não afeta o peso.
- **Nenhuma divergência de placar**.
- **Desacordo com a Maioria.** Em 150 votações o Governo orientou SIM ou NAO e a Maioria ficou sem orientação, e só em 2 elas se contradizem (Governo NAO, Maioria SIM). Isso confirma usar a bancada Governo como referência.
