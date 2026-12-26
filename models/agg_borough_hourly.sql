-- depends: fct_trips
-- description: trips, revenue and averages per pickup borough per hour of day
SELECT
    pickup_borough,
    pickup_hour,
    count(*)                        AS trips,
    round(sum(total_amount), 2)     AS revenue,
    round(avg(total_amount), 2)     AS avg_total,
    round(avg(trip_distance), 2)    AS avg_distance,
    round(avg(duration_minutes), 1) AS avg_minutes
FROM main.fct_trips
GROUP BY pickup_borough, pickup_hour
ORDER BY pickup_borough, pickup_hour
