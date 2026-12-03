-- =====================================================================
-- 01_star_schema.sql — builds the dimensional model from stg_aircraft_events
-- (the conformed staging table written by etl/extract.py; logical column names only).
-- Placeholders {{...}} are filled from config/settings.json by etl/build_warehouse.py.
--
-- Grain note: the source has ONE ROW PER AIRCRAFT, but injury totals are recorded per EVENT and
-- repeated on every aircraft row of a multi-aircraft collision. Summing them per row double-counts.
-- => two facts: fact_event (one row per event, injuries) and fact_aircraft (one row per aircraft).
-- =====================================================================

-- ---------- dim_date: bounds derived from the data, not hard-coded ----------
DROP TABLE IF EXISTS dim_date;
CREATE TABLE dim_date AS
WITH RECURSIVE bounds AS (
    SELECT date(MIN(event_date), 'start of year') AS d0,
           date(MAX(event_date), 'start of year', '+1 year', '-1 day') AS d1
    FROM stg_aircraft_events
),
d(dt) AS (
    SELECT d0 FROM bounds
    UNION ALL
    SELECT date(dt, '+1 day') FROM d, bounds WHERE dt < bounds.d1
)
SELECT CAST(strftime('%Y%m%d', dt) AS INTEGER)               AS date_key,
       dt                                                    AS date,
       CAST(strftime('%Y', dt) AS INTEGER)                   AS year,
       (CAST(strftime('%Y', dt) AS INTEGER) / 10) * 10       AS decade,
       CAST(strftime('%m', dt) AS INTEGER)                   AS month_no,
       substr('JanFebMarAprMayJunJulAugSepOctNovDec', 3 * CAST(strftime('%m', dt) AS INTEGER) - 2, 3) AS month_name,
       'Q' || ((CAST(strftime('%m', dt) AS INTEGER) + 2) / 3) AS quarter,
       CASE WHEN CAST(strftime('%m', dt) AS INTEGER) IN (12, 1, 2) THEN 'Winter'
            WHEN CAST(strftime('%m', dt) AS INTEGER) IN (3, 4, 5)  THEN 'Spring'
            WHEN CAST(strftime('%m', dt) AS INTEGER) IN (6, 7, 8)  THEN 'Summer'
            ELSE 'Autumn' END                                AS season,   -- northern-hemisphere seasons
       CAST(strftime('%w', dt) AS INTEGER)                   AS weekday_no,
       substr('SunMonTueWedThuFriSat', 3 * CAST(strftime('%w', dt) AS INTEGER) + 1, 3) AS weekday_name
FROM d;

-- ---------- dim_location ----------
DROP TABLE IF EXISTS dim_location;
CREATE TABLE dim_location AS
WITH loc AS (
    SELECT DISTINCT
           COALESCE(country, 'Unknown') AS country,
           CASE WHEN country = '{{home_country}}' AND location LIKE '%, __'
                THEN UPPER(substr(location, -2)) ELSE 'N/A' END AS state_code,
           COALESCE(location, 'Unknown') AS location
    FROM stg_aircraft_events
)
SELECT ROW_NUMBER() OVER (ORDER BY country, state_code, location) AS location_key,
       country, state_code, location,
       CASE WHEN country = '{{home_country}}' THEN 'Domestic' ELSE 'International' END AS domestic_flag
FROM loc;

-- ---------- dim_aircraft (make/model/type attributes — a "junk + descriptive" dimension) ----------
DROP TABLE IF EXISTS dim_aircraft;
CREATE TABLE dim_aircraft AS
WITH a AS (
    SELECT DISTINCT
           COALESCE(make, 'Unknown')              AS make,
           COALESCE(model, 'Unknown')             AS model,
           COALESCE(aircraft_category, 'Not reported') AS aircraft_category,
           COALESCE(engine_type, 'Not reported')  AS engine_type,
           COALESCE(CAST(number_of_engines AS INTEGER), -1) AS number_of_engines,
           COALESCE(amateur_built, 'Not reported') AS build_type
    FROM stg_aircraft_events
)
SELECT ROW_NUMBER() OVER (ORDER BY make, model, aircraft_category, engine_type, number_of_engines, build_type) AS aircraft_key,
       a.*,
       CASE WHEN number_of_engines = -1 THEN 'Not reported'
            WHEN number_of_engines >= 3 THEN '3+' ELSE CAST(number_of_engines AS TEXT) END AS engines_band
FROM a;

-- ---------- dim_flight_context (operational circumstances) ----------
DROP TABLE IF EXISTS dim_flight_context;
CREATE TABLE dim_flight_context AS
WITH c AS (
    SELECT DISTINCT
           COALESCE(phase_of_flight, 'Not reported')   AS phase_of_flight,
           COALESCE(purpose_of_flight, 'Not reported') AS purpose_of_flight,
           COALESCE(weather_condition, 'Not reported') AS weather_condition,
           COALESCE(far_description, 'Not reported')   AS far_description,
           COALESCE(schedule, 'Not reported')          AS schedule
    FROM stg_aircraft_events
)
SELECT ROW_NUMBER() OVER (ORDER BY phase_of_flight, purpose_of_flight, weather_condition, far_description, schedule) AS context_key,
       c.*,
       CASE WHEN far_description LIKE 'Part 121%' OR far_description LIKE 'Part 135%' OR far_description LIKE 'Part 129%'
                 OR far_description LIKE '%Commercial%' OR schedule = 'Scheduled'
            THEN 'Commercial' ELSE 'General / other' END AS operation_class
FROM c;

-- ---------- fact_event (grain: one occurrence) ----------
DROP TABLE IF EXISTS fact_event;
CREATE TABLE fact_event AS
WITH e AS (
    SELECT event_id,
           MIN(investigation_type)      AS investigation_type,
           MIN(event_date)              AS event_date,
           MIN(country)                 AS country,
           MIN(location)                AS location,
           MIN(CAST(latitude AS REAL))  AS latitude,
           MIN(CAST(longitude AS REAL)) AS longitude,
           MIN(weather_condition)       AS weather_condition,
           -- event-level totals are repeated per aircraft row: take MAX, never SUM
           MAX(fatal_injuries)          AS fatal_injuries,
           MAX(serious_injuries)        AS serious_injuries,
           MAX(minor_injuries)          AS minor_injuries,
           MAX(uninjured)               AS uninjured,
           COUNT(*)                     AS aircraft_involved,
           MAX(publication_date)        AS publication_date
    FROM stg_aircraft_events
    GROUP BY event_id
)
SELECT ROW_NUMBER() OVER (ORDER BY e.event_date, e.event_id) AS event_key,
       e.event_id,
       CAST(strftime('%Y%m%d', e.event_date) AS INTEGER) AS date_key,
       l.location_key,
       e.investigation_type,
       COALESCE(e.weather_condition, 'Not reported') AS weather_condition,
       e.latitude, e.longitude,
       COALESCE(e.fatal_injuries, 0)   AS fatal_injuries,
       COALESCE(e.serious_injuries, 0) AS serious_injuries,
       COALESCE(e.minor_injuries, 0)   AS minor_injuries,
       COALESCE(e.uninjured, 0)        AS uninjured,
       CASE WHEN e.fatal_injuries IS NULL AND e.serious_injuries IS NULL AND e.minor_injuries IS NULL THEN 1 ELSE 0 END
                                       AS injuries_not_reported,
       e.aircraft_involved,
       CASE WHEN COALESCE(e.fatal_injuries, 0) > 0 THEN 1 ELSE 0 END AS is_fatal,
       CASE WHEN COALESCE(e.fatal_injuries, 0) > 0 THEN 'Fatal'
            WHEN COALESCE(e.serious_injuries, 0) > 0 THEN 'Serious'
            WHEN COALESCE(e.minor_injuries, 0) > 0 THEN 'Minor'
            ELSE 'None' END                                   AS highest_injury,
       CASE WHEN e.publication_date IS NOT NULL
            THEN CAST(julianday(e.publication_date) - julianday(e.event_date) AS INTEGER) END AS days_to_publication
FROM e
JOIN dim_location l
  ON l.country  = COALESCE(e.country, 'Unknown')
 AND l.location = COALESCE(e.location, 'Unknown')
 AND l.state_code = CASE WHEN e.country = '{{home_country}}' AND e.location LIKE '%, __'
                         THEN UPPER(substr(e.location, -2)) ELSE 'N/A' END;

-- ---------- fact_aircraft (grain: one aircraft involved in an event) ----------
DROP TABLE IF EXISTS fact_aircraft;
CREATE TABLE fact_aircraft AS
SELECT s.accident_number,
       f.event_key,
       f.date_key,
       a.aircraft_key,
       c.context_key,
       COALESCE(s.aircraft_damage, 'Not reported') AS aircraft_damage,
       CASE WHEN s.aircraft_damage = 'Destroyed' THEN 1 ELSE 0 END AS is_destroyed,
       CASE WHEN s.injury_severity LIKE 'Fatal%' THEN 'Fatal'
            WHEN s.injury_severity IS NULL THEN 'Not reported'
            ELSE s.injury_severity END                AS injury_severity_class,
       s.registration,
       s.air_carrier
FROM stg_aircraft_events s
JOIN fact_event f ON f.event_id = s.event_id
JOIN dim_aircraft a
  ON a.make = COALESCE(s.make, 'Unknown') AND a.model = COALESCE(s.model, 'Unknown')
 AND a.aircraft_category = COALESCE(s.aircraft_category, 'Not reported')
 AND a.engine_type = COALESCE(s.engine_type, 'Not reported')
 AND a.number_of_engines = COALESCE(CAST(s.number_of_engines AS INTEGER), -1)
 AND a.build_type = COALESCE(s.amateur_built, 'Not reported')
JOIN dim_flight_context c
  ON c.phase_of_flight = COALESCE(s.phase_of_flight, 'Not reported')
 AND c.purpose_of_flight = COALESCE(s.purpose_of_flight, 'Not reported')
 AND c.weather_condition = COALESCE(s.weather_condition, 'Not reported')
 AND c.far_description = COALESCE(s.far_description, 'Not reported')
 AND c.schedule = COALESCE(s.schedule, 'Not reported');
