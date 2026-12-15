"""Testes da chave ``emendas`` do painel estático (sem banco)."""

import json

import pandas as pd

from iag.painel import emendas as pe

ANO = {
    "id_deputado": [10, 10, 99], "nome_deputado": ["A", "A", "Z"], "uf": ["SP", "SP", "RJ"], "ano": [2023, 2024, 2024],
    "n_emendas": [2, 3, 1], "empenhado": [1_000_000.0, 4_000_000.0, 1.0], "liquidado": [0.0, 0.0, 0.0],
    "pago": [500_000.0, 3_000_000.0, 1.0], "rap_pagos": [250_000.0, 0.0, 0.0], "taxa_execucao": [0.5, 0.75, 1.0],
    "pago_total": [750_000.0, 3_000_000.0, 1.0], "empenhado_esp": [0.0, 1_000_000.0, 0.0], "pago_esp": [0.0, 1_000_000.0, 0.0],
    "n_emendas_herdadas": [0, 1, 0], "empenhado_herdado": [0.0, 2_000_000.0, 0.0], "pago_herdado": [0.0, 1_500_000.0, 0.0],
}
PER = {
    "id_deputado": [10], "nome_deputado": ["A"], "uf": ["SP"], "periodo": ["2024-2026"], "n_anos_com_emenda": [1],
    "n_emendas": [3], "empenhado": [4_000_000.0], "pago": [3_000_000.0], "rap_pagos": [0.0],
    "funcao_1": ["Saúde"], "funcao_1_pct": [75.0], "funcao_2": ["Urbanismo"], "funcao_2_pct": [25.0],
    "funcao_3": [None], "funcao_3_pct": [None], "pct_no_estado": [100.0], "pct_sem_municipio": [80.0],
    "n_emendas_herdadas": [1], "empenhado_herdado": [2_000_000.0], "pago_herdado": [1_500_000.0],
}


def _saidas(tmp_path):
    pd.DataFrame(ANO).to_csv(tmp_path / "emendas_deputado_ano.csv", index=False)
    pd.DataFrame(PER).to_csv(tmp_path / "emendas_deputado.csv", index=False)


def test_sem_saidas_devolve_none(tmp_path):
    assert pe.montar([[10, "A", "X", "SP", None]], tmp_path, tmp_path / "nao-existe.csv") is None


def test_monta_por_posicao_do_deputado_e_em_milhoes(tmp_path):
    _saidas(tmp_path)
    deps = [[7, "B", "Y", "RJ", None], [10, "A", "X", "SP", None]]
    e = pe.montar(deps, tmp_path, tmp_path / "nao-existe.csv")
    assert set(e["anos"]) == {1}  # posição 1 = id 10; o id 99 não está no painel
    assert e["meta"]["fora_do_painel"] == 1 and e["meta"]["data_base"] is None
    assert e["anos"][1][0] == [2023, 2, 1.0, 0.5, 0.25, 0.0, 0.0, 0, 0.0, 0.0]
    assert e["anos"][1][1][7:] == [1, 2.0, 1.5]  # herdadas em campos próprios
    p = e["periodos"][1]["2024-2026"]
    assert p[2:5] == [4.0, 3.0, 0.0] and p[5:9] == ["Saúde", 75.0, "Urbanismo", 25.0] and p[9] is None


def test_acrescentar_no_dados_json(tmp_path, monkeypatch):
    _saidas(tmp_path)
    painel = tmp_path / "painel"
    painel.mkdir()
    (painel / "dados.json").write_text(json.dumps({"deputados": [[10, "A", "X", "SP", None]]}), encoding="utf-8")
    monkeypatch.setattr(pe, "SAIDA", tmp_path)
    monkeypatch.setattr(pe.montar, "__defaults__", (tmp_path, tmp_path / "nao-existe.csv"))
    assert pe.acrescentar(painel)
    d = json.loads((painel / "dados.json").read_text(encoding="utf-8"))
    assert d["emendas"]["periodos"]["0"]["2024-2026"][1] == 3
