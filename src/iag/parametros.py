"""Parâmetros do método do IAG.

Único lugar do código com os valores do método. A tabela ouro.parametros
espelha estes valores (a partir da T04). Mudar qualquer valor exige OK
explícito do Luiz e registro nas instruções do projeto.
"""

from datetime import date

# Versão dos parâmetros: sobe a cada mudança aprovada pelo Luiz.
# 1.0 (11/12/2026): cortes das faixas fixados na T06.
# 1.1 (11/12/2026): regra do aviso de sensibilidade decidida pelo Luiz (VARIACOES_AVISO).
VERSAO_PARAMETROS = "1.1"
DATA_PARAMETROS = date(2026, 12, 11)

# Período: 57ª legislatura.
LEGISLATURA = 57
DATA_INICIO = date(2023, 2, 1)
DATA_FIM = date(2027, 1, 31)

# Votações de mandatos presidenciais diferentes nunca se somam.
INICIO_NOVO_MANDATO_PRESIDENCIAL = date(2027, 1, 1)

# Referência do governo: orientação da bancada do Líder do Governo.
# A grafia exata nos dados é confirmada na T01.
BANCADA_GOVERNO = "Governo"
BANCADA_CHECAGEM = "Maioria"
ORIENTACOES_ELEGIVEIS = ("Sim", "Não")  # obstrução do governo conta como Não

# Pesos de relevância; peso final = disputa × relevância,
# com disputa = 1 − |(Sim − Não) / (Sim + Não)|.
PESO_RELEVANCIA_ALTA = 2.0  # PEC, MPV, iniciativa do Executivo e urgência presidencial
PESO_RELEVANCIA_PROCEDIMENTAL = 0.5  # requerimentos procedimentais (sempre)
PESO_RELEVANCIA_PADRAO = 1.0  # demais votações
TIPOS_RELEVANCIA_ALTA = ("PEC", "MPV")
# Decisão de 11/12/2026 (Luiz): matéria com urgência pedida pelo Presidente
# da República (art. 64 da Constituição) também recebe peso 2.
URGENCIA_PRESIDENCIAL_RELEVANCIA_ALTA = True

# Amostra mínima: 30 votações elegíveis OU 25% delas (basta uma das duas).
# Deputados abaixo disso saem como "amostra insuficiente", identificados
# nominalmente nas saídas.
AMOSTRA_MINIMA_ABSOLUTA = 30
AMOSTRA_MINIMA_PROPORCAO = 0.25

# IAG relativo = IAG − mediana da Câmara, calculada só com deputados
# de amostra suficiente.
MEDIANA_SO_AMOSTRA_SUFICIENTE = True

# Faixas de leitura: 5 classes por quebras naturais (Jenks),
# cortes fixados na T06 e mantidos durante a legislatura.
NUMERO_FAIXAS = 5
NOMES_FAIXAS = (
    "oposição",
    "oposicionista moderado",
    "independente",
    "alinhado",
    "governista",
)
# Cortes fixados na T06 (Jenks, 5 classes, GVF 0,977), sobre o IAG ponderado
# da legislatura até 31/12/2026 dos deputados com amostra suficiente.
# Cada corte é o ponto médio, arredondado a 0,1, entre o maior valor de uma
# classe e o menor da seguinte; a classificação é a mesma das quebras de Jenks.
# Regra: faixa i se CORTES[i-1] <= IAG < CORTES[i].
CORTES_FAIXAS: tuple[float, ...] | None = (24.7, 50.2, 71.8, 87.6)

# Aviso de sensibilidade na publicação (decisão do Luiz, 11/12/2026): o deputado
# recebe aviso quando muda de faixa em alguma destas variações da validação (T07),
# que estão na mesma escala do IAG oficial. Intervalo atravessando um corte não gera aviso.
VARIACOES_AVISO = ("b_sem_requerimentos", "c_requerimentos_peso_1")

# Intervalos de confiança.
NIVEL_CONFIANCA = 0.95
REPETICOES_BOOTSTRAP = 1000  # plano de execução, T05
SEMENTE_BOOTSTRAP = 20230201

# Janela móvel, em meses.
JANELA_MOVEL_MESES = 12
