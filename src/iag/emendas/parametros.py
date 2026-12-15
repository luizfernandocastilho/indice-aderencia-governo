"""Parâmetros do Índice de Execução das Emendas (IEE), proposta E02 aprovada em 15/12/2026.

Ficam separados dos parâmetros do IAG (src/iag/parametros.py), cujo método está fechado.
"""

VERSAO_IEE = "0.1"

# Anos do orçamento com nota: emendas apresentadas pela 57ª legislatura (2023 foi emendado em 2022).
ANOS_IEE = (2024, 2025, 2026)
# Anos já fechados: base dos cortes das faixas. O ano aberto sai como provisório até o arquivo
# da CGU com o exercício encerrado (janeiro do ano seguinte).
ANOS_FECHADOS = (2024, 2025)
ANO_ABERTO = 2026

# Amostra mínima: empenhado próprio de pelo menos 25% da cota do ano. A cota é a mediana do
# empenhado dos deputados com emenda no ano (as individuais são impositivas e quase todos empenham a cota).
AMOSTRA_MINIMA_COTA = 0.25

# IEE esperado: taxa de pagamento de todas as emendas próprias dos deputados com a mesma chave.
CHAVE_ESPERADO = ("ano", "tipo", "codigo_acao")

# Faixas: cortes de Jenks (5 classes) no IEE dos anos fechados, fixos durante a legislatura.
# Reproduzir com ``python -m iag.emendas.iee --faixas``.
NOMES_FAIXAS_IEE = ("muito baixa", "baixa", "média", "alta", "muito alta")
CORTES_FAIXAS_IEE = (41.7, 63.0, 78.7, 91.0)

# Favorecidos que só intermedeiam o pagamento (bancos mandatários): ficam fora do destino.
CNPJ_INTERMEDIARIOS = {"00000000": "Banco do Brasil", "00360305": "Caixa Econômica Federal"}
NATUREZAS_PRIVADAS = frozenset({
    "Associação Privada", "Fundação Privada", "Organização Social (OS)", "Organização Religiosa",
    "Cooperativa", "Entidade Sindical", "Serviço Social Autônomo",
    "Sociedade Empresária Limitada", "Sociedade Anônima Fechada", "Sociedade Anônima Aberta",
    "Empresário (Individual)", "Sociedade Simples Limitada", "Sociedade Simples Pura",
    "Sociedade Empresária em Nome Coletivo", "Consórcio de Sociedades",
    "Empresa Simples de Inovação - Inova Simples", "Estabelecimento, no Brasil, de Sociedade Estrangeira",
    "Produtor Rural (Pessoa Física)", "Serviço Notarial e Registral (Cartório)",
})
