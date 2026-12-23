"""Motor econômico de retenção orientada a lucro esperado."""

from __future__ import annotations

import numpy as np
import pandas as pd

from profit_churn.config import RetentionEconomics


def customer_value_at_risk(
    monthly_charges: np.ndarray | pd.Series, econ: RetentionEconomics
) -> np.ndarray:
    """Margem bruta em risco no horizonte configurado."""
    charges = np.asarray(monthly_charges, dtype=float)
    return charges * econ.horizon_months * econ.gross_margin


def offer_cost(monthly_charges: np.ndarray | pd.Series, econ: RetentionEconomics) -> np.ndarray:
    """Custo da oferta de retenção (desconto percentual por N meses)."""
    charges = np.asarray(monthly_charges, dtype=float)
    return charges * econ.offer_discount_pct * econ.offer_months


def expected_retention_profit(
    churn_prob: np.ndarray | pd.Series,
    monthly_charges: np.ndarray | pd.Series,
    econ: RetentionEconomics,
) -> np.ndarray:
    """Lucro esperado ao acionar cada cliente com oferta de retenção.

    E[Pi_i] = p_i * gamma * (V_i - C_offer_i) - (1 - p_i) * alpha * C_offer_i - C_contact
    """
    p = np.asarray(churn_prob, dtype=float)
    v_risk = customer_value_at_risk(monthly_charges, econ)
    c_offer = offer_cost(monthly_charges, econ)
    return (
        p * econ.save_rate * (v_risk - c_offer)
        - (1.0 - p) * econ.loyal_take_rate * c_offer
        - econ.contact_cost
    )


def realized_retention_profit(
    y_true: np.ndarray | pd.Series,
    targeted_mask: np.ndarray | pd.Series,
    monthly_charges: np.ndarray | pd.Series,
    econ: RetentionEconomics,
) -> float:
    """Lucro esperado realizado no conjunto de teste dado o churn real y_true."""
    y = np.asarray(y_true, dtype=float)
    mask = np.asarray(targeted_mask, dtype=bool)
    if not np.any(mask):
        return 0.0

    v_risk = customer_value_at_risk(monthly_charges, econ)
    c_offer = offer_cost(monthly_charges, econ)
    per_customer = y * (econ.save_rate * (v_risk - c_offer) - econ.contact_cost) + (1.0 - y) * (
        -econ.loyal_take_rate * c_offer - econ.contact_cost
    )
    return float(np.sum(per_customer[mask]))


def campaign_cost(
    y_true: np.ndarray | pd.Series,
    targeted_mask: np.ndarray | pd.Series,
    monthly_charges: np.ndarray | pd.Series,
    econ: RetentionEconomics,
) -> float:
    """Custo total esperado da campanha (contato + incentivos aceitos)."""
    y = np.asarray(y_true, dtype=float)
    mask = np.asarray(targeted_mask, dtype=bool)
    if not np.any(mask):
        return 0.0

    c_offer = offer_cost(monthly_charges, econ)
    per_customer_cost = (
        econ.contact_cost + (y * econ.save_rate + (1.0 - y) * econ.loyal_take_rate) * c_offer
    )
    return float(np.sum(per_customer_cost[mask]))


def select_by_expected_profit(
    churn_prob: np.ndarray | pd.Series,
    monthly_charges: np.ndarray | pd.Series,
    econ: RetentionEconomics,
    max_contact_rate: float = 1.0,
) -> np.ndarray:
    """Seleciona clientes com E[Lucro] > 0 respeitando capacidade máxima de contato."""
    exp_profit = expected_retention_profit(churn_prob, monthly_charges, econ)
    n = len(exp_profit)
    max_contacts = max(0, int(np.floor(n * max_contact_rate)))
    mask = np.zeros(n, dtype=bool)
    if max_contacts == 0:
        return mask

    positive_idx = np.where(exp_profit > 0.0)[0]
    if len(positive_idx) == 0:
        return mask

    ranked_positive = positive_idx[np.argsort(exp_profit[positive_idx])[::-1]]
    chosen = ranked_positive[:max_contacts]
    mask[chosen] = True
    return mask


def find_optimal_uniform_threshold(
    y_val: np.ndarray | pd.Series,
    prob_val: np.ndarray | pd.Series,
    monthly_val: np.ndarray | pd.Series,
    econ: RetentionEconomics,
) -> tuple[float, float]:
    """Busca o melhor threshold uniforme no conjunto de validação maximizando lucro."""
    probs = np.asarray(prob_val, dtype=float)
    best_threshold = 0.50
    best_profit = -np.inf

    for threshold in np.linspace(0.05, 0.95, 91):
        mask = probs >= threshold
        profit = realized_retention_profit(y_val, mask, monthly_val, econ)
        if profit > best_profit:
            best_profit = profit
            best_threshold = float(round(threshold, 2))

    return best_threshold, float(best_profit)


def _summarize_policy(
    y_true: np.ndarray,
    mask: np.ndarray,
    monthly_charges: np.ndarray,
    econ: RetentionEconomics,
) -> dict[str, float | int]:
    profit = realized_retention_profit(y_true, mask, monthly_charges, econ)
    cost = campaign_cost(y_true, mask, monthly_charges, econ)
    targeted = int(np.sum(mask))
    total = len(y_true)
    tp = int(np.sum((y_true == 1) & mask))
    positives = int(np.sum(y_true == 1))

    return {
        "realized_profit": round(profit, 2),
        "campaign_cost": round(cost, 2),
        "roi_pct": round((profit / cost) * 100.0, 2) if cost > 0 else 0.0,
        "customers_targeted": targeted,
        "target_rate_pct": round((targeted / total) * 100.0, 2) if total > 0 else 0.0,
        "precision": round(tp / targeted, 4) if targeted > 0 else 0.0,
        "recall": round(tp / positives, 4) if positives > 0 else 0.0,
    }


def evaluate_policies(
    y_true: np.ndarray | pd.Series,
    churn_prob: np.ndarray | pd.Series,
    monthly_charges: np.ndarray | pd.Series,
    econ: RetentionEconomics,
    uniform_threshold: float,
    max_contact_rate: float = 1.0,
) -> dict[str, dict[str, float | int] | float]:
    """Compara política ingênua (0.50), threshold uniforme ótimo e lucro esperado individual."""
    y = np.asarray(y_true, dtype=int)
    p = np.asarray(churn_prob, dtype=float)
    charges = np.asarray(monthly_charges, dtype=float)

    naive_mask = p >= 0.50
    uniform_mask = p >= uniform_threshold
    ev_mask = select_by_expected_profit(p, charges, econ, max_contact_rate=max_contact_rate)

    naive_summary = _summarize_policy(y, naive_mask, charges, econ)
    uniform_summary = _summarize_policy(y, uniform_mask, charges, econ)
    ev_summary = _summarize_policy(y, ev_mask, charges, econ)

    incremental_vs_naive = round(
        float(ev_summary["realized_profit"]) - float(naive_summary["realized_profit"]), 2
    )

    return {
        "naive_050": naive_summary,
        "optimal_uniform_threshold": {
            "threshold": round(uniform_threshold, 2),
            **uniform_summary,
        },
        "expected_profit_policy": ev_summary,
        "incremental_profit_vs_naive": incremental_vs_naive,
    }


def build_profit_curve(
    y_true: np.ndarray | pd.Series,
    churn_prob: np.ndarray | pd.Series,
    monthly_charges: np.ndarray | pd.Series,
    econ: RetentionEconomics,
) -> pd.DataFrame:
    """Curva de lucro acumulado: ranking por E[Lucro] vs. ranking por P(Churn)."""
    y = np.asarray(y_true, dtype=int)
    p = np.asarray(churn_prob, dtype=float)
    charges = np.asarray(monthly_charges, dtype=float)
    ev = expected_retention_profit(p, charges, econ)

    n = len(y)
    fractions = np.linspace(0.0, 1.0, 41)
    order_ev = np.argsort(ev)[::-1]
    order_prob = np.argsort(p)[::-1]

    rows: list[dict[str, float]] = []
    for frac in fractions:
        k = int(round(frac * n))
        mask_ev = np.zeros(n, dtype=bool)
        mask_prob = np.zeros(n, dtype=bool)
        if k > 0:
            mask_ev[order_ev[:k]] = True
            mask_prob[order_prob[:k]] = True

        rows.append(
            {
                "contact_rate_pct": round(frac * 100.0, 1),
                "profit_ranked_by_ev": round(
                    realized_retention_profit(y, mask_ev, charges, econ), 2
                ),
                "profit_ranked_by_prob": round(
                    realized_retention_profit(y, mask_prob, charges, econ), 2
                ),
            }
        )

    return pd.DataFrame(rows)
