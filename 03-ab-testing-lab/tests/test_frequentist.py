import numpy as np
import pytest
from scipy import stats

from ab_testing_lab.frequentist import (
    benjamini_hochberg,
    bonferroni,
    mde_continuous,
    mde_proportions,
    power_continuous,
    power_proportions,
    sample_size_continuous,
    sample_size_proportions,
    two_proportion_ztest,
    welch_ttest,
)


def test_ztest_matches_manual_and_chi2():
    r = two_proportion_ztest(1000, 10000, 1100, 10000)
    assert r.abs_lift == pytest.approx(0.01)
    assert r.rel_lift == pytest.approx(0.10)
    pool = 2100 / 20000
    z = 0.01 / np.sqrt(pool * (1 - pool) * 2 / 10000)
    assert r.z_stat == pytest.approx(z)
    assert r.p_value == pytest.approx(2 * stats.norm.sf(z))
    # z² equivale ao qui-quadrado de Pearson sem correção de continuidade
    chi2, p, _, _ = stats.chi2_contingency([[1000, 9000], [1100, 8900]], correction=False)
    assert r.z_stat**2 == pytest.approx(chi2)
    assert r.p_value == pytest.approx(p)
    assert r.ci_low < 0.01 < r.ci_high
    assert r.rel_ci_low < 0.10 < r.rel_ci_high


def test_ztest_null_and_validation():
    r = two_proportion_ztest(500, 5000, 500, 5000)
    assert r.z_stat == 0 and r.p_value == pytest.approx(1.0)
    with pytest.raises(ValueError):
        two_proportion_ztest(1, 0, 1, 10)


def test_welch_matches_scipy():
    rng = np.random.default_rng(0)
    a = rng.normal(10, 2, 300)
    b = rng.normal(10.5, 4, 450)
    r = welch_ttest(a, b)
    ref = stats.ttest_ind(b, a, equal_var=False)
    assert r.t_stat == pytest.approx(ref.statistic)
    assert r.p_value == pytest.approx(ref.pvalue)
    assert r.df == pytest.approx(ref.df)
    ci = ref.confidence_interval(0.95)
    assert r.ci_low == pytest.approx(ci.low)
    assert r.ci_high == pytest.approx(ci.high)
    assert r.mean_diff == pytest.approx(b.mean() - a.mean())
    sp = np.sqrt(
        ((len(a) - 1) * a.var(ddof=1) + (len(b) - 1) * b.var(ddof=1)) / (len(a) + len(b) - 2)
    )
    assert r.cohens_d == pytest.approx(r.mean_diff / sp)


def test_sample_size_known_value():
    # Valor de referência: 10% -> 11%, alpha 5%, poder 80% => ~14.75k por grupo
    assert sample_size_proportions(0.10, 0.01) == pytest.approx(14751, abs=2)
    # Continuo: sigma=1, delta=0.2 => 2*(2.8016/0.2)² ~ 392.4
    assert sample_size_continuous(1.0, 0.2) == 393


def test_power_consistent_with_sample_size():
    n = sample_size_proportions(0.05, 0.005, power=0.9)
    assert power_proportions(0.05, 0.005, n) >= 0.9
    assert power_proportions(0.05, 0.005, n - 20) < 0.9 + 1e-3
    assert power_continuous(1.0, 0.2, 393) >= 0.8


def test_mde_roundtrip():
    n = 20_000
    d = mde_proportions(0.10, n)
    assert power_proportions(0.10, d, n) == pytest.approx(0.8, abs=1e-6)
    dc = mde_continuous(2.0, n)
    assert power_continuous(2.0, dc, n) == pytest.approx(0.8, abs=1e-6)
    # MDE diminui com N
    assert mde_proportions(0.10, 4 * n) < d


def test_bonferroni_and_bh():
    p = np.array([0.001, 0.008, 0.039, 0.041, 0.042, 0.06, 0.074, 0.205, 0.212, 0.216])
    adj, rej = bonferroni(p)
    assert adj == pytest.approx(np.minimum(p * 10, 1))
    assert rej.tolist() == [True] + [False] * 9
    q, rej_bh = benjamini_hochberg(p)
    # Referência (statsmodels fdr_bh): q monótonos
    assert q[0] == pytest.approx(0.01)
    assert q[1] == pytest.approx(0.04)
    assert q[2] == pytest.approx(0.084)  # min_k>=3 p_k*10/k = 0.042*10/5
    assert np.all(q >= p)
    assert rej_bh.tolist() == [True, True] + [False] * 8
    # BH é menos conservador que Bonferroni
    assert rej_bh.sum() >= rej.sum()
