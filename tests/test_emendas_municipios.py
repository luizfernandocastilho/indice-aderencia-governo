"""Testes das emendas por município (população IBGE × valor recebido, com autores)."""

import json

import pandas as pd

from iag.emendas import municipios as mu


def _ibge(pasta):
    (pasta / "municipios.json").write_text(json.dumps([
        {"id": 1, "nome": "São José do Norte", "microrregiao": {"mesorregiao": {"UF": {"sigla": "RS"}}}},
        {"id": 2, "nome": "Embu das Artes", "microrregiao": None,
         "regiao-imediata": {"regiao-intermediaria": {"UF": {"sigla": "SP"}}}},
    ]), encoding="utf-8")
    cab = {"D1C": "Município (Código)", "V": "Valor", "D3N": "Ano"}
    (pasta / "populacao_estimada.json").write_text(json.dumps([
        cab, {"D1C": "1", "V": "1000", "D3N": "2025"}, {"D1C": "1", "V": "1100", "D3N": "2026"},
        {"D1C": "2", "V": "10000", "D3N": "2026"}, {"D1C": "2", "V": "9000", "D3N": "2025"},
    ]), encoding="utf-8")


NOMES = pd.DataFrame({"uf": ["SP"], "nome_cgu": ["EMBU"], "codigo_ibge": [2], "justificativa": ["nome antigo"]})


def test_tabela_versionada_de_nomes_bate_com_formato():
    t = pd.read_csv(mu.NOMES, dtype={"codigo_ibge": int})
    assert list(t.columns) == ["uf", "nome_cgu", "codigo_ibge", "justificativa"] and not t.duplicated(["uf", "nome_cgu"]).any()


def _pagamentos():
    linhas = [  # tipo, autor, município, UF, natureza, CNPJ, valor
        ("Emenda Individual - Transferências Especiais", "1", "FULANO", "SÃO JOSÉ DO NORTE", "RS", "Município", "11111111000100", 110.0),
        ("Emenda de Bancada", "B1", "BANCADA DO RS", "SAO JOSE DO NORTE", "RS", "Associação Privada", "22222222000100", 110.0),
        ("Emenda de Comissão", "C1", "COM. DA SAUDE", "EMBU", "SP", "Fundo Público da Administração Direta Municipal", "33333333000100", 500.0),
        ("Emenda Individual - Transferências com Finalidade Definida", "1", "FULANO", "BRASÍLIA", "DF", "Sociedade de Economia Mista", "00000000000191", 999.0),
        ("Emenda de Bancada", "B1", "BANCADA DO RS", "PORTO ALEGRE", "RS", "Estado ou Distrito Federal", "44444444000100", 50.0),
    ]
    p = pd.DataFrame(linhas, columns=["tipo", "codigo_autor", "nome_autor", "municipio_favorecido", "uf_favorecido",
                                      "natureza", "codigo_favorecido", "valor"])
    p["ano"] = 2025
    return p


def test_ibge_usa_ano_mais_recente_e_uf_pela_regiao_imediata(tmp_path):
    _ibge(tmp_path)
    ib = mu.ler_ibge(tmp_path).set_index("codigo_ibge")
    assert ib.loc[2, "uf"] == "SP" and ib.loc[1, "populacao"] == 1100 and set(ib["ano_populacao"]) == {2026}


def test_ligacao_por_nome_e_tabela_de_nomes_antigos(tmp_path):
    _ibge(tmp_path)
    p = mu.ligar_municipios(_pagamentos(), mu.ler_ibge(tmp_path), NOMES)
    assert list(p["codigo_ibge"][:3]) == [1, 1, 2]  # "EMBU" é o nome antigo de Embu das Artes


def test_esfera_e_valor_por_habitante(tmp_path):
    _ibge(tmp_path)
    ib = mu.ler_ibge(tmp_path)
    lig = pd.DataFrame({"codigo_autor": ["1"], "nome_autor": ["FULANO"], "id_deputado": ["7"], "tipo_autor": ["deputado"]})
    p = mu.autores(mu.ligar_municipios(_pagamentos(), ib, NOMES), lig)
    assert list(mu.esfera(p)) == ["municipal", "privada", "municipal", "intermediário", "estadual"]
    m, pares, cob = mu.por_municipio(p, ib)
    m = m.set_index("codigo_ibge")
    assert m.loc[1, "valor"] == 220.0 and m.loc[1, "por_habitante"] == 0.2 and m.loc[1, "n_autores"] == 2
    assert m.loc[1, "valor_privadas"] == 110.0 and m.loc[2, "valor_comissão"] == 500.0
    assert m.loc[1, "pct_maior_autor"] == 50.0
    dep = pares[pares["tipo_autor"] == "deputado"].iloc[0]
    assert dep["id_deputado"] == 7 and dep["codigo_ibge"] == 1
    assert cob.set_index("esfera").loc["intermediário", "valor_mi"] == round(999 / 1e6, 1)
