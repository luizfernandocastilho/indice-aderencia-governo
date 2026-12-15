"""Página de emendas do painel estático: emendas.html + emendas.json, ao lado do IAG.

O Índice de Execução das Emendas (IEE) é um módulo separado (src/iag/emendas, proposta E02):
não entra no cálculo do IAG. Aqui só se leem as saídas de ``make emendas`` e o dados.json do IAG
(para nomes, partidos, fotos e o IAG da legislatura usado no cruzamento).

Uso avulso, sem banco: ``python -m iag.painel.emendas [pasta]`` gera a página na pasta onde já
está o dados.json (padrão: dados/publicacao/painel).
"""

from __future__ import annotations

import json
import shutil
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd

from iag.emendas import parametros as pe
from iag.emendas.comum import BRUTOS, SAIDA
from iag.painel import municipios as pm

MODELO = Path(__file__).with_name("emendas.html")
FONTE_URL = "https://portaldatransparencia.gov.br/download-de-dados/emendas-parlamentares"
ARQUIVO_CGU = BRUTOS / "cgu" / "extraido" / "EmendasParlamentares.csv"
CORES_FAIXAS = ("#c6dbef", "#9ecae1", "#4292c6", "#2171b5", "#08306b")
TEXTO_FAIXAS = ("#08306b", "#08306b", "#ffffff", "#ffffff", "#ffffff")
CHAVE_PERIODOS = [str(a) for a in reversed(pe.ANOS_IEE)] + ["legislatura"]


def _mi(x) -> float | None:
    """Reais para milhões de reais, com 3 casas (precisão de mil reais)."""
    return None if pd.isna(x) else round(float(x) / 1e6, 3)


def _num(x, casas: int = 1) -> float | None:
    return None if pd.isna(x) else round(float(x), casas)


def _data_base(arquivo: Path) -> str | None:
    """Data do arquivo da CGU usado (o portal não informa a data de atualização na página)."""
    return datetime.fromtimestamp(arquivo.stat().st_mtime).astimezone().date().isoformat() if arquivo.exists() else None


def montar(painel: dict, pasta: Path = SAIDA, arquivo_cgu: Path = ARQUIVO_CGU) -> dict | None:
    """Conteúdo do emendas.json, ou None se ``make emendas`` ainda não gerou iee_deputado.csv.

    valores[periodo]: [k, IEE, esperado, relativo, faixa (-1 = sem nota), nota (1/0), nº emendas,
        empenhado, pago no ano, restos a pagar pagos, % Pix, mês da metade do pago, nº municípios,
        % no maior município, maior município, % entidades privadas, % via banco mandatário,
        dias até a ordem bancária nas emendas Pix (mediana ponderada), % do Pix com ordem em até 30 dias]
    anos[k]: [ano, nº emendas, empenhado, pago no ano, restos a pagar pagos, nº herdadas,
        empenhado herdado, pago herdado], de 2023 a 2026 (valores em R$ mi)
    iag[k]: [IAG ponderado da legislatura, faixa do IAG] (só amostra suficiente no IAG)
    """
    arq_iee, arq_anos = pasta / "iee_deputado.csv", pasta / "emendas_deputado_ano.csv"
    if not (arq_iee.exists() and arq_anos.exists()):
        return None
    iee = pd.read_csv(arq_iee, dtype={"periodo": str})
    anos = pd.read_csv(arq_anos)

    deputados = [list(d) for d in painel["deputados"]]
    idx = {int(d[0]): k for k, d in enumerate(deputados)}
    # quem tem emenda mas não aparece no IAG (ex.: sem votação no Plenário) entra só com nome e UF
    extras = anos.drop_duplicates("id_deputado").set_index("id_deputado")
    for i in sorted(set(iee["id_deputado"]) | set(anos["id_deputado"])):
        if int(i) not in idx and int(i) in extras.index:
            idx[int(i)] = len(deputados)
            deputados.append([int(i), extras.at[i, "nome_deputado"], "", extras.at[i, "uf"], None])

    faixa_idx = {n: k for k, n in enumerate(pe.NOMES_FAIXAS_IEE)}
    valores, periodos = {}, []
    for per in CHAVE_PERIODOS:
        g = iee[iee["periodo"] == per]
        if g.empty:
            continue
        valores[per] = [[
            idx[int(r.id_deputado)], _num(r.iee), _num(r.iee_esperado), _num(r.iee_relativo),
            faixa_idx.get(r.faixa, -1) if r.amostra_suficiente else -1, 1 if r.amostra_suficiente else 0,
            int(r.n_emendas), _mi(r.empenhado), _mi(r.pago), _mi(r.rap_pagos), _num(r.pct_pix),
            None if pd.isna(r.mes_metade_pago) else int(r.mes_metade_pago),
            None if pd.isna(r.n_municipios) else int(r.n_municipios), _num(r.pct_maior_municipio),
            r.maior_municipio if isinstance(r.maior_municipio, str) else "", _num(r.pct_privadas),
            _num(r.pct_intermediario), _num(getattr(r, "dias_pix_mediana", None), 0),
            _num(getattr(r, "pct_pix_ate_30_dias", None)),
        ] for r in g.itertuples()]
        suf = g[g["amostra_suficiente"]]
        periodos.append({"p": per, "provisorio": bool(g["provisorio"].any()), "cota": _mi(g["cota"].max()),
                         "mediana": _num(suf["iee"].median()), "n": len(suf)})

    por_ano: dict[int, list] = {}
    for r in anos.sort_values(["id_deputado", "ano"]).itertuples():
        por_ano.setdefault(idx[int(r.id_deputado)], []).append([
            int(r.ano), int(r.n_emendas), _mi(r.empenhado), _mi(r.pago), _mi(r.rap_pagos),
            int(r.n_emendas_herdadas), _mi(r.empenhado_herdado), _mi(r.pago_herdado)])

    leg = painel.get("valores", {}).get("legislatura", [])
    iag = {v[0]: [v[1], v[7]] for v in leg if v[8]}
    meta = painel.get("meta", {})
    return {
        "meta": {
            "versao": pe.VERSAO_IEE, "cortes": list(pe.CORTES_FAIXAS_IEE), "faixas": list(pe.NOMES_FAIXAS_IEE),
            "cores": list(CORES_FAIXAS), "texto": list(TEXTO_FAIXAS), "amostra_minima_cota": pe.AMOSTRA_MINIMA_COTA,
            "ano_aberto": pe.ANO_ABERTO, "anos": list(pe.ANOS_IEE),
            "fonte_url": FONTE_URL, "data_base": _data_base(arquivo_cgu),
            "faixas_iag": meta.get("faixas", []), "cores_iag": meta.get("cores", []),
            "versao_base_iag": meta.get("versao_base"), "repositorio": meta.get("repositorio"),
        },
        "periodos": periodos,
        "deputados": deputados,
        "valores": valores,
        "anos": por_ano,
        "iag": iag,
    }


def gerar(pasta_painel: Path, painel: dict | None = None, pasta: Path = SAIDA, arquivo_cgu: Path = ARQUIVO_CGU) -> bool:
    """Grava emendas.json e emendas.html ao lado do dados.json e marca no dados.json que a página existe.

    ``painel`` é o conteúdo do dados.json; se faltar, é lido da pasta. False se não há saídas de emendas.
    """
    arquivo = pasta_painel / "dados.json"
    painel = painel if painel is not None else json.loads(arquivo.read_text(encoding="utf-8"))
    dados = montar(painel, pasta, arquivo_cgu)
    for chave in ("pagina_emendas", "pagina_municipios"):
        painel.setdefault("meta", {}).pop(chave, None)
    if dados is not None:
        painel["meta"]["pagina_emendas"] = "emendas.html"
        if pm.gerar(pasta_painel, pasta):  # página de municípios (emendas por habitante e autores)
            painel["meta"]["pagina_municipios"] = dados["meta"]["pagina_municipios"] = "municipios.html"
        (pasta_painel / "emendas.json").write_text(json.dumps(dados, ensure_ascii=False, separators=(",", ":")),
                                                   encoding="utf-8")
        shutil.copyfile(MODELO, pasta_painel / "emendas.html")
    arquivo.write_text(json.dumps(painel, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return dados is not None


if __name__ == "__main__":
    destino = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("dados/publicacao/painel")
    print("página de emendas gerada" if gerar(destino) else "sem saídas de make emendas; nada gerado")
