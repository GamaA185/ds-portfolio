-- Limpeza inicial dos dados brutos do IBM Telco Customer Churn.
-- Trata o caso real de 11 registros com tenure = 0 e TotalCharges em branco (" ").
CREATE OR REPLACE TABLE clean_customers AS
SELECT
    TRIM(customerID) AS customer_id,
    TRIM(gender) AS gender,
    CAST(SeniorCitizen AS INTEGER) AS senior_citizen,
    TRIM(Partner) AS partner,
    TRIM(Dependents) AS dependents,
    CAST(tenure AS INTEGER) AS tenure,
    TRIM(PhoneService) AS phone_service,
    TRIM(MultipleLines) AS multiple_lines,
    TRIM(InternetService) AS internet_service,
    TRIM(OnlineSecurity) AS online_security,
    TRIM(OnlineBackup) AS online_backup,
    TRIM(DeviceProtection) AS device_protection,
    TRIM(TechSupport) AS tech_support,
    TRIM(StreamingTV) AS streaming_tv,
    TRIM(StreamingMovies) AS streaming_movies,
    TRIM(Contract) AS contract,
    TRIM(PaperlessBilling) AS paperless_billing,
    TRIM(PaymentMethod) AS payment_method,
    CAST(MonthlyCharges AS DOUBLE) AS monthly_charges,
    COALESCE(TRY_CAST(NULLIF(TRIM(TotalCharges), '') AS DOUBLE), 0.0) AS total_charges,
    CASE WHEN TRIM(Churn) = 'Yes' THEN 1 ELSE 0 END AS churn
FROM read_csv_auto('{{RAW_CSV_PATH}}', header = true, all_varchar = true);
