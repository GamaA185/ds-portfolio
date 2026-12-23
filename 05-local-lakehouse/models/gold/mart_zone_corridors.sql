-- Gold Mart: Origin-Destination Zone Corridors ranked by trip volume.
SELECT
    pickup_borough,
    pickup_zone,
    dropoff_borough,
    dropoff_zone,
    COUNT(*) AS trip_count,
    ROUND(SUM(total_amount), 2) AS total_revenue,
    ROUND(AVG(fare_amount), 2) AS avg_fare,
    ROUND(AVG(avg_speed_mph), 2) AS avg_speed_mph,
    ROUND(AVG(trip_duration_min), 2) AS avg_duration_min,
    ROUND(AVG(trip_distance), 2) AS avg_distance_miles,
    BOOL_OR(is_airport_trip) AS is_airport_corridor
FROM int_valid_trips
GROUP BY pickup_borough, pickup_zone, dropoff_borough, dropoff_zone
ORDER BY trip_count DESC
