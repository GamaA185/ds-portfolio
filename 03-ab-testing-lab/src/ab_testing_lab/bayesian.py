"""Análise bayesiana: Beta-Binomial conjugado e aproximação normal para métricas contínuas."""

from __future__ import annotations

from dataclasses import asdict, dataclass

import numpy as np
from scipy import stats


@dataclass(frozen=True)
class BayesianResult:
    prob_b_beats_a: float
    expected_loss_b: float  # perda esperada ao escolher B (na métrica)
    expected_loss_a: float  # perda esperada ao escolher A
    rel_lift_mean: float
    rel_lift_ci_low: float
    rel_lift_ci_high: float

    def to_dict(self) -> dict:
        return asdict(self)


def beta_binomial_analysis(
    x_a: int,
    n_a: int,
    x_b: int,
    n_b: int,
    prior: tuple[float, float] = (1.0, 1.0),
    n_samples: int = 200_000,
    seed: int = 42,
    ci: float = 0.95,
) -> BayesianResult:
    """Posteriors Beta(a0 + x, b0 + n - x) comparados por Monte Carlo (determinístico via seed)."""
    rng = np.random.default_rng(seed)
    a0, b0 = prior
    pa = rng.beta(a0 + x_a, b0 + n_a - x_a, n_samples)
    pb = rng.beta(a0 + x_b, b0 + n_b - x_b, n_samples)
    rel = pb / pa - 1.0
    lo, hi = np.quantile(rel, [(1 - ci) / 2, 1 - (1 - ci) / 2])
    return BayesianResult(
        prob_b_beats_a=float(np.mean(pb > pa)),
        expected_loss_b=float(np.mean(np.maximum(pa - pb, 0.0))),
        expected_loss_a=float(np.mean(np.maximum(pb - pa, 0.0))),
        rel_lift_mean=float(rel.mean()),
        rel_lift_ci_low=float(lo),
        rel_lift_ci_high=float(hi),
    )


def posterior_density(
    x: int, n: int, prior: tuple[float, float] = (1.0, 1.0), points: int = 400
) -> tuple[np.ndarray, np.ndarray]:
    """Pontos (p, densidade) da posterior Beta para plotagem."""
    dist = stats.beta(prior[0] + x, prior[1] + n - x)
    lo, hi = dist.ppf([0.0005, 0.9995])
    grid = np.linspace(lo, hi, points)
    return grid, dist.pdf(grid)


def normal_bayes_continuous(
    control,
    treatment,
    n_samples: int = 200_000,
    seed: int = 42,
    ci: float = 0.95,
) -> BayesianResult:
    """Comparação bayesiana de médias (priori não informativa => posterior ~ N(média, s²/n)).

    Probabilidade e perda esperada têm forma fechada; o IC do lift relativo usa Monte Carlo.
    """
    a = np.asarray(control, dtype=float)
    b = np.asarray(treatment, dtype=float)
    ma, mb = a.mean(), b.mean()
    sa, sb = a.std(ddof=1) / np.sqrt(len(a)), b.std(ddof=1) / np.sqrt(len(b))
    mu = mb - ma
    sd = float(np.hypot(sa, sb))
    m = mu / sd
    prob = float(stats.norm.cdf(m))
    loss_b = float(sd * stats.norm.pdf(m) - mu * stats.norm.cdf(-m))  # E[max(A-B, 0)]
    loss_a = float(sd * stats.norm.pdf(m) + mu * stats.norm.cdf(m))  # E[max(B-A, 0)]
    rng = np.random.default_rng(seed)
    pa = rng.normal(ma, sa, n_samples)
    pb = rng.normal(mb, sb, n_samples)
    rel = pb / pa - 1.0
    lo, hi = np.quantile(rel, [(1 - ci) / 2, 1 - (1 - ci) / 2])
    return BayesianResult(
        prob_b_beats_a=prob,
        expected_loss_b=loss_b,
        expected_loss_a=loss_a,
        rel_lift_mean=float(rel.mean()),
        rel_lift_ci_low=float(lo),
        rel_lift_ci_high=float(hi),
    )
