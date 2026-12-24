-- How much buffer does a Deutschlandticket traveller need before an ICE/IC?
-- Every regional or S-Bahn arrival in the month with a long-distance departure 4 to 60 minutes later.
WITH a AS (
  SELECT * FROM read_parquet('{src}') WHERE arr_plan IS NOT NULL AND cat IN ('regional', 'sbahn') AND NOT arr_cancelled
), d AS (
  SELECT * FROM read_parquet('{src}') WHERE dep_plan IS NOT NULL AND cat = 'long' AND NOT dep_cancelled
)
SELECT date_diff('minute', a.arr_plan, d.dep_plan) AS buffer,
       a.cat,
       count(*) AS connections,
       avg((coalesce(a.arr_delay, 0) + 5 > date_diff('minute', a.arr_plan, d.dep_plan) + coalesce(d.dep_delay, 0))::INT) AS missed
FROM a JOIN d ON a.eva = d.eva
  AND d.dep_plan BETWEEN a.arr_plan + INTERVAL 4 MINUTE AND a.arr_plan + INTERVAL 60 MINUTE
GROUP BY ALL ORDER BY 1, 2
