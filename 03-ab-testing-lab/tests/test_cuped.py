import numpy as np
import pytest

from ab_testing_lab.cuped import cuped_adjust, cuped_analysis
from ab_testing_lab.simulation import simulate_cuped


def _data(rho, n, effect=0.0, seed=0):
    rng = np.random.default_rng(seed)
    x = rng.normal(50, 10, 2 * n)
    y = 100 + rho * 10 * (x - 50) / 10 * 2 + np.sqrt(1 - rho**2) * 20 * rng.standard_normal(2 * n)
    y[n:] += effect
    return y, x


def test_adjustment_preserves_mean_and_theta_formula():
    y, x = _data(0.7, 5000)
    y_adj, theta = cuped_adjust(y, x)
    assert theta == pytest.approx(np.cov(y, x)[0, 1] / np.var(x, ddof=1))
    assert y_adj.mean() == pytest.approx(y.mean())


def test_variance_reduction_near_rho_squared():
    n = 20_000
    y, x = _data(0.7, n)
    r = cuped_analysis(y[:n], x[:n], y[n:], x[n:])
    assert r.variance_reduction == pytest.approx(0.49, abs=0.02)
    assert r.ess_multiplier == pytest.approx(1 / (1 - r.rho**2))
    assert r.rho == pytest.approx(0.7, abs=0.02)
    assert (r.after.ci_high - r.after.ci_low) < (r.before.ci_high - r.before.ci_low)


def test_effect_estimate_unbiased_and_more_significant():
    n = 5_000
    y, x = _data(0.8, n, effect=1.5, seed=3)
    r = cuped_analysis(y[:n], x[:n], y[n:], x[n:])
    assert r.after.mean_diff == pytest.approx(1.5, abs=0.8)
    assert r.after.p_value <= r.before.p_value


def test_no_correlation_no_reduction():
    n = 5_000
    y, x = _data(0.0, n, seed=5)
    r = cuped_analysis(y[:n], x[:n], y[n:], x[n:])
    assert r.variance_reduction < 0.01


def test_monte_carlo_reduction_rho_070():
    out = simulate_cuped(rho=0.7, n=1000, n_sims=500)
    assert out["empirical_reduction"] == pytest.approx(0.49, abs=0.02)
    assert out["std_effect_estimate_after"] < out["std_effect_estimate_before"]
