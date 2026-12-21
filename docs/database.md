# MySQL analytics and export layer

EV Sentinel now has an optional relational data pipeline in addition to the existing offline replay. The database is MySQL 8.0 (tested using a separate local MySQL 8.0.46 instance). It does not connect to live chargers or change the original trained models. The app can still be opened without Python or MySQL.

## Pipeline

```mermaid
flowchart LR
  A[UrbanEV ZIP] --> B[MySQL raw observations and weather]
  B --> C[SQL training archive export]
  C --> D[Existing Python ML pipeline]
  D --> E[Frozen forecast exports]
  E --> F[MySQL predictions and evaluation]
  F --> G[SQL-backed offline JavaScript compiler]
  G --> H[EV Sentinel website]
```

The raw-source path is optional. The frozen replay path needs no original ZIP. Both preserve the original data values; no model is retrained by the SQL setup.

## Windows setup

1. Start your existing MySQL Server 8 service. MySQL Workbench is useful but not required by the Python importer.
2. Open the repository folder. From CMD run `tools\scripts\Setup_MySQL.cmd`. To import the full six-month source as well, add `--archive "C:\path\UrbanEV-authors-processed-data.zip"`.
3. Enter your existing MySQL user's password when prompted. Nothing is saved to the repository. The user must be able to create the dedicated `ev_sentinel` database, tables and views; for routine read-only analysis, use a separate read-only account if available. Host/user/port can be set explicitly, e.g. `--user your_user --host 127.0.0.1 --port 3306`. The setup doesn't change existing MySQL user accounts or global configuration.
4. The script imports 275 zones, 181 daily calendar records, 792,000 replay observations and 1,584,000 horizon-specific forecasts, validates every frozen forecast field, then regenerates offline JavaScript directly from SQL. Optional raw import adds 1,194,600 zone-hour rows and 4,344 weather-hour rows. Allow several minutes, depending on server performance.
5. Open MySQL Workbench, connect to your server, refresh **Schemas**, choose `ev_sentinel`, and open `analytics/database/analysis.sql`. Execute individual queries or the complete script.
6. Double-click `index.html` as usual to inspect the replay. The website itself requires no database connection.

The setup uses `mysql-connector-python`. Install manually with `python -m pip install -r analytics/database/requirements.txt` if desired. To run the individual steps:

```cmd
python analytics/database/manage.py import --archive "C:\path\UrbanEV-authors-processed-data.zip"
python analytics/database/manage.py verify
python analytics/database/manage.py export
python analytics/database/manage.py report
```

`import` creates/updates only the named project schema and commits only after verification; `verify` compares every forecast field with the source files; `export` verifies before compiling and passes SQL-reconstructed daily shards to the existing compiler. `report` compares original saved full-precision research metrics with SQL-computed error from the rounded replay data. Each command prompts for the password (unless an environment variable is supplied by the user). No secrets are committed. If the server isn't running, start it in Services or from the installed MySQL tools; do not reinstall or change passwords solely to run EV Sentinel.

## Schema

| Table | Grain and purpose |
| --- | --- |
| `zones` | One row per original UrbanEV zone; immutable ID and display order |
| `calendar_days` | One row per observed date, flags and network totals |
| `replay_observations` | One actual occupancy value per replay target hour and zone |
| `predictions` | One forecast per horizon, target hour and zone, with interval, flags and adaptive experiment |
| `replay_shards` | Per-day/horizon metadata and canonical content digest |
| `model_metrics` | Full-precision pooled research results |
| `factor_scorecard` | Original factor ablation results |
| `interval_coverage` | Original measured coverage summaries |
| `raw_observations` | Optional source archive charging and price records |
| `weather_hourly` | Optional original hourly weather records |
| `import_metadata` | Import provenance and source hash |

Foreign keys connect forecasts to observations and zones. Indexes support time/horizon and zone-history queries. Replay occupancy fields are stored in integer **basis points** (0–10,000), exactly as exported; views convert them to occupancy fractions and percentage-point errors. `flags` is the original bit mask. `v_replay`, `v_hourly_network`, `v_clean_model_metrics` and `v_raw_features` expose joins, group aggregations and lagged features using SQL window functions. The raw feature view is exploratory: current occupancy and current price fields are observed source values, not automatically forecast-time inputs. Quality flags remain retrospective where documented; never interpret realised target-hour weather or actual occupancy as known at issue time.

## SQL-backed model inputs (optional, not a retrain)

After importing with the original archive, reconstruct the source numeric CSVs from SQL:

```cmd
python analytics/database/manage.py export-training --archive "C:\path\UrbanEV-authors-processed-data.zip" --output data/raw/UrbanEV-from-mysql.zip
```

The original ZIP supplies static station/POI/geospatial files; the SQL rows supply the six numeric matrices and hourly weather. The exporter checks every CSV token against the original before publication. Existing research scripts can then use `--archive data/raw/UrbanEV-from-mysql.zip`. This is optional and should be run in a separate experiment copy if retraining is desired; the SQL setup does not retrain or change any results. Raw archives, local credentials and temporary database files should remain outside Git.

## Example queries

```sql
SELECT zone_id, predicted_occupancy, estimated_free_ports
FROM ev_sentinel.v_replay
WHERE horizon = 1 AND target_at = '2022-11-05 08:00:00'
ORDER BY predicted_occupancy LIMIT 5;

SELECT horizon, model, mae_pp, rmse_pp
FROM ev_sentinel.v_clean_model_metrics
ORDER BY horizon, mae_pp;
```

See `analytics/database/analysis.sql` for eight practical examples. These are replay analytics, not live reservations or estimates of unobserved demand.

## Verified implementation

An isolated MySQL 8.0.46 instance successfully imported the complete frozen replay and six-month source archive. Every forecast field matched the original source, all 250 generated JavaScript data files were byte-identical in the original test (the later layout update changed only evidence source path labels), and all seven rebuilt source CSV token streams matched the original archive. The existing user database and project files were not changed during testing. See [validation results](../analytics/database/validation.json).
