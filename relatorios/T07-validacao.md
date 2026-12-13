# T07 · Validação do IAG

Gerado em 11/12/2026, com dados da Câmara até 10/12/2026. Referências externas da T07a: `referencias-externas.md`, `referencias-externas.csv` e `referencias-externas-radar-deputados.csv`. Para reproduzir: `make validate`.

## Resumo

| Teste | Resultado |
|---|---|
| 1. Validade de face | **Passa.** Os líderes do governo ficam no topo e todos os líderes da oposição e da minoria ficam no fundo. PT e PL estão em lados opostos. |
| 2. Comparação externa | **Passa, com uma correção de premissa.** O Radar do Congresso, por deputado, tem correlação de 0,998 com o IAG simples. A diferença média é de 1 ponto, e 45 de 497 deputados diferem em mais de 5 pontos. Esses 45 estão concentrados em PL e Novo e foram explicados até onde os dados permitem. A Arko bate com o índice de presença. A Ética não bate e não é explicável sem o método dela. |
| 3. Sensibilidade | **Passa na ordenação.** O Spearman com a versão oficial fica entre 0,992 e 0,999 nas variações de método (a, b, c) e em 0,919 com a ausência contando contra (d). 77 deputados mudam de faixa em duas ou mais variações e recebem aviso (tabela `ouro.validacao_sensibilidade`). |
| 4. Auditoria amostral | **Planilha gerada; a conferência é do Luiz.** São 20 votações sorteadas com semente fixa e 5 votos de cada, em `T07-auditoria-amostral.xlsx`. |

Nenhuma regra foi mudada. Os ajustes recomendados estão no fim, aguardando decisão.

## 1. Validade de face

Legislatura (1/2/2023 a 31/12/2026), IAG ponderado. O percentil é calculado entre os 630 deputados com amostra suficiente.

| Liderança | Deputado | Período como líder | IAG ponderado | Percentil | Faixa |
|---|---|---|---|---|---|
| Governo | José Guimarães (PT) | fev/2023 a abr/2026 | 99,0 | 99,5 | governista |
| Governo | Paulo Pimenta (PT) | desde abr/2026 | 97,1 | 89,2 | governista |
| Oposição | Carlos Jordy (PL) | mar/2023 a abr/2024 | 8,9 | 5,2 | oposição |
| Oposição | Filipe Barros (PL) | abr/2024 a fev/2025 | 9,8 | 6,0 | oposição |
| Oposição | Zucco (PL) | fev/2025 a dez/2025 | 10,2 | 7,0 | oposição |
| Oposição | Cabo Gilberto Silva (PL) | desde dez/2025 | 10,1 | 6,8 | oposição |
| Minoria | Eduardo Bolsonaro (PL) | mar/2023 a fev/2024 | 7,3 | 1,7 | oposição |
| Minoria | Bia Kicis (PL) | fev/2024 a fev/2025 | 10,5 | 7,6 | oposição |
| Minoria | Caroline de Toni (PL) | fev/2025 a nov/2025 | 7,8 | 2,5 | oposição |
| Minoria | Chris Tonietto (PL) | nov/2025 a dez/2025 | 8,6 | 3,8 | oposição |
| Minoria | Gustavo Gayer (PL) | desde dez/2025 | 7,2 | 1,3 | oposição |

Medianas dos partidos pedidos (T05, partido atual): PT 98,1 · PSOL 84,7 · MDB 80,4 · PSD 78,7 · UNIÃO 74,8 · PP 74,8 · REPUBLICANOS 73,2 · PL 12,6 · NOVO 11,3.

A ordem esperada se confirma: a esquerda da base no topo, o centro entre 73 e 81, e PL e Novo no fundo. Paulo Pimenta fica no percentil 89, e não no topo, porque a legislatura inteira inclui o período anterior à liderança. Desde abril de 2026, o voto dele é o próprio voto de referência.

## 2. Comparação externa

### 2.1 Radar do Congresso: a medida comparável é o IAG simples, não a presença

A T07a registrou, com base no texto do site, que o Radar conta a ausência contra o deputado. Os dados dizem o contrário:

- O número de votações de cada deputado no Radar é praticamente o número de votos que ele de fato deu nas nossas votações elegíveis. A mediana da razão é 1,003 (de 0,94 a 1,41).
- Esse número fica bem abaixo das oportunidades de presença.
- O total confirma: o Radar soma 292.306 votos de deputado em 2023–2025. Nós temos 284.286 votos válidos no IAG e 358.381 oportunidades de presença.

**Na prática, o Radar deixa a ausência fora**, como o IAG. Por isso a comparação principal usa o IAG simples: sem pesos e com a ausência fora, que é o que o Radar faz.

Período: fev/2023 a dez/2025, porque o Radar não tem 2026. Entram os 497 deputados com 30 ou mais votações no Radar. A ligação foi feita pelo id da Câmara e todos os 500 deputados do Radar foram ligados.

| Nossa medida | Pearson | Spearman | Diferença média (nós − Radar) | Diferença média absoluta | Deputados com diferença > 5 |
|---|---|---|---|---|---|
| **IAG simples** | **0,998** | **0,997** | **+1,0** | **1,2** | **45** |
| IAG ponderado | 0,995 | 0,992 | −5,9 | 6,1 | 240 |
| Presença na posição (regra do Radar) | 0,901 | 0,877 | −14,7 | 14,7 | 389 |
| Presença na posição (nossa regra) | 0,888 | 0,871 | −14,0 | 14,5 | 384 |

![Radar contra IAG simples e presença](T07-radar-vs-iag.png)

**Por ano, IAG simples**

| Ano | Deputados | Pearson | Diferença média | Radar, Câmara | Nosso IAG simples, Câmara |
|---|---|---|---|---|---|
| 2023 | 467 | 0,995 | +2,0 | 72,6 | 74,8 |
| 2024 | 465 | 0,995 | +1,8 | 70,6 | 72,8 |
| 2025 | 478 | 1,000 | −0,1 | 66,4 | 66,4 |
| 2023–2025 | 497 | 0,998 | +1,0 | 69,5 | 70,8 |

**Por partido (partido atual, como no Radar), 2023 a 2025**

| Partido | Deputados | Radar | Nosso IAG simples | Diferença |
|---|---|---|---|---|
| REDE | 2 | 97,6 | 97,7 | +0,1 |
| PT | 62 | 97,5 | 97,6 | +0,1 |
| PCdoB | 10 | 96,8 | 96,9 | +0,1 |
| PV | 6 | 95,8 | 95,7 | 0,0 |
| PSB | 17 | 92,1 | 92,1 | +0,1 |
| PDT | 9 | 88,7 | 88,8 | +0,2 |
| AVANTE | 5 | 88,5 | 88,3 | −0,2 |
| PSOL | 12 | 84,2 | 83,8 | −0,4 |
| MDB | 38 | 78,3 | 78,3 | +0,1 |
| PSD | 46 | 78,1 | 78,6 | +0,5 |
| CIDADANIA | 2 | 77,5 | 77,7 | +0,2 |
| UNIÃO | 50 | 73,9 | 74,3 | +0,5 |
| REPUBLICANOS | 41 | 72,5 | 73,5 | +1,0 |
| PP | 45 | 71,7 | 72,2 | +0,5 |
| PODE | 26 | 70,1 | 70,4 | +0,4 |
| SOLIDARIEDADE | 4 | 69,9 | 69,8 | −0,1 |
| PSDB | 16 | 69,5 | 70,4 | +0,9 |
| PRD | 3 | 65,1 | 67,8 | +2,7 |
| PL | 97 | 29,8 | 33,9 | +4,1 |
| MISSÃO | 1 | 23,6 | 25,4 | +1,9 |
| NOVO | 5 | 18,9 | 25,8 | +6,8 |

**Diferenças acima de 5 pontos.**

- Nenhum partido passa de 5 pontos, exceto o Novo (+6,8).
- Entre os deputados, 45 de 497 passam de 5 pontos, quase todos de PL e Novo e sempre com o nosso valor acima do Radar. As maiores: Priscila Costa (PL) +17,0, Coronel Fernanda (PL) +8,5, Gilson Marques (Novo) +7,9, Delegado Éder Mauro (PL) +7,8, Capitão Alberto Neto (PL) +7,3, Adriana Ventura (Novo) +7,3, Marcel van Hattem (Novo) +7,2. A lista completa está em `T07-radar-por-deputado.csv`.

Causa provável:

- Para esses deputados, o Radar conta mais votações do que nós. Coronel Fernanda tem 748 no Radar e 631 aqui; Priscila Costa tem 114 e 81.
- As votações a mais são votos contra o governo. O Radar tem 1.444 votações em 2023–2025; nós temos 1.001 votações nominais do Plenário nesse período, das quais 781 são elegíveis. O Radar, portanto, usa um conjunto maior de votações.
- Testei uma hipótese concreta: o Radar contaria a ausência em votação com orientação de obstrução do partido. Ela não explica a diferença (correlação de 0,03 entre as votações a mais e essas ausências).
- O Radar não publica a lista das votações que usa, então a diferença residual fica sem explicação fechada. Ela afeta só o nível da oposição, não a ordem: o Spearman é 0,997.

### 2.2 Outras referências

| Fonte | Número externo | Nosso número no mesmo recorte | Leitura |
|---|---|---|---|
| Arko Advice, maio de 2024 (52 votações) | 46,47% votaram com o governo | presença na posição 45,1% (32 votações); IAG simples 55,1 | Bate com a presença na posição (−1,4 ponto), o que indica que a Arko conta a ausência contra. Maio de 2024 é também o mês mais baixo da nossa série até então (só junho e julho de 2025 ficam abaixo). |
| Arko Advice, abril de 2023 | 46,39% | presença na posição 43,4% (8 votações) | Diferença de 3 pontos, com poucas votações no mês. |
| Ética Inteligência Política, 1º semestre de 2025 e de 2026 | 58% → 38,1% | IAG simples agregado: 71,1 → 73,2; presença na posição: 53,0 → 58,5 | **Não bate.** Não vemos a queda em 2026. A Ética não descreve o método (ver 2.3). |
| Estadão, jun/2025 (base com ministérios) | 72% | não comparado | O recorte de "partidos com ministério" e o período não estão definidos na fonte. |
| Genial/Quaest, out–dez/2025 (pesquisa com 167 deputados) | 32% se dizem governo, 28% independentes, 35% oposição | faixas na legislatura: governista 24,8%, alinhado 33,2%, independente 12,9%, oposicionista moderado 9,4%, oposição 19,8% | Não é medida de voto. A oposição declarada (35%) fica perto da soma das duas faixas de oposição (29,2%). |

### 2.3 A tendência de 2026

A mediana da Câmara na janela móvel de 12 meses cai de cerca de 85 (meados de 2025) para 62 (janela dez/2025–nov/2026) e volta a 81 na janela do ano de 2026.

O salto do último ponto tem uma explicação mecânica:

- Em 2026, ano eleitoral, houve só 118 votações elegíveis, contra 319 em 2025.
- A janela que fecha em novembro de 2026 ainda inclui dezembro de 2025: 34 votações disputadas, com IAG agregado de 54,7, que pesam mais que todo o segundo semestre de 2026.
- Quando dezembro de 2025 sai da janela, a mediana sobe.

O número da Ética (38,1% no 1º semestre de 2026) não aparece em nenhuma medida nossa. Sem o método publicado, não dá para dizer se ela mede votos, vitórias do governo ou outro recorte. Fica registrado como divergência não explicada.

![Mediana da Câmara na janela móvel](T07-tendencia-mediana.png)

## 3. Sensibilidade

Legislatura, 630 deputados com amostra suficiente, com os mesmos cortes de faixa da T06. O recálculo da versão oficial reproduz `ouro.iag` exatamente (há um teste para isso).

| Variação | Spearman com o oficial | Diferença média | Mudam de faixa |
|---|---|---|---|
| (a) sem pesos (IAG simples) | 0,9925 | +7,1 | 218 |
| (b) requerimentos excluídos | 0,9949 | +0,2 | 37 |
| (c) requerimentos procedimentais com relevância 1 | 0,9989 | −0,1 | 13 |
| (d) ausência contando contra (ponderado) | 0,9187 | −12,3 | 323 |

![Sensibilidade](T07-sensibilidade.png)

Leitura:

- A ordem dos deputados é robusta às escolhas de método (a, b, c), com Spearman de 0,99 ou mais.
- O peso dado aos requerimentos quase não muda o resultado: com (c), 13 deputados mudam de faixa.
- As variações (a) e (d) mudam a escala, não só a ordem:
  - Sem pesos, a oposição sobe cerca de 15 pontos, porque passa a contar por inteiro as votações consensuais, onde acompanha o governo.
  - Com a ausência contra, todos descem.
  - Como os cortes da T06 foram feitos na escala do ponderado, muitas mudanças de faixa nessas duas variações são deslocamento de escala.
- A correlação de 0,92 em (d) mostra que a ausência muda a leitura de parte dos deputados. É por isso que o índice de presença na posição sai ao lado da nota.

**Deputados com aviso (mudam de faixa em duas ou mais variações): 77.** Gravados em `ouro.validacao_sensibilidade` (coluna `aviso_sensibilidade`). Destes, 19 têm menos de 100 votações. Por faixa oficial:

- **oposição (2):** Sérgio Turra (PP-RS); Pastor Gil (PL-MA).
- **oposicionista moderado (9):** Pedro Lupion (REPUBLICANOS-PR); Sonize Barbosa (PL-AP); Carmen Zanotto (CIDADANIA-SC); Vermelho (PL-PR); David Soares (PODE-SP); João Carlos (REPUBLICANOS-AM); Gilberto Nascimento (PODE-SP); Elmano Férrer (PP-PI); Luisa Canziani (UNIÃO-PR).
- **independente (25):** Ilacir Bicalho (REPUBLICANOS-MG); Sandro Alex (PSD-PR); Pinheirinho (PP-MG); Beto Pereira (REPUBLICANOS-MS); Darci de Matos (PSD-SC); Dr Fabio Rueda (UNIÃO-AC); Stefano Aguiar (PSD-MG); Amom Mandel (REPUBLICANOS-AM); Sergio Souza (MDB-PR); Chiquinho Brazão (S.PART.-RJ); Alex Manente (CIDADANIA-SP); Duarte Gonçalves Jr (REPUBLICANOS-MG); Aécio Neves (PSDB-MG); Ismael Alexandrino (PSD-GO); Milton Vieira (REPUBLICANOS-SP); Glaustin da Fokus (PODE-GO); Alexandre Leite (UNIÃO-SP); Vinicius Carvalho (PL-SP); Ricardo Silva (PSD-SP); Danilo Forte (PP-CE); Carlos Gomes (REPUBLICANOS-RS); Ribamar Silva (PODE-SP); Délio Pinheiro (PDT-MG); Paulo Abi-Ackel (PSDB-MG); Newton Cardoso Jr (MDB-MG).
- **alinhado (32):** Lêda Borges (REPUBLICANOS-GO); Weliton Prado (PSD-MG); Julio Cesar Ribeiro (REPUBLICANOS-DF); Marcelo Crivella (REPUBLICANOS-RJ); Marco Bertaiolli (PSD-SP); Júnior Ferrari (PSD-PA); Arthur Lira (PP-AL); Rosangela Gomes (REPUBLICANOS-RJ); Vavá (AVANTE-MG); Fábio Henrique (UNIÃO-SE); Heitor Schuch (PSD-RS); Amanda Gentil (PP-MA); Júlio Cesar (PSD-PI); Celso Sabino (PDT-PA); Hugo Motta (REPUBLICANOS-PB); Nely Aquino (PODE-MG); Luis Tibé (AVANTE-MG); Renilce Nicodemos (MDB-PA); Domingos Neto (PSD-CE); Luciano Bivar (MDB-PE); Helena Lima (PSD-RR); Júlio Oliveira (PP-TO); Ruy Carneiro (PODE-PB); Romero Rodrigues (PODE-PB); Mário Negromonte Jr. (PSB-BA); Murilo Galdino (REPUBLICANOS-PB); Guilherme Uchoa (PSD-PE); Neto Carletto (AVANTE-BA); Paulo Lemos (PT-AP); Marreca Filho (PODE-MA); Átila Lins (PSD-AM); Castro Neto (MDB-PI).
- **governista (9):** Duda Salabert (PSOL-MG); Rafael Brito (MDB-AL); Sérgio Brito (PSD-BA); Dr. Gonçalo (PODE-MA); Hildo do Candango (REPUBLICANOS-GO); Fabio Reis (PSD-SE); Eliane Braz (PSD-CE); Aliel Machado (PV-PR); Nelinho Freitas (MDB-CE).

A tabela completa, com o valor de cada variação, está em `T07-sensibilidade-por-deputado.csv`.

## 4. Auditoria amostral

`T07-auditoria-amostral.xlsx` tem três abas:

- **Leia-me:** regras de codificação e como conferir.
- **Votações:** as 20 votações sorteadas (semente 20261211), com data, proposição, descrição, se é requerimento, orientação do governo (normalizada e original), placar, pesos e links. Os links são o evento no site da Câmara, a página da proposição e a API de votos e de orientações. Há colunas vazias para conferir a orientação e o placar.
- **Votos:** 5 votos registrados de cada votação (100 no total; ausentes fora do sorteio), com o deputado, o partido da época, o voto, a codificação no IAG e colunas vazias para conferir o voto e a codificação.

O sorteio cobre 2023 a 2026, orientações Sim e Não, projetos, PLP, PEC e requerimentos (urgência e outros).

## Ajustes recomendados (não aplicados; aguardam decisão do Luiz)

1. **Regra do aviso de sensibilidade. Decidido pelo Luiz em 11/12/2026:** o aviso vale, por enquanto, só para quem muda de faixa com outro peso para os requerimentos, ou seja, nas variações (b) ou (c). São 49 deputados. O intervalo atravessando um corte não gera aviso. Está aplicado em `parametros.VARIACOES_AVISO` (parâmetros versão 1.1), em `ouro.validacao_sensibilidade` e no painel. Proposta original: Como especificada, a regra marca 77 deputados. Em 30 deles, as duas mudanças vêm só de (a) e (d), que deslocam a escala inteira. *Sugestão:* dar o aviso quando o deputado muda de faixa em (b) ou (c), que estão na mesma escala (49 deputados), ou quando o intervalo bootstrap atravessa um corte (240, ver T06). *Alternativa:* manter a regra do plano como está.
2. **Corrigir a premissa sobre o Radar.** Na nota metodológica e nas instruções, o Radar deve aparecer comparado com o **IAG simples**: na prática ele deixa a ausência fora. Hoje está registrado como comparável à presença na posição.
3. **Diferença da oposição contra o Radar.** O nosso IAG simples fica 4 a 7 pontos acima do Radar para PL e Novo, porque o Radar usa mais votações (1.444 contra 1.001 nominais em 2023–2025). *Sugestão:* pedir ao Congresso em Foco a lista das votações e registrar a diferença na nota como limitação conhecida.
4. **2026 com poucas votações.** São 118 votações elegíveis no ano eleitoral. *Sugestão:* que o painel mostre o número de votações do período ao lado da nota e destaque a janela móvel com cuidado nos meses finais.
5. **Ética Inteligência Política.** Registrar na nota como referência não comparável (método não publicado) e não usá-la como validação.
