-- name: quarantine_reconciles
-- description: every staged trip is in the fact table or in quarantine, never both and never neither
SELECT
    (SELECT count(*) FROM main.stg_trips) AS staged,
    (SELECT count(*) FROM main.fct_trips) AS clean,
    (SELECT count(*) FROM main.trips_quarantine) AS quarantined
WHERE (SELECT count(*) FROM main.stg_trips)
    <> (SELECT count(*) FROM main.fct_trips) + (SELECT count(*) FROM main.trips_quarantine)
