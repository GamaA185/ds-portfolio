"""Testes frequentistas, poder/tamanho de amostra e correções de múltiplos testes."""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass

import numpy as np
from scipy import optimize, stats


@dataclass(frozen=True)
class ProportionTestResult:
    p_control: float
    p_treatment: float
    abs_lift: float
    rel_lift: float
    z_stat: float
    p_value: float
    ci_low: float  # IC do lift absoluto (Wald, variância não agrupada)
    ci_high: float
    rel_ci_low: float  # IC do lift relativo (método delta sobre a razão p_t / p_c)
    rel_ci_high: float
    alpha: float

    @property
    def significant(self) -> bool:
        return self.p_value < self.alpha

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass(frozen=True)
class WelchResult:
    mean_control: float
    mean_treatment: float
    mean_diff: float
    t_stat: float
    df: float
    p_value: float
    ci_low: float
    ci_high: float
    cohens_d: float
    alpha: float

    @property
    def significant(self) -> bool:
        return self.p_value < self.alpha

    def to_dict(self) -> dict:
        return asdict(self)


def two_proportion_ztest(
    x_control: int, n_control: int, x_treatment: int, n_treatment: int, alpha: float = 0.05
) -> ProportionTestResult:
    """Teste z de duas proporções (bicaudal) com variância agrupada sob H0."""
    if min(n_control, n_treatment) <= 0:
        raise ValueError("Tamanhos de amostra devem ser positivos.")
    p_c = x_control / n_control
    p_t = x_treatment / n_treatment
    diff = p_t - p_c
    pooled = (x_control + x_treatment) / (n_control + n_treatment)
    se0 = math.sqrt(pooled * (1 - pooled) * (1 / n_control + 1 / n_treatment))
    z = diff / se0 if se0 > 0 else 0.0
    p_value = float(2 * stats.norm.sf(abs(z)))
    se1 = math.sqrt(p_c * (1 - p_c) / n_control + p_t * (1 - p_t) / n_treatment)
    zc = stats.norm.ppf(1 - alpha / 2)
    rel = diff / p_c if p_c > 0 else float("nan")
    # Método delta para log(p_t / p_c)
    if p_c > 0 and p_t > 0 and x_control > 0 and x_treatment > 0:
        se_log = math.sqrt((1 - p_t) / (n_treatment * p_t) + (1 - p_c) / (n_control * p_c))
        ratio = p_t / p_c
        rel_lo = ratio * math.exp(-zc * se_log) - 1
        rel_hi = ratio * math.exp(zc * se_log) - 1
    else:
        rel_lo = rel_hi = float("nan")
    return ProportionTestResult(
        p_control=p_c,
        p_treatment=p_t,
        abs_lift=diff,
        rel_lift=rel,
        z_stat=float(z),
        p_value=p_value,
        ci_low=diff - zc * se1,
        ci_high=diff + zc * se1,
        rel_ci_low=rel_lo,
        rel_ci_high=rel_hi,
        alpha=alpha,
    )


def welch_ttest(control, treatment, alpha: float = 0.05) -> WelchResult:
    """Teste t de Welch (variâncias desiguais) com IC e d de Cohen."""
    a = np.asarray(control, dtype=float)
    b = np.asarray(treatment, dtype=float)
    n1, n2 = len(a), len(b)
    if n1 < 2 or n2 < 2:
        raise ValueError("São necessárias ao menos 2 observações por grupo.")
    m1, m2 = a.mean(), b.mean()
    v1, v2 = a.var(ddof=1), b.var(ddof=1)
    se = math.sqrt(v1 / n1 + v2 / n2)
    diff = m2 - m1
    t = diff / se if se > 0 else 0.0
    df = (v1 / n1 + v2 / n2) ** 2 / ((v1 / n1) ** 2 / (n1 - 1) + (v2 / n2) ** 2 / (n2 - 1))
    p = float(2 * stats.t.sf(abs(t), df))
    tc = stats.t.ppf(1 - alpha / 2, df)
    sp = math.sqrt(((n1 - 1) * v1 + (n2 - 1) * v2) / (n1 + n2 - 2))
    d = diff / sp if sp > 0 else 0.0
    return WelchResult(
        mean_control=float(m1),
        mean_treatment=float(m2),
        mean_diff=float(diff),
        t_stat=float(t),
        df=float(df),
        p_value=p,
        ci_low=float(diff - tc * se),
        ci_high=float(diff + tc * se),
        cohens_d=float(d),
        alpha=alpha,
    )


# ----------------------------------------------------------------------------
# Poder e tamanho de amostra
# ----------------------------------------------------------------------------


def sample_size_proportions(
    p_baseline: float, mde_abs: float, alpha: float = 0.05, power: float = 0.80
) -> int:
    """N por grupo para detectar lift absoluto `mde_abs` (bicaudal, grupos iguais)."""
    p1, p2 = p_baseline, p_baseline + mde_abs
    if not (0 < p1 < 1 and 0 < p2 < 1) or mde_abs == 0:
        raise ValueError("Proporções devem estar em (0, 1) e o MDE deve ser diferente de zero.")
    za = stats.norm.ppf(1 - alpha / 2)
    zb = stats.norm.ppf(power)
    pbar = (p1 + p2) / 2
    num = za * math.sqrt(2 * pbar * (1 - pbar)) + zb * math.sqrt(p1 * (1 - p1) + p2 * (1 - p2))
    return int(math.ceil(num**2 / mde_abs**2))


def sample_size_continuous(
    sigma: float, mde_abs: float, alpha: float = 0.05, power: float = 0.80
) -> int:
    """N por grupo para detectar diferença de médias `mde_abs` com desvio padrão `sigma`."""
    if sigma <= 0 or mde_abs == 0:
        raise ValueError("sigma deve ser positivo e o MDE diferente de zero.")
    za = stats.norm.ppf(1 - alpha / 2)
    zb = stats.norm.ppf(power)
    return int(math.ceil(2 * (sigma * (za + zb) / mde_abs) ** 2))


def power_proportions(p_baseline: float, mde_abs: float, n: float, alpha: float = 0.05) -> float:
    """Poder analítico (aprox. normal) do teste z de duas proporções com n por grupo."""
    p1, p2 = p_baseline, p_baseline + mde_abs
    za = stats.norm.ppf(1 - alpha / 2)
    pbar = (p1 + p2) / 2
    se0 = math.sqrt(2 * pbar * (1 - pbar) / n)
    se1 = math.sqrt((p1 * (1 - p1) + p2 * (1 - p2)) / n)
    d = abs(mde_abs)
    return float(stats.norm.cdf((d - za * se0) / se1) + stats.norm.cdf((-d - za * se0) / se1))


def power_continuous(sigma: float, mde_abs: float, n: float, alpha: float = 0.05) -> float:
    """Poder analítico do teste z/t (aprox. normal) para médias, n por grupo."""
    za = stats.norm.ppf(1 - alpha / 2)
    se = sigma * math.sqrt(2 / n)
    d = abs(mde_abs)
    return float(stats.norm.cdf(d / se - za) + stats.norm.cdf(-d / se - za))


def mde_proportions(p_baseline: float, n: float, alpha: float = 0.05, power: float = 0.80) -> float:
    """Menor lift absoluto (positivo) detectável com n por grupo e poder dado."""

    def f(d: float) -> float:
        return power_proportions(p_baseline, d, n, alpha) - power

    hi = 1 - p_baseline - 1e-9
    if f(hi) < 0:
        return float("nan")
    return float(optimize.brentq(f, 1e-9, hi, xtol=1e-12))


def mde_continuous(sigma: float, n: float, alpha: float = 0.05, power: float = 0.80) -> float:
    """MDE (diferença de médias) em forma fechada para n por grupo."""
    za = stats.norm.ppf(1 - alpha / 2)
    zb = stats.norm.ppf(power)
    return float((za + zb) * sigma * math.sqrt(2 / n))


# ----------------------------------------------------------------------------
# Múltiplos testes
# ----------------------------------------------------------------------------


def bonferroni(p_values, alpha: float = 0.05) -> tuple[np.ndarray, np.ndarray]:
    """Retorna (p ajustados, rejeições) pela correção de Bonferroni."""
    p = np.asarray(p_values, dtype=float)
    adj = np.minimum(p * len(p), 1.0)
    return adj, adj < alpha


def benjamini_hochberg(p_values, alpha: float = 0.05) -> tuple[np.ndarray, np.ndarray]:
    """Retorna (p ajustados / q-values, rejeições) pelo procedimento BH (controle de FDR)."""
    p = np.asarray(p_values, dtype=float)
    m = len(p)
    order = np.argsort(p)
    ranked = p[order] * m / np.arange(1, m + 1)
    # monotonicidade: mínimo acumulado da direita para a esquerda
    adj_sorted = np.minimum.accumulate(ranked[::-1])[::-1]
    adj = np.empty(m)
    adj[order] = np.minimum(adj_sorted, 1.0)
    return adj, adj <= alpha
