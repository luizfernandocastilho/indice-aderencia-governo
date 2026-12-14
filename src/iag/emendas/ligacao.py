"""Ligação do autor da emenda (CGU) ao id do deputado na Câmara.

Chave do autor: código + nome, porque o mesmo código pode ter mais de um nome (herança de emendas,
mudança de nome). A tabela versionada ligacao_manual.csv vem antes de tudo. Depois, em ordem: nome parlamentar; nome civil; UF das emendas para desempatar.
Trava: quem só tem emendas de 2023 (orçamento emendado em 2022) não pode ser deputado cuja primeira
legislatura é a 57ª; nesse caso o nome igual é de outra pessoa ou de outro cargo.
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from iag.emendas.comum import BRUTOS, normalizar, separar_heranca

MANUAL = Path(__file__).with_name("ligacao_manual.csv")
COLUNAS = ["codigo_autor", "nome_autor", "id_deputado", "nome_deputado", "uf", "metodo", "candidatos",
           "tipo_autor", "herdada_de", "uf_emendas", "anos", "observacao"]


def ler_deputados(pasta: Path = BRUTOS / "camara") -> tuple[pd.DataFrame, pd.DataFrame]:
    """Deputados da 57ª (uma linha por grafia do nome) e o cadastro de todas as legislaturas."""
    cadastro = pd.read_csv(pasta / "deputados.csv", sep=";", dtype=str)
    cadastro = pd.DataFrame({
        "id_deputado": cadastro["uri"].str.rsplit("/", n=1).str[-1].astype(int),
        "nome": cadastro["nome"], "nome_civil": cadastro["nomeCivil"],
        "leg_inicial": cadastro["idLegislaturaInicial"].astype(int),
        "leg_final": cadastro["idLegislaturaFinal"].astype(int),
    })
    api = pd.DataFrame(json.loads((pasta / "deputados-leg57-p1.json").read_text())["dados"])
    api = api.rename(columns={"id": "id_deputado", "siglaUf": "uf"})[["id_deputado", "nome", "uf"]]
    atual = api[["id_deputado", "uf"]].drop_duplicates().merge(cadastro[["id_deputado", "nome"]], on="id_deputado")
    # a grafia atual vem primeiro: é ela que dá o nome_deputado
    nomes = pd.concat([atual, api]).drop_duplicates(["id_deputado", "nome"])
    nomes = nomes.merge(cadastro[["id_deputado", "nome_civil", "leg_inicial"]], on="id_deputado", how="left")
    return nomes, cadastro


def ler_senadores(pasta: Path = BRUTOS / "senado") -> pd.DataFrame:
    """Senadores e suplentes das 56ª e 57ª legislaturas (API do Senado)."""
    linhas = []
    for legislatura in (56, 57):
        bruto = json.loads((pasta / f"senadores-leg{legislatura}.json").read_text())
        for s in bruto["ListaParlamentarLegislatura"]["Parlamentares"]["Parlamentar"]:
            ident = s["IdentificacaoParlamentar"]
            mandatos = s.get("Mandatos", {}).get("Mandato", [])
            mandatos = mandatos if isinstance(mandatos, list) else [mandatos]
            for uf in {m.get("UfParlamentar") for m in mandatos} or {None}:
                linhas.append((ident["NomeParlamentar"], ident.get("NomeCompletoParlamentar"), uf))
    return pd.DataFrame(linhas, columns=["nome", "nome_civil", "uf"]).drop_duplicates()


def ler_manual(caminho: Path = MANUAL) -> pd.DataFrame:
    """Ligações decididas à mão, cada uma com a justificativa."""
    return pd.read_csv(caminho, dtype={"codigo_autor": str}, keep_default_na=False)


def autores(emendas: pd.DataFrame) -> pd.DataFrame:
    """Um registro por código + nome, com a UF mais frequente das emendas e os anos."""
    def uf_frequente(ufs: pd.Series) -> str:
        contagem = ufs[ufs != ""].value_counts()
        return sorted(contagem[contagem == contagem.max()].index)[0] if len(contagem) else ""

    return emendas.groupby(["codigo_autor", "nome_autor"]).agg(
        uf_emendas=("uf_emenda", uf_frequente), anos=("ano", lambda a: tuple(sorted(set(a))))).reset_index()


def _indice(df: pd.DataFrame, coluna: str, valor: str) -> dict[str, set]:
    indice: dict[str, set] = {}
    for nome, v in zip(df[coluna].map(normalizar), df[valor]):
        if nome:
            indice.setdefault(nome, set()).add(v)
    return indice


def ligar(tabela: pd.DataFrame, deputados: pd.DataFrame, senadores: pd.DataFrame,
          manual: pd.DataFrame | None = None) -> pd.DataFrame:
    """Aplica a tabela manual e depois as regras a cada autor (codigo_autor, nome_autor, uf_emendas, anos)."""
    por_nome = _indice(deputados, "nome", "id_deputado")
    por_civil = _indice(deputados, "nome_civil", "id_deputado")
    cadastro = deputados.drop_duplicates("id_deputado").set_index("id_deputado")
    senado: dict[str, set] = {}
    for coluna in ("nome", "nome_civil"):
        for nome, ufs in _indice(senadores, coluna, "uf").items():
            senado.setdefault(nome, set()).update(ufs)

    manuais = {}
    if manual is not None:
        fora = sorted(set(manual["id_deputado"]) - set(cadastro.index))
        if fora:
            raise ValueError(f"ligacao_manual.csv tem id que não é de deputado da 57ª: {fora}")
        manuais = {(m.codigo_autor, normalizar(m.nome_autor)): m.id_deputado for m in manual.itertuples()}

    def descrever(ids) -> str:
        return "; ".join(f"{i} {cadastro.loc[i, 'nome']} ({cadastro.loc[i, 'uf']})" for i in sorted(ids))

    linhas = []
    for a in tabela.itertuples():
        limpo, herdada_de = separar_heranca(a.nome_autor)
        chave = normalizar(limpo)
        metodo = "nome_parlamentar" if chave in por_nome else "nome_civil"
        ids = por_nome.get(chave) or por_civil.get(chave) or set()
        na_mao = manuais.get((a.codigo_autor, normalizar(a.nome_autor)))
        if na_mao is not None:
            ids, metodo = {na_mao}, "manual"
        candidatos, observacao, escolhido = descrever(ids), "", None
        if set(a.anos) == {2023} and na_mao is None:
            barrados = {i for i in ids if cadastro.loc[i, "leg_inicial"] >= 57}
            if barrados:
                observacao = "nome igual ao de deputado que só estreou na 57ª; emenda de 2023 foi escrita em 2022"
            ids = ids - barrados
        if len(ids) > 1:
            na_uf = {i for i in ids if cadastro.loc[i, "uf"] == a.uf_emendas}
            if len(na_uf) == 1:
                ids, metodo = na_uf, metodo + "+uf"
        if len(ids) == 1:
            escolhido, tipo = next(iter(ids)), "deputado"
            if a.uf_emendas and cadastro.loc[escolhido, "uf"] != a.uf_emendas:
                observacao = "UF mais frequente das emendas difere da UF do deputado"
        elif ids:
            metodo, tipo = "ambiguo", "sem_casamento"
        elif chave in senado:
            metodo = tipo = "senador"
            if a.uf_emendas and a.uf_emendas not in senado[chave]:
                observacao = "UF mais frequente das emendas difere da UF do senador"
        else:
            metodo = tipo = "sem_casamento"
        linhas.append({
            "codigo_autor": a.codigo_autor, "nome_autor": a.nome_autor, "id_deputado": escolhido,
            "nome_deputado": cadastro.loc[escolhido, "nome"] if escolhido is not None else "",
            "uf": cadastro.loc[escolhido, "uf"] if escolhido is not None else "",
            "metodo": metodo, "candidatos": candidatos, "tipo_autor": tipo, "herdada_de": herdada_de,
            "uf_emendas": a.uf_emendas, "anos": tuple(a.anos), "observacao": observacao,
        })
    r = pd.DataFrame(linhas, columns=COLUNAS)
    r["id_deputado"] = r["id_deputado"].astype("Int64")
    return r


def sugerir(ligacao: pd.DataFrame, deputados: pd.DataFrame, cadastro: pd.DataFrame) -> pd.DataFrame:
    """Preenche candidatos e observação de quem ficou sem deputado, para a revisão manual (não liga ninguém)."""
    r = ligacao.copy()
    nomes = deputados.drop_duplicates("id_deputado").set_index("id_deputado")
    civis = {i: set(normalizar(n).split()) for i, n in nomes["nome_civil"].items()}
    diretos = r[r["id_deputado"].notna() & (r["herdada_de"] == "")].groupby("codigo_autor")["id_deputado"].agg(set)
    antigos = cadastro[cadastro["leg_final"].between(55, 56)]
    ex: dict[str, set] = {}
    for coluna in ("nome", "nome_civil"):
        for nome, ids in _indice(antigos, coluna, "id_deputado").items():
            ex.setdefault(nome, set()).update(ids)
    for i, a in r[r["id_deputado"].isna()].iterrows():
        chave = normalizar(separar_heranca(a["nome_autor"])[0])
        partes, notas = set(chave.split()), [a["observacao"]] if a["observacao"] else []
        senador_de_sempre = a["tipo_autor"] == "senador" and a["anos"] != (2023,)
        if chave in ex and not senador_de_sempre:  # senador com código só de 2023 pode ter emendado como deputado
            notas.append("nome igual ao de deputado que não está na 57ª: id " + ", ".join(map(str, sorted(ex[chave]))))
        elif a["tipo_autor"] == "sem_casamento":
            ids = set() if a["herdada_de"] else set(diretos.get(a["codigo_autor"], set()))
            motivo = "mesmo código de autor de um deputado já ligado"
            if not ids and len(partes) > 1:
                ids = {j for j, civil in civis.items() if partes <= civil}
                motivo = "todas as palavras do nome estão no nome civil"
            if ids:
                r.at[i, "candidatos"] = "; ".join(f"{j} {nomes.loc[j, 'nome']} ({nomes.loc[j, 'uf']})" for j in sorted(ids))
                notas.append("sugestão a confirmar: " + motivo)
        r.at[i, "observacao"] = "; ".join(notas)
    r["anos"] = r["anos"].map(lambda anos: ", ".join(map(str, anos)))
    return r


def para_revisar(ligacao: pd.DataFrame, emendas: pd.DataFrame) -> pd.DataFrame:
    """Sem casamento, ambíguos e os ligados com alguma ressalva, do maior valor para o menor."""
    somas = emendas.groupby(["codigo_autor", "nome_autor"]).agg(
        empenhado=("empenhado", "sum")).round(2)
    r = ligacao[(ligacao["tipo_autor"] == "sem_casamento") | (ligacao["observacao"] != "")]
    r = r.merge(somas.reset_index(), on=["codigo_autor", "nome_autor"])
    return r.sort_values("empenhado", ascending=False).reset_index(drop=True)


def juntar(emendas: pd.DataFrame, ligacao: pd.DataFrame) -> pd.DataFrame:
    """Emendas com o id do deputado, o tipo do autor e a marca de herança."""
    chave = ["codigo_autor", "nome_autor"]
    colunas = chave + ["id_deputado", "nome_deputado", "uf", "metodo", "tipo_autor", "herdada_de"]
    return emendas.merge(ligacao[colunas], on=chave, how="left", validate="many_to_one")
