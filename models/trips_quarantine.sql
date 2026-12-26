-- depends: stg_trips
-- description: trips that break a quality rule, each with the rule it broke
SELECT
    trip_id,
    pickup_at,
    dropoff_at,
    pickup_location_id,
    dropoff_location_id,
    total_amount,
    duration_minutes,
    CASE
        WHEN total_amount < 0       THEN 'negative_total'
        WHEN duration_minutes <= 0  THEN 'non_positive_duration'
        WHEN duration_minutes > 360 THEN 'duration_over_six_hours'
        ELSE 'unknown'
    END AS reason
FROM main.stg_trips
WHERE total_amount < 0
   OR duration_minutes <= 0
   OR duration_minutes > 360
