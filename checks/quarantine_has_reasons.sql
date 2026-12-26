-- name: quarantine_has_reasons
-- description: every quarantined trip carries the rule it broke
SELECT trip_id FROM main.trips_quarantine WHERE reason IS NULL OR reason = 'unknown'
