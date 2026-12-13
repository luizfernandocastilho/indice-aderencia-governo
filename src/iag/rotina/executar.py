"""Rotina semanal de atualização do IAG e congelamento da versão final (T10).

Uma execução:

1. para se a versão final já foi congelada (``dados/rotina/CONGELADO.json``);
2. baixa de novo os arquivos anuais do ano corrente (e do anterior em janeiro) e o de deputados;
   a carga bronze só recarrega um arquivo se o SHA-256 mudou;
3. se nenhum arquivo anual mudou, registra "sem mudanças" e termina (o caso do recesso);
4. se mudou: refaz prata (votações, API da Câmara e dimensões), ouro, o índice e a
   sensibilidade, sempre com os cortes de faixa fixos de ``parametros`` (as faixas não são recalculadas);
5. roda os testes; se algum falhar, não publica e avisa;
6. publica: base aberta em ``dados/publicacao/atual`` (versão ``1.0+AAAAMMDD``) e painel estático,
   que também vai para o GitHub Pages (branch gh-pages; uma falha no envio só gera aviso);
7. registra contagens, diferenças em relação à execução anterior e quem mudou de faixa.

Com ``congelar=True`` (a partir de 1/2/2027) faz uma execução completa, mesmo sem mudança,
exporta a versão "57ª legislatura — final" em ``dados/publicacao/final`` e grava o marcador
de congelamento: as execuções seguintes não fazem mais nada.
"""

from __future__ import annotations

import json
import logging
import os
import subprocess
import traceback
from dataclasses import asdict, dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path

import pandas as pd
from sqlalchemy import Engine, text

from iag import parametros as p
from iag.db import RAIZ, motor

log = logging.getLogger(__name__)

PASTA_ROTINA = RAIZ / "dados" / "rotina"
MARCADOR_CONGELADO = PASTA_ROTINA / "CONGELADO.json"
REGISTRO = PASTA_ROTINA / "execucoes.jsonl"
DATA_CONGELAMENTO = p.DATA_FIM + timedelta(days=1)  # 1/2/2027, dia seguinte ao fim da legislatura
VERSAO_FINAL = "57ª legislatura — final"
PASTA_FINAL = RAIZ / "dados" / "publicacao" / "final"


@dataclass
class Execucao:
    inicio: str
    status: str = "em_andamento"  # sem_mudancas | atualizado | congelado | falha | ja_congelado
    etapa: str = ""
    mensagem: str = ""
    anos_baixados: list[int] = field(default_factory=list)
    arquivos_mudaram: list[str] = field(default_factory=list)
    hash_origem: str = ""
    antes: dict = field(default_factory=dict)
    depois: dict = field(default_factory=dict)
    mudancas_faixa: list[dict] = field(default_factory=list)
    pages: str = ""
    fim: str = ""


# ---------------------------------------------------------------- retratos


def retrato(engine: Engine) -> tuple[dict, pd.DataFrame]:
    """Contagens da base e o IAG da legislatura por deputado, para comparar execuções."""
    with engine.connect() as con:
        existe = con.execute(text("SELECT to_regclass('ouro.iag') IS NOT NULL")).scalar()
        if not existe:
            return {}, pd.DataFrame(columns=["id_deputado", "nome_parlamentar", "iag_ponderado", "faixa"])
        cont = con.execute(
            text(
                """SELECT (SELECT count(*) FROM prata.votacoes) AS votacoes_nominais,
                          (SELECT count(DISTINCT id_votacao) FROM ouro.deputado_votacao) AS votacoes_elegiveis,
                          (SELECT count(*) FROM ouro.deputado_votacao) AS linhas_deputado_votacao,
                          (SELECT max(data)::text FROM ouro.deputado_votacao) AS ultima_votacao,
                          (SELECT count(*) FROM ouro.iag WHERE periodo = 'legislatura') AS deputados,
                          (SELECT count(*) FROM ouro.iag WHERE periodo = 'legislatura' AND amostra_suficiente)
                                AS deputados_amostra_suficiente,
                          (SELECT max(mediana_camara) FROM ouro.iag WHERE periodo = 'legislatura') AS mediana_camara"""
            )
        ).mappings().one()
        avisos = 0
        if con.execute(text("SELECT to_regclass('ouro.validacao_sensibilidade') IS NOT NULL")).scalar():
            avisos = con.execute(text("SELECT count(*) FROM ouro.validacao_sensibilidade WHERE aviso_sensibilidade")).scalar()
        leg = pd.read_sql(
            text(
                """SELECT id_deputado, nome_parlamentar, partido_atual, uf, iag_ponderado,
                          CASE WHEN amostra_suficiente THEN faixa ELSE 'amostra insuficiente' END AS faixa
                   FROM ouro.iag WHERE periodo = 'legislatura'"""
            ),
            con,
        )
    d = {k: (float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else v) for k, v in cont.items()}
    d = {k: (int(v) if isinstance(v, float) and v.is_integer() and k != "mediana_camara" else v) for k, v in d.items()}
    d["avisos_sensibilidade"] = int(avisos)
    return d, leg


def mudancas_de_faixa(antes: pd.DataFrame, depois: pd.DataFrame) -> list[dict]:
    """Deputados cuja faixa (ou situação de amostra) na legislatura mudou entre duas execuções."""
    m = depois.merge(antes[["id_deputado", "faixa", "iag_ponderado"]], on="id_deputado", how="left", suffixes=("", "_antes"))
    m["faixa_antes"] = m["faixa_antes"].fillna("sem registro")
    mud = m[m["faixa"] != m["faixa_antes"]].sort_values("nome_parlamentar")
    return [
        {
            "id_deputado": int(r.id_deputado),
            "deputado": f"{r.nome_parlamentar} ({r.partido_atual}-{r.uf})",
            "de": r.faixa_antes,
            "para": r.faixa,
            "iag_antes": None if pd.isna(r.iag_ponderado_antes) else round(float(r.iag_ponderado_antes), 1),
            "iag_depois": None if pd.isna(r.iag_ponderado) else round(float(r.iag_ponderado), 1),
        }
        for r in mud.itertuples()
    ]


# ---------------------------------------------------------------- etapas


def anos_a_baixar(hoje: date) -> list[int]:
    """Ano corrente e, em janeiro e fevereiro, também o anterior (fecha dezembro), dentro da legislatura."""
    anos = {hoje.year} | ({hoje.year - 1} if hoje.month <= 2 else set())
    return sorted(a for a in anos if p.DATA_INICIO.year <= a <= p.DATA_FIM.year)


def baixar(engine: Engine, anos: list[int]) -> list[str]:
    """Carga bronze dos anos pedidos; devolve os arquivos anuais que mudaram."""
    from iag.ingestao.bronze import CONJUNTOS_SEM_ANO, ingerir_tudo

    res = ingerir_tudo(engine, anos=tuple(anos))
    for r in res:
        log.info("bronze %s %s: %s", r.conjunto, r.ano or "-", r.status)
    return [
        f"{r.conjunto}-{r.ano}" for r in res
        if r.status in ("carregado", "substituido") and r.conjunto not in CONJUNTOS_SEM_ANO
    ]


def recalcular(engine: Engine) -> None:
    """Prata, coleta da API, ouro, índice e sensibilidade. Os cortes das faixas vêm de parametros."""
    from iag.calculo import iag
    from iag.ingestao import api
    from iag.ouro import base, visoes
    from iag.prata import dimensoes, votacoes
    from iag.validacao import validacao as v

    votacoes.construir(engine)
    # deputados, líderes, histórico e tramitações mudam toda semana: coleta de novo;
    # proposições e autores só para chaves novas.
    api.coletar(engine, "api_deputados", ["57"], "deputados", paginado=True,
                params={"idLegislatura": 57}, atualizar=True)
    api.coletar(engine, "api_lideres", ["57"], "legislaturas/{chave}/lideres", paginado=True, atualizar=True)
    with engine.connect() as con:
        deps = con.execute(text(
            """SELECT DISTINCT d->>'id' FROM bronze.api_deputados, jsonb_array_elements(resposta->'dados') d
               UNION SELECT DISTINCT deputado_id::text FROM bronze.votacoes_votos""")).scalars().all()
        props = con.execute(text(
            """SELECT DISTINCT p.proposicao_id::text FROM bronze.votacoes_proposicoes p
               JOIN prata.votacoes v ON v.id_votacao = p."idVotacao" """)).scalars().all()
    deps, props = sorted(set(deps), key=int), sorted(set(props), key=int)
    api.coletar(engine, "api_deputados_historico", deps, "deputados/{chave}/historico", atualizar=True)
    api.coletar(engine, "api_proposicoes", props, "proposicoes/{chave}")
    api.coletar(engine, "api_proposicoes_autores", props, "proposicoes/{chave}/autores")
    api.coletar(engine, "api_proposicoes_tramitacoes", props, "proposicoes/{chave}/tramitacoes", atualizar=True)
    dimensoes.construir(engine)
    base.construir(engine)
    visoes.criar(engine)
    iag.construir(engine)
    v.gravar_sensibilidade(engine, v.sensibilidade(v.linhas(engine), v.oficial(engine))[0])


def testar() -> tuple[bool, str]:
    """Roda a suíte de testes; devolve (passou, fim da saída)."""
    env = {**os.environ, "PYTHONPATH": str(RAIZ / "src")}
    r = subprocess.run(["uv", "run", "pytest", "-q", "-p", "no:cacheprovider"], cwd=RAIZ, env=env,
                       capture_output=True, text=True)
    saida = (r.stdout + r.stderr).strip().splitlines()
    return r.returncode == 0, "\n".join(saida[-15:])


def publicar(engine: Engine, final: bool = False) -> dict:
    """Base aberta em dados/publicacao/atual e painel estático; na versão final, também em dados/publicacao/final."""
    from iag.painel import estatico
    from iag.publicacao.exportar import PASTA_PADRAO, exportar

    res = exportar(PASTA_PADRAO, engine)
    estatico.gerar(RAIZ / "dados" / "publicacao" / "painel")
    if final:
        res = exportar(PASTA_FINAL, engine, versao=VERSAO_FINAL)
        estatico.gerar(PASTA_FINAL / "painel", versao_base=VERSAO_FINAL)
    return res


def publicar_pages(final: bool = False) -> str:
    """Envia o painel (o final, no congelamento) ao GitHub Pages; devolve uma linha para o registro.

    Uma falha aqui não desfaz a publicação local: vira mensagem no registro e notificação.
    """
    from iag.painel import pages

    origem = PASTA_FINAL / "painel" if final else pages.PASTA_PAINEL
    try:
        r = pages.publicar(origem)
    except Exception as exc:  # noqa: BLE001 - git/rede: registra e segue
        detalhe = getattr(exc, "stderr", "") or str(exc)
        avisar("IAG: painel não foi para o GitHub Pages", detalhe.strip()[:200])
        return f"GitHub Pages: falhou ({detalhe.strip()[:500]})"
    if r.status == "sem_mudancas":
        return f"GitHub Pages: painel já estava atualizado em {r.url}"
    return f"GitHub Pages: painel publicado em {r.url} (commit {r.commit})"


def avisar(titulo: str, texto: str) -> None:
    """Notificação do macOS; o registro em dados/rotina é a fonte do alerta."""
    try:
        subprocess.run(["osascript", "-e", f"display notification {json.dumps(texto[:200])} with title {json.dumps(titulo)}"],
                       timeout=10, capture_output=True)
    except Exception:  # noqa: BLE001 - notificação é só conveniência
        pass


# ---------------------------------------------------------------- registro


def registrar(e: Execucao) -> Path:
    PASTA_ROTINA.mkdir(parents=True, exist_ok=True)
    with REGISTRO.open("a", encoding="utf-8") as f:
        f.write(json.dumps(asdict(e), ensure_ascii=False, default=str) + "\n")
    caminho = PASTA_ROTINA / f"{e.inicio[:16].replace(':', '').replace('T', '-')}.md"
    caminho.write_text(relatorio(e), encoding="utf-8")
    return caminho


def relatorio(e: Execucao) -> str:
    l = [f"# Rotina do IAG · {e.inicio[:16].replace('T', ' ')}", "", f"**Situação:** {e.status}"]
    if e.mensagem:
        l += ["", e.mensagem]
    if e.anos_baixados:
        l += ["", f"Anos baixados: {', '.join(map(str, e.anos_baixados))}. "
              f"Arquivos que mudaram: {', '.join(e.arquivos_mudaram) or 'nenhum'}."]
    if e.depois:
        l += ["", "| Medida | Antes | Depois |", "|---|---|---|"]
        for k, v in e.depois.items():
            l.append(f"| {k} | {e.antes.get(k, '')} | {v} |")
        l += ["", f"**Mudaram de faixa na legislatura: {len(e.mudancas_faixa)}**"]
        if e.mudancas_faixa:
            l += ["", "| Deputado | De | Para | IAG antes | IAG depois |", "|---|---|---|---|---|"]
            l += [f"| {m['deputado']} | {m['de']} | {m['para']} | {m['iag_antes']} | {m['iag_depois']} |" for m in e.mudancas_faixa]
    if e.pages:
        l += ["", e.pages]
    if e.hash_origem:
        l += ["", f"Hash dos dados de origem: `{e.hash_origem}`"]
    return "\n".join(l) + "\n"


# ---------------------------------------------------------------- execução


def rodar(hoje: date | None = None, forcar: bool = False, congelar: bool | None = None,
          engine: Engine | None = None) -> Execucao:
    hoje = hoje or date.today()
    engine = engine or motor()
    congelar = hoje >= DATA_CONGELAMENTO if congelar is None else congelar
    e = Execucao(inicio=datetime.now().isoformat(timespec="seconds"))

    if MARCADOR_CONGELADO.exists():
        e.status, e.mensagem = "ja_congelado", f"Versão final congelada: {MARCADOR_CONGELADO.read_text(encoding='utf-8')}"
        e.fim = datetime.now().isoformat(timespec="seconds")
        registrar(e)
        return e

    from iag.publicacao.exportar import cargas_origem, hash_origem

    try:
        e.etapa = "retrato anterior"
        e.antes, leg_antes = retrato(engine)
        e.etapa = "download"
        e.anos_baixados = anos_a_baixar(hoje)
        e.arquivos_mudaram = baixar(engine, e.anos_baixados)
        e.hash_origem = hash_origem(cargas_origem(engine))
        if not e.arquivos_mudaram and not forcar and not congelar:
            e.status, e.mensagem = "sem_mudancas", "Nenhum arquivo de votações mudou na Câmara: nada recalculado."
            return e
        e.etapa = "recálculo"
        recalcular(engine)
        e.etapa = "testes"
        ok, saida = testar()
        if not ok:
            e.status = "falha"
            e.mensagem = "Testes falharam: nada foi publicado.\n\n```\n" + saida + "\n```"
            return e
        e.etapa = "comparação"
        e.depois, leg_depois = retrato(engine)
        e.mudancas_faixa = mudancas_de_faixa(leg_antes, leg_depois)
        e.etapa = "publicação"
        publicar(engine, final=congelar)
        e.etapa = "GitHub Pages"
        e.pages = publicar_pages(final=congelar)
        if congelar:
            PASTA_ROTINA.mkdir(parents=True, exist_ok=True)
            MARCADOR_CONGELADO.write_text(
                json.dumps({"data": hoje.isoformat(), "versao": VERSAO_FINAL, "hash_origem": e.hash_origem,
                            "pasta": str(PASTA_FINAL)}, ensure_ascii=False),
                encoding="utf-8",
            )
            e.status = "congelado"
            e.mensagem = f"Versão final congelada em {PASTA_FINAL}."
        else:
            e.status = "atualizado"
        e.etapa = ""
        return e
    except Exception as exc:  # noqa: BLE001 - qualquer falha vira registro e alerta
        e.status = "falha"
        e.mensagem = f"Falha na etapa {e.etapa}: {exc}\n\n```\n{traceback.format_exc()[-3000:]}\n```"
        return e
    finally:
        if e.status != "ja_congelado":
            e.fim = datetime.now().isoformat(timespec="seconds")
            caminho = registrar(e)
            if e.status == "falha":
                avisar("IAG: a rotina falhou", f"Etapa {e.etapa}. Registro em {caminho}")
