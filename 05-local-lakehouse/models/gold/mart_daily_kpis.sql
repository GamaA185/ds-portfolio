-- Gold Mart: Daily KPIs with 7-day rolling baseline and z-score anomaly detection.
WITH daily AS (
    SELECT
        pickup_date,
        COUNT(*) AS trip_count,
        SUM(total_amount) AS total_revenue,
        AVG(fare_amount) AS avg_fare,
        AVG(tip_pct) AS avg_tip_pct,
        AVG(trip_duration_min) AS avg_duration_min,
        AVG(CASE WHEN is_airport_trip THEN 1.0 ELSE 0.0 END) AS airport_trip_share
    FROM int_valid_trips
    GROUP BY pickup_date
),
with_rolling AS (
    SELECT
        pickup_date,
        trip_count,
        total_revenue,
        avg_fare,
        avg_tip_pct,
        avg_duration_min,
        airport_trip_share,
        AVG(trip_count) OVER (
            ORDER BY pickup_date
            ROWS BETWEEN 7 PRECEDING AND 1 PRECEDING
        ) AS rolling_7d_trips_avg,
        AVG(total_revenue) OVER (
            ORDER BY pickup_date
            ROWS BETWEEN 7 PRECEDING AND 1 PRECEDING
        ) AS rolling_7d_revenue_avg,
        STDDEV_SAMP(total_revenue) OVER (
            ORDER BY pickup_date
            ROWS BETWEEN 7 PRECEDING AND 1 PRECEDING
        ) AS rolling_7d_revenue_std
    FROM daily
)
SELECT
    pickup_date,
    trip_count,
    ROUND(total_revenue, 2) AS total_revenue,
    ROUND(avg_fare, 2) AS avg_fare,
    ROUND(avg_tip_pct, 4) AS avg_tip_pct,
    ROUND(avg_duration_min, 2) AS avg_duration_min,
    ROUND(airport_trip_share, 4) AS airport_trip_share,
    ROUND(COALESCE(rolling_7d_trips_avg, trip_count), 2) AS rolling_7d_trips_avg,
    ROUND(COALESCE(rolling_7d_revenue_avg, total_revenue), 2) AS rolling_7d_revenue_avg,
    ROUND(
        CASE
            WHEN rolling_7d_revenue_std IS NOT NULL AND rolling_7d_revenue_std > 0
            THEN (total_revenue - rolling_7d_revenue_avg) / rolling_7d_revenue_std
            ELSE 0.0
        END,
        3
    ) AS revenue_zscore,
    CASE
        WHEN rolling_7d_revenue_std IS NOT NULL
             AND rolling_7d_revenue_std > 0
             AND ABS((total_revenue - rolling_7d_revenue_avg) / rolling_7d_revenue_std) >= 2.0
        THEN TRUE
        ELSE FALSE
    END AS is_anomaly
FROM with_rolling
ORDER BY pickup_date
