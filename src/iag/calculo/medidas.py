"""Medidas do IAG (T05): funções puras, testáveis sem banco.

Para um conjunto de linhas de ouro.deputado_votacao de um deputado:
- iag_ponderado = 100 × Σ(peso_final × concorda) / Σ peso_final, nas linhas entra_iag;
- iag_simples   = 100 × média(concorda), nas mesmas linhas;
- presenca_posicao = 100 × Σ concorda / nº de linhas entra_presenca (ausência vale 0);
- intervalo de Wilson do simples e bootstrap percentil do ponderado.
"""

from __future__ import annotations

import math

import numpy as np
from scipy.stats import norm

from iag import parametros as p


def iag_ponderado(concorda: np.ndarray, pesos: np.ndarray) -> float | None:
    soma = float(np.sum(pesos))
    if soma <= 0:
        return None
    return 100.0 * float(np.sum(pesos * concorda)) / soma


def iag_simples(concorda: np.ndarray) -> float | None:
    if len(concorda) == 0:
        return None
    return 100.0 * float(np.mean(concorda))


def presenca_posicao(concorda_presenca: np.ndarray) -> float | None:
    """``concorda_presenca``: concorda com ausência já valendo 0."""
    if len(concorda_presenca) == 0:
        return None
    return 100.0 * float(np.mean(concorda_presenca))


def wilson(k: int, n: int, nivel: float = p.NIVEL_CONFIANCA) -> tuple[float | None, float | None]:
    """Intervalo de Wilson para k sucessos em n, em pontos de 0 a 100."""
    if n == 0:
        return None, None
    z = norm.ppf(1 - (1 - nivel) / 2)
    ph = k / n
    den = 1 + z * z / n
    centro = (ph + z * z / (2 * n)) / den
    meia = z * math.sqrt(ph * (1 - ph) / n + z * z / (4 * n * n)) / den
    inf = 0.0 if k == 0 else max(0.0, centro - meia)  # nos extremos o limite é exato
    sup = 1.0 if k == n else min(1.0, centro + meia)
    return 100 * inf, 100 * sup


def bootstrap_ponderado(
    concorda: np.ndarray,
    pesos: np.ndarray,
    semente: list[int],
    repeticoes: int = p.REPETICOES_BOOTSTRAP,
    nivel: float = p.NIVEL_CONFIANCA,
) -> tuple[float | None, float | None]:
    """Intervalo percentil por reamostragem das votações (com reposição)."""
    n = len(concorda)
    if n == 0 or float(np.sum(pesos)) <= 0:
        return None, None
    rng = np.random.default_rng(semente)
    idx = rng.integers(0, n, size=(repeticoes, n))
    w = pesos[idx]
    num = np.sum(w * concorda[idx], axis=1)
    den = np.sum(w, axis=1)
    validas = den > 0
    est = 100.0 * num[validas] / den[validas]
    if len(est) == 0:
        return None, None
    a = (1 - nivel) / 2
    return float(np.quantile(est, a)), float(np.quantile(est, 1 - a))


def amostra_suficiente(n_votacoes: int, n_elegiveis: int) -> bool:
    """30 votações OU 25% das elegíveis do período (basta uma)."""
    return n_votacoes >= p.AMOSTRA_MINIMA_ABSOLUTA or (
        n_elegiveis > 0 and n_votacoes >= p.AMOSTRA_MINIMA_PROPORCAO * n_elegiveis
    )


def faixa(iag_ponderado: float | None) -> str | None:
    """Faixa de leitura pelos cortes fixos da T06: faixa i se corte[i-1] <= IAG < corte[i]."""
    if iag_ponderado is None or p.CORTES_FAIXAS is None or math.isnan(iag_ponderado):
        return None
    i = sum(iag_ponderado >= c for c in p.CORTES_FAIXAS)
    return p.NOMES_FAIXAS[i]
