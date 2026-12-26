-- name: fct_row_count_floor
-- description: the clean fact table still holds most of the load
SELECT 1 WHERE (SELECT count(*) FROM main.fct_trips) < 200
