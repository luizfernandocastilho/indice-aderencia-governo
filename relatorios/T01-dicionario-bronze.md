# T01 · Dicionário bronze e reconhecimento das colunas

Gerado em 11/12/2026 a partir das cargas feitas no computador do Luiz (fonte: `https://dadosabertos.camara.leg.br/arquivos/{conjunto}/csv/{conjunto}-{ano}.csv`). Os números abaixo foram conferidos nos dados carregados em `bronze`.

## Resumo

- 7 conjuntos anuais de 2023 a 2026 e o arquivo `deputados` carregados: 29 cargas, 1.638.197 linhas. Os arquivos de 2027 ainda não existem na fonte (HTTP 404) e isso ficou registrado em `bronze._log_cargas` com situação `inexistente`.
- Todos os arquivos vêm em UTF-8 com BOM e separador `;`, com aspas duplas.
- A carga é idempotente. Rodar `make ingest` de novo baixou tudo outra vez, achou o mesmo SHA-256 e registrou `sem_mudanca` sem recarregar.
- O servidor da Câmara corta conexões no meio dos arquivos grandes. O download retoma do byte em que parou (cabeçalho `Range`) e só conta tentativa quando nenhum byte novo chega (3 tentativas, espera de 2 e 4 s).
- As tabelas têm nomes em minúsculas com `_` (`votacoesOrientacoes` vira `bronze.votacoes_orientacoes`) e as colunas mantêm a grafia original, então devem ser citadas entre aspas (`"idVotacao"`).

## Contagem de linhas por ano

| Conjunto | 2023 | 2024 | 2025 | 2026 | 2027 |
|---|---:|---:|---:|---:|---|
| votacoes | 10.846 | 10.372 | 13.826 | 10.295 | não existe |
| votacoesOrientacoes | 4.359 | 4.361 | 4.947 | 2.357 | não existe |
| votacoesVotos | 128.679 | 116.400 | 175.067 | 64.656 | não existe |
| votacoesObjetos | 57.239 | 60.950 | 102.038 | 48.477 | não existe |
| votacoesProposicoes | 8.806 | 7.458 | 10.332 | 7.971 | não existe |
| proposicoes | 62.440 | 61.541 | 107.591 | 59.060 | não existe |
| proposicoesAutores | 164.956 | 97.129 | 154.583 | 73.570 | não existe |
| deputados (sem ano) | 7.891 | | | | |

Votações do Plenário (`siglaOrgao = 'PLEN'`), nominais e com orientação do Governo:

| Ano do arquivo | Votações PLEN | Nominais | Governo orientou Sim | Não | Obstrução | Liberado | Bancada listada sem orientação | Elegíveis (Sim, Não, Obstrução) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 2023 | 1.090 | 300 | 145 | 93 | 0 | 12 | 50 | 238 |
| 2024 | 2.144 | 273 | 134 | 90 | 0 | 7 | 42 | 224 |
| 2025 | 2.041 | 429 | 182 | 134 | 3 | 10 | 99 | 319 |
| 2026 | 1.879 | 151 | 77 | 42 | 0 | 0 | 32 | 119 |
| **Total** | **7.154** | **1.153** | **538** | **359** | **3** | **29** | **223** | **900** |

Os 900 elegíveis são uma contagem preliminar. A T02 ainda tira as votações secretas (ver P3) e aplica as demais regras.

## Respostas às 5 perguntas

**1. Bancada do Governo.** No arquivo de orientações ela aparece como `siglaBancada = 'Governo'`, sem variações. As outras bancadas transversais são `Maioria`, `Minoria` e `Oposição`. A coluna `uriBancada` vem vazia para todas elas. Cada par (`idVotacao`, `siglaBancada`) aparece uma vez só. Na API de líderes a mesma bancada se chama `Governo na CD`. Em todas as 1.152 votações do Plenário com linha do Governo também há linha da Maioria. As duas concordam em 698 casos (441 Sim/Sim e 257 Não/Não), e 151 vezes o Governo orientou enquanto a Maioria ficou sem orientação.

**2. Valores da orientação** (todas as bancadas): `Sim` (6.645), `Não` (5.748), vazio (2.332), `Obstrução` (658) e `Liberado` (641). Não aparecem `Abstenção` nem `Art. 17`. O valor vazio quer dizer que a bancada está listada sem orientação. Para o Governo no Plenário: Sim 538, Não 359, vazio 223, Liberado 29 e Obstrução 3.

**3. Valores do voto individual**: `Sim` (285.015), `Não` (191.322), `Obstrução` (5.335), `Abstenção` (1.175), `Artigo 17` (1.068) e vazio (887). Art. 17 vem escrito `Artigo 17`. Todos os 887 votos vazios caem em duas votações secretas do Plenário (ver P3). Ausência não aparece como valor: o deputado ausente simplesmente não tem linha.

**4. Plenário e votações nominais.** O Plenário é `siglaOrgao = 'PLEN'` (`idOrgao = '180'`) em `votacoes` e em `votacoesOrientacoes`. Os arquivos de votos não trazem órgão, por isso é preciso ligar com `votacoes` por `idVotacao`. Uma votação é nominal quando tem linhas em `votacoesVotos`. A verificação cruzada confirma: toda votação do Plenário com `votosSim + votosNao > 0` tem votos individuais, e toda votação com orientação tem votos individuais. As simbólicas não têm votos nem orientações. Os votos individuais vão de 14/3/2023 a 10/12/2026, todos com `deputado_idLegislatura = 57`. O arquivo de 2023 também traz votações de 9/1 a 31/1/2023 (fim da 56ª), mas nenhuma é nominal.

**5. Chave.** `idVotacao` (texto no formato `NNNNNNN-NN`, como `2374400-121`) liga `votacoesOrientacoes`, `votacoesVotos`, `votacoesObjetos` e `votacoesProposicoes` a `votacoes.id`. Não há órfãos: todo `idVotacao` de votos e de orientações existe em `votacoes`. Nas proposições a chave é `proposicao_id` (em `votacoesProposicoes` e `votacoesObjetos`), que corresponde a `proposicoes.id` e a `proposicoesAutores.idProposicao`. Deputados se ligam por `deputado_id`, que corresponde ao fim de `deputados.uri`, porque o arquivo `deputados` não tem coluna `id`.

## Diferenças em relação à proposta e pontos para as próximas tasks

- **P1. Proposições antigas.** Das 530 proposições ligadas às votações orientadas pelo Governo no Plenário, 138 foram apresentadas antes de 2023 e não estão em `proposicoes-2023..2026`. Sem elas não dá para saber, por exemplo, se um PL antigo é de iniciativa do Executivo. Sugestão para a T03: buscar só esses ids pela API (`/proposicoes/{id}` e `/proposicoes/{id}/autores`) e gravar em bronze, ou carregar os arquivos anuais anteriores.
- **P2. Urgência presidencial (decisão de 11/12).** O CSV de proposições só traz o regime do último status (`ultimoStatus_regime`). Nele, `Urgência (Art. 64, CF)` aparece em 33 proposições e `Urgência (Art. 62, CF)`, das MPVs, em 253. Como a urgência pode ser retirada depois, a T03 deve olhar as tramitações (`/proposicoes/{id}/tramitacoes`) ou as mensagens (`MSC`) para saber se havia urgência na data da votação.
- **P3. Votações secretas.** `2576389-4` (29/10/2025) e `2645346-18` (2/9/2026, PDL de indicação de autoridade) têm todos os votos em branco. A segunda tem orientação `Sim` do Governo. A T02 deve tirar essas votações, já que o voto individual não é público.
- **P4. Votação com mais de uma proposição.** Em 93 das 1.152 votações orientadas pelo Governo, `votacoesProposicoes` traz duas proposições. A T03/T04 precisa de uma regra para escolher a proposição principal ao dar o peso de relevância (por exemplo, a de maior relevância, ou `votacoes.ultimaApresentacaoProposicao_idProposicao`).
- **P5. Votações em comissões.** Há votações nominais com orientação em comissões, como CCJC (285). Elas ficam fora do IAG, como previsto.
- **P6. Bancada listada sem orientação.** 223 votações do Plenário trazem a linha do Governo com `orientacao` vazia. Pelo método elas ficam fora ("sem orientação").
- **P7. Ano 0.** `proposicoes` tem 158.116 linhas com `ano = 0`, que são pareceres, requerimentos internos e outros documentos acessórios.
- **P8. Ausência.** A ausência sai da diferença entre deputados em exercício na data e os votos registrados, o que depende da T03 (exercício).

---

# Parte automática (gerada por `python -m iag.ingestao.dicionario`)

Exemplos são os 3 valores mais frequentes; textos longos foram cortados em 60 caracteres.

## Cargas (última por conjunto e ano)

| Conjunto | Ano | Tabela | Situação | Linhas | Bytes | SHA-256 (12) | Encoding | Sep. | BOM |
|---|---|---|---|---:|---:|---|---|---|---|
| deputados | — | bronze.deputados | carregado | 7.891 | 1.374.025 | 69520f9e1b02 | utf-8 | ; | sim |
| proposicoes | 2023 | bronze.proposicoes | carregado | 62.440 | 52.267.597 | 0941e936fb5e | utf-8 | ; | sim |
| proposicoes | 2024 | bronze.proposicoes | carregado | 61.541 | 53.097.409 | 84cb2d79aacd | utf-8 | ; | sim |
| proposicoes | 2025 | bronze.proposicoes | carregado | 107.591 | 90.244.722 | 9e6395c4814a | utf-8 | ; | sim |
| proposicoes | 2026 | bronze.proposicoes | carregado | 59.060 | 50.712.464 | 5f030108f79a | utf-8 | ; | sim |
| proposicoes | 2027 | bronze.proposicoes | inexistente |  |  |  |  |  |  |
| proposicoesAutores | 2023 | bronze.proposicoes_autores | carregado | 164.956 | 42.276.976 | 6fd7ebbef621 | utf-8 | ; | sim |
| proposicoesAutores | 2024 | bronze.proposicoes_autores | carregado | 97.129 | 24.402.636 | 8ad4edeeb0ed | utf-8 | ; | sim |
| proposicoesAutores | 2025 | bronze.proposicoes_autores | carregado | 154.583 | 38.940.156 | f55bb2733549 | utf-8 | ; | sim |
| proposicoesAutores | 2026 | bronze.proposicoes_autores | carregado | 73.570 | 18.319.946 | ef62995c8ac4 | utf-8 | ; | sim |
| proposicoesAutores | 2027 | bronze.proposicoes_autores | inexistente |  |  |  |  |  |  |
| votacoes | 2023 | bronze.votacoes | carregado | 10.846 | 6.705.050 | ffccffb60149 | utf-8 | ; | sim |
| votacoes | 2024 | bronze.votacoes | carregado | 10.372 | 6.270.874 | 5479d4b89a93 | utf-8 | ; | sim |
| votacoes | 2025 | bronze.votacoes | carregado | 13.826 | 8.764.563 | 3b77fbc787ab | utf-8 | ; | sim |
| votacoes | 2026 | bronze.votacoes | carregado | 10.295 | 6.249.231 | 4bd061a24b75 | utf-8 | ; | sim |
| votacoes | 2027 | bronze.votacoes | inexistente |  |  |  |  |  |  |
| votacoesObjetos | 2023 | bronze.votacoes_objetos | carregado | 57.239 | 26.315.755 | 78a0dd3ab279 | utf-8 | ; | sim |
| votacoesObjetos | 2024 | bronze.votacoes_objetos | carregado | 60.950 | 27.222.248 | 240b2739dc1a | utf-8 | ; | sim |
| votacoesObjetos | 2025 | bronze.votacoes_objetos | carregado | 102.038 | 45.041.058 | 184d94410f39 | utf-8 | ; | sim |
| votacoesObjetos | 2026 | bronze.votacoes_objetos | carregado | 48.477 | 21.835.176 | 4bb6d95cc125 | utf-8 | ; | sim |
| votacoesObjetos | 2027 | bronze.votacoes_objetos | inexistente |  |  |  |  |  |  |
| votacoesOrientacoes | 2023 | bronze.votacoes_orientacoes | carregado | 4.359 | 1.052.068 | c5a9a1e2f05a | utf-8 | ; | sim |
| votacoesOrientacoes | 2024 | bronze.votacoes_orientacoes | carregado | 4.361 | 1.023.616 | 1c73c8d5bc72 | utf-8 | ; | sim |
| votacoesOrientacoes | 2025 | bronze.votacoes_orientacoes | carregado | 4.947 | 1.095.383 | 85242e9a9ccb | utf-8 | ; | sim |
| votacoesOrientacoes | 2026 | bronze.votacoes_orientacoes | carregado | 2.357 | 559.973 | 67adadf0603f | utf-8 | ; | sim |
| votacoesOrientacoes | 2027 | bronze.votacoes_orientacoes | inexistente |  |  |  |  |  |  |
| votacoesProposicoes | 2023 | bronze.votacoes_proposicoes | carregado | 8.806 | 4.730.242 | 3b7d890f8bdb | utf-8 | ; | sim |
| votacoesProposicoes | 2024 | bronze.votacoes_proposicoes | carregado | 7.458 | 3.872.962 | 6876538f566a | utf-8 | ; | sim |
| votacoesProposicoes | 2025 | bronze.votacoes_proposicoes | carregado | 10.332 | 5.001.472 | 57caf4a3bb9d | utf-8 | ; | sim |
| votacoesProposicoes | 2026 | bronze.votacoes_proposicoes | carregado | 7.971 | 4.013.882 | 45d84793d5af | utf-8 | ; | sim |
| votacoesProposicoes | 2027 | bronze.votacoes_proposicoes | inexistente |  |  |  |  |  |  |
| votacoesVotos | 2023 | bronze.votacoes_votos | carregado | 128.679 | 42.793.597 | 1a8573a51bb7 | utf-8 | ; | sim |
| votacoesVotos | 2024 | bronze.votacoes_votos | carregado | 116.400 | 38.680.746 | 8636ad0b9a94 | utf-8 | ; | sim |
| votacoesVotos | 2025 | bronze.votacoes_votos | carregado | 175.067 | 58.233.239 | 3947bbacff2e | utf-8 | ; | sim |
| votacoesVotos | 2026 | bronze.votacoes_votos | carregado | 64.656 | 21.480.760 | 7fc85fe2ebff | utf-8 | ; | sim |
| votacoesVotos | 2027 | bronze.votacoes_votos | inexistente |  |  |  |  |  |  |

## bronze.deputados

13 colunas de dados (todas `text`) + `_ano_arquivo`, `_baixado_em`, `_sha256`.

| Coluna | Vazios (%) | Distintos | Exemplos |
|---|---:|---:|---|
| `uri` | 0.0 | 7.891 | https://dadosabertos.camara.leg.br/api/v2/deputados/1009; https://dadosabertos.camara.leg.br/api/v2/deputados/133894; https://dadosabertos.camara.leg.br/api/v2/deputados/130999 |
| `nome` | 0.0 | 7.552 | MONTEIRO DE BARROS; MELO FRANCO; CASTELO BRANCO |
| `idLegislaturaInicial` | 0.0 | 56 | 49; 48; 50 |
| `idLegislaturaFinal` | 0.0 | 56 | 57; 55; 47 |
| `nomeCivil` | 0.0 | 7.866 | José Bonifácio de Andrada e Silva; Paulino José Soares de Souza; Ildefonso Simões Lopes |
| `cpf` | 100.0 | 1 |  |
| `siglaSexo` | 0.0 | 2 | M; F |
| `urlRedeSocial` | 92.7 | 577 | https://www.instagram.com/pastordiniz.ad, https://www.fac...; https://www.instagram.com/yandramourase, https://www.face...; https://twitter.com/cel_armando, https://www.facebook.com... |
| `urlWebsite` | 99.2 | 64 | www.luizcarlosramos.com.br; www.lindomargarcon.com.br; www.deputadoflavianomelo.com.br |
| `dataNascimento` | 11.2 | 6.571 | 1952-01-17; 1944-11-29; 1976-08-26 |
| `dataFalecimento` | 44.7 | 4.192 | 2021-04-03; 1955-09-09; 1941-02-08 |
| `ufNascimento` | 12.2 | 29 | MG; SP; RJ |
| `municipioNascimento` | 17.4 | 1.462 | Rio de Janeiro; São Paulo; Recife |

## bronze.proposicoes

31 colunas de dados (todas `text`) + `_ano_arquivo`, `_baixado_em`, `_sha256`.

| Coluna | Vazios (%) | Distintos | Exemplos |
|---|---:|---:|---|
| `id` | 0.0 | 290.632 | 2427959; 2386400; 2392855 |
| `uri` | 0.0 | 290.632 | https://dadosabertos.camara.leg.br/api/v2/proposicoes/234...; https://dadosabertos.camara.leg.br/api/v2/proposicoes/237...; https://dadosabertos.camara.leg.br/api/v2/proposicoes/238... |
| `siglaTipo` | 0.0 | 91 | RPD; PRL; REQ |
| `numero` | 0.0 | 8.226 | 1; 2; 3 |
| `ano` | 0.0 | 5 | 0; 2025; 2026 |
| `codTipo` | 0.0 | 268 | 190; 328; 139 |
| `descricaoTipo` | 0.0 | 267 | Parecer do Relator; Requerimento de Retirada de Pauta; Projeto de Lei |
| `ementa` | 3.0 | 188.708 | Parecer do Relator, Dep. Marcos Pereira (REPUBLIC-SP), pe...; Parecer do Relator, Dep. Altineu Côrtes (PL-RJ), pela apr...; Requerimento de Votação Nominal |
| `ementaDetalhada` | 99.5 | 1.006 | Altera o Decreto-lei nº 2.848 de 1940.; Altera o Decreto-Lei nº 2.848, de 7 de dezembro de 1940.; Altera o Decreto-Lei nº 2.848, de 7 de Dezembro de 1940. |
| `keywords` | 90.4 | 27.427 | Sustação, decreto, criação, Política Nacional de Educação...; Sustação, Decreto, aumento, Alíquota, Imposto sobre Opera...; Sustação, Decreto, disciplinamento, Uso da força, Arma nã... |
| `dataApresentacao` | 0.0 | 171.058 | 2025-08-14T00:00:00; 2025-06-17T00:00:00; 2025-05-27T00:00:00 |
| `uriOrgaoNumerador` | 0.0 | 177 | https://dadosabertos.camara.leg.br/api/v2/orgaos/180; https://dadosabertos.camara.leg.br/api/v2/orgaos/2003; https://dadosabertos.camara.leg.br/api/v2/orgaos/4 |
| `uriPropAnterior` | 100.0 | 1 |  |
| `uriPropPrincipal` | 30.8 | 48.226 | https://dadosabertos.camara.leg.br/api/v2/proposicoes/244...; https://dadosabertos.camara.leg.br/api/v2/proposicoes/257...; https://dadosabertos.camara.leg.br/api/v2/proposicoes/248... |
| `uriPropPosterior` | 100.0 | 3 | http://legis.senado.leg.br/dadosabertos/materia/PLC/42/2017; http://legis.senado.leg.br/dadosabertos/materia/PLC/49/2018 |
| `urlInteiroTeor` | 0.4 | 276.745 | https://www.camara.leg.br/proposicoesWeb/prop_mostrarinte...; https://www.camara.leg.br/proposicoesWeb/prop_mostrarinte...; https://www.camara.leg.br/proposicoesWeb/prop_mostrarinte... |
| `urnFinal` | 100.0 | 1 |  |
| `ultimoStatus_dataHora` | 0.0 | 113.182 | 2024-11-05T15:00:00; 2023-09-27T00:00:00; 2026-02-26T00:00:00 |
| `ultimoStatus_sequencia` | 0.0 | 165 | 1; 2; 3 |
| `ultimoStatus_uriRelator` | 88.3 | 554 | https://dadosabertos.camara.leg.br/api/v2/deputados/178937; https://dadosabertos.camara.leg.br/api/v2/deputados/204506; https://dadosabertos.camara.leg.br/api/v2/deputados/204372 |
| `ultimoStatus_idOrgao` | 56.0 | 121 | 5470; 180; 4 |
| `ultimoStatus_siglaOrgao` | 56.0 | 120 | 1SECM; PLEN; MESA |
| `ultimoStatus_uriOrgao` | 56.0 | 121 | https://dadosabertos.camara.leg.br/api/v2/orgaos/5470; https://dadosabertos.camara.leg.br/api/v2/orgaos/180; https://dadosabertos.camara.leg.br/api/v2/orgaos/4 |
| `ultimoStatus_regime` | 89.8 | 14 | Ordinário (Art. 151, III, RICD); Art. 223 - CF; Prioridade (Art. 151, II, RICD) |
| `ultimoStatus_descricaoTramitacao` | 0.0 | 95 | Apresentação de Proposição; Análise Parecer; Arquivamento |
| `ultimoStatus_idTipoTramitacao` | 0.0 | 95 | 100; 319; 502 |
| `ultimoStatus_descricaoSituacao` | 56.0 | 63 | Arquivada; Aguardando Providências Internas; Aguardando Remessa ao Arquivo |
| `ultimoStatus_idSituacao` | 56.0 | 64 | 923; 936; 931 |
| `ultimoStatus_despacho` | 0.0 | 106.155 | Encaminhamento de resposta por meio do sistema Infoleg; Parecer do Relator, Dep. Altineu Côrtes (PL-RJ), pela apr...; Parecer do Relator, Dep. Marcos Pereira (REPUBLIC-SP), pe... |
| `ultimoStatus_apreciacao` | 7.1 | 8 | Indefinida; Proposição Sujeita à Apreciação Conclusiva pelas Comissõe...; Proposição Sujeita à Apreciação Conclusiva pelas Comissõe... |
| `ultimoStatus_url` | 30.9 | 185.336 | https://www.camara.leg.br/proposicoesWeb/prop_mostrarinte...; https://www.camara.leg.br/proposicoesWeb/prop_mostrarinte...; https://www.camara.leg.br/proposicoesWeb/prop_mostrarinte... |

## bronze.proposicoes_autores

12 colunas de dados (todas `text`) + `_ano_arquivo`, `_baixado_em`, `_sha256`.

| Coluna | Vazios (%) | Distintos | Exemplos |
|---|---:|---:|---|
| `idProposicao` | 0.0 | 292.075 | 2351506; 2402861; 2438602 |
| `uriProposicao` | 0.0 | 292.075 | https://dadosabertos.camara.leg.br/api/v2/proposicoes/235...; https://dadosabertos.camara.leg.br/api/v2/proposicoes/240...; https://dadosabertos.camara.leg.br/api/v2/proposicoes/243... |
| `idDeputadoAutor` | 9.8 | 993 | 178937; 204506; 220654 |
| `uriAutor` | 0.8 | 1.265 | https://dadosabertos.camara.leg.br/api/v2/deputados/178937; https://dadosabertos.camara.leg.br/api/v2/deputados/204506; https://dadosabertos.camara.leg.br/api/v2/deputados/220654 |
| `codTipoAutor` | 0.0 | 25 | 10000; 2; 30000 |
| `tipoAutor` | 0.0 | 25 | Deputado(a); COMISSÃO PERMANENTE; Órgão do Poder Executivo |
| `nomeAutor` | 0.0 | 1.647 | Altineu Côrtes; Marcos Pereira; Delegado Paulo Bilynskyj |
| `siglaPartidoAutor` | 9.0 | 56 | PL; PT; REPUBLIC |
| `uriPartidoAutor` | 19.6 | 46 | https://dadosabertos.camara.leg.br/api/v2/partidos/37906; https://dadosabertos.camara.leg.br/api/v2/partidos/36844; https://dadosabertos.camara.leg.br/api/v2/partidos/38009 |
| `siglaUFAutor` | 9.0 | 28 | RJ; SP; MG |
| `ordemAssinatura` | 0.0 | 333 | 1; 2; 3 |
| `proponente` | 0.0 | 2 | 1; 0 |

## bronze.votacoes

20 colunas de dados (todas `text`) + `_ano_arquivo`, `_baixado_em`, `_sha256`.

| Coluna | Vazios (%) | Distintos | Exemplos |
|---|---:|---:|---|
| `id` | 0.0 | 45.339 | 2252875-64; 2586724-2; 2488506-4 |
| `uri` | 0.0 | 45.339 | https://dadosabertos.camara.leg.br/api/v2/votacoes/2618539-2; https://dadosabertos.camara.leg.br/api/v2/votacoes/241835...; https://dadosabertos.camara.leg.br/api/v2/votacoes/234455... |
| `data` | 0.0 | 473 | 2023-05-24; 2025-12-02; 2024-11-27 |
| `dataHoraRegistro` | 0.2 | 31.512 | 2024-12-09T19:19:58; 2026-11-10T19:00:26; 2025-07-16T17:52:53 |
| `idOrgao` | 0.0 | 97 | 180; 2003; 539385 |
| `uriOrgao` | 0.0 | 97 | https://dadosabertos.camara.leg.br/api/v2/orgaos/180; https://dadosabertos.camara.leg.br/api/v2/orgaos/2003; https://dadosabertos.camara.leg.br/api/v2/orgaos/539385 |
| `siglaOrgao` | 0.0 | 97 | PLEN; CCJC; CCOM |
| `idEvento` | 0.0 | 3.297 | 0; 80571; 74965 |
| `uriEvento` | 14.3 | 3.297 | https://dadosabertos.camara.leg.br/api/v2/eventos/80571; https://dadosabertos.camara.leg.br/api/v2/eventos/74965; https://dadosabertos.camara.leg.br/api/v2/eventos/83204 |
| `aprovacao` | 0.7 | 3 | 1; 0 |
| `votosSim` | 0.0 | 402 | 0; 11; 1 |
| `votosNao` | 0.0 | 351 | 0; 1; 10 |
| `votosOutros` | 0.0 | 62 | 0; 1; 2 |
| `descricao` | 0.0 | 10.843 | Aprovado o Parecer.; Aprovado o Requerimento.; Aprovado. |
| `ultimaAberturaVotacao_dataHoraRegistro` | 90.5 | 4.114 | 2025-04-09T11:06:22; 2024-11-04T20:47:28; 2025-07-15T21:41:12 |
| `ultimaAberturaVotacao_descricao` | 90.5 | 1.163 | Votação da Redação Final.; Votação em turno único.; Iniciada a Votação da Matéria. |
| `ultimaApresentacaoProposicao_dataHoraRegistro` | 47.0 | 18.944 | 2022-08-04T17:28:26; 2019-05-08T13:00:43; 2023-07-05T21:28:26 |
| `ultimaApresentacaoProposicao_descricao` | 11.5 | 24.208 | Parecer do Relator, Dep. Marcos Pereira (REPUBLIC-SP), pe...; Parecer do Relator, Dep. Julio Cesar Ribeiro (REPUBLIC-DF...; Parecer da Relatora, Dep. Maria Rosas (REPUBLIC-SP), pela... |
| `ultimaApresentacaoProposicao_idProposicao` | 0.0 | 17.465 | 0; 2333786; 2354525 |
| `ultimaApresentacaoProposicao_uriProposicao` | 50.8 | 17.465 | https://dadosabertos.camara.leg.br/api/v2/proposicoes/233...; https://dadosabertos.camara.leg.br/api/v2/proposicoes/235...; https://dadosabertos.camara.leg.br/api/v2/proposicoes/220... |

## bronze.votacoes_objetos

12 colunas de dados (todas `text`) + `_ano_arquivo`, `_baixado_em`, `_sha256`.

| Coluna | Vazios (%) | Distintos | Exemplos |
|---|---:|---:|---|
| `idVotacao` | 0.0 | 42.131 | 2443764-266; 2443764-146; 2443764-151 |
| `uriVotacao` | 0.0 | 42.131 | https://dadosabertos.camara.leg.br/api/v2/votacoes/244376...; https://dadosabertos.camara.leg.br/api/v2/votacoes/244376...; https://dadosabertos.camara.leg.br/api/v2/votacoes/244376... |
| `data` | 0.0 | 437 | 2025-05-20; 2024-07-10; 2024-12-17 |
| `descricao` | 0.0 | 9.120 | Aprovado o Parecer.; Aprovada a Redação Final.; Aprovado o Requerimento. |
| `proposicao_id` | 0.0 | 117.916 | 2333786; 2200561; 2354525 |
| `proposicao_uri` | 0.0 | 117.916 | https://dadosabertos.camara.leg.br/api/v2/proposicoes/233...; https://dadosabertos.camara.leg.br/api/v2/proposicoes/220...; https://dadosabertos.camara.leg.br/api/v2/proposicoes/235... |
| `proposicao_ementa` | 1.7 | 65.403 | Institui o Imposto sobre Bens e Serviços - IBS, a Contrib...; Institui o Imposto sobre Bens e Serviços IBS, a Contribui...; Requerimento de Votação Nominal |
| `proposicao_codTipo` | 0.0 | 162 | 870; 328; 190 |
| `proposicao_siglaTipo` | 0.0 | 65 | RPD; EMP; REQ |
| `proposicao_numero` | 0.0 | 4.324 | 1; 2; 3 |
| `proposicao_ano` | 81.3 | 25 | 2025; 2023; 2026 |
| `proposicao_titulo` | 0.0 | 117.904 | REQ 1304/2022; REQ 1406/2019 => PEC 293/2004; REQ 1015/2023 |

## bronze.votacoes_orientacoes

7 colunas de dados (todas `text`) + `_ano_arquivo`, `_baixado_em`, `_sha256`.

| Coluna | Vazios (%) | Distintos | Exemplos |
|---|---:|---:|---|
| `idVotacao` | 0.0 | 1.601 | 2350568-29; 2318217-77; 2345368-50 |
| `uriVotacao` | 0.0 | 1.601 | https://dadosabertos.camara.leg.br/api/v2/votacoes/235056...; https://dadosabertos.camara.leg.br/api/v2/votacoes/231821...; https://dadosabertos.camara.leg.br/api/v2/votacoes/235250... |
| `siglaOrgao` | 0.0 | 25 | PLEN; CCJC; CE |
| `descricao` | 0.0 | 1.556 | Aprovado o Requerimento de Urgência (Art. 155 do RICD).; Rejeitado o Requerimento de Retirada de Pauta. Resultado:...; Rejeitado o Requerimento de Retirada de Pauta. Resultado:... |
| `siglaBancada` | 0.0 | 40 | Minoria; Oposição; Governo |
| `uriBancada` | 69.2 | 15 | https://dadosabertos.camara.leg.br/api/v2/partidos/37901; https://dadosabertos.camara.leg.br/api/v2/partidos/37906; https://dadosabertos.camara.leg.br/api/v2/partidos/36832 |
| `orientacao` | 14.6 | 5 | Sim; Não; Obstrução |

## bronze.votacoes_proposicoes

12 colunas de dados (todas `text`) + `_ano_arquivo`, `_baixado_em`, `_sha256`.

| Coluna | Vazios (%) | Distintos | Exemplos |
|---|---:|---:|---|
| `idVotacao` | 0.0 | 32.850 | 2368193-2; 2366492-2; 2434342-3 |
| `uriVotacao` | 0.0 | 32.850 | https://dadosabertos.camara.leg.br/api/v2/votacoes/2368193-2; https://dadosabertos.camara.leg.br/api/v2/votacoes/2366492-2; https://dadosabertos.camara.leg.br/api/v2/votacoes/2434342-3 |
| `data` | 0.0 | 469 | 2023-05-24; 2023-06-14; 2024-11-27 |
| `descricao` | 0.0 | 8.165 | Aprovado o Parecer.; Aprovado o Requerimento.; Aprovada a Redação Final. |
| `proposicao_id` | 0.0 | 19.173 | 2354756; 2351335; 2487262 |
| `proposicao_uri` | 0.0 | 19.173 | https://dadosabertos.camara.leg.br/api/v2/proposicoes/235...; https://dadosabertos.camara.leg.br/api/v2/proposicoes/235...; https://dadosabertos.camara.leg.br/api/v2/proposicoes/248... |
| `proposicao_titulo` | 0.0 | 19.173 | RCP 4/2023; RCP 2/2023; PL 2338/2023 |
| `proposicao_ementa` | 0.0 | 19.009 | Requer a criação de Comissão Parlamentar de Inquérito par...; Requer a Vossa Excelência, nos termos do § 3º do art. 58 ...; Dispõe sobre o desenvolvimento, o fomento e o uso ético e... |
| `proposicao_codTipo` | 0.0 | 101 | 139; 553; 294 |
| `proposicao_siglaTipo` | 0.0 | 33 | PL; REQ; PDL |
| `proposicao_numero` | 0.0 | 5.666 | 4; 2; 1 |
| `proposicao_ano` | 0.0 | 26 | 2023; 2025; 2024 |

## bronze.votacoes_votos

12 colunas de dados (todas `text`) + `_ano_arquivo`, `_baixado_em`, `_sha256`.

| Coluna | Vazios (%) | Distintos | Exemplos |
|---|---:|---:|---|
| `idVotacao` | 0.0 | 1.635 | 2500080-320; 2196833-326; 347421-200 |
| `uriVotacao` | 0.0 | 1.635 | https://dadosabertos.camara.leg.br/api/v2/votacoes/250008...; https://dadosabertos.camara.leg.br/api/v2/votacoes/219683...; https://dadosabertos.camara.leg.br/api/v2/votacoes/347421... |
| `dataHoraVoto` | 0.0 | 266.524 | 2025-07-15T17:59:05; 2025-04-29T18:19:12; 2024-04-10T15:36:10 |
| `voto` | 0.2 | 6 | Sim; Não; Obstrução |
| `deputado_id` | 0.0 | 645 | 74041; 220588; 220543 |
| `deputado_uri` | 0.0 | 645 | https://dadosabertos.camara.leg.br/api/v2/deputados/74041; https://dadosabertos.camara.leg.br/api/v2/deputados/220588; https://dadosabertos.camara.leg.br/api/v2/deputados/220543 |
| `deputado_nome` | 0.0 | 647 | Luiz Couto; Roberto Duarte; Ricardo Ayres |
| `deputado_siglaPartido` | 0.0 | 26 | PL; PT; UNIÃO |
| `deputado_uriPartido` | 0.0 | 27 | https://dadosabertos.camara.leg.br/api/v2/partidos/37906; https://dadosabertos.camara.leg.br/api/v2/partidos/36844; https://dadosabertos.camara.leg.br/api/v2/partidos/38009 |
| `deputado_siglaUf` | 0.0 | 27 | SP; MG; RJ |
| `deputado_idLegislatura` | 0.0 | 1 | 57 |
| `deputado_urlFoto` | 0.0 | 645 | https://www.camara.leg.br/internet/deputado/bandep/74041.jpg; https://www.camara.leg.br/internet/deputado/bandep/220588...; https://www.camara.leg.br/internet/deputado/bandep/220543... |

