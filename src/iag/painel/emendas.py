"""Emendas individuais no painel estático.

As emendas são um módulo separado do IAG (src/iag/emendas): não entram no cálculo do índice.
Aqui só se leem as saídas de ``make emendas`` (dados/emendas/*.csv) e se monta a chave
``emendas`` do dados.json, indexada pela posição do deputado em ``dados["deputados"]``.

Uso avulso, sem banco: ``python -m iag.painel.emendas [pasta]`` acrescenta (ou troca) a chave
``emendas`` no dados.json já gerado na pasta (padrão: dados/publicacao/painel).
"""

from __future__ import annotations

import json
import sys
from datetime import date
from pathlib import Path

import pandas as pd

from iag.emendas.comum import BRUTOS, SAIDA

FONTE_URL = "https://portaldatransparencia.gov.br/download-de-dados/emendas-parlamentares"
ARQUIVO_CGU = BRUTOS / "cgu" / "extraido" / "EmendasParlamentares.csv"
PERIODO_PRINCIPAL = "2024-2026"


def _mi(x) -> float | None:
    """Reais para milhões de reais, com 3 casas (precisão de mil reais)."""
    return None if pd.isna(x) else round(float(x) / 1e6, 3)


def _num(x, casas: int = 1) -> float | None:
    return None if pd.isna(x) else round(float(x), casas)


def _txt(x) -> str | None:
    return None if pd.isna(x) or x == "" else str(x)


def _data_base(arquivo: Path) -> str | None:
    """Data do arquivo da CGU usado (o portal não informa a data de atualização na página)."""
    return date.fromtimestamp(arquivo.stat().st_mtime).isoformat() if arquivo.exists() else None


def montar(deputados: list, pasta: Path = SAIDA, arquivo_cgu: Path = ARQUIVO_CGU) -> dict | None:
    """Chave ``emendas`` do dados.json, ou None se ``make emendas`` ainda não rodou.

    anos[k]: linhas [ano, nº emendas, empenhado, pago no ano, restos a pagar pagos,
             empenhado especiais, pago especiais, nº herdadas, empenhado herdado, pago herdado] (R$ mi)
    periodos[k][periodo]: [anos com emenda, nº emendas, empenhado, pago no ano, restos a pagar pagos,
             função 1, %, função 2, %, função 3, %, % no próprio estado, % sem município,
             nº herdadas, empenhado herdado, pago herdado]
    """
    arq_ano, arq_per = pasta / "emendas_deputado_ano.csv", pasta / "emendas_deputado.csv"
    if not (arq_ano.exists() and arq_per.exists()):
        return None
    idx = {int(d[0]): k for k, d in enumerate(deputados)}
    anos = pd.read_csv(arq_ano)
    per = pd.read_csv(arq_per, dtype={"periodo": str})

    por_ano: dict[int, list] = {}
    for r in anos.sort_values(["id_deputado", "ano"]).itertuples():
        k = idx.get(int(r.id_deputado))
        if k is None:
            continue
        por_ano.setdefault(k, []).append([
            int(r.ano), int(r.n_emendas), _mi(r.empenhado), _mi(r.pago), _mi(r.rap_pagos),
            _mi(r.empenhado_esp), _mi(r.pago_esp),
            int(r.n_emendas_herdadas), _mi(r.empenhado_herdado), _mi(r.pago_herdado),
        ])

    por_periodo: dict[int, dict] = {}
    for r in per.itertuples():
        k = idx.get(int(r.id_deputado))
        if k is None:
            continue
        por_periodo.setdefault(k, {})[r.periodo] = [
            int(r.n_anos_com_emenda), int(r.n_emendas), _mi(r.empenhado), _mi(r.pago), _mi(r.rap_pagos),
            _txt(r.funcao_1), _num(r.funcao_1_pct), _txt(r.funcao_2), _num(r.funcao_2_pct),
            _txt(r.funcao_3), _num(r.funcao_3_pct), _num(r.pct_no_estado), _num(r.pct_sem_municipio),
            int(r.n_emendas_herdadas), _mi(r.empenhado_herdado), _mi(r.pago_herdado),
        ]

    fora = sorted(set(anos["id_deputado"].astype(int)) - set(idx))
    return {
        "meta": {
            "fonte": "Controladoria-Geral da União, Portal da Transparência: emendas parlamentares (download em lote)",
            "fonte_url": FONTE_URL,
            "data_base": _data_base(arquivo_cgu),
            "periodo_principal": PERIODO_PRINCIPAL,
            "fora_do_painel": len(fora),
        },
        "anos": por_ano,
        "periodos": por_periodo,
    }


def acrescentar(pasta_painel: Path) -> bool:
    """Acrescenta a chave ``emendas`` a um dados.json já gerado. Devolve False se não houver emendas."""
    arquivo = pasta_painel / "dados.json"
    dados = json.loads(arquivo.read_text(encoding="utf-8"))
    e = montar(dados["deputados"])
    if e is None:
        dados.pop("emendas", None)
    else:
        dados["emendas"] = e
    arquivo.write_text(json.dumps(dados, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return e is not None


if __name__ == "__main__":
    pasta = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("dados/publicacao/painel")
    print("emendas acrescentadas" if acrescentar(pasta) else "sem saídas de make emendas; nada acrescentado")
