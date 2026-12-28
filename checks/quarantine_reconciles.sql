-- name: quarantine_reconciles
-- description: every staged trip is in the fact table or in quarantine, never both and never neither
WITH membership AS (
    SELECT trip_id, 'staged' AS source FROM main.stg_trips
    UNION ALL
    SELECT trip_id, 'clean' FROM main.fct_trips
    UNION ALL
    SELECT trip_id, 'quarantined' FROM main.trips_quarantine
)
SELECT
    trip_id,
    count(*) FILTER (WHERE source = 'staged') AS staged,
    count(*) FILTER (WHERE source = 'clean') AS clean,
    count(*) FILTER (WHERE source = 'quarantined') AS quarantined
FROM membership
GROUP BY trip_id
HAVING trip_id IS NULL OR staged <> 1 OR clean + quarantined <> 1
ORDER BY trip_id
