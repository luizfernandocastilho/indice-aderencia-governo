"""Testes do módulo de emendas (dados mínimos, escritos à mão; não são resultados)."""

import math

import pandas as pd
import pytest

from iag.emendas import comum, cruzamento, indicadores, ligacao, transferegov

FD = comum.TIPO_FINALIDADE
ESP = comum.TIPO_ESPECIAL


@pytest.mark.parametrize("bruto, esperado", [
    ("  José  D'Ávila-Neto ", "JOSE D AVILA NETO"),
    ("FAUSTO SANTOS JR.", "FAUSTO SANTOS JR"),
    ("Átila Lira", "ATILA LIRA"),
    ("DEP. ROSEANA SARNEY", "ROSEANA SARNEY"),
    ("DEP JOSIVALDO JP", "JOSIVALDO JP"),
    ("DEPIERI NETO", "DEPIERI NETO"),
    (None, ""),
])
def test_normalizar_nome(bruto, esperado):
    assert comum.normalizar(bruto) == esperado


@pytest.mark.parametrize("bruto, esperado", [
    ("ZE ADRIANO (EX-PARLAMENTAR GERLEN DINIZ, NOS TERMOS ART. 78 LDO 2025 E DA MENSAGEM 95-CN, DE 06.11.25)",
     ("ZE ADRIANO", "GERLEN DINIZ")),
    # a fonte corta alguns nomes antes de fechar o parêntese
    ("DR. FLAVIO (EX-PARLAMENTAR DELEGADO RAMAGEM, NOS TERMOS DA DECISAO ADPF 854, DE 03",
     ("DR. FLAVIO", "DELEGADO RAMAGEM")),
    ("PEDRO UCZAI", ("PEDRO UCZAI", "")),
])
def test_separar_heranca(bruto, esperado):
    assert comum.separar_heranca(bruto) == esperado


def test_taxa_de_execucao():
    taxa = comum.razao(pd.Series([50.0, 0.0, 0.0]), pd.Series([200.0, 100.0, 0.0]))
    assert taxa[0] == 0.25
    assert taxa[1] == 0
    assert math.isnan(taxa[2])  # sem empenho não há taxa


DEPUTADOS = pd.DataFrame(
    [(1, "Ana Lima", "SP", "ANA SOUZA LIMA", 56), (2, "Zé Adriano", "AC", "JOSE ADRIANO SILVA", 57),
     (3, "João Reis", "BA", "JOAO REIS", 55), (4, "João Reis", "PR", "JOAO CARLOS REIS", 55),
     (5, "Bia Novaes", "MA", "BEATRIZ NOVAES", 57)],
    columns=["id_deputado", "nome", "uf", "nome_civil", "leg_inicial"])
SENADORES = pd.DataFrame([("Caio Prado", "CAIO PRADO NETO", "RN")], columns=["nome", "nome_civil", "uf"])


def _autores(*linhas):
    return pd.DataFrame(linhas, columns=["codigo_autor", "nome_autor", "uf_emendas", "anos"])


def _ligar(nome, uf="", anos=(2024,), codigo="10"):
    return ligacao.ligar(_autores((codigo, nome, uf, tuple(anos))), DEPUTADOS, SENADORES).iloc[0]


@pytest.mark.parametrize("nome, uf, anos, id_deputado, metodo, tipo", [
    ("ANA LIMA", "SP", (2024,), 1, "nome_parlamentar", "deputado"),
    ("ANA SOUZA LIMA", "SP", (2024,), 1, "nome_civil", "deputado"),
    ("JOAO REIS", "PR", (2024,), 4, "nome_parlamentar+uf", "deputado"),
    ("JOAO REIS", "SC", (2024,), None, "ambiguo", "sem_casamento"),
    ("CAIO PRADO", "RN", (2024,), None, "senador", "senador"),
    ("FULANO DE TAL", "SP", (2024,), None, "sem_casamento", "sem_casamento"),
])
def test_regras_de_ligacao(nome, uf, anos, id_deputado, metodo, tipo):
    r = _ligar(nome, uf, anos)
    assert (None if pd.isna(r.id_deputado) else r.id_deputado, r.metodo, r.tipo_autor) == (id_deputado, metodo, tipo)


def test_estreante_da_57_nao_recebe_emenda_escrita_em_2022():
    r = _ligar("BIA NOVAES", "RO", (2023,))
    assert pd.isna(r.id_deputado) and r.tipo_autor == "sem_casamento"
    assert "Bia Novaes" in r.candidatos  # fica para revisão
    assert _ligar("BIA NOVAES", "MA", (2024,)).id_deputado == 5


def test_herdada_liga_ao_herdeiro_e_guarda_o_ex():
    r = _ligar("ZE ADRIANO (EX-PARLAMENTAR GERLEN DINIZ, NOS TERMOS ART. 78)", "AC", (2025,))
    assert (r.id_deputado, r.herdada_de) == (2, "GERLEN DINIZ")


def _manual(id_deputado):
    return pd.DataFrame([("10", "CAPITAO BIA", id_deputado, "mesmo código")],
                        columns=["codigo_autor", "nome_autor", "id_deputado", "justificativa"])


def test_ligacao_manual_vem_antes_das_regras():
    tabela = _autores(("10", "Capitão Bia", "", (2024,)), ("11", "CAPITAO BIA", "", (2024,)))
    r = ligacao.ligar(tabela, DEPUTADOS, SENADORES, _manual(5))
    assert (r.id_deputado[0], r.metodo[0], r.tipo_autor[0]) == (5, "manual", "deputado")
    assert pd.isna(r.id_deputado[1])  # a chave é código + nome


def test_ligacao_manual_recusa_id_fora_da_legislatura():
    with pytest.raises(ValueError, match="999"):
        ligacao.ligar(_autores(("10", "CAPITAO BIA", "", (2024,))), DEPUTADOS, SENADORES, _manual(999))


def test_tabela_manual_versionada_esta_completa():
    manual = ligacao.ler_manual()
    assert len(manual) and not manual.duplicated(["codigo_autor", "nome_autor"]).any()
    assert (manual["justificativa"].str.len() > 0).all()


def _emenda(codigo, tipo, empenhado, pago, rap=0.0, herdada="", uf="SP", municipio="Santos",
            localidade="SANTOS - SP", funcao="Saúde", ano=2024):
    return dict(id_deputado=1, nome_deputado="Ana Lima", uf="SP", ano=ano, codigo_emenda=codigo, tipo=tipo,
                empenhado=empenhado, liquidado=pago, pago=pago, rap_pagos=rap, herdada_de=herdada,
                uf_emenda=uf, municipio=municipio, localidade=localidade, funcao=funcao)


EMENDAS = pd.DataFrame([
    _emenda("a", FD, 100.0, 20.0, rap=30.0),
    _emenda("a", FD, 100.0, 0.0, uf="BA", municipio="Ilhéus", localidade="ILHÉUS - BA", funcao="Educação"),
    _emenda("b", ESP, 200.0, 200.0, uf="", municipio="", localidade="Nacional"),
    _emenda("c", FD, 999.0, 999.0, herdada="GERLEN DINIZ"),
])


def test_por_ano_nao_soma_herdadas_e_separa_tipos():
    r = indicadores.por_ano(EMENDAS).iloc[0]
    assert (r.n_emendas, r.empenhado, r.pago, r.rap_pagos, r.pago_total) == (2, 400, 220, 30, 250)
    assert r.taxa_execucao == 0.55
    assert (r.empenhado_fd, r.taxa_execucao_fd, r.empenhado_esp, r.taxa_execucao_esp) == (200, 0.1, 200, 1)
    assert (r.n_emendas_herdadas, r.empenhado_herdado) == (1, 999)


def test_por_deputado_distribuicao():
    r = indicadores.por_deputado(EMENDAS).iloc[0]
    assert r.periodo == "2024-2026"
    assert (r.funcao_1, r.funcao_1_pct, r.funcao_2, r.funcao_2_pct) == ("Saúde", 75, "Educação", 25)
    assert (r.n_municipios, r.pct_no_estado, r.pct_nacional, r.pct_sem_municipio) == (2, 25, 50, 50)


def test_2023_fica_a_parte():
    dados = pd.concat([EMENDAS, pd.DataFrame([_emenda("d", FD, 10.0, 10.0, ano=2023)])])
    r = indicadores.por_deputado(dados).set_index("periodo")
    assert r.loc["2023", "empenhado"] == 10
    assert r.loc["2024-2026", "empenhado"] == 400


def test_planos_por_autor_sem_dados_bancarios():
    planos = pd.DataFrame({
        "codigo_parlamentar_emenda_plano_acao": ["7", "7"],
        "nome_parlamentar_emenda_plano_acao": ["Ana Lima", "Ana Lima"],
        "ano_emenda_parlamentar_plano_acao": ["2024", "2024"],
        "cnpj_beneficiario_plano_acao": ["1", "1"],
        "situacao_plano_acao": ["CIENTE", "IMPEDIDO"],
        "valor_custeio_plano_acao": [10.0, 0.0], "valor_investimento_plano_acao": [30.0, 60.0],
        "codigo_banco_plano_acao": ["001", "001"], "numero_conta_plano_acao": [1, 1],
    })
    r = transferegov.por_autor_ano(planos)
    assert not [c for c in r.columns if any(x in c for x in ("banco", "agencia", "conta"))]
    r = r.iloc[0]
    assert (r.n_planos, r.valor_planos, r.valor_sem_impedidos, r.n_beneficiarios, r.pct_impedidos) == (2, 100, 40, 1, 50)


def test_conferencia_compara_planos_com_empenhado_e_pago():
    resumo = pd.DataFrame([("7", 2026, "Ana Lima", 1, "deputado", 100.0, 40.0)], columns=[
        "codigo_autor", "ano", "nome_autor", "id_deputado", "tipo_autor", "valor_planos", "valor_sem_impedidos"])
    cgu = pd.DataFrame([("7", "ANA LIMA", 2026, ESP, 100.0, 40.0, 0.0)], columns=[
        "codigo_autor", "nome_autor", "ano", "tipo", "empenhado", "pago", "rap_pagos"])
    r = transferegov.conferir(resumo, cgu).iloc[0]
    assert (r.diferenca, r.bate, r.bate_com_pago) == (-60, False, True)


def test_cruzamento_exclui_amostra_insuficiente():
    emendas = pd.DataFrame({"id_deputado": [1, 2], "empenhado": [100.0, 100.0], "pago": [40.0, 10.0],
                            "pago_total": [50.0, 10.0], "taxa_execucao": [0.4, 0.1]})
    iag = pd.DataFrame({"id_deputado": [1, 2], "iag_ponderado": [80.0, None], "faixa": ["alinhado", None],
                        "amostra_suficiente": [True, False]})
    r = cruzamento.juntar(emendas, iag)
    assert list(r.id_deputado) == [1]
    assert r.pct_pago_no_ano.iloc[0] == 0.8
