-- name: fct_no_negative_totals
-- description: no trip in the fact table has a negative total
SELECT trip_id, total_amount FROM main.fct_trips WHERE total_amount < 0
