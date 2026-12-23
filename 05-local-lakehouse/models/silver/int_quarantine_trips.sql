-- Silver Quarantine: Explicitly captures dirty real-world NYC TLC rows
-- with a prioritized, mutually exclusive rejection_reason for auditability.
WITH classified AS (
    SELECT
        t.*,
        CASE
            WHEN t.pickup_datetime IS NULL OR t.dropoff_datetime IS NULL
                THEN 'missing_timestamp'
            WHEN t.pickup_datetime < TIMESTAMP '{{month_start}}'
                 OR t.pickup_datetime >= TIMESTAMP '{{month_end}}'
                THEN 'out_of_month_pickup'
            WHEN t.trip_duration_min IS NULL
                 OR t.trip_duration_min < 0.5
                 OR t.trip_duration_min > 360.0
                THEN 'invalid_trip_duration'
            WHEN t.fare_amount IS NULL OR t.fare_amount <= 0
                THEN 'non_positive_fare'
            WHEN t.trip_distance IS NULL OR t.trip_distance <= 0
                THEN 'non_positive_distance'
            WHEN t.total_amount IS NULL OR t.total_amount <= 0
                THEN 'non_positive_total'
            WHEN t.pickup_location_id IS NULL
                 OR t.dropoff_location_id IS NULL
                 OR pu.location_id IS NULL
                 OR dz.location_id IS NULL
                 OR pu.borough IN ('Unknown', 'N/A')
                 OR dz.borough IN ('Unknown', 'N/A')
                THEN 'unknown_or_null_zone'
            ELSE NULL
        END AS rejection_reason
    FROM stg_yellow_trips AS t
    LEFT JOIN stg_taxi_zones AS pu
        ON t.pickup_location_id = pu.location_id
    LEFT JOIN stg_taxi_zones AS dz
        ON t.dropoff_location_id = dz.location_id
)
SELECT
    trip_row_id,
    vendor_id,
    pickup_datetime,
    dropoff_datetime,
    pickup_location_id,
    dropoff_location_id,
    trip_distance,
    fare_amount,
    tip_amount,
    total_amount,
    trip_duration_min,
    rejection_reason,
    CURRENT_TIMESTAMP AS _quarantined_at
FROM classified
WHERE rejection_reason IS NOT NULL
