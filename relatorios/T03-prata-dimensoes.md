# T03 · Prata: deputados, exercício, líderes e proposições

Gerado em 11/12/2026. Código: `src/iag/ingestao/api.py` (coleta) e `src/iag/prata/dimensoes.py` (`make transform`). As respostas da API ficam guardadas como vieram (JSONB) em `bronze.api_deputados`, `bronze.api_lideres`, `bronze.api_deputados_historico`, `bronze.api_proposicoes`, `bronze.api_proposicoes_autores` e `bronze.api_proposicoes_tramitacoes`.

## Resumo

| Tabela | Linhas | Conteúdo |
|---|---:|---|
| `prata.deputados` | 649 | Deputados da legislatura 57 (API), com nome civil, sexo e nascimento do CSV. 645 votaram ao menos uma vez |
| `prata.deputados_historico` | 2.902 | Períodos com início, fim, situação, condição eleitoral, partido e UF, recortados ao período do IAG |
| `prata.lideres` | 672 | Líderes e vice-líderes do Governo, da Maioria, da Minoria e da Oposição na Câmara, com datas |
| `prata.proposicoes` | 529 | Proposições ligadas às votações, com autores, `iniciativa_executivo` e `urgencia_presidencial_alguma_vez` |
| `prata.proposicoes_autores` | 3.977 | Autores de cada proposição |
| `prata.votacao_urgencia` | 1.151 | Urgência presidencial (art. 64 da CF) na data de cada votação, pela proposição principal |
| `prata.ministros` | 33 | Períodos de licença para exercer cargo de Ministro de Estado |

A coleta respeitou o limite de 5 requisições por segundo. A API da Câmara derrubou conexões várias vezes, então a coleta usa 5 tentativas com espera crescente e retoma só as chaves que faltam. Todas as 649 consultas de histórico e as 529 de proposições foram atendidas, sem nenhum 404.

## Deputados, suplentes e partidos

- 649 deputados passaram pela legislatura 57. 645 votaram em votações nominais do Plenário. Os 4 que nunca votaram assumiram ministério ou cargo logo na posse: Enio Verri, Jhonatan de Jesus, Alexandre Padilha e Luiz Marinho.
- 115 deputados exerceram o mandato como suplentes em algum momento.
- **Trocas de partido**: 335 mudanças de sigla no histórico, de 183 deputados (o número inclui fusões e federações registradas como alteração). Nos votos, 171 deputados aparecem com mais de um partido ao longo do tempo. `prata.votos.partido` traz o partido da época de cada voto.

## Líderes do Governo

| Líder do Governo na Câmara | id | Início | Fim |
|---|---|---|---|
| José Guimarães (PT-CE) | 141470 | 1/2/2023 | 14/4/2026 |
| Paulo Pimenta (PT-RS) | 74400 | 14/4/2026 | em curso |

Houve 41 registros de vice-líder do Governo. Em todo o período há um só Líder do Governo por data, conferido por teste. Na API a bancada se chama `Governo na CD`. `prata.lideres` também traz os líderes da Maioria (Aguinaldo Ribeiro, André Figueiredo, Arlindo Chinaglia, Silvio Costa Filho), da Minoria e da Oposição.

## Proposições do Executivo e urgência presidencial

- **Grafia do autor Executivo**: `nome = 'Poder Executivo'`, `tipo = 'Órgão do Poder Executivo'`, `codTipo = 30000`. É a única forma que aparece, tanto na API quanto no CSV. A regra usa `codTipo = 30000`.
- **Proposições do Executivo votadas**: 75 de 529. São 31 PL, 11 PLP, todas as 28 MPV, 3 PEC e 2 MSC. Estão em 238 das 899 votações elegíveis.
- **Urgência presidencial** (`Urgência (Art. 64, CF)` no regime de alguma tramitação): aparece em 17 proposições (16 PL e 1 PLP), todas também de iniciativa do Executivo. Atinge 54 votações: 21 em 2023, 10 em 2024, 18 em 2025 e 5 em 2026.
  - Regra adotada: `urgencia_presidencial_pedida` é verdadeira quando houve uma tramitação com esse regime até a data da votação. Em todas as 54 votações a urgência ainda estava em vigor na data.
  - Como toda matéria com urgência presidencial já é de iniciativa do Executivo, a decisão de 11/12 não muda nenhum peso nos dados atuais. A regra fica no código para o caso de aparecer uma exceção.
- As 138 proposições anteriores a 2023, que faltavam no CSV (T01), vieram da API. Nenhuma votação ficou sem proposição principal cadastrada.

## Ministros

`prata.ministros` traz 33 períodos de licença com o status "Ministro de Estado", de 14 deputados: Paulo Teixeira, Sônia Guajajara, Luiz Marinho, Alexandre Padilha, Paulo Pimenta, Juscelino Filho, Daniela do Waguinho, Marina Silva, Silvio Costa Filho, André Fufuca, Celso Sabino, Gleisi Hoffmann, Guilherme Boulos e José Guimarães (desde 14/4/2026). Os períodos se repartem quando há reassunções curtas, por exemplo para votar ou no início de cada sessão legislativa.

**Limite do dado**: o histórico diz que a licença foi para exercer o cargo de Ministro de Estado, mas não diz qual ministério. Se a pasta for necessária, as fontes possíveis são os decretos de nomeação no Diário Oficial da União e as páginas dos ministérios. Não as usei, para não misturar fontes sem conferência.

## Teste: voto × período de exercício

- Regra de casamento: o voto casa com um período de exercício que cobre **o dia** do voto. O histórico registra licenças e saídas com hora, às vezes à meia-noite do próprio dia ou com data retroativa, e na comparação por horário exato 41 votos caíam fora.
- Resultado: dos 467.285 votos, **467.255 casam**. Não há voto com mais de um período de exercício no mesmo instante, e os períodos de um mesmo deputado não se sobrepõem.
- **Casos sem correspondência (30 votos, 6 deputados)**: em todos, a licença começa no dia do voto ou antes, e mesmo assim o deputado votou. É licença registrada à meia-noite do dia ou com data retroativa.

| Deputado (id) | Dia do voto | Votos | Situação no histórico |
|---|---|---:|---|
| Carla Zambelli (204507) | 29/5/2025 | 7 | licença desde 29/5/2025 00h00 |
| Carla Zambelli (204507) | 2/6/2025 | 2 | licença desde 29/5/2025 |
| Murilo Galdino (220584) | 28/5/2026 | 8 | licença desde 27/5/2026 23h55 |
| Dayany Bittencourt (220659) | 9/2/2026 | 7 | licença desde 2/2/2026 |
| Eduardo Velloso (220589) | 13/12/2023 | 4 | licença desde 13/12/2023 00h00 |
| Junior Lourenço (204574) | 5/12/2023 | 2 | licença desde 4/12/2023 |

- **Regra para a T04**: o voto registrado prevalece. O deputado que votou entra na votação mesmo que o histórico o dê como licenciado no dia. Ausência (presença 0) só vale para quem estava em exercício no dia, pelo histórico, e não votou.
