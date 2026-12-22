"""Roda o módulo de emendas inteiro: ``python -m iag.emendas`` (baixe antes com scripts/baixar_emendas.sh)."""

import logging
import shutil

import pandas as pd

from iag.emendas import comum, cruzamento, iee, indicadores, ligacao, municipios, transferegov, velocidade

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("iag.emendas")
ENTREGA = ("iee_deputado.csv", "emendas_deputado.csv", "ligacao_revisar.csv", "cruzamento_faixas.csv", "cruzamento.png")


def mostrar(titulo: str, tabela: pd.DataFrame) -> None:
    print(f"\n## {titulo}\n{tabela.to_string()}")


def principal() -> None:
    log.info("lendo os dados brutos")
    emendas = comum.ler_cgu()
    deputados, cadastro = ligacao.ler_deputados()
    senadores = ligacao.ler_senadores()
    manual = ligacao.ler_manual()

    log.info("ligação dos autores")
    tabela = ligacao.ligar(ligacao.autores(emendas), deputados, senadores, manual)
    tabela = ligacao.sugerir(tabela, deputados, cadastro)
    revisar = ligacao.para_revisar(tabela, emendas)
    comum.gravar(tabela, "ligacao_autores.csv")
    comum.gravar(revisar, "ligacao_revisar.csv")
    dados = ligacao.juntar(emendas, tabela)
    regra = dados["metodo"].where(dados["herdada_de"] == "", dados["metodo"] + " (herdada)")
    metodos = tabela["metodo"].where(tabela["herdada_de"] == "", tabela["metodo"] + " (herdada)")
    mostrar("Autores (código + nome) por regra", pd.DataFrame({
        "autores": metodos.value_counts(), "empenhado_mi": dados.groupby(regra)["empenhado"].sum() / 1e6}).round(1))
    por_tipo = dados.pivot_table(index="ano", columns="tipo_autor", values="empenhado", aggfunc="sum", margins=True)
    mostrar("Empenhado por tipo de autor (R$ mi)", (por_tipo / 1e6).round(1))
    mostrar("Empenhado por tipo de autor (%)", (100 * por_tipo.div(por_tipo["All"], axis=0)).round(2))
    mostrar("Autores distintos por ano", dados.assign(autor=dados["codigo_autor"] + dados["nome_autor"]).pivot_table(
        index="ano", columns="tipo_autor", values="autor", aggfunc="nunique", margins=True))
    mostrar("20 maiores sem casamento", revisar[revisar["tipo_autor"] == "sem_casamento"].head(20)[
        ["codigo_autor", "nome_autor", "anos", "empenhado", "candidatos", "observacao"]])

    log.info("indicadores")
    ano = indicadores.por_ano(dados)
    deputado = indicadores.por_deputado(dados)
    comum.gravar(ano, "emendas_deputado_ano.csv")
    comum.gravar(deputado, "emendas_deputado.csv")
    proprias = ano[ano["n_emendas"] > 0]
    mostrar(f"Deputados com emenda própria, de {deputados['id_deputado'].nunique()}", proprias.groupby("ano").size()
            .to_frame("deputados").join(ano[ano["n_emendas_herdadas"] > 0].groupby("ano").size().rename("com_herdadas")))
    for sufixo, nome in (("", "todas"), ("_fd", "finalidade definida"), ("_esp", "especiais")):
        t = proprias.groupby("ano")[[f"{c}{sufixo}" for c in ("empenhado", "pago", "rap_pagos")]].sum()
        t["taxa_execucao"] = comum.razao(t[f"pago{sufixo}"], t[f"empenhado{sufixo}"]) * 1e6
        mostrar(f"Totais dos deputados ligados, R$ mi: {nome}", (t / 1e6).round(4))

    log.info("IEE (proposta E02)")
    tabela_iee = iee.calcular(dados).merge(iee.destino(iee.ler_favorecidos(), tabela),
                                            on=["id_deputado", "periodo"], how="left")
    tabela_iee = tabela_iee.merge(velocidade.por_deputado(velocidade.pagamentos_pix(), dados),
                                  on=["id_deputado", "periodo"], how="left")
    comum.gravar(tabela_iee, "iee_deputado.csv")
    mostrar("IEE por período", tabela_iee.groupby("periodo").agg(
        deputados=("id_deputado", "size"), com_nota=("amostra_suficiente", "sum"), iee_mediano=("iee", "median"),
        relativo_mediano=("iee_relativo", "median"), mes_metade_mediano=("mes_metade_pago", "median"),
        pct_pix_mediano=("pct_pix", "median"), dias_pix_mediano=("dias_pix_mediana", "median")).round(2))
    mostrar("Deputados por faixa do IEE", pd.crosstab(tabela_iee["periodo"], tabela_iee["faixa"]))

    log.info("municípios: emendas por habitante e autores")
    ibge = municipios.ler_ibge()
    pagamentos = municipios.ligar_municipios(municipios.ler_pagamentos(iee.ARQUIVO_FAVORECIDOS), ibge)
    por_mun, pares, cobertura = municipios.por_municipio(municipios.autores(pagamentos, tabela), ibge)
    comum.gravar(por_mun, "municipios.csv")
    comum.gravar(pares, "municipios_autores.csv")
    comum.gravar(cobertura, "municipios_cobertura.csv")
    mostrar("Pagamentos por esfera do favorecido (só municipal e privada entram por município)", cobertura)
    mostrar("Por porte do município", por_mun.groupby("porte", observed=True).agg(
        municipios=("codigo_ibge", "size"), com_emenda=("valor", lambda v: int((v > 0).sum())),
        por_habitante_mediano=("por_habitante", "median"), valor_bi=("valor", lambda v: round(v.sum() / 1e9, 2))))

    log.info("Transferegov")
    planos = transferegov.ligar(transferegov.por_autor_ano(transferegov.ler()), deputados, senadores, manual)
    conferencia = transferegov.conferir(planos, emendas)
    comum.gravar(planos, "transferegov_autor_ano.csv")
    comum.gravar(conferencia, "conferencia_cgu_transferegov.csv")
    mostrar("CGU x Transferegov, todos os autores", transferegov.resumir_conferencia(conferencia))
    mostrar("CGU x Transferegov, só deputados ligados",
            transferegov.resumir_conferencia(conferencia[conferencia["tipo_autor"] == "deputado"]))

    log.info("cruzamento com o IAG")
    iag, origem = cruzamento.ler_iag()
    log.info("IAG lido de %s", origem.relative_to(comum.RAIZ))
    recortes = {"2024-2026": cruzamento.juntar(deputado[deputado["periodo"] == "2024-2026"], iag)}
    recortes |= {str(a): cruzamento.juntar(ano[ano["ano"] == a], iag) for a in (2024, 2025, 2026)}
    correl, faixas = cruzamento.correlacoes(recortes), cruzamento.por_faixa(recortes)
    comum.gravar(correl, "cruzamento_correlacoes.csv")
    comum.gravar(faixas, "cruzamento_faixas.csv")
    rho = correl.query("recorte == '2024-2026' and metrica == 'taxa_execucao'")["rho_spearman"].iloc[0]
    cruzamento.grafico(recortes["2024-2026"], rho, comum.SAIDA / "cruzamento.png")
    mostrar("Correlação de Spearman com o IAG", correl.drop(columns="descricao"))
    mostrar("Por faixa do IAG", faixas)

    entrega = comum.SAIDA / "entrega"
    entrega.mkdir(exist_ok=True)
    for nome in ENTREGA:
        shutil.copy2(comum.SAIDA / nome, entrega / nome)
    log.info("saídas em %s", comum.SAIDA.relative_to(comum.RAIZ))


if __name__ == "__main__":
    pd.set_option("display.width", 250, "display.max_columns", 40, "display.max_colwidth", 90)
    principal()
