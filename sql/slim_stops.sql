-- One clean row per train stop: planned times, delays in minutes, cancellations.
-- Replacement buses are dropped, and each stop id is kept once.
COPY (
  SELECT
    eva,
    any_value(station_name)                                          AS station,
    any_value(CASE
      WHEN train_type IN ('ICE','IC','EC','ECE','RJ','RJX','TGV','EST','THA','NJ','EN','ES','FLX','WB','ICD','ECD','D') THEN 'long'
      WHEN train_type = 'S' THEN 'sbahn'
      ELSE 'regional' END)                                           AS cat,
    any_value(upper(replace(coalesce(line_number, ''), ' ', '')))    AS line,
    any_value(train_line_ride_id)                                    AS ride,
    any_value(arrival_planned_time)::TIMESTAMP                       AS arr_plan,
    date_diff('minute', any_value(arrival_planned_time), any_value(arrival_change_time))     AS arr_delay,
    bool_or(arrival_is_canceled)                                     AS arr_cancelled,
    any_value(departure_planned_time)::TIMESTAMP                     AS dep_plan,
    date_diff('minute', any_value(departure_planned_time), any_value(departure_change_time)) AS dep_delay,
    bool_or(departure_is_canceled)                                   AS dep_cancelled
  FROM read_parquet('{src}')
  WHERE train_type NOT IN ('Bus', 'SEV') AND train_type IS NOT NULL
  GROUP BY id, eva
) TO '{dst}' (FORMAT parquet);
