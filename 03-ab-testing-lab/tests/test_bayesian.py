import numpy as np
import pytest

from ab_testing_lab.bayesian import (
    beta_binomial_analysis,
    normal_bayes_continuous,
    posterior_density,
)


def test_symmetry_when_a_equals_b():
    r = beta_binomial_analysis(1000, 10000, 1000, 10000)
    assert r.prob_b_beats_a == pytest.approx(0.5, abs=0.01)
    assert r.expected_loss_a == pytest.approx(r.expected_loss_b, rel=0.05)
    assert r.rel_lift_ci_low < 0 < r.rel_lift_ci_high


def test_monotonic_in_b_conversions():
    probs = [
        beta_binomial_analysis(1000, 10000, xb, 10000).prob_b_beats_a for xb in range(950, 1151, 50)
    ]
    assert all(b > a for a, b in zip(probs, probs[1:], strict=False))


def test_expected_loss_non_negative_and_decreasing():
    losses = [
        beta_binomial_analysis(1000, 10000, xb, 10000).expected_loss_b
        for xb in (950, 1000, 1100, 1200)
    ]
    assert all(v >= 0 for v in losses)
    assert all(b < a for a, b in zip(losses, losses[1:], strict=False))


def test_deterministic_with_seed():
    a = beta_binomial_analysis(100, 1000, 120, 1000, seed=7)
    b = beta_binomial_analysis(100, 1000, 120, 1000, seed=7)
    assert a == b


def test_matches_analytic_for_clear_winner():
    r = beta_binomial_analysis(1000, 10000, 1300, 10000)
    assert r.prob_b_beats_a > 0.999
    assert r.rel_lift_mean == pytest.approx(0.3, abs=0.03)


def test_posterior_density_integrates_to_one():
    x, y = posterior_density(100, 1000)
    assert np.trapezoid(y, x) == pytest.approx(1.0, abs=3e-3)  # caudas truncadas em 0.05%


def test_normal_bayes_continuous():
    rng = np.random.default_rng(1)
    a = rng.normal(10, 2, 2000)
    same = rng.normal(10, 2, 2000)
    r0 = normal_bayes_continuous(a, a.copy())
    assert r0.prob_b_beats_a == pytest.approx(0.5)
    assert r0.expected_loss_a == pytest.approx(r0.expected_loss_b)
    better = normal_bayes_continuous(a, same + 0.5)
    assert better.prob_b_beats_a > 0.99
    assert better.expected_loss_b >= 0
    assert better.expected_loss_b < better.expected_loss_a
