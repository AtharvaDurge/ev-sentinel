\set ON_ERROR_STOP on
BEGIN;
DO $$
BEGIN
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'ev_viewer') THEN
    CREATE ROLE ev_viewer LOGIN PASSWORD 'ev_local_viewer';
  END IF;
END
$$;
CREATE TABLE IF NOT EXISTS forecast_metrics (
  month text, scope text, model text, n integer, mae real, rmse real,
  busy_mae real, busy_n integer, over10 integer, over20 integer,
  under20 integer, cost real, coverage real, width real
);
CREATE TABLE IF NOT EXISTS fault_metrics (
  quarter text, scope text, method text, budget integer, n integer,
  alerts integer, faults integer, hits integer, false_alerts integer,
  missed integer, precision real, recall real, clean_hits integer,
  clean_faults integer, clean_alerts integer, ap real, cost_1 integer,
  cost_5 integer, cost_20 integer, priority_cost integer
);
CREATE TABLE IF NOT EXISTS charging_activity (
  month text, sessions integer, energy double precision, faults integer
);
TRUNCATE forecast_metrics, fault_metrics, charging_activity;
\copy forecast_metrics FROM '/research/forecast_metrics.csv' WITH (FORMAT csv, HEADER MATCH)
\copy fault_metrics FROM '/research/fault_metrics.csv' WITH (FORMAT csv, HEADER MATCH)
\copy charging_activity FROM '/core/daily.csv' WITH (FORMAT csv, HEADER MATCH)
GRANT USAGE ON SCHEMA public TO ev_viewer;
GRANT SELECT ON forecast_metrics, fault_metrics, charging_activity TO ev_viewer;
COMMIT;
