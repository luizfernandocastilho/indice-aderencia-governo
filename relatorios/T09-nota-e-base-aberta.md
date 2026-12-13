# T09 · Nota metodológica final e base aberta

Gerado em 11/12/2026, com votações da Câmara até 10/12/2026 e parâmetros do método na versão 1.1.

## Resumo

- A nota metodológica está na versão 1.0, sem nenhum marcador pendente: [IAG · Nota metodológica](https://claude.ai/artifact/J4vh2MSyWX613HECMvJs9n).
- A base aberta 1.0 tem quatro CSVs e o dicionário, em `dados/publicacao/v1/` (fora do Git) e em `/mnt/project-files/iag/publicacao/v1/`.
- A conferência de 5 deputados sorteados bateu em tudo: recálculo a partir do CSV, `iag_deputados.csv`, painel e faixa pelos cortes da nota.
- O painel agora aponta para a nota final e foi republicado ([Painel do IAG](https://claude.ai/artifact/C8C1fAnLfqTk4CkGkR3k8g)).
- Testes: 96 passando (4 novos em `tests/test_publicacao.py`).

## Base aberta (`python -m iag.publicacao`, `make publicar`)

UTF-8 sem BOM, separador vírgula, decimal com ponto, datas ISO. Licença CC BY 4.0; fonte: Câmara dos Deputados, Dados Abertos.

| Arquivo | Linhas | SHA-256 |
|---|---:|---|
| `iag_deputados.csv` | 28.781 | `30e907efd15acefc94cd038a84848655cd51237acff693eb59d28b55ad30a535` |
| `iag_partidos.csv` | 107 | `aab534495d8ad5797ec44061ff9e10b2eef1f9131d2373dba3feaaa40d6d43b6` |
| `votacoes.csv` | 899 | `37f8a70e4f3f3535e95a8e26da13d800e43d700fb32d263a828cb967c560d2f6` |
| `deputado_votacao.csv` | 460.904 | `a52d775cd03c3e521266b0444155796391b164fdda08c131598d2ef9ff0563e8` |
| `dicionario_dados.md` | | colunas, licença, versões e hashes |

- **Hash dos dados de origem:** `badcb1a624ba68338a3cf26255deb7e313e8acc47f0cd7e284268732195263c5`. É o SHA-256 da lista ordenada `conjunto;ano;sha256` das 29 cargas em `bronze._log_cargas`. A atualização semanal (T10) pode comparar esse valor para saber se a origem mudou.
- **`votacoes.csv` é um arquivo a mais** em relação ao plano. Ele evita repetir a proposição, a descrição e o placar em 460 mil linhas. Liga com `deputado_votacao.csv` por `id_votacao`.
- **Nada é recalculado na exportação.** Tudo sai de `ouro.iag_publicacao`, `ouro.iag`, `ouro.iag_partido`, `ouro.deputado_votacao` e `ouro.validacao_sensibilidade`. A exportação para com erro se as colunas não baterem com o dicionário.
- **Deputados com amostra insuficiente** saem com as notas vazias e `aviso_amostra = amostra insuficiente`. `aviso_sensibilidade` só é preenchido na legislatura (49 deputados), pela regra decidida em 11/12.
- **A proposição vem como a Câmara publica.** Exemplo: o id 106701 aparece como PL 5809/2025, embora tenha sido apresentado em 2003. A API da Câmara traz esses mesmos valores.

## Conferência cruzada (`make conferir`)

Foram sorteados 5 deputados com amostra suficiente na legislatura (semente 20261211). Em cada um, as medidas foram recalculadas do zero só com `deputado_votacao.csv`. Cada célula traz três valores: recálculo / `iag_deputados.csv` / painel.

| Deputado | Votações | Ponderado | Simples | Presença | Faixa | Confere |
|---|---|---|---|---|---|---|
| Eros Biondini (PL-MG) | 792 / 792 / 792 | 12,2 / 12,2 / 12,2 | 31,9 / 31,9 / 31,9 | 28,1 / 28,1 / 28,1 | oposição | sim |
| Dani Cunha (PL-RJ) | 724 / 724 / 724 | 63,1 / 63,1 / 63,1 | 72,7 / 72,7 / 72,7 | 58,5 / 58,5 / 58,5 | independente | sim |
| Paulo Azi (UNIÃO-BA) | 637 / 637 / 637 | 68,8 / 68,8 / 68,8 | 74,6 / 74,6 / 74,6 | 52,8 / 52,8 / 52,8 | independente | sim |
| Thiago Flores (UNIÃO-RO) | 752 / 752 / 752 | 35,0 / 35,0 / 35,0 | 48,4 / 48,4 / 48,4 | 40,5 / 40,5 / 40,5 | oposicionista moderado | sim |
| Marcos Tavares (PDT-RJ) | 710 / 710 / 710 | 88,4 / 88,4 / 88,4 | 89,7 / 89,7 / 89,7 | 70,9 / 70,9 / 70,9 | governista | sim |

A faixa foi refeita com os cortes publicados na nota (24,7 · 50,2 · 71,8 · 87,6) e bate com a do CSV e a do painel.

## O que mudou na nota

1. **Números preenchidos** com os resultados das T01 a T07:
   - colunas, grafia da bancada e valores de voto e orientação;
   - funil de elegibilidade e tamanho da base por ano;
   - líderes do governo, regra de requerimento, Executivo e urgência, e distribuição dos pesos;
   - medianas por recorte, cortes e contagens das faixas e parâmetros do bootstrap;
   - lista nominal de quem não tem amostra suficiente, contagens de trocas, suplentes e ministros;
   - resultados da validação e base aberta.
2. **Ajustes aprovados aplicados:**
   - aviso só para mudança de faixa com outro peso para os requerimentos (parâmetros 1.1);
   - Radar do Congresso comparado ao IAG simples, porque deixa a ausência fora;
   - corrigida a frase que dizia que o índice de presença seguia a regra do Radar. Agora a referência é a Arko, que bate com ele.
3. **Correção de fato:** o intervalo de Wilson sai só para o IAG simples. O índice de presença não tem intervalo no cálculo, e a nota dizia o contrário.
4. **Duas limitações novas** (recomendações 3 e 4 da T07): a diferença de cobertura em relação ao Radar e as poucas votações de 2026.
5. **Fontes** atualizadas com os links da T07a e o painel. O título deixou de ter "(rascunho)", e o quadro de versões ganhou a linha 1.0.

## Ficou em aberto (decisão do Luiz)

- **Auditoria manual.** A conferência das 20 votações da planilha da T07 ainda não foi feita. A nota diz que a taxa de erro entra na próxima versão.
- **Onde publicar.** O endereço público de download e a abertura do repositório estão "por definir" na nota. A licença do código será definida quando o repositório for aberto.
- **Autoria na citação.** Ficou "CASTILHO, Luiz Fernando". Se a autoria for institucional, basta trocar.
- **Acesso aos links.** A nota e o painel são artefatos privados. Para que leitores externos abram os links, é preciso compartilhá-los.
