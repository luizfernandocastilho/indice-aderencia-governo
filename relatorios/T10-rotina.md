# T10 · Rotina semanal e congelamento

Gerado em 11/12/2026.

## Resumo

- `make rotina` (`scripts/rotina.sh` → `python -m iag.rotina`) faz a atualização semanal. Uma execução:
  - sobe o Docker e o banco;
  - baixa o ano corrente (e o anterior em janeiro e fevereiro);
  - para com "sem_mudancas" se nenhum arquivo de votações mudou;
  - se mudou, refaz prata (com nova coleta na API), ouro, índice e sensibilidade, com os cortes de faixa fixos;
  - roda os testes, e só publica (base aberta e painel estático) se passarem;
  - registra contagens, diferenças e mudanças de faixa.
- `make congelar` (automático a partir de 1/2/2027) faz:
  - a carga final;
  - a versão "57ª legislatura — final" em `dados/publicacao/final/` (base, dicionário com data e hash, painel);
  - o marcador `dados/rotina/CONGELADO.json`, que desliga a rotina.
- **Agendamentos criados** (tarefas agendadas do app Claude para desktop):
  - `iag-rotina-semanal`: segunda-feira às 6h (o app aplica até cerca de 15 min de atraso). Roda `make rotina`, republica o painel quando há atualização e avisa em caso de falha.
  - `iag-congelamento-final`: uma vez, em 1/2/2027 às 8h. Congela, republica o painel com a versão final, registra a versão na nota e desliga a tarefa semanal.
- Testes: 104 passando (8 novos em `tests/test_rotina.py`, sem rede: sem mudança, falha nos testes, erro em etapa, atualização, congelamento e execução depois do congelamento).

## Execuções de teste (11/12/2026)

| Execução | Resultado |
|---|---|
| 1ª, forçada | **falha** na etapa de recálculo: `DROP TABLE prata.orientacao_governo` esbarrou na visão `ouro.painel_votacoes`, criada na T08. A rotina registrou a falha, mandou a notificação e não publicou nada; o banco ficou intacto (transação desfeita). |
| Correção | Os `DROP TABLE` da prata de votações passaram a usar `CASCADE`, como já fazia a prata de dimensões. As visões são recriadas no passo do ouro. |
| 2ª, forçada | **atualizado.** Duração: 2 h 05 min, quase toda na coleta do histórico de 649 deputados (a API cortou conexões várias vezes). Resultado: 1.151 votações nominais, 899 elegíveis, 460.904 linhas, 645 deputados (630 com amostra), mediana de 76,4, 49 avisos e nenhuma mudança de faixa. O hash da origem não mudou. |

## Registros

- `dados/rotina/execucoes.jsonl`: uma linha JSON por execução.
- `dados/rotina/AAAA-MM-DD-HHMM.md`: relatório de cada execução, com a tabela antes e depois e a lista de mudanças de faixa.
- `dados/rotina/rotina.log`: a saída completa.

## Limites conhecidos

- A tarefa agendada só roda com o app Claude aberto e o computador ligado. Se o app estiver fechado na hora, roda quando ele abrir; um atraso de mais de 7 dias pula a execução.
- O primeiro uso da tarefa pode pedir permissão para comandos. Clicar "Run now" na página da tarefa uma vez deixa as permissões gravadas. Atenção: isso roda a rotina inteira, que leva horas se houver mudança.
- A cópia para a pasta do projeto (`/mnt/project-files/iag/publicacao/`) não é automática: a tarefa agendada não tem acesso a ela. A base atualizada fica em `dados/publicacao/v1`.
- Durante o recesso (23/12 a 1/2) a expectativa é "sem_mudancas" toda semana.
