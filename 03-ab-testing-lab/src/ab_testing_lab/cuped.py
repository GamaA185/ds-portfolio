"""CUPED: redução de variância usando covariável pré-experimento."""

from __future__ import annotations

from dataclasses import asdict, dataclass

import numpy as np

from .frequentist import WelchResult, welch_ttest


@dataclass(frozen=True)
class CupedResult:
    theta: float
    rho: float
    variance_reduction: float  # fração em [0, 1]
    ess_multiplier: float  # 1 / (1 - rho²)
    before: WelchResult
    after: WelchResult

    def to_dict(self) -> dict:
        d = asdict(self)
        return d


def cuped_adjust(y, x, theta: float | None = None, x_mean: float | None = None):
    """Retorna (Y_cuped, theta). Y_cuped = Y - theta * (X - mean(X)); theta = Cov(Y,X)/Var(X)."""
    y = np.asarray(y, dtype=float)
    x = np.asarray(x, dtype=float)
    if theta is None:
        vx = np.var(x, ddof=1)
        theta = float(np.cov(y, x, ddof=1)[0, 1] / vx) if vx > 0 else 0.0
    mx = x.mean() if x_mean is None else x_mean
    return y - theta * (x - mx), float(theta)


def cuped_analysis(
    y_control, x_control, y_treatment, x_treatment, alpha: float = 0.05
) -> CupedResult:
    """Aplica CUPED com theta agrupado (ambos os braços) e compara Welch antes/depois."""
    yc, xc = np.asarray(y_control, float), np.asarray(x_control, float)
    yt, xt = np.asarray(y_treatment, float), np.asarray(x_treatment, float)
    y_all = np.concatenate([yc, yt])
    x_all = np.concatenate([xc, xt])
    mx = x_all.mean()
    _, theta = cuped_adjust(y_all, x_all)
    yc_adj, _ = cuped_adjust(yc, xc, theta, mx)
    yt_adj, _ = cuped_adjust(yt, xt, theta, mx)
    rho = float(np.corrcoef(y_all, x_all)[0, 1])
    var_before = np.var(y_all, ddof=1)
    var_after = np.var(np.concatenate([yc_adj, yt_adj]), ddof=1)
    reduction = float(1 - var_after / var_before) if var_before > 0 else 0.0
    denom = 1 - rho**2
    return CupedResult(
        theta=theta,
        rho=rho,
        variance_reduction=reduction,
        ess_multiplier=float(1 / denom) if denom > 0 else float("inf"),
        before=welch_ttest(yc, yt, alpha),
        after=welch_ttest(yc_adj, yt_adj, alpha),
    )
