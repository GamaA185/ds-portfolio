-- Bronze Staging: NYC Taxi Zone Lookup
-- Explicit types, trimmed strings, and ingestion audit timestamp.
SELECT
    CAST(LocationID AS INTEGER) AS location_id,
    COALESCE(NULLIF(TRIM(CAST(Borough AS VARCHAR)), ''), 'Unknown') AS borough,
    COALESCE(NULLIF(TRIM(CAST(Zone AS VARCHAR)), ''), 'Unknown') AS zone,
    COALESCE(NULLIF(TRIM(CAST(service_zone AS VARCHAR)), ''), 'N/A') AS service_zone,
    CURRENT_TIMESTAMP AS _ingested_at
FROM raw_taxi_zones
WHERE LocationID IS NOT NULL
