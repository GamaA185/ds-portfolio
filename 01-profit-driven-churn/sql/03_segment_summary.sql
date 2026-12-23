-- Resumo analítico por contrato e faixa de permanência (cohort de risco).
SELECT
    contract,
    tenure_bucket,
    COUNT(*) AS customers,
    ROUND(AVG(churn) * 100.0, 2) AS churn_rate_pct,
    ROUND(AVG(monthly_charges), 2) AS avg_monthly_charges,
    ROUND(SUM(CASE WHEN churn = 1 THEN annualized_revenue ELSE 0.0 END), 2) AS annual_revenue_at_risk
FROM customer_features
GROUP BY contract, tenure_bucket
ORDER BY
    CASE contract
        WHEN 'Month-to-month' THEN 1
        WHEN 'One year' THEN 2
        ELSE 3
    END,
    CASE tenure_bucket
        WHEN '0-6m' THEN 1
        WHEN '7-12m' THEN 2
        WHEN '13-24m' THEN 3
        WHEN '25-48m' THEN 4
        ELSE 5
    END;
