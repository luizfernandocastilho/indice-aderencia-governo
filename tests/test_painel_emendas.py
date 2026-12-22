"""Testes da página de emendas (IEE) do painel estático, sem banco."""

import json

import pandas as pd

from iag.painel import emendas as pe

IEE = {
    "id_deputado": [10, 10, 99], "periodo": ["2025", "legislatura", "2025"], "provisorio": [False, True, False],
    "amostra_suficiente": [True, True, False], "iee": [80.0, 80.0, None], "iee_esperado": [75.0, 75.0, None],
    "iee_relativo": [5.0, 5.0, None], "faixa": ["alta", "alta", None], "n_emendas": [3, 3, 1],
    "empenhado": [4e6, 4e6, 1e6], "pago": [3.2e6, 3.2e6, 1e6], "rap_pagos": [0.0, 0.0, 0.0], "pct_pix": [25.0, 25.0, 0.0],
    "cota": [37e6, 37e6, 37e6], "mes_metade_pago": [7, None, None], "n_municipios": [4, 4, None],
    "pct_maior_municipio": [50.0, 50.0, None], "maior_municipio": ["X/SP", "X/SP", None],
    "pct_privadas": [10.0, 10.0, None], "pct_intermediario": [0.0, 0.0, None],
}
ANOS = {
    "id_deputado": [10, 10, 99], "nome_deputado": ["A", "A", "Z"], "uf": ["SP", "SP", "RJ"], "ano": [2023, 2025, 2025],
    "n_emendas": [2, 3, 1], "empenhado": [1e6, 4e6, 1e6], "pago": [5e5, 3.2e6, 1e6], "rap_pagos": [2.5e5, 0.0, 0.0],
    "n_emendas_herdadas": [0, 1, 0], "empenhado_herdado": [0.0, 2e6, 0.0], "pago_herdado": [0.0, 1.5e6, 0.0],
}
PAINEL = {"meta": {"faixas": ["oposição", "governista"], "cores": ["#000", "#fff"]},
          "deputados": [[7, "B", "Y", "RJ", None], [10, "A", "X", "SP", None]],
          "valores": {"legislatura": [[1, 70.0, 0, 0, 0, 0, 40, 1, 1, 0, "X"], [0, 20.0, 0, 0, 0, 0, 10, -1, 0, 0, "Y"]]}}


def _saidas(tmp_path):
    pd.DataFrame(IEE).to_csv(tmp_path / "iee_deputado.csv", index=False)
    pd.DataFrame(ANOS).to_csv(tmp_path / "emendas_deputado_ano.csv", index=False)


def test_sem_saidas_devolve_none(tmp_path):
    assert pe.montar(PAINEL, tmp_path, tmp_path / "nao-existe.csv") is None


def test_monta_valores_anos_e_iag(tmp_path):
    _saidas(tmp_path)
    e = pe.montar(PAINEL, tmp_path, tmp_path / "nao-existe.csv")
    assert [p["p"] for p in e["periodos"]] == ["2025", "legislatura"]
    assert e["deputados"][2][:4] == [99, "Z", "", "RJ"]  # tem emenda, mas não está no IAG
    v = {x[0]: x for x in e["valores"]["2025"]}
    assert v[1][1:6] == [80.0, 75.0, 5.0, 3, 1] and v[1][7:9] == [4.0, 3.2] and v[1][11] == 7
    assert v[2][4:6] == [-1, 0]  # sem nota
    assert e["anos"][1][1] == [2025, 3, 4.0, 3.2, 0.0, 1, 2.0, 1.5]
    assert e["iag"] == {1: [70.0, 1]}  # só quem tem amostra suficiente no IAG


def test_gerar_grava_pagina_e_marca_dados_json(tmp_path):
    _saidas(tmp_path)
    painel = tmp_path / "painel"
    painel.mkdir()
    (painel / "dados.json").write_text(json.dumps(PAINEL), encoding="utf-8")
    assert pe.gerar(painel, None, tmp_path, tmp_path / "nao-existe.csv")
    assert (painel / "emendas.html").exists() and (painel / "emendas.json").exists()
    assert json.loads((painel / "dados.json").read_text(encoding="utf-8"))["meta"]["pagina_emendas"] == "emendas.html"


def test_pagina_de_municipios(tmp_path):
    from iag.painel import municipios as pm

    pd.DataFrame({"codigo_ibge": [2, 1], "municipio": ["B", "A"], "uf": ["SP", "RS"], "populacao": [100, 10],
                  "ano_populacao": [2026, 2026], "valor": [0.0, 2e6], "valor_individual": [0.0, 1e6],
                  "valor_bancada": [0.0, 1e6], "valor_comissão": [0.0, 0.0], "valor_privadas": [0.0, 5e5],
                  "n_autores": [0, 2], "por_habitante": [0.0, 2e5], "indice_relativo": [0.0, 100.0],
                  "porte": ["até 5 mil", "até 5 mil"]}).to_csv(tmp_path / "municipios.csv", index=False)
    pd.DataFrame({"codigo_ibge": [1, 1], "codigo_autor": ["1", "B"], "nome_autor": ["FULANO", "BANCADA DO RS"],
                  "tipo_autor": ["deputado", "bancada"], "valor": [1e6, 1e6], "id_deputado": [7.0, None],
                  "pct_municipio": [50.0, 50.0]}).to_csv(tmp_path / "municipios_autores.csv", index=False)
    pd.DataFrame({"esfera": ["municipal"], "sem_codigo": [0], "valor_mi": [2.0], "pct": [100.0]}).to_csv(
        tmp_path / "municipios_cobertura.csv", index=False)
    m = pm.montar(tmp_path)
    assert [x[1] for x in m["municipios"]] == ["A", "B"]  # em ordem alfabética
    assert m["municipios"][0][4:7] == [2.0, 200000.0, 100.0] and m["municipios"][0][9:13] == [50.0, 50.0, 0.0, 25.0]
    assert {tuple(a) for a in m["autores"]} == {("FULANO", "deputado", 7), ("BANCADA DO RS", "bancada", None)}
    assert sorted(p[2] for p in m["pares"]) == [1.0, 1.0] and m["meta"]["ano_populacao"] == 2026
