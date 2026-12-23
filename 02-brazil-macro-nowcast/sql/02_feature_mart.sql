-- 02_feature_mart.sql
-- Feature mart estritamente retroativo (zero look-ahead bias).
-- Todas as features na linha t dependem exclusivamente de observações <= t - 1.
-- Inclui uma linha adicional para o próximo mês (is_forecast_target = TRUE)
-- para gerar o nowcast sem duplicar lógica de engenharia de atributos.

CREATE OR REPLACE TABLE macro_feature_mart AS
WITH extended_series AS (
    SELECT
        ref_date,
        ipca,
        selic,
        fx_usd,
        igpm,
        ibc_br
    FROM clean_macro_monthly

    UNION ALL

    SELECT
        CAST(MAX(ref_date) + INTERVAL 1 MONTH AS DATE) AS ref_date,
        CAST(NULL AS DOUBLE) AS ipca,
        CAST(NULL AS DOUBLE) AS selic,
        CAST(NULL AS DOUBLE) AS fx_usd,
        CAST(NULL AS DOUBLE) AS igpm,
        CAST(NULL AS DOUBLE) AS ibc_br
    FROM clean_macro_monthly
),
features AS (
    SELECT
        ref_date,
        ipca AS target_ipca,
        (ipca IS NULL) AS is_forecast_target,

        -- Lags do target (IPCA mensal %)
        LAG(ipca, 1) OVER w AS ipca_lag_1,
        LAG(ipca, 2) OVER w AS ipca_lag_2,
        LAG(ipca, 3) OVER w AS ipca_lag_3,
        LAG(ipca, 6) OVER w AS ipca_lag_6,
        LAG(ipca, 12) OVER w AS ipca_lag_12,

        -- Lags da Selic acumulada no mês (%)
        LAG(selic, 1) OVER w AS selic_lag_1,
        LAG(selic, 2) OVER w AS selic_lag_2,
        LAG(selic, 3) OVER w AS selic_lag_3,

        -- Lags do câmbio USD/BRL e variação mensal em t-1
        LAG(fx_usd, 1) OVER w AS fx_usd_lag_1,
        LAG(fx_usd, 2) OVER w AS fx_usd_lag_2,
        LAG(fx_usd, 3) OVER w AS fx_usd_lag_3,
        ((LAG(fx_usd, 1) OVER w) / NULLIF(LAG(fx_usd, 2) OVER w, 0.0) - 1.0) * 100.0 AS fx_mom_lag_1,

        -- Lags do IGP-M mensal (%)
        LAG(igpm, 1) OVER w AS igpm_lag_1,
        LAG(igpm, 2) OVER w AS igpm_lag_2,
        LAG(igpm, 3) OVER w AS igpm_lag_3,

        -- Lags do IBC-Br (atividade econômica)
        LAG(ibc_br, 1) OVER w AS ibc_br_lag_1,
        LAG(ibc_br, 2) OVER w AS ibc_br_lag_2,
        LAG(ibc_br, 3) OVER w AS ibc_br_lag_3,

        -- Médias e desvios móveis do IPCA estritamente até t-1
        AVG(ipca) OVER (ORDER BY ref_date ROWS BETWEEN 3 PRECEDING AND 1 PRECEDING) AS ipca_roll_mean_3m,
        STDDEV_SAMP(ipca) OVER (ORDER BY ref_date ROWS BETWEEN 3 PRECEDING AND 1 PRECEDING) AS ipca_roll_std_3m,
        AVG(ipca) OVER (ORDER BY ref_date ROWS BETWEEN 6 PRECEDING AND 1 PRECEDING) AS ipca_roll_mean_6m,
        STDDEV_SAMP(ipca) OVER (ORDER BY ref_date ROWS BETWEEN 6 PRECEDING AND 1 PRECEDING) AS ipca_roll_std_6m,
        AVG(ipca) OVER (ORDER BY ref_date ROWS BETWEEN 12 PRECEDING AND 1 PRECEDING) AS ipca_roll_mean_12m,
        STDDEV_SAMP(ipca) OVER (ORDER BY ref_date ROWS BETWEEN 12 PRECEDING AND 1 PRECEDING) AS ipca_roll_std_12m,

        -- IPCA acumulado 12 meses estritamente até t-1 (capitalização composta)
        (
            EXP(
                SUM(LN(1.0 + ipca / 100.0)) OVER (
                    ORDER BY ref_date ROWS BETWEEN 12 PRECEDING AND 1 PRECEDING
                )
            ) - 1.0
        ) * 100.0 AS ipca_acc_12m_lag_1,

        -- Médias móveis de 3 meses de covariáveis até t-1
        AVG(igpm) OVER (ORDER BY ref_date ROWS BETWEEN 3 PRECEDING AND 1 PRECEDING) AS igpm_roll_mean_3m,
        AVG(selic) OVER (ORDER BY ref_date ROWS BETWEEN 3 PRECEDING AND 1 PRECEDING) AS selic_roll_mean_3m,

        -- Sazonalidade cíclica do mês calendário (determinística, conhecida ex-ante)
        SIN(2.0 * PI() * EXTRACT(MONTH FROM ref_date) / 12.0) AS month_sin,
        COS(2.0 * PI() * EXTRACT(MONTH FROM ref_date) / 12.0) AS month_cos
    FROM extended_series
    WINDOW w AS (ORDER BY ref_date)
)
SELECT *
FROM features
WHERE ipca_lag_12 IS NOT NULL
ORDER BY ref_date;
