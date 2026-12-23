"""Motor Monte Carlo vetorizado (determinístico por seed) para validar o motor estatístico."""

from __future__ import annotations

import numpy as np
from scipy import stats

from .diagnostics import naive_boundaries, obrien_fleming_boundaries
from .frequentist import sample_size_proportions


def _pooled_z(x1, n1, x2, n2):
    """Estatística z de duas proporções (variância agrupada), vetorizada."""
    p1, p2 = x1 / n1, x2 / n2
    pool = (x1 + x2) / (n1 + n2)
    se = np.sqrt(pool * (1 - pool) * (1 / n1 + 1 / n2))
    with np.errstate(divide="ignore", invalid="ignore"):
        z = np.where(se > 0, (p2 - p1) / se, 0.0)
    return z


def simulate_aa_type1(
    p: float = 0.10, n: int = 5_000, n_sims: int = 20_000, alpha: float = 0.05, seed: int = 1
) -> dict:
    """Taxa empírica de falso positivo em testes A/A (um único look)."""
    rng = np.random.default_rng(seed)
    xa = rng.binomial(n, p, n_sims)
    xb = rng.binomial(n, p, n_sims)
    z = _pooled_z(xa, n, xb, n)
    rate = float(np.mean(np.abs(z) > stats.norm.ppf(1 - alpha / 2)))
    return {"alpha": alpha, "n_per_arm": n, "n_sims": n_sims, "type1_error": rate}


def simulate_power(
    p: float = 0.10,
    rel_lift: float = 0.10,
    alpha: float = 0.05,
    power: float = 0.80,
    n_sims: int = 20_000,
    seed: int = 2,
) -> dict:
    """Poder empírico no tamanho de amostra teórico."""
    p2 = p * (1 + rel_lift)
    n = sample_size_proportions(p, p2 - p, alpha, power)
    rng = np.random.default_rng(seed)
    xa = rng.binomial(n, p, n_sims)
    xb = rng.binomial(n, p2, n_sims)
    z = _pooled_z(xa, n, xb, n)
    emp = float(np.mean(np.abs(z) > stats.norm.ppf(1 - alpha / 2)))
    return {
        "baseline": p,
        "rel_lift": rel_lift,
        "n_per_arm": int(n),
        "target_power": power,
        "n_sims": n_sims,
        "empirical_power": emp,
    }


def simulate_peeking(
    p: float = 0.10,
    n_per_look: int = 1_000,
    n_looks: int = 5,
    alpha: float = 0.05,
    n_sims: int = 20_000,
    seed: int = 3,
    return_paths: int = 0,
) -> dict:
    """Erro tipo I sob A/A com K looks: peeking ingênuo vs. fronteiras O'Brien-Fleming."""
    rng = np.random.default_rng(seed)
    inc_a = rng.binomial(n_per_look, p, (n_sims, n_looks))
    inc_b = rng.binomial(n_per_look, p, (n_sims, n_looks))
    cum_n = n_per_look * np.arange(1, n_looks + 1)
    z = _pooled_z(np.cumsum(inc_a, axis=1), cum_n, np.cumsum(inc_b, axis=1), cum_n)
    naive_b = naive_boundaries(n_looks, alpha)
    obf_b = obrien_fleming_boundaries(n_looks, alpha)
    naive = float(np.mean(np.any(np.abs(z) > naive_b, axis=1)))
    obf = float(np.mean(np.any(np.abs(z) > obf_b, axis=1)))
    out = {
        "alpha": alpha,
        "n_looks": n_looks,
        "n_per_look": n_per_look,
        "n_sims": n_sims,
        "naive_type1": naive,
        "obf_type1": obf,
        "obf_boundaries": [float(v) for v in obf_b],
        "single_look_type1": float(np.mean(np.abs(z[:, -1]) > naive_b[-1])),
    }
    if return_paths:
        out["paths"] = z[:return_paths]
    return out


def simulate_cuped(
    rho: float = 0.70, n: int = 2_000, n_sims: int = 2_000, effect: float = 0.0, seed: int = 4
) -> dict:
    """Redução empírica de variância via CUPED em dados gaussianos bivariados (Y, X)."""
    rng = np.random.default_rng(seed)
    x = rng.standard_normal((n_sims, 2 * n))
    e = rng.standard_normal((n_sims, 2 * n))
    y = rho * x + np.sqrt(1 - rho**2) * e
    y[:, n:] += effect
    xm = x.mean(axis=1, keepdims=True)
    xc = x - xm
    theta = (xc * (y - y.mean(axis=1, keepdims=True))).sum(1, keepdims=True) / (xc**2).sum(
        1, keepdims=True
    )
    y_adj = y - theta * xc
    var_before = y.var(axis=1, ddof=1)
    var_after = y_adj.var(axis=1, ddof=1)
    reduction = float(np.mean(1 - var_after / var_before))

    def diff_se(arr):
        a, b = arr[:, :n], arr[:, n:]
        return b.mean(1) - a.mean(1)

    d_before, d_after = diff_se(y), diff_se(y_adj)
    return {
        "rho": rho,
        "n_per_arm": n,
        "n_sims": n_sims,
        "theoretical_reduction": rho**2,
        "empirical_reduction": reduction,
        "ess_multiplier": float(1 / (1 - rho**2)),
        "std_effect_estimate_before": float(d_before.std()),
        "std_effect_estimate_after": float(d_after.std()),
    }


def run_benchmark_suite() -> dict:
    """Executa a suíte completa de validação Monte Carlo."""
    return {
        "aa_type1": simulate_aa_type1(),
        "power": simulate_power(),
        "peeking": simulate_peeking(),
        "cuped": simulate_cuped(),
    }
