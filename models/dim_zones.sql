-- description: the taxi zone lookup, one row per location id
SELECT
    locationid   AS location_id,
    borough,
    zone,
    service_zone
FROM raw.zones
