"""Testes da rotina semanal e do congelamento (T10), sem rede e sem mexer no banco."""

from datetime import date

import pandas as pd
import pytest

from iag.rotina import executar as r


@pytest.fixture
def isolada(tmp_path, monkeypatch):
    """Pastas temporárias e etapas pesadas trocadas por registros de chamada."""
    monkeypatch.setattr(r, "PASTA_ROTINA", tmp_path)
    monkeypatch.setattr(r, "MARCADOR_CONGELADO", tmp_path / "CONGELADO.json")
    monkeypatch.setattr(r, "REGISTRO", tmp_path / "execucoes.jsonl")
    monkeypatch.setattr(r, "avisar", lambda *a: chamadas.append("avisar"))
    chamadas: list[str] = []
    leg = pd.DataFrame({"id_deputado": [1], "nome_parlamentar": ["A"], "partido_atual": ["X"], "uf": ["SP"],
                        "iag_ponderado": [50.0], "faixa": ["independente"]})
    monkeypatch.setattr(r, "retrato", lambda e: ({"votacoes_elegiveis": 1}, leg))
    monkeypatch.setattr(r, "recalcular", lambda e: chamadas.append("recalcular"))
    monkeypatch.setattr(r, "publicar", lambda e, final=False: chamadas.append(f"publicar final={final}"))
    monkeypatch.setattr(r, "publicar_pages", lambda final=False: chamadas.append(f"pages final={final}") or "pages ok")
    monkeypatch.setattr(r, "testar", lambda: (True, "ok"))
    import iag.publicacao.exportar as ex
    monkeypatch.setattr(ex, "cargas_origem", lambda e: pd.DataFrame({"conjunto": ["v"], "ano": [2026], "sha256": ["a"]}))
    return chamadas


def test_anos_a_baixar():
    assert r.anos_a_baixar(date(2026, 12, 14)) == [2026]
    assert r.anos_a_baixar(date(2027, 1, 4)) == [2026, 2027]
    assert r.anos_a_baixar(date(2027, 2, 1)) == [2026, 2027]


def test_data_do_congelamento():
    assert r.DATA_CONGELAMENTO == date(2027, 2, 1)


def test_mudancas_de_faixa():
    antes = pd.DataFrame({"id_deputado": [1, 2], "iag_ponderado": [70.0, 30.0], "faixa": ["independente", "oposicionista moderado"]})
    depois = pd.DataFrame({"id_deputado": [1, 2, 3], "nome_parlamentar": ["A", "B", "C"], "partido_atual": ["X"] * 3,
                           "uf": ["SP"] * 3, "iag_ponderado": [72.0, 30.5, None],
                           "faixa": ["alinhado", "oposicionista moderado", "amostra insuficiente"]})
    m = r.mudancas_de_faixa(antes, depois)
    assert [(x["id_deputado"], x["de"], x["para"]) for x in m] == [
        (1, "independente", "alinhado"), (3, "sem registro", "amostra insuficiente")]


def test_sem_mudancas_nao_recalcula(isolada, monkeypatch):
    monkeypatch.setattr(r, "baixar", lambda e, anos: [])
    e = r.rodar(date(2026, 12, 28), engine=object())
    assert e.status == "sem_mudancas" and isolada == []
    assert r.REGISTRO.read_text(encoding="utf-8").count("\n") == 1


def test_falha_nos_testes_nao_publica_e_avisa(isolada, monkeypatch):
    monkeypatch.setattr(r, "baixar", lambda e, anos: ["votacoesVotos-2026"])
    monkeypatch.setattr(r, "testar", lambda: (False, "1 failed"))
    e = r.rodar(date(2026, 12, 14), engine=object())
    assert e.status == "falha" and e.etapa == "testes"
    assert isolada == ["recalcular", "avisar"]


def test_erro_em_etapa_vira_falha(isolada, monkeypatch):
    def quebra(e, anos):
        raise RuntimeError("HTTP 500")
    monkeypatch.setattr(r, "baixar", quebra)
    e = r.rodar(date(2026, 12, 14), engine=object())
    assert e.status == "falha" and e.etapa == "download" and "HTTP 500" in e.mensagem
    assert "avisar" in isolada


def test_atualizacao_publica(isolada, monkeypatch):
    monkeypatch.setattr(r, "baixar", lambda e, anos: ["votacoesVotos-2026"])
    e = r.rodar(date(2026, 12, 14), engine=object())
    assert e.status == "atualizado"
    assert isolada == ["recalcular", "publicar final=False", "pages final=False"]
    assert e.pages == "pages ok"
    assert not r.MARCADOR_CONGELADO.exists()


def test_congelamento_roda_mesmo_sem_mudanca_e_desliga_a_rotina(isolada, monkeypatch):
    monkeypatch.setattr(r, "baixar", lambda e, anos: [])
    e = r.rodar(date(2027, 2, 1), engine=object())
    assert e.status == "congelado" and r.MARCADOR_CONGELADO.exists()
    assert isolada == ["recalcular", "publicar final=True", "pages final=True"]
    seguinte = r.rodar(date(2027, 2, 8), engine=object())
    assert seguinte.status == "ja_congelado"
    assert isolada == ["recalcular", "publicar final=True", "pages final=True"]


def test_falha_no_pages_so_avisa(isolada, monkeypatch):
    """Sem rede ou sem permissão no GitHub, a rotina termina atualizada e registra a falha."""
    import subprocess

    from iag.painel import pages

    def falha(origem):
        raise subprocess.CalledProcessError(1, ["git", "push"], stderr="sem rede")

    monkeypatch.undo()
    monkeypatch.setattr(pages, "publicar", falha)
    monkeypatch.setattr(r, "avisar", lambda *a: isolada.append("avisar"))
    assert r.publicar_pages() == "GitHub Pages: falhou (sem rede)"
    assert isolada[-1] == "avisar"
