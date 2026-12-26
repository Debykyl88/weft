-- name: fct_pickup_zone_known
-- description: every fact row resolves to a known pickup zone
SELECT trip_id, pickup_location_id FROM main.fct_trips WHERE pickup_borough IS NULL
