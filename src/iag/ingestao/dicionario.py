"""Gera a parte automática do dicionário bronze: cargas, colunas, contagens e exemplos.

Uso: uv run python -m iag.ingestao.dicionario > relatorios/_dicionario_auto.md
"""

from sqlalchemy import text

from iag.db import motor


def _md(valor) -> str:
    s = "" if valor is None else str(valor)
    s = s.replace("|", "\\|").replace("\n", " ")
    return s if len(s) <= 60 else s[:57] + "..."


def gerar(esquema: str = "bronze") -> str:
    saida: list[str] = []
    with motor().connect() as con:
        cargas = con.execute(
            text(
                f"""
                SELECT DISTINCT ON (conjunto, ano) conjunto, ano, tabela, status, linhas,
                       left(sha256, 12) AS sha, bytes, encoding, separador, tem_bom
                FROM {esquema}._log_cargas
                WHERE status <> 'sem_mudanca'
                ORDER BY conjunto, ano, id DESC
                """
            )
        ).mappings().all()
        saida.append("## Cargas (última por conjunto e ano)\n")
        saida.append("| Conjunto | Ano | Tabela | Situação | Linhas | Bytes | SHA-256 (12) | Encoding | Sep. | BOM |")
        saida.append("|---|---|---|---|---:|---:|---|---|---|---|")
        for c in cargas:
            linhas = "" if c["linhas"] is None else f"{c['linhas']:,}".replace(",", ".")
            bytes_ = "" if c["bytes"] is None else f"{c['bytes']:,}".replace(",", ".")
            saida.append(
                f"| {c['conjunto']} | {c['ano'] or '—'} | bronze.{c['tabela']} | {c['status']} | {linhas} | "
                f"{bytes_} | {c['sha'] or ''} | {c['encoding'] or ''} | {_md(c['separador'])} | "
                f"{'' if c['tem_bom'] is None else ('sim' if c['tem_bom'] else 'não')} |"
            )

        tabelas = sorted({c["tabela"] for c in cargas if c["status"] != "inexistente"})
        for t in tabelas:
            cols = con.execute(
                text(
                    "SELECT column_name FROM information_schema.columns "
                    "WHERE table_schema = :e AND table_name = :t ORDER BY ordinal_position"
                ),
                {"e": esquema, "t": t},
            ).scalars().all()
            dados = [c for c in cols if not c.startswith("_")]
            saida.append(f"\n## bronze.{t}\n")
            saida.append(f"{len(dados)} colunas de dados (todas `text`) + `_ano_arquivo`, `_baixado_em`, `_sha256`.\n")
            saida.append("| Coluna | Vazios (%) | Distintos | Exemplos |")
            saida.append("|---|---:|---:|---|")
            total = con.execute(text(f"SELECT count(*) FROM {esquema}.{t}")).scalar()
            for c in dados:
                q = f'"{c}"'
                vazios, distintos = con.execute(
                    text(
                        f"SELECT count(*) FILTER (WHERE coalesce({q}, '') = ''), "
                        f"count(DISTINCT {q}) FROM {esquema}.{t}"
                    )
                ).one()
                exemplos = con.execute(
                    text(
                        f"SELECT {q} FROM {esquema}.{t} WHERE coalesce({q}, '') <> '' "
                        f"GROUP BY 1 ORDER BY count(*) DESC LIMIT 3"
                    )
                ).scalars().all()
                pct = 100 * vazios / total if total else 0
                saida.append(
                    f"| `{c}` | {pct:.1f} | {f'{distintos:,}'.replace(',', '.')} | {'; '.join(_md(e) for e in exemplos)} |"
                )
    return "\n".join(saida) + "\n"


if __name__ == "__main__":
    print(gerar())
