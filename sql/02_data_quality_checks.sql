-- Each row: (check_name, failing_rows, severity). severity 'error' blocks the refresh, 'warn' is reported.
SELECT 'event_id unique in fact_event' AS check_name,
       COUNT(*) - COUNT(DISTINCT event_id) AS failing_rows, 'error' AS severity FROM fact_event
UNION ALL SELECT 'aircraft rows conserved (staging = fact_aircraft)',
       (SELECT COUNT(*) FROM stg_aircraft_events) - (SELECT COUNT(*) FROM fact_aircraft), 'error'
UNION ALL SELECT 'every event has a date in dim_date',
       (SELECT COUNT(*) FROM fact_event f LEFT JOIN dim_date d ON d.date_key = f.date_key WHERE d.date_key IS NULL), 'error'
UNION ALL SELECT 'no negative injury counts',
       (SELECT COUNT(*) FROM fact_event WHERE fatal_injuries < 0 OR serious_injuries < 0 OR minor_injuries < 0), 'error'
UNION ALL SELECT 'event-level injuries consistent across aircraft rows',
       (SELECT COUNT(*) FROM (SELECT event_id FROM stg_aircraft_events GROUP BY event_id
                               HAVING COUNT(DISTINCT COALESCE(fatal_injuries, -1)) > 1)), 'warn'
UNION ALL SELECT 'event date not in the future',
       (SELECT COUNT(*) FROM fact_event f JOIN dim_date d USING (date_key) WHERE d.date > date('now')), 'warn'
UNION ALL SELECT 'severity text says Fatal but fatal count is 0',
       (SELECT COUNT(*) FROM fact_aircraft a JOIN fact_event e USING (event_key)
         WHERE a.injury_severity_class = 'Fatal' AND e.fatal_injuries = 0), 'warn'
UNION ALL SELECT 'accident_number unique',
       (SELECT COUNT(*) - COUNT(DISTINCT accident_number) FROM fact_aircraft), 'warn';
