-- 03_macro_summary.sql
-- Tabela analítica anual para o painel Panorama Macro e Explorador SQL.

CREATE OR REPLACE TABLE macro_summary_yearly AS
SELECT
    CAST(EXTRACT(YEAR FROM ref_date) AS INTEGER) AS year,
    COUNT(*) AS months_count,
    ROUND((EXP(SUM(LN(1.0 + ipca / 100.0))) - 1.0) * 100.0, 2) AS ipca_acc_year_pct,
    ROUND((EXP(SUM(LN(1.0 + selic / 100.0))) - 1.0) * 100.0, 2) AS selic_acc_year_pct,
    ROUND((EXP(SUM(LN(1.0 + igpm / 100.0))) - 1.0) * 100.0, 2) AS igpm_acc_year_pct,
    ROUND(AVG(fx_usd), 4) AS fx_usd_avg,
    ROUND(AVG(ibc_br), 2) AS ibc_br_avg
FROM clean_macro_monthly
GROUP BY 1
ORDER BY 1 DESC;
