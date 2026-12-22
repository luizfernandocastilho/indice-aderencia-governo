"""Publicação do painel no GitHub Pages, contra um repositório Git temporário (sem rede)."""

import subprocess

import pytest

from iag.painel import pages


def _git(*a, cwd):
    return subprocess.run(["git", *a], cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()


@pytest.fixture
def repo(tmp_path, monkeypatch):
    remoto = tmp_path / "remoto.git"
    _git("init", "-q", "--bare", str(remoto), cwd=tmp_path)
    local = tmp_path / "local"
    _git("init", "-q", "-b", "main", str(local), cwd=tmp_path)
    for k, v in (("user.name", "teste"), ("user.email", "teste@exemplo.invalid"), ("commit.gpgsign", "false")):
        _git("config", k, v, cwd=local)
    (local / "README.md").write_text("x")
    _git("add", ".", cwd=local)
    _git("commit", "-qm", "inicio", cwd=local)
    _git("remote", "add", "origin", str(remoto), cwd=local)
    _git("push", "-q", "origin", "main", cwd=local)
    monkeypatch.setattr(pages, "RAIZ", local)
    painel = tmp_path / "painel"
    painel.mkdir()
    (painel / "index.html").write_text("<html></html>")
    (painel / "dados.json").write_text('{"meta": {"ultima_votacao": "2026-12-10", "ultima_carga": "2026-12-13"}}')
    return local, remoto, painel


def test_cria_branch_com_cname_e_nao_repete_commit(repo):
    local, remoto, painel = repo
    copia = local / "dados" / "gh-pages"
    r = pages.publicar(painel, copia=copia)
    assert r.status == "publicado" and r.url == f"https://{pages.PAGES_DOMINIO}/"
    arquivos = set(_git("ls-tree", "--name-only", "gh-pages", cwd=remoto).splitlines())
    assert arquivos == {"CNAME", ".nojekyll", "index.html", "dados.json"}
    assert _git("show", "gh-pages:CNAME", cwd=remoto) == pages.PAGES_DOMINIO
    assert "dados até 2026-12-10" in _git("log", "-1", "--format=%s", "gh-pages", cwd=remoto)
    # o main não recebe nada do painel
    assert _git("ls-tree", "--name-only", "main", cwd=remoto) == "README.md"

    assert pages.publicar(painel, copia=copia).status == "sem_mudancas"

    (painel / "dados.json").write_text('{"meta": {"ultima_votacao": "2026-12-17", "ultima_carga": "2026-12-21"}}')
    assert pages.publicar(painel, copia=copia).status == "publicado"
    assert _git("rev-list", "--count", "gh-pages", cwd=remoto) == "2"


def test_reaproveita_branch_existente_numa_copia_nova(repo, tmp_path):
    local, remoto, painel = repo
    pages.publicar(painel, copia=local / "dados" / "gh-pages")
    _git("worktree", "remove", "--force", str(local / "dados" / "gh-pages"), cwd=local)
    _git("branch", "-D", "gh-pages", cwd=local)
    (painel / "index.html").write_text("<html>2</html>")
    assert pages.publicar(painel, copia=local / "dados" / "gh-pages").status == "publicado"
    assert _git("rev-list", "--count", "gh-pages", cwd=remoto) == "2"


def test_sem_painel_gerado_avisa(repo, tmp_path):
    local, _, _ = repo
    with pytest.raises(FileNotFoundError):
        pages.publicar(tmp_path / "nao-existe", copia=local / "dados" / "gh-pages")


def test_envia_paginas_de_emendas_e_municipios(repo):
    local, remoto, painel = repo
    for nome in pages.OPCIONAIS:
        (painel / nome).write_text("x")
    pages.publicar(painel, copia=local / "dados" / "gh-pages")
    arquivos = set(_git("ls-tree", "--name-only", "gh-pages", cwd=remoto).splitlines())
    assert set(pages.OPCIONAIS) <= arquivos
