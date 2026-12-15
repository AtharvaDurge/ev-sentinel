-- Open results/research.db in SQLite. All monthly and quarterly rows retain separate scopes.
SELECT scope, model, sum(mae*n)/sum(n) AS pooled_mae,
       sum(busy_mae*busy_n)/sum(busy_n) AS busy_mae,
       sum(over20) AS extreme_errors FROM forecast_metrics GROUP BY scope,model;

SELECT scope,method,budget,sum(hits) AS correct,sum(clean_hits) AS clean_correct,
       sum(priority_cost) AS weighted_cost FROM fault_metrics GROUP BY scope,method,budget;

SELECT * FROM significance WHERE q_bh<0.05 ORDER BY scope,month;
