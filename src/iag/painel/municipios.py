"""Página "Municípios" do painel: emendas por habitante e autores (municipios.html + municipios.json).

Lê as saídas de ``make emendas`` (municipios.csv, municipios_autores.csv, municipios_cobertura.csv).
Módulo à parte do IAG. Uso avulso: ``python -m iag.painel.municipios [pasta]``.
"""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

import pandas as pd

from iag.emendas import municipios as mu
from iag.emendas.comum import SAIDA

MODELO = Path(__file__).with_name("municipios.html")
TIPOS = ("deputado", "senador", "bancada", "comissão", "relator", "sem_casamento")


def _mi(x) -> float | None:
    return None if pd.isna(x) else round(float(x) / 1e6, 3)


def montar(pasta: Path = SAIDA) -> dict | None:
    """municipios[i]: [código IBGE, nome, UF, população, R$ mi, R$/hab, índice (100 = mediana), porte,
        nº de autores, % individuais, % bancada, % comissão, % privadas]
    autores[a]: [nome, tipo, id do deputado ou null]; pares: [município i, autor a, R$ mi]
    """
    arq = [pasta / n for n in ("municipios.csv", "municipios_autores.csv", "municipios_cobertura.csv")]
    if not all(a.exists() for a in arq):
        return None
    m = pd.read_csv(arq[0]).sort_values("municipio").reset_index(drop=True)
    pares = pd.read_csv(arq[1], dtype={"codigo_autor": str})
    cob = pd.read_csv(arq[2])
    portes = {n: k for k, n in enumerate(mu.NOMES_PORTES)}

    def pct(parte, total):
        return None if not total else round(100 * float(parte) / float(total), 1)

    municipios = []
    for r in m.to_dict("records"):
        municipios.append([
            int(r["codigo_ibge"]), r["municipio"], r["uf"],
            None if pd.isna(r["populacao"]) else int(r["populacao"]), _mi(r["valor"]),
            None if pd.isna(r["por_habitante"]) else round(float(r["por_habitante"]), 2),
            None if pd.isna(r["indice_relativo"]) else float(r["indice_relativo"]), portes.get(r["porte"], -1),
            int(r["n_autores"]), pct(r["valor_individual"], r["valor"]), pct(r["valor_bancada"], r["valor"]),
            pct(r["valor_comissão"], r["valor"]), pct(r["valor_privadas"], r["valor"]),
        ])
    idx = {c: k for k, c in enumerate(m["codigo_ibge"].astype(int))}

    pares = pares.sort_values("valor", ascending=False)
    chave_autor = pares[["nome_autor", "tipo_autor", "id_deputado"]].drop_duplicates(["nome_autor", "tipo_autor"])
    autores = [[r.nome_autor, r.tipo_autor, None if pd.isna(r.id_deputado) else int(r.id_deputado)]
               for r in chave_autor.itertuples()]
    aidx = {(a[0], a[1]): k for k, a in enumerate(autores)}
    lista = [[idx[int(r.codigo_ibge)], aidx[(r.nome_autor, r.tipo_autor)], _mi(r.valor)]
             for r in pares.itertuples() if int(r.codigo_ibge) in idx]

    com = m[m["valor"] > 0]
    return {
        "meta": {
            "ano_populacao": int(m["ano_populacao"].max()), "portes": list(mu.NOMES_PORTES),
            "mediana_por_habitante": round(float(com["por_habitante"].median()), 2),
            "cobertura": [[r.esfera, float(r.valor_mi), float(r.pct)] for r in cob.itertuples()],
            "fonte_url": "https://portaldatransparencia.gov.br/download-de-dados/emendas-parlamentares",
            "ibge_url": "https://sidra.ibge.gov.br/tabela/6579",
        },
        "municipios": municipios,
        "autores": autores,
        "pares": lista,
    }


def gerar(pasta_painel: Path, pasta: Path = SAIDA) -> bool:
    dados = montar(pasta)
    if dados is None:
        return False
    (pasta_painel / "municipios.json").write_text(json.dumps(dados, ensure_ascii=False, separators=(",", ":")),
                                                  encoding="utf-8")
    shutil.copyfile(MODELO, pasta_painel / "municipios.html")
    return True


if __name__ == "__main__":
    destino = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("dados/publicacao/painel")
    print("página de municípios gerada" if gerar(destino) else "sem saídas de make emendas; nada gerado")
