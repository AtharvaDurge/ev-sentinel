-- EV Sentinel / MySQL 8.0. Dedicated project database. No DROP statements.
CREATE DATABASE IF NOT EXISTS ev_sentinel CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;
USE ev_sentinel;
CREATE TABLE IF NOT EXISTS zones (
 zone_id VARCHAR(20) PRIMARY KEY, zone_index SMALLINT UNSIGNED NOT NULL UNIQUE,
 ports INT UNSIGNED NOT NULL, longitude DOUBLE NOT NULL, latitude DOUBLE NOT NULL,
 poi_type VARCHAR(64) NOT NULL, CHECK (ports > 0)
) ENGINE=InnoDB;
CREATE TABLE IF NOT EXISTS calendar_days (
 target_date DATE PRIMARY KEY, hours TINYINT UNSIGNED NOT NULL,
 occupancy DOUBLE NOT NULL, utilisation DOUBLE NOT NULL,
 occupancy_clean DOUBLE, utilisation_clean DOUBLE,
 flagged_zone_hours INT UNSIGNED NOT NULL, incident_zone_hours INT UNSIGNED NOT NULL,
 flatline_zone_hours INT UNSIGNED NOT NULL, anomaly BOOLEAN NOT NULL, incident BOOLEAN NOT NULL,
 holiday VARCHAR(64) NOT NULL, is_holiday BOOLEAN NOT NULL, pre_holiday BOOLEAN NOT NULL, day_type VARCHAR(32) NOT NULL
) ENGINE=InnoDB;
CREATE TABLE IF NOT EXISTS replay_observations (
 target_at DATETIME NOT NULL, zone_id VARCHAR(20) NOT NULL, actual_bp SMALLINT UNSIGNED NOT NULL,
 PRIMARY KEY(target_at,zone_id), FOREIGN KEY(zone_id) REFERENCES zones(zone_id), CHECK(actual_bp<=10000)
) ENGINE=InnoDB;
CREATE TABLE IF NOT EXISTS replay_shards (
 horizon TINYINT UNSIGNED NOT NULL, target_date DATE NOT NULL, metadata_json JSON NOT NULL,
 content_sha256 CHAR(64) NOT NULL, PRIMARY KEY(horizon,target_date), CHECK(horizon IN (1,24))
) ENGINE=InnoDB;
CREATE TABLE IF NOT EXISTS predictions (
 horizon TINYINT UNSIGNED NOT NULL, target_at DATETIME NOT NULL, zone_id VARCHAR(20) NOT NULL,
 prediction_bp SMALLINT UNSIGNED NOT NULL, lower_bp SMALLINT UNSIGNED NOT NULL, upper_bp SMALLINT UNSIGNED NOT NULL,
 method TINYINT UNSIGNED NOT NULL, flags TINYINT UNSIGNED NOT NULL,
 adaptive_prediction_bp SMALLINT UNSIGNED NOT NULL, adaptive_lower_bp SMALLINT UNSIGNED NOT NULL, adaptive_upper_bp SMALLINT UNSIGNED NOT NULL,
 adaptive_method TINYINT UNSIGNED NOT NULL, low_confidence BOOLEAN NOT NULL, low_confidence_asof BOOLEAN NOT NULL,
 PRIMARY KEY(horizon,target_at,zone_id), KEY idx_predictions_zone(zone_id,horizon,target_at),
 FOREIGN KEY(target_at,zone_id) REFERENCES replay_observations(target_at,zone_id),
 CHECK(horizon IN (1,24)), CHECK(prediction_bp<=10000 AND lower_bp<=prediction_bp AND prediction_bp<=upper_bp AND upper_bp<=10000),
 CHECK(adaptive_prediction_bp<=10000 AND adaptive_lower_bp<=adaptive_prediction_bp AND adaptive_prediction_bp<=adaptive_upper_bp AND adaptive_upper_bp<=10000)
) ENGINE=InnoDB;
CREATE TABLE IF NOT EXISTS model_metrics (
 horizon TINYINT UNSIGNED NOT NULL, model VARCHAR(64) NOT NULL, sample VARCHAR(32) NOT NULL, segment VARCHAR(100) NOT NULL, train_mode VARCHAR(32) NOT NULL,
 n BIGINT UNSIGNED NOT NULL, ports BIGINT UNSIGNED NOT NULL, sum_abs DOUBLE NOT NULL, weighted_abs DOUBLE NOT NULL, sse DOUBLE NOT NULL,
 mae_pp DOUBLE NOT NULL, capacity_weighted_mae_pp DOUBLE NOT NULL, rmse_pp DOUBLE NOT NULL, zone_mae_pp DOUBLE,
 PRIMARY KEY(horizon,model,sample,segment,train_mode)
) ENGINE=InnoDB;
CREATE TABLE IF NOT EXISTS factor_scorecard (
 horizon TINYINT UNSIGNED NOT NULL, sample VARCHAR(32) NOT NULL, segment VARCHAR(100) NOT NULL, train_mode VARCHAR(32) NOT NULL, factor_group VARCHAR(64) NOT NULL,
 mean_delta_pp DOUBLE, mean_weighted_delta_pp DOUBLE, months INT UNSIGNED, n BIGINT UNSIGNED, months_helpful INT UNSIGNED,
 PRIMARY KEY(horizon,sample,segment,train_mode,factor_group)
) ENGINE=InnoDB;
CREATE TABLE IF NOT EXISTS interval_coverage (
 horizon TINYINT UNSIGNED NOT NULL, model VARCHAR(64) NOT NULL, sample VARCHAR(32) NOT NULL, segment VARCHAR(100) NOT NULL,
 n BIGINT UNSIGNED NOT NULL, ports BIGINT UNSIGNED NOT NULL, covered DOUBLE, weighted_covered DOUBLE, width_sum DOUBLE,
 coverage DOUBLE, capacity_weighted_coverage DOUBLE, mean_width_pp DOUBLE, PRIMARY KEY(horizon,model,sample,segment)
) ENGINE=InnoDB;
CREATE TABLE IF NOT EXISTS raw_observations (
 target_at DATETIME NOT NULL, zone_id VARCHAR(20) NOT NULL,
 occupied_ports DOUBLE, duration DOUBLE, volume DOUBLE, volume_11kw DOUBLE, e_price DOUBLE, s_price DOUBLE,
 source_values JSON NOT NULL, PRIMARY KEY(target_at,zone_id), KEY idx_raw_zone(zone_id,target_at),
 FOREIGN KEY(zone_id) REFERENCES zones(zone_id)
) ENGINE=InnoDB;
CREATE TABLE IF NOT EXISTS weather_hourly (
 target_at DATETIME PRIMARY KEY, temperature DOUBLE, sea_level_pressure DOUBLE, pressure DOUBLE, humidity DOUBLE, rain DOUBLE, dew_point DOUBLE,
 source_values JSON NOT NULL
) ENGINE=InnoDB;
CREATE TABLE IF NOT EXISTS import_metadata (meta_key VARCHAR(100) PRIMARY KEY, meta_value JSON NOT NULL) ENGINE=InnoDB;
CREATE OR REPLACE VIEW v_replay AS
 SELECT p.horizon,p.target_at,DATE_SUB(p.target_at,INTERVAL p.horizon HOUR) AS issued_at,p.zone_id,z.zone_index+1 AS display_zone,z.ports,
 p.prediction_bp/10000.0 AS predicted_occupancy,o.actual_bp/10000.0 AS actual_occupancy,
 p.lower_bp/10000.0 AS interval_lower,p.upper_bp/10000.0 AS interval_upper,
 z.ports*(1-p.prediction_bp/10000.0) AS estimated_free_ports,
 ABS(CAST(p.prediction_bp AS SIGNED)-CAST(o.actual_bp AS SIGNED))/100.0 AS absolute_error_pp,
 (p.flags & 3)=0 AS is_clean,(p.flags & 4)<>0 AS saturated_actual,p.low_confidence_asof,
 CASE WHEN p.prediction_bp>=8000 THEN 'Nearly full' WHEN p.prediction_bp>=5000 THEN 'Busy' WHEN p.prediction_bp>=2000 THEN 'Moderate' ELSE 'Quiet' END AS busyness
 FROM predictions p JOIN replay_observations o USING(target_at,zone_id) JOIN zones z USING(zone_id);
CREATE OR REPLACE VIEW v_hourly_network AS
 SELECT horizon,target_at,COUNT(*) AS zone_count,SUM(ports*predicted_occupancy)/SUM(ports) AS predicted_occupancy,
 SUM(ports*actual_occupancy)/SUM(ports) AS actual_occupancy,SUM(estimated_free_ports) AS estimated_free_ports,
 SUM(predicted_occupancy>=0.8) AS zones_near_full FROM v_replay GROUP BY horizon,target_at;
CREATE OR REPLACE VIEW v_clean_model_metrics AS SELECT * FROM model_metrics WHERE sample='clean' AND segment='overall' AND model IN ('ML','adaptive','last_available','last_week','daytype_median','similar_scaled') AND train_mode IN ('clean','baseline');
CREATE OR REPLACE VIEW v_raw_features AS
 SELECT o.target_at,o.zone_id,o.occupied_ports/z.ports AS occupancy,o.duration,z.ports,o.e_price,o.s_price,
 LAG(o.occupied_ports/z.ports,1) OVER(PARTITION BY o.zone_id ORDER BY o.target_at) AS lag1_occupancy,
 LAG(o.occupied_ports/z.ports,24) OVER(PARTITION BY o.zone_id ORDER BY o.target_at) AS lag24_occupancy,
 LAG(o.occupied_ports/z.ports,168) OVER(PARTITION BY o.zone_id ORDER BY o.target_at) AS lag168_occupancy,
 c.day_type,c.is_holiday,c.pre_holiday
 FROM raw_observations o JOIN zones z USING(zone_id) JOIN calendar_days c ON c.target_date=DATE(o.target_at);
