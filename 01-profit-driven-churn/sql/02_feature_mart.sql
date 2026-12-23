-- Camada analítica de features em SQL (DuckDB) sem data leakage.
CREATE OR REPLACE TABLE customer_features AS
SELECT
    customer_id,
    gender,
    senior_citizen,
    partner,
    dependents,
    tenure,
    phone_service,
    multiple_lines,
    internet_service,
    online_security,
    online_backup,
    device_protection,
    tech_support,
    streaming_tv,
    streaming_movies,
    contract,
    paperless_billing,
    payment_method,
    monthly_charges,
    total_charges,
    (
        CASE WHEN online_security = 'Yes' THEN 1 ELSE 0 END
        + CASE WHEN online_backup = 'Yes' THEN 1 ELSE 0 END
        + CASE WHEN device_protection = 'Yes' THEN 1 ELSE 0 END
        + CASE WHEN tech_support = 'Yes' THEN 1 ELSE 0 END
        + CASE WHEN streaming_tv = 'Yes' THEN 1 ELSE 0 END
        + CASE WHEN streaming_movies = 'Yes' THEN 1 ELSE 0 END
    ) AS num_addon_services,
    CASE
        WHEN internet_service = 'Fiber optic' AND tech_support = 'No' THEN 1
        ELSE 0
    END AS has_fiber_no_support,
    CASE WHEN contract = 'Month-to-month' THEN 1 ELSE 0 END AS is_month_to_month,
    CASE WHEN payment_method = 'Electronic check' THEN 1 ELSE 0 END AS is_electronic_check,
    CASE
        WHEN tenure <= 6 THEN '0-6m'
        WHEN tenure <= 12 THEN '7-12m'
        WHEN tenure <= 24 THEN '13-24m'
        WHEN tenure <= 48 THEN '25-48m'
        ELSE '49m+'
    END AS tenure_bucket,
    CASE
        WHEN tenure > 0 THEN total_charges / tenure
        ELSE monthly_charges
    END AS avg_historical_monthly,
    monthly_charges - (
        CASE
            WHEN tenure > 0 THEN total_charges / tenure
            ELSE monthly_charges
        END
    ) AS monthly_charge_delta,
    monthly_charges * 12.0 AS annualized_revenue,
    churn
FROM clean_customers;
