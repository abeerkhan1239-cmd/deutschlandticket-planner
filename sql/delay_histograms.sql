-- How often is a train n minutes late? Counted separately for arrivals and departures.
-- Delays are clipped to -5 .. 90 minutes; cancelled stops go in bin 999.
WITH events AS (
  SELECT 'arr' AS side, eva, cat, line, arr_plan AS plan, arr_delay AS delay, arr_cancelled AS cancelled
  FROM read_parquet('{src}') WHERE arr_plan IS NOT NULL
  UNION ALL
  SELECT 'dep', eva, cat, line, dep_plan, dep_delay, dep_cancelled
  FROM read_parquet('{src}') WHERE dep_plan IS NOT NULL
)
SELECT side, {keys},
       CASE WHEN cancelled THEN 999 ELSE greatest(-5, least(90, coalesce(delay, 0))) END AS bin,
       count(*) AS n
FROM events
GROUP BY ALL
