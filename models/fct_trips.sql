-- depends: stg_trips, dim_zones, trips_quarantine
-- description: the trips that passed the quality rules, with both ends' zones
SELECT
    t.trip_id,
    t.vendor_id,
    t.pickup_at,
    t.dropoff_at,
    t.pickup_date,
    t.pickup_hour,
    t.passenger_count,
    t.trip_distance,
    t.payment_type,
    t.fare_amount,
    t.tip_amount,
    t.tolls_amount,
    t.total_amount,
    t.duration_minutes,
    t.pickup_location_id,
    pu.borough  AS pickup_borough,
    pu.zone     AS pickup_zone,
    t.dropoff_location_id,
    dz.borough  AS dropoff_borough,
    dz.zone     AS dropoff_zone
FROM main.stg_trips AS t
LEFT JOIN main.dim_zones AS pu ON pu.location_id = t.pickup_location_id
LEFT JOIN main.dim_zones AS dz ON dz.location_id = t.dropoff_location_id
WHERE t.trip_id NOT IN (SELECT trip_id FROM main.trips_quarantine)
