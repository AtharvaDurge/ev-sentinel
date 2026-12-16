"""Generate the provisioned dashboard. Uses only the Python standard library."""
import json
from pathlib import Path


SOURCE = {"type": "grafana-postgresql-datasource", "uid": "ev-results"}


def chart(panel_id, title, description, query, width, x, y, unit="short", decimals=0):
    return {
        "id": panel_id, "title": title, "description": description,
        "type": "barchart", "datasource": SOURCE,
        "gridPos": {"x": x, "y": y, "w": width, "h": 9},
        "targets": [{"refId": "A", "datasource": SOURCE, "editorMode": "code",
                     "format": "table", "rawQuery": True, "rawSql": query}],
        "fieldConfig": {"defaults": {"unit": unit, "decimals": decimals, "min": 0,
                                     "color": {"mode": "palette-classic"}}, "overrides": []},
        "options": {"legend": {"showLegend": True, "placement": "bottom", "displayMode": "list"},
                    "tooltip": {"mode": "all"}, "orientation": "auto",
                    "showValue": "auto", "xField": "Period", "stacking": "none"}
    }


def choice(name, label, values):
    options = []
    for item in values.split(","):
        text, _, value = item.strip().partition(" : ")
        options.append({"text": text, "value": value or text, "selected": not options})
    return {"name": name, "label": label, "type": "custom", "query": values,
            "current": options[0], "multi": False, "includeAll": False, "options": options}


def main():
    forecast = """
SELECT to_char(to_date(month || '-01', 'YYYY-MM-DD'), 'Mon YYYY') AS "Period",
       max(CASE WHEN model = 'Latest' THEN
           CASE WHEN ${error:sqlstring} = 'Busy hours' THEN busy_mae ELSE mae END END) AS "Latest hour",
       max(CASE WHEN model = 'Adaptive' THEN
           CASE WHEN ${error:sqlstring} = 'Busy hours' THEN busy_mae ELSE mae END END) AS "Adaptive"
FROM forecast_metrics
WHERE scope = ${scope:sqlstring}
GROUP BY month ORDER BY month
"""
    fault = """
SELECT 'Q' || extract(quarter from (quarter || '-01')::date)::int || ' ' ||
       left(quarter, 4) AS "Period",
       max(hits) FILTER (WHERE method = 'Boost') AS "Standard ranking",
       max(hits) FILTER (WHERE method = 'Reserve10') AS "Reserved ranking"
FROM fault_metrics
WHERE scope = ${scope:sqlstring} AND budget::text = ${budget:sqlstring}
GROUP BY quarter ORDER BY quarter
"""
    clean = fault.replace("max(hits)", "max(clean_hits)")
    dashboard = {
        "uid": "ev-sentinel", "title": "EV Sentinel · Charging decisions",
        "schemaVersion": 39, "version": 1, "editable": False,
        "tags": ["EV Sentinel", "Historical evaluation"], "hideControls": False,
        "timepicker": {"hidden": True}, "refresh": "",
        "templating": {"list": [
            choice("scope", "Evaluation group", "Seen in training : seen, Held out from training : heldout"),
            choice("error", "Forecast error", "All hours,Busy hours"),
            choice("budget", "Review budget (%)", "1,5,10")
        ]},
        "panels": [
            {"id": 1, "type": "text", "title": "Explore two charging decisions",
             "gridPos": {"x": 0, "y": 0, "w": 24, "h": 3},
             "options": {"mode": "markdown", "content":
                 "**Shenzhen:** Compare typical and busy-hour forecast errors.  \n"
                 "**Jiaxing:** Change the review budget to compare total faults found and faults found after 20 prior fault-free sessions.  \n"
                 "Historical evaluation from two separate datasets."}},
            chart(2, "How far off was the forecast? · Shenzhen",
                  "Average absolute occupancy error in percentage points. Lower is better.",
                  forecast, 24, 0, 3, "suffix: pp", 2),
            chart(3, "Total recorded faults found · Jiaxing",
                  "Both policies use the same review budget. The reserved policy sets aside 10% of reviews.",
                  fault, 12, 0, 12),
            chart(4, "Faults found after a clean history · Jiaxing",
                  "Posts with 20 or more prior completed sessions and zero target faults in their last 20.",
                  clean, 12, 12, 12)
        ]
    }
    path = Path(__file__).resolve().parent / "dashboards" / "ev.json"
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(dashboard, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
