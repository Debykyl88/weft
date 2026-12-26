-- description: one row per loaded trip, typed, with the derived fields the marts need
SELECT
    row_number() OVER (
        ORDER BY tpep_pickup_datetime, tpep_dropoff_datetime,
                 pulocationid, dolocationid, total_amount
    ) AS trip_id,
    vendorid                                AS vendor_id,
    tpep_pickup_datetime                    AS pickup_at,
    tpep_dropoff_datetime                   AS dropoff_at,
    CAST(tpep_pickup_datetime AS DATE)      AS pickup_date,
    date_part('hour', tpep_pickup_datetime) AS pickup_hour,
    passenger_count,
    trip_distance,
    pulocationid                            AS pickup_location_id,
    dolocationid                            AS dropoff_location_id,
    payment_type,
    fare_amount,
    tip_amount,
    tolls_amount,
    total_amount,
    date_diff('second', tpep_pickup_datetime, tpep_dropoff_datetime) / 60.0 AS duration_minutes
FROM raw.trips
