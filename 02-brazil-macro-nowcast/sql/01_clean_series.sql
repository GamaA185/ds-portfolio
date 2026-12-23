-- 01_clean_series.sql
-- Limpeza, deduplicação mensal e preenchimento estritamente retroativo (forward-fill)
-- apenas para covariáveis secundárias que possuem atraso de divulgação (ex.: IBC-Br).
-- O target (IPCA) nunca sofre forward-fill.

CREATE OR REPLACE TABLE clean_macro_monthly AS
WITH dedup AS (
    SELECT
        series_code,
        CAST(DATE_TRUNC('month', ref_date) AS DATE) AS ref_date,
        CAST(value AS DOUBLE) AS value
    FROM raw_bcb_series
    WHERE ref_date IS NOT NULL
      AND value IS NOT NULL
    QUALIFY ROW_NUMBER() OVER (
        PARTITION BY series_code, DATE_TRUNC('month', ref_date)
        ORDER BY ref_date DESC
    ) = 1
),
pivoted AS (
    SELECT
        ref_date,
        MAX(CASE WHEN series_code = '433' THEN value END) AS ipca,
        MAX(CASE WHEN series_code = '4390' THEN value END) AS selic_raw,
        MAX(CASE WHEN series_code = '3698' THEN value END) AS fx_usd_raw,
        MAX(CASE WHEN series_code = '189' THEN value END) AS igpm_raw,
        MAX(CASE WHEN series_code = '24363' THEN value END) AS ibc_br_raw
    FROM dedup
    GROUP BY ref_date
),
ipca_bounds AS (
    SELECT
        MIN(ref_date) AS min_date,
        MAX(ref_date) AS max_date
    FROM pivoted
    WHERE ipca IS NOT NULL
),
bounded AS (
    SELECT p.*
    FROM pivoted p
    CROSS JOIN ipca_bounds b
    WHERE p.ref_date BETWEEN b.min_date AND b.max_date
)
SELECT
    ref_date,
    ipca,
    LAST_VALUE(selic_raw IGNORE NULLS) OVER (
        ORDER BY ref_date ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS selic,
    LAST_VALUE(fx_usd_raw IGNORE NULLS) OVER (
        ORDER BY ref_date ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS fx_usd,
    LAST_VALUE(igpm_raw IGNORE NULLS) OVER (
        ORDER BY ref_date ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS igpm,
    LAST_VALUE(ibc_br_raw IGNORE NULLS) OVER (
        ORDER BY ref_date ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS ibc_br,
    (ibc_br_raw IS NULL) AS ibc_br_ffilled
FROM bounded
WHERE ipca IS NOT NULL
ORDER BY ref_date;
