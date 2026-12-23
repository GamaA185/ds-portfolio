"""Testes das propriedades matemáticas e políticas do motor de lucro esperado."""

from __future__ import annotations

import numpy as np

from profit_churn.config import RetentionEconomics
from profit_churn.profit import (
    expected_retention_profit,
    realized_retention_profit,
    select_by_expected_profit,
)


def test_expected_profit_monotonicity_and_zero_prob() -> None:
    econ = RetentionEconomics()
    probs = np.array([0.0, 0.25, 0.50, 0.80])
    charges = np.array([80.0, 80.0, 80.0, 80.0])

    ev = expected_retention_profit(probs, charges, econ)
    assert ev[0] < 0.0
    assert np.all(np.diff(ev) > 0.0)


def test_expected_profit_increases_with_monthly_charges_for_high_risk() -> None:
    econ = RetentionEconomics()
    probs = np.array([0.70, 0.70])
    charges = np.array([30.0, 110.0])

    ev = expected_retention_profit(probs, charges, econ)
    assert ev[1] > ev[0]


def test_select_by_expected_profit_respects_positive_ev_and_budget_cap() -> None:
    econ = RetentionEconomics()
    probs = np.array([0.01, 0.40, 0.75, 0.90, 0.85])
    charges = np.array([50.0, 90.0, 100.0, 110.0, 95.0])

    mask_all = select_by_expected_profit(probs, charges, econ, max_contact_rate=1.0)
    ev = expected_retention_profit(probs, charges, econ)
    assert not mask_all[0]
    assert np.all(ev[mask_all] > 0.0)

    mask_cap = select_by_expected_profit(probs, charges, econ, max_contact_rate=0.4)
    assert int(np.sum(mask_cap)) == 2
    # Deve selecionar os 2 maiores lucros esperados (índices 3 e 4 ou 2)
    top2 = set(np.argsort(ev)[::-1][:2].tolist())
    assert set(np.where(mask_cap)[0].tolist()) == top2


def test_realized_profit_zero_when_nobody_targeted() -> None:
    econ = RetentionEconomics()
    y = np.array([1, 0, 1])
    mask = np.array([False, False, False])
    charges = np.array([80.0, 70.0, 90.0])
    assert realized_retention_profit(y, mask, charges, econ) == 0.0
