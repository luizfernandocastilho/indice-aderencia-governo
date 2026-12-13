"""Um teste por regra de requerimento (T02). Textos no formato real da Câmara."""

import pytest

from iag.prata.requerimentos import (
    REGRAS_SUBTIPO,
    SUBTIPO_INDEFINIDO,
    classificar,
    eh_requerimento,
)


@pytest.mark.parametrize(
    "descricao",
    [
        "Aprovado o Requerimento de Urgência (Art. 155 do RICD). Sim: 337; não: 17; total: 354.",
        "Rejeitado o Requerimento. Sim: 130; não: 337; abstenção: 1; total: 468.",
        "Aprovado, por unanimidade, o Requerimento de Urgência (Art. 155 do RICD).",
        "Rejeitada a preferência. Sim: 1; Não: 2; Total: 3.",
        "Rejeitado o Recurso nº 22, de 2025 (art. 58, § 1º c/c art. 132, § 2º, RICD).",
        "Rejeitado o Destaque. Sim: 1; não: 2; total: 3.",
        "Rejeitada a inclusão. Sim: 1; Não: 2; Abstenção: 0; Total: 3.",
    ],
)
def test_reconhece_votacao_de_requerimento(descricao):
    assert eh_requerimento(descricao)


@pytest.mark.parametrize(
    "descricao",
    [
        "Aprovado o Projeto de Lei nº 3.802, de 2024. Sim: 340; Não: 117.",
        "Mantido o texto. Sim: 300; Não: 100; Total: 400.",
        "Aprovada a Subemenda Substitutiva Global ao Projeto de Lei nº 1, de 2023, ressalvados os destaques.",
        "Aprovada a Redação Final assinada pelo relator, Dep. Fulano. Sim: 1; Não: 2.",
    ],
)
def test_nao_confunde_materia_com_requerimento(descricao):
    assert not eh_requerimento(descricao)
    assert classificar(descricao).eh_requerimento is False


CASOS = {
    "URGENCIA": "Requerimento de Urgência (Art. 155 do RICD)",
    "RETIRADA_DE_PAUTA": "Requerimento de retirada de pauta do PL 1/2023",
    "ALTERACAO_DA_PAUTA": "Requerimento do Dep. Fulano, que solicita que a pauta da presente Sessão seja apreciada na seguinte ordem",
    "ADIAMENTO": "Requerimento de adiamento da discussão por 2 sessões",
    "ENCERRAMENTO_DE_DISCUSSAO": "Requerimento de encerramento da discussão",
    "ENCERRAMENTO_DE_ENCAMINHAMENTO": "Requerimento de encerramento do encaminhamento",
    "VOTACAO_NOMINAL": "Apresentação do RPD n. 9 PLEN (Requerimento de Votação pelo Processo Nominal)",
    "VERIFICACAO": "Requerimento de verificação de votação",
    "VOTACAO_POR_PARTES": "Requerimento de votação por partes",
    "QUEBRA_DE_INTERSTICIO": "Requerimento dos Senhores Líderes que solicita a dispensa do interstício",
    "PREFERENCIA": "Requerimento de preferência para votação do substitutivo",
    "RECURSO": "Recurso nº 5/2024 contra apreciação conclusiva",
    "DESTAQUE": "Requerimento de destaque simples",
    "INCLUSAO_NA_ORDEM_DO_DIA": "Requerimento de Inclusão na Ordem do Dia n. 3411/2015",
    "RETIRADA_DE_TRAMITACAO": "Requer a retirada de tramitação da emenda nº 72",
    "DESARQUIVAMENTO": "Requerimento de Desarquivamento de Proposições n. 443/2019",
    "APENSACAO": "Requerimento de Desapensação n. 678/2022",
    "MOCAO": "Requerimento de Moção de repúdio",
    "CONVOCACAO": "Requer a convocação do Ministro de Estado",
    "INFORMACAO": "Requerimento de Informação ao Ministério",
    "CPI": "Requerimento de criação de Comissão Parlamentar de Inquérito",
    "SESSAO_SOLENE": "Requerimento de sessão solene em homenagem",
}


def test_todas_as_regras_tem_caso():
    assert set(CASOS) == {r.subtipo for r in REGRAS_SUBTIPO}


@pytest.mark.parametrize("subtipo,texto", sorted(CASOS.items()))
def test_regra_de_subtipo(subtipo, texto):
    c = classificar("Rejeitado o Requerimento. Sim: 1; não: 2; total: 3.", texto)
    assert c.subtipo == subtipo
    assert c.fonte == "auxiliar"
    esperado = subtipo not in {"MOCAO", "CONVOCACAO", "INFORMACAO", "CPI", "SESSAO_SOLENE"}
    assert c.procedimental is esperado


def test_descricao_tem_prioridade_sobre_auxiliar():
    c = classificar("Aprovado o Requerimento de Urgência (Art. 155 do RICD).", "Requerimento de Moção")
    assert (c.subtipo, c.fonte) == ("URGENCIA", "descricao")


def test_sem_tipo_identificado_conta_como_procedimental():
    c = classificar("Aprovado o Requerimento. Sim: 204; não: 202; total: 407.")
    assert (c.subtipo, c.procedimental) == (SUBTIPO_INDEFINIDO, True)
