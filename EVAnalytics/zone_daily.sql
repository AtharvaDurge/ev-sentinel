SELECT date(time) AS day,zone,max(ports) AS ports, count(*) AS hours_seen,
avg(occupancy) AS mean_occupancy_pct,100.0*sum(duration)/sum(ports) AS utilization_pct,
sum(volume) AS estimated_kwh FROM zone_hourly GROUP BY zone,day
