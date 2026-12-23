import numpy as np
import pytest
from scipy import stats

from ab_testing_lab.diagnostics import (
    naive_boundaries,
    obrien_fleming_boundaries,
    srm_check,
)
from ab_testing_lab.simulation import simulate_aa_type1, simulate_peeking, simulate_power


def test_srm_ok_warning_critical():
    assert srm_check([5000, 5020]).severity == "ok"
    assert srm_check([5000, 5000]).p_value == pytest.approx(1.0)
    crit = srm_check([5000, 5400])
    assert crit.severity == "critical"
    assert crit.p_value < 0.001


def test_srm_warning_band():
    # chi2 = (a-b)²/(a+b); escolhe diferença com p entre 0.001 e 0.01
    res = srm_check([4863, 5137])
    chi2 = 274**2 / 10000
    assert res.chi2 == pytest.approx(chi2)
    assert res.p_value == pytest.approx(stats.chi2.sf(chi2, 1))
    assert res.severity == "warning"


def test_srm_custom_ratio():
    assert srm_check([8000, 2000], [0.8, 0.2]).severity == "ok"
    assert srm_check([5000, 5000], [0.8, 0.2]).severity == "critical"


def test_obf_boundaries_match_literature():
    b = obrien_fleming_boundaries(5)
    # Valores publicados (Jennison & Turnbull): 4.56, 3.23, 2.63, 2.28, 2.04
    assert b == pytest.approx([4.56, 3.23, 2.63, 2.28, 2.04], abs=0.02)
    assert np.all(np.diff(b) < 0)
    assert obrien_fleming_boundaries(1)[0] == pytest.approx(1.96, abs=1e-3)
    assert obrien_fleming_boundaries(2) == pytest.approx([2.80, 1.98], abs=0.01)
    assert np.all(naive_boundaries(3) == pytest.approx(1.96, abs=1e-3))


def test_monte_carlo_aa_type1():
    r = simulate_aa_type1(n_sims=20_000)
    assert 0.035 <= r["type1_error"] <= 0.065


def test_monte_carlo_power():
    r = simulate_power(n_sims=10_000)
    assert 0.77 <= r["empirical_power"] <= 0.83


def test_monte_carlo_peeking_vs_obf():
    r = simulate_peeking(n_looks=5, n_sims=20_000)
    assert r["naive_type1"] > 0.12
    assert r["obf_type1"] <= 0.065
    assert r["obf_type1"] >= 0.03
