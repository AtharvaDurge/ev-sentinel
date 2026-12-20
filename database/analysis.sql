-- Run after importing frozen replay data in MySQL Workbench.
USE ev_sentinel;
-- 1. Driver: quietest zones at a historical target hour.
SELECT zone_id,ports,ROUND(predicted_occupancy*100,2) AS occupancy_pct,ROUND(estimated_free_ports) AS free_ports
FROM v_replay WHERE horizon=1 AND target_at='2022-11-05 08:00:00' ORDER BY predicted_occupancy LIMIT 5;
-- 2. Operator: pressure and spare capacity at the same target hour.
SELECT * FROM v_hourly_network WHERE horizon=1 AND target_at='2022-11-05 08:00:00';
-- 3. Mean absolute error calculated directly from frozen predictions (rounded basis points).
SELECT horizon,COUNT(*) AS clean_rows,AVG(absolute_error_pp) AS mae_pp FROM v_replay WHERE is_clean GROUP BY horizon;
-- 4. Original full-precision research results (not rounded app data).
SELECT horizon,model,mae_pp,rmse_pp FROM v_clean_model_metrics ORDER BY horizon,mae_pp;
-- 5. High uncertainty near capacity.
SELECT horizon,COUNT(*) AS flagged_rows FROM v_replay WHERE low_confidence_asof AND predicted_occupancy>=0.8 GROUP BY horizon;
-- 6. Calendar effects: actual vs predicted occupancy by day type.
SELECT p.horizon,c.day_type,AVG(p.predicted_occupancy)*100 AS average_predicted_pct,AVG(p.actual_occupancy)*100 AS average_actual_pct
FROM v_replay p JOIN calendar_days c ON DATE(p.target_at)=c.target_date GROUP BY p.horizon,c.day_type;
-- 7. Factor ablation scorecard.
SELECT horizon,factor_group,mean_delta_pp,months_helpful FROM factor_scorecard WHERE sample='clean' AND segment='overall' AND train_mode='clean' ORDER BY horizon,mean_delta_pp DESC;
-- 8. SQL window function: zone-hour lagged occupancy, imported raw archive only.
SELECT * FROM v_raw_features WHERE zone_id='1043' AND target_at BETWEEN '2022-11-05 00:00:00' AND '2022-11-05 23:00:00' ORDER BY target_at;
