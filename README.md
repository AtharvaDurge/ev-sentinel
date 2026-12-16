# EV Sentinel

Explore two charging decisions using historical data from two Chinese cities. In Shenzhen, compare forecasts for next-hour charging occupancy. In Jiaxing, decide how to use a limited fault review budget.

## Open the project

1. Extract this ZIP fully into a new folder.
2. Double-click **Open Dashboard.cmd** for the offline explorer. Start with **See what changes at rush hour** or **Review just 1 in 100 sessions**. The website uses the saved results included in the ZIP.
3. With Docker Desktop running in Linux containers mode, double-click **Start Grafana.cmd**. The first launch downloads the container images and imports the saved result tables. The script opens the local Grafana dashboard at http://localhost:3001/d/ev-sentinel.

The Grafana dashboard has three charts. The first compares forecast error across three test months. The other two compare total detected faults and faults found after a clean history. Use the filters at the top to change the evaluation group, forecast error type, or fault review budget. Grafana runs locally on port 3001 with viewer access. The database is accessible to Grafana through the Compose network.

To stop Grafana, run `docker compose down` from the project root. After rerunning the Python pipeline, launch **Start Grafana.cmd** again to import the updated CSVs. The import replaces the summary rows in a single transaction.

## Reproduce the analysis

The project includes both original source archives in `data/`. Keep them zipped. Use Python 3.12 and run these commands from the extracted project root in PowerShell:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r EVAnalytics\requirements.txt -r EVAnalytics\ResearchV2\requirements.txt
.\.venv\Scripts\python.exe EVAnalytics\run.py
.\.venv\Scripts\python.exe EVAnalytics\verify.py
.\.venv\Scripts\python.exe EVAnalytics\ResearchV2\run_research.py
```

The Python pipeline creates SQLite tables, fits the models, checks evaluation metrics and regenerates the offline explorer. Grafana reads three summary CSVs through PostgreSQL using a read-only data source account.

## Datasets and models

| Dataset | One record represents | Main task |
| --- | --- | --- |
| Jiaxing | An EV charging transaction | Rank sessions by the risk of a recorded charger-side fault ending |
| UrbanEV, Shenzhen | One zone during one hour | Forecast next-hour occupancy |

Jiaxing compares charger history, logistic regression and gradient boosting. The research experiments also test policies that reserve part of the review budget for posts with clean histories. UrbanEV compares simple forecasts, gradient boosting and adaptive model selection across future months and held-out zones. The detailed offline view includes anomaly impact, interval coverage, model explanations and statistical comparisons.

Scores come from historical tests. The estimated peak assumes constant power within each session. A fault label represents a recorded ending reason. Fault review budgets are retrospective ranking scenarios.

## Project files

| Path | Purpose |
| --- | --- |
| `data/` | Two original dataset ZIPs |
| `EVAnalytics/run.py`, `verify.py` | Core pipeline and checks |
| `EVAnalytics/ResearchV2/` | Extended experiments and saved evaluation results |
| `EVAnalytics/templates/` | Offline website source |
| `EVAnalytics/build/dashboard.html` | Offline website entry |
| `compose.yaml`, `grafana/` | Grafana, PostgreSQL import, dashboard source and provisioning |

Grafana setup follows its [file provisioning documentation](https://grafana.com/docs/grafana/latest/administration/provisioning/).
