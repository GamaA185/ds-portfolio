-- Gold Mart: Hourly Demand & Revenue by Pickup Borough and Weekday/Weekend.
SELECT
    pickup_borough,
    is_weekend,
    pickup_hour,
    COUNT(*) AS trip_count,
    ROUND(SUM(total_amount), 2) AS total_revenue,
    ROUND(AVG(fare_amount), 2) AS avg_fare,
    ROUND(AVG(tip_pct), 4) AS avg_tip_pct,
    ROUND(AVG(trip_duration_min), 2) AS avg_duration_min,
    ROUND(QUANTILE_CONT(trip_duration_min, 0.90), 2) AS p90_duration_min
FROM int_valid_trips
GROUP BY pickup_borough, is_weekend, pickup_hour
ORDER BY pickup_borough, is_weekend, pickup_hour
