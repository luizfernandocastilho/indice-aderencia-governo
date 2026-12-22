"""Publica o painel estático no GitHub Pages (branch gh-pages).

Uso: ``python -m iag.painel.pages [pasta]`` (padrão: dados/publicacao/painel, gerada por
``make painel-estatico``). Copia index.html, dados.json e, quando existirem, as páginas de emendas e municípios para uma cópia de trabalho do branch
gh-pages em ``dados/gh-pages`` (fora do Git do main), grava CNAME e .nojekyll, faz commit e push.
Se nada mudou, não faz commit. O branch gh-pages só guarda o painel; o código e os dados
brutos continuam fora dele.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

from iag.db import RAIZ
from iag.painel.dados import PAGES_BRANCH, PAGES_DOMINIO

PASTA_PAINEL = RAIZ / "dados" / "publicacao" / "painel"
COPIA = RAIZ / "dados" / "gh-pages"
ARQUIVOS = ("index.html", "dados.json")
# páginas de emendas e municípios: enviadas quando make painel-estatico as gerou
OPCIONAIS = ("emendas.html", "emendas.json", "municipios.html", "municipios.json")


@dataclass
class Resultado:
    status: str  # publicado | sem_mudancas
    commit: str = ""
    url: str = ""


def url_publica() -> str:
    return f"https://{PAGES_DOMINIO}/" if PAGES_DOMINIO else (
        "https://luizfernandocastilho.github.io/indice-aderencia-governo/"
    )


def _git(*args: str, cwd: Path | None = None, checar: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=cwd or RAIZ, capture_output=True, text=True, check=checar)


def preparar_copia(branch: str = PAGES_BRANCH, copia: Path = COPIA) -> Path:
    """Garante uma worktree do branch gh-pages em ``copia``, criando o branch (órfão) se não existir."""
    if (copia / ".git").exists():
        _git("fetch", "origin", branch, cwd=copia, checar=False)
        if _git("rev-parse", "--verify", "-q", f"origin/{branch}", cwd=copia, checar=False).returncode == 0:
            _git("reset", "-q", "--hard", f"origin/{branch}", cwd=copia)
        return copia
    _git("worktree", "prune")
    copia.parent.mkdir(parents=True, exist_ok=True)
    remoto = _git("ls-remote", "--exit-code", "--heads", "origin", branch, checar=False).returncode == 0
    if remoto:
        _git("fetch", "origin", f"{branch}:{branch}", checar=False)
        _git("worktree", "add", "-f", str(copia), branch)
    else:
        _git("worktree", "add", "-f", "--detach", str(copia))
        _git("checkout", "-q", "--orphan", branch, cwd=copia)
        _git("rm", "-rfq", "--ignore-unmatch", ".", cwd=copia)
    return copia


def montar_site(origem: Path, copia: Path, dominio: str = PAGES_DOMINIO) -> None:
    """Copia o painel para a worktree e grava CNAME (ou o apaga) e .nojekyll."""
    for nome in ARQUIVOS:
        if not (origem / nome).exists():
            raise FileNotFoundError(f"{origem / nome} não existe: rode make painel-estatico antes")
        shutil.copyfile(origem / nome, copia / nome)
    for nome in OPCIONAIS:
        if (origem / nome).exists():
            shutil.copyfile(origem / nome, copia / nome)
    (copia / ".nojekyll").write_text("", encoding="utf-8")
    cname = copia / "CNAME"
    if dominio:
        cname.write_text(dominio + "\n", encoding="utf-8")
    elif cname.exists():
        cname.unlink()


def publicar(origem: Path = PASTA_PAINEL, mensagem: str | None = None, enviar: bool = True,
             branch: str = PAGES_BRANCH, copia: Path = COPIA) -> Resultado:
    copia = preparar_copia(branch, copia)
    montar_site(origem, copia)
    _git("add", "-A", ".", cwd=copia)
    if not _git("status", "--porcelain", cwd=copia).stdout.strip():
        return Resultado("sem_mudancas", url=url_publica())
    _git("commit", "-q", "-m", mensagem or _mensagem(origem), cwd=copia)
    commit = _git("rev-parse", "--short", "HEAD", cwd=copia).stdout.strip()
    if enviar:
        _git("push", "-q", "origin", f"HEAD:{branch}", cwd=copia)
    return Resultado("publicado", commit=commit, url=url_publica())


def _mensagem(origem: Path) -> str:
    import json

    try:
        meta = json.loads((origem / "dados.json").read_text(encoding="utf-8"))["meta"]
        return f"Painel: dados até {meta['ultima_votacao']} (carga de {meta['ultima_carga']})"
    except Exception:  # noqa: BLE001 - a mensagem é só informativa
        return "Painel: atualização dos dados"


if __name__ == "__main__":
    origem = Path(sys.argv[1]) if len(sys.argv) > 1 else PASTA_PAINEL
    try:
        r = publicar(origem)
    except subprocess.CalledProcessError as exc:
        sys.exit(f"git {' '.join(exc.cmd[1:])} falhou:\n{exc.stderr}")
    print(f"{r.status} {r.commit} {r.url}".strip())
