"""Testes do painel (T08): o app abre sem erro e a versão estática monta os dados."""

from pathlib import Path

import pytest

APP = str(Path(__file__).resolve().parents[1] / "src" / "iag" / "painel" / "app.py")

pytestmark = pytest.mark.banco


def test_app_abre_e_mostra_ficha():
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_file(APP, default_timeout=180)
    at.query_params["deputado"] = "74400"  # Paulo Pimenta: ex-ministro e Líder do Governo
    at.run()
    assert not at.exception
    assert at.dataframe[0].value.shape[0] > 500
    assert any("Paulo Pimenta" in s.value for s in at.subheader)


def test_publicacao_sem_nota_para_amostra_insuficiente():
    from iag.painel import dados as d

    t = d.tabela(d.engine_leitor(), "legislatura")
    insuf = t[~t["amostra_suficiente"]]
    assert len(insuf) > 0 and insuf["iag_ponderado"].isna().all()
    assert insuf["avisos"].str.startswith("amostra insuficiente").all()


def test_estatico_monta_dados():
    from iag.painel import dados as d
    from iag.painel.estatico import montar

    m = montar(d.engine_leitor())
    assert {"meta", "periodos", "deputados", "valores", "votacoes", "divergencias"} <= set(m)
    assert m["meta"]["cortes"] == [24.7, 50.2, 71.8, 87.6]
    leg = m["valores"]["legislatura"]
    assert all(v[1] is not None for v in leg if v[8])
    # foto oficial (urlFoto da API) à esquerda do nome: quase todos têm
    com_foto = [dep for dep in m["deputados"] if dep[4]]
    assert len(com_foto) >= 0.95 * len(m["deputados"])
    assert all(dep[4].startswith("https://www.camara.leg.br/") for dep in com_foto)
