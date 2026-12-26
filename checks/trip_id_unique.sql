-- name: trip_id_unique
-- description: trip_id is unique in the staging model
SELECT trip_id, count(*) AS n FROM main.stg_trips GROUP BY trip_id HAVING count(*) > 1
