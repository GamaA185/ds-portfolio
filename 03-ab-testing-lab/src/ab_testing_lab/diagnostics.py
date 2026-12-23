"""Diagnósticos: SRM (Sample Ratio Mismatch) e fronteiras sequenciais O'Brien-Fleming."""

from __future__ import annotations

from dataclasses import asdict, dataclass

import numpy as np
from scipy import optimize, stats


@dataclass(frozen=True)
class SRMResult:
    chi2: float
    p_value: float
    severity: str  # "ok" | "warning" | "critical"
    observed: tuple[int, ...]
    expected: tuple[float, ...]

    def to_dict(self) -> dict:
        return asdict(self)


def srm_check(observed, expected_ratios=None) -> SRMResult:
    """Qui-quadrado de aderência. p<0.001 crítico, p<0.01 alerta, caso contrário ok."""
    obs = np.asarray(observed, dtype=float)
    k = len(obs)
    ratios = np.full(k, 1 / k) if expected_ratios is None else np.asarray(expected_ratios, float)
    ratios = ratios / ratios.sum()
    expected = ratios * obs.sum()
    chi2, p = stats.chisquare(obs, expected)
    severity = "critical" if p < 0.001 else "warning" if p < 0.01 else "ok"
    return SRMResult(
        chi2=float(chi2),
        p_value=float(p),
        severity=severity,
        observed=tuple(int(v) for v in obs),
        expected=tuple(float(v) for v in expected),
    )


def _crossing_probability(c: float, n_looks: int, h: float = 0.01) -> float:
    """P(cruzar a fronteira em algum look sob H0) para limites |S_k| >= c*sqrt(K).

    Com z_k = c*sqrt(K/k), a fronteira na escala da soma S_k = sqrt(k)*Z_k é constante
    (= c*sqrt(K)). Integração numérica recursiva (Armitage-McPherson-Rowe) sobre uma grade.
    """
    bound = c * np.sqrt(n_looks)
    m = int(np.floor(bound / h))
    grid = (np.arange(-m, m + 1) + 0.0) * h
    grid = grid[np.abs(grid) < bound]
    dens = stats.norm.pdf(grid)
    kernel = stats.norm.pdf(grid[:, None] - grid[None, :]) * h
    for _ in range(1, n_looks):
        dens = kernel @ dens
    # massa de sobrevivência; correção do primeiro look usa pdf*h (erro O(h²))
    survive = float(dens.sum() * h)
    return 1.0 - survive


def obrien_fleming_boundaries(n_looks: int, alpha: float = 0.05) -> np.ndarray:
    """Fronteiras z bicaudais O'Brien-Fleming z_k = c*sqrt(K/k), looks igualmente espaçados.

    A constante c é calibrada numericamente para que o erro tipo I global seja exatamente alpha.
    """
    if n_looks < 1:
        raise ValueError("n_looks deve ser >= 1")
    if n_looks == 1:
        return np.array([stats.norm.ppf(1 - alpha / 2)])
    c0 = stats.norm.ppf(1 - alpha / 2)
    c = optimize.brentq(
        lambda cc: _crossing_probability(cc, n_looks) - alpha, c0 * 0.9, c0 * 1.3, xtol=1e-6
    )
    k = np.arange(1, n_looks + 1)
    return c * np.sqrt(n_looks / k)


def naive_boundaries(n_looks: int, alpha: float = 0.05) -> np.ndarray:
    """Fronteira ingênua: z crítico fixo em todos os looks (peeking)."""
    return np.full(n_looks, stats.norm.ppf(1 - alpha / 2))
