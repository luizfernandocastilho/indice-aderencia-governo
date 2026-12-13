"""Classificação de requerimentos nas votações nominais do Plenário (T02).

Regras de texto explícitas, aplicadas nesta ordem:

1. ``eh_requerimento``: a votação decide um requerimento (ou um instrumento
   procedimental equivalente: preferência, recurso, destaque, inclusão na
   pauta), e não o texto de uma matéria. Decide-se só pela ``descricao`` da
   votação (ver ``PADROES_REQUERIMENTO``).
2. ``subtipo``: primeira regra de ``REGRAS_SUBTIPO`` que casar com o texto
   combinado da votação (descrição, última abertura, última apresentação e
   ementa do REQ/RPD/REC ligado à votação). Sem regra que case, o subtipo é
   ``NAO_ESPECIFICADO``: o arquivo da Câmara costuma dizer só "Aprovado o
   Requerimento", sem o tipo.
3. ``procedimental``: verdadeiro para todo requerimento, exceto os subtipos
   de ``SUBTIPOS_NAO_PROCEDIMENTAIS`` (moção, convocação, informação, CPI,
   sessão solene), que tratam de mérito político e não da tramitação.

Decisão de execução (T02, 11/12/2026): requerimento sem tipo identificado
conta como procedimental. No Plenário, as votações nominais de requerimento
são de tramitação (urgência, retirada de pauta, adiamento, votação nominal,
preferência etc.); os não procedimentais têm texto próprio e caem nas regras.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

_I = re.IGNORECASE

PADROES_REQUERIMENTO: tuple[re.Pattern, ...] = (
    re.compile(r"\b(?:aprovad|rejeitad)[oa]s?\b[^.;:]{0,40}?\b(?:o|os)\s+requerimentos?\b", _I),
    re.compile(r"\b(?:aprovad|rejeitad)[oa]s?\b[^.;:]{0,40}?\ba\s+prefer[êe]ncia\b", _I),
    re.compile(r"\b(?:aprovad|rejeitad)[oa]s?\b[^.;:]{0,40}?\bo\s+recurso\b", _I),
    re.compile(r"\b(?:aprovad|rejeitad)[oa]s?\b[^.;:]{0,40}?\bo\s+destaque\b", _I),
    re.compile(r"\b(?:aprovad|rejeitad)[oa]s?\b[^.;:]{0,40}?\ba\s+inclus[ãa]o\b", _I),
)


@dataclass(frozen=True)
class Regra:
    subtipo: str
    padrao: re.Pattern


def _r(subtipo: str, expressao: str) -> Regra:
    return Regra(subtipo, re.compile(expressao, _I))


# Ordem importa: a primeira que casar vale.
REGRAS_SUBTIPO: tuple[Regra, ...] = (
    _r("URGENCIA", r"\burg[êe]ncia\b"),
    _r("RETIRADA_DE_PAUTA", r"retirad[ao]\s+d[ae]\s+(?:pauta|ordem do dia)|retire\s+de\s+pauta|seja retirad[ao] da pauta"),
    _r("ALTERACAO_DA_PAUTA", r"invers[ãa]o\s+d[ae]\s+pauta|altera[çc][ãa]o\s+d[ae]\s+pauta|que a pauta\b[^.]{0,60}\bseja apreciada"),
    _r("ADIAMENTO", r"\badiamento\b|\badiar\b"),
    _r("ENCERRAMENTO_DE_DISCUSSAO", r"encerramento\s+d[ae]\s+discuss[ãa]o"),
    _r("ENCERRAMENTO_DE_ENCAMINHAMENTO", r"encerramento\s+d[oe]\s+encaminhamento"),
    _r("VOTACAO_NOMINAL", r"vota[çc][ãa]o\s+(?:pelo\s+processo\s+)?nominal"),
    _r("VERIFICACAO", r"\bverifica[çc][ãa]o\b"),
    _r("VOTACAO_POR_PARTES", r"vota[çc][ãa]o\s+(?:em\s+globo|por\s+(?:partes|grupos|artigo))|\bm[ée]todo\s+de\s+vota[çc][ãa]o"),
    _r("QUEBRA_DE_INTERSTICIO", r"interst[íi]cio"),
    _r("PREFERENCIA", r"\bprefer[êe]ncia\b"),
    _r("RECURSO", r"\brecurso\b"),
    _r("DESTAQUE", r"\bdestaque\b"),
    _r("INCLUSAO_NA_ORDEM_DO_DIA", r"inclus[ãa]o\s+(?:na\s+ordem\s+do\s+dia|em\s+pauta)|\bRejeitada a inclus[ãa]o\b"),
    _r("RETIRADA_DE_TRAMITACAO", r"retirada\s+de\s+tramita[çc][ãa]o"),
    _r("DESARQUIVAMENTO", r"desarquivamento"),
    _r("APENSACAO", r"apensa[çc][ãa]o|desapensa[çc][ãa]o"),
    _r("MOCAO", r"\bmo[çc][ãa]o\b"),
    _r("CONVOCACAO", r"\bconvoca[çc][ãa]o\b|\bconvoque\b"),
    _r("INFORMACAO", r"requerimento\s+de\s+informa[çc](?:[ãa]o|[õo]es)"),
    _r("CPI", r"comiss[ãa]o\s+parlamentar\s+de\s+inqu[ée]rito|\bCPI\b"),
    _r("SESSAO_SOLENE", r"sess[ãa]o\s+solene"),
)

SUBTIPOS_NAO_PROCEDIMENTAIS = frozenset({"MOCAO", "CONVOCACAO", "INFORMACAO", "CPI", "SESSAO_SOLENE"})
SUBTIPO_INDEFINIDO = "NAO_ESPECIFICADO"


@dataclass(frozen=True)
class Classificacao:
    eh_requerimento: bool
    subtipo: str | None
    procedimental: bool
    regra: str | None  # texto que casou, para conferência
    fonte: str | None = None  # "descricao" ou "auxiliar"


def eh_requerimento(descricao: str | None) -> bool:
    texto = descricao or ""
    return any(p.search(texto) for p in PADROES_REQUERIMENTO)


def classificar(descricao: str | None, *textos_auxiliares: str | None) -> Classificacao:
    """Classifica a votação. ``textos_auxiliares`` só ajudam a achar o subtipo."""
    if not eh_requerimento(descricao):
        return Classificacao(False, None, False, None)
    # A descrição tem prioridade; depois os textos auxiliares, na ordem dada.
    for i, texto in enumerate((descricao, *textos_auxiliares)):
        if not texto:
            continue
        for regra in REGRAS_SUBTIPO:
            m = regra.padrao.search(texto)
            if m:
                return Classificacao(
                    True,
                    regra.subtipo,
                    regra.subtipo not in SUBTIPOS_NAO_PROCEDIMENTAIS,
                    m.group(0),
                    "descricao" if i == 0 else "auxiliar",
                )
    return Classificacao(True, SUBTIPO_INDEFINIDO, True, None)
