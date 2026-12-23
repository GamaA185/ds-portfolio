-- Silver Valid Trips: Clean, enriched trips joined with NYC pickup & dropoff zones.
-- Uses ANTI JOIN against int_quarantine_trips on trip_row_id to guarantee exact
-- Bronze = Silver Valid + Silver Quarantine row conservation.
SELECT
    t.trip_row_id,
    t.vendor_id,
    t.pickup_datetime,
    t.dropoff_datetime,
    CAST(t.pickup_datetime AS DATE) AS pickup_date,
    CAST(EXTRACT(HOUR FROM t.pickup_datetime) AS INTEGER) AS pickup_hour,
    EXTRACT(ISODOW FROM t.pickup_datetime) IN (6, 7) AS is_weekend,
    t.passenger_count,
    t.trip_distance,
    t.trip_duration_min,
    t.trip_distance / (t.trip_duration_min / 60.0) AS avg_speed_mph,
    t.pickup_location_id,
    pu.borough AS pickup_borough,
    pu.zone AS pickup_zone,
    t.dropoff_location_id,
    dz.borough AS dropoff_borough,
    dz.zone AS dropoff_zone,
    t.payment_type,
    t.fare_amount,
    COALESCE(t.tip_amount, 0.0) AS tip_amount,
    GREATEST(COALESCE(t.tip_amount, 0.0), 0.0) / t.fare_amount AS tip_pct,
    t.tolls_amount,
    t.total_amount,
    COALESCE(t.airport_fee, 0.0) AS airport_fee,
    (
        COALESCE(t.airport_fee, 0.0) > 0
        OR pu.zone IN ('JFK Airport', 'LaGuardia Airport', 'Newark Airport')
        OR dz.zone IN ('JFK Airport', 'LaGuardia Airport', 'Newark Airport')
    ) AS is_airport_trip
FROM stg_yellow_trips AS t
INNER JOIN stg_taxi_zones AS pu
    ON t.pickup_location_id = pu.location_id
INNER JOIN stg_taxi_zones AS dz
    ON t.dropoff_location_id = dz.location_id
ANTI JOIN int_quarantine_trips AS q
    ON t.trip_row_id = q.trip_row_id
