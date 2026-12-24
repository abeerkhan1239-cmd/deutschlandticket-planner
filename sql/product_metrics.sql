-- Product metrics from the app's own event log (one row per search).
-- A search counts as converted when the traveller presses "Choose this route".
WITH s AS (
  SELECT search_id,
         max(CASE WHEN kind = 'search'  THEN 1 ELSE 0 END)  AS searched,
         max(CASE WHEN kind = 'choose'  THEN 1 ELSE 0 END)  AS chose,
         max(CASE WHEN kind = 'choose'  THEN is_best END)   AS took_recommendation,
         max(CASE WHEN kind = 'choose'  THEN minutes_saved END) AS minutes_saved,
         max(CASE WHEN kind = 'choose'  THEN euros_saved END)   AS euros_saved
  FROM events GROUP BY search_id
)
SELECT count(*)                                                   AS searches,
       sum(chose)                                                 AS selections,
       round(1.0 * sum(chose) / count(*), 3)                      AS search_to_selection,
       round(avg(took_recommendation), 3)                         AS recommendation_acceptance,
       round(avg(minutes_saved), 1)                               AS avg_minutes_saved_vs_regional_only,
       round(avg(euros_saved), 2)                                 AS avg_euros_saved_vs_fastest
FROM s WHERE searched = 1
