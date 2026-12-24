-- Real connections from a month the model has not seen: a train arrives, another one is
-- planned to leave the same station 3 to 45 minutes later. Did a passenger make it?
WITH a AS (
  SELECT * FROM read_parquet('{src}')
  WHERE arr_plan IS NOT NULL AND hash(ride, eva, 7) % {every} = 0
), d AS (
  SELECT * FROM read_parquet('{src}') WHERE dep_plan IS NOT NULL
)
SELECT a.eva, a.station, a.cat AS cat_in, a.line AS line_in, d.cat AS cat_out, d.line AS line_out, a.arr_plan,
       date_diff('minute', a.arr_plan, d.dep_plan) AS buffer,
       (a.arr_cancelled OR d.dep_cancelled
        OR coalesce(a.arr_delay, 0) + {need} > date_diff('minute', a.arr_plan, d.dep_plan) + coalesce(d.dep_delay, 0)
       ) AS missed
FROM a JOIN d ON a.eva = d.eva
  AND d.dep_plan BETWEEN a.arr_plan + INTERVAL 3 MINUTE AND a.arr_plan + INTERVAL 45 MINUTE
  AND a.ride <> d.ride AND (a.line <> d.line OR a.line = '')
  AND NOT (a.cat = 'sbahn' AND d.cat = 'sbahn')
