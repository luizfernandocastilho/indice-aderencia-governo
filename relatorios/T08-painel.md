# T08 · Painel e fichas por deputado

Gerado em 11/12/2026, com dados até 10/12/2026 e parâmetros na versão 1.1.

## Onde roda

| Versão | Como abrir | Dados |
|---|---|---|
| Streamlit (principal) | `make app` no computador do Luiz, em http://localhost:8501 | Lê o esquema `ouro` ao vivo, com o usuário só de leitura `iag_leitor` (`IAG_DB_URL_LEITOR` no `.env`) |
| Estática (para revisão e para compartilhar) | Página privada no Claude: https://claude.ai/artifact/C8C1fAnLfqTk4CkGkR3k8g | Foto dos dados no momento da geração: `make painel-estatico` grava `dados/publicacao/painel/` (index.html + dados.json) |

Ainda não existe um servidor público para o Streamlit. A versão estática tem as mesmas telas e serve para revisar e compartilhar o painel. A decisão sobre hospedagem pública fica para a T10.

## O que o painel mostra

**Tela principal**
- Filtros: período (legislatura, anos e janelas móveis de 12 meses), partido atual, UF, faixa e, na versão estática, busca por nome.
- Números do topo: quantos deputados entram no filtro, mediana da Câmara e votações elegíveis.
- Distribuição dos deputados por faixa.
- Gráfico de pontos com o intervalo de 95%, do maior para o menor IAG ponderado, com os limites das faixas tracejados. Com até 60 deputados no filtro, o Streamlit mostra o nome de cada um.
- Tabela com IAG ponderado, intervalo, IAG simples, presença na posição, faixa, votações e avisos. O Streamlit permite baixar a tabela em CSV.

**Ficha do deputado** (link direto: `?deputado=ID` no Streamlit; `#d-ID` na estática)
- Faixa, as três medidas, a diferença para a mediana da Câmara e o intervalo.
- Série da janela móvel de 12 meses, com:
  - a mediana do partido atual e a da Câmara;
  - os períodos como ministro sombreados;
  - as trocas de partido marcadas.
- Tabela das trocas de partido, com o IAG antes e depois.
- Votações em que o deputado divergiu do governo no período escolhido, das mais disputadas para as menos, com link para o evento no site da Câmara.

**Sem amostra suficiente:** a nota fica em branco e o painel explica quantas votações faltaram.

**Avisos.** Pela decisão do Luiz de 11/12/2026, há aviso só quando a faixa muda com outro peso para os requerimentos. São 49 deputados na legislatura. O intervalo atravessando um corte não gera aviso.

**Rodapé:** data da última votação e da última carga, versão dos parâmetros e link da nota metodológica. Por enquanto o link aponta para a proposta; a T09 troca pela nota final.

**Visual:** sem cores partidárias. As faixas usam uma escala divergente marrom–cinza–verde-azulado (ColorBrewer BrBG), legível por quem tem daltonismo.

## O que mudou no banco

- Novas visões em `ouro`, criadas por `make transform`:
  - `painel_votacoes`: detalhes e link de cada votação;
  - `painel_ministros`: períodos como ministro;
  - `painel_atualizacao`: datas e versão.
- Com elas, o painel não lê a prata.
- `ouro.parametros` ganhou a chave `variacoes_aviso`, e os parâmetros passaram para a versão 1.1.

## Como atualizar

1. `make transform calc validate`: refaz o ouro, as notas e os avisos.
2. Streamlit: basta recarregar a página. O cache dura 1 hora.
3. Versão estática: `make painel-estatico` e depois republicar `dados/publicacao/painel/` na mesma página.

## Testes

`tests/test_painel.py` cobre três coisas:
- o app abre sem erro e mostra a ficha;
- deputados sem amostra ficam sem nota;
- a versão estática monta os dados.

Suíte completa: 92 testes passando.
