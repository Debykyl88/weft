-- name: fct_durations_in_range
-- description: every fact row lasts between zero and six hours
SELECT trip_id, duration_minutes FROM main.fct_trips
WHERE duration_minutes <= 0 OR duration_minutes > 360
