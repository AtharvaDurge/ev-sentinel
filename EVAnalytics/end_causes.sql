SELECT cause, fault, abnormal, count(*) AS sessions FROM charging_sessions
GROUP BY cause,fault,abnormal ORDER BY sessions DESC
