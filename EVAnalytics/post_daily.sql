SELECT date(start) AS day, post, district, location, count(*) AS sessions,
sum(kwh) AS kwh, sum(hours) AS session_hours, sum(fault) AS faults,
sum(abnormal) AS abnormal, avg(fault) AS fault_rate
FROM charging_sessions GROUP BY day,post,district,location
