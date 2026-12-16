# EV Sentinel ⚡

### Can a charging network anticipate its next busy hour—and decide which suspicious session deserves attention first?

EV Sentinel investigates two practical EV charging decisions: **forecasting charging-zone occupancy** and **prioritizing recorded charger faults when only a small number of sessions can be reviewed**.

This retrospective research project uses Python, pandas, NumPy, scikit-learn, SciPy, SQLite, offline dashboards and locally generated Power BI files.

> **One dashboard:** Open `EVAnalytics/build/dashboard.html`. Its Decision Lab introduction presents the two operator questions, the headline results, and the trade-offs. Use **Open the detailed views** to inspect the research experiments or charging overview. The generated `core.html` and `research.html` pages sit behind that entry page.

## A short demo story

1. Start with **two questions, two datasets**. Jiaxing supplies session outcomes; Shenzhen supplies hourly zone occupancy.
2. Point to the forecast comparison. The adaptive method improves average MAE in the saved seen-zone tests, but busy-hour MAE gets worse. Open **Research experiments > Forecasts** to explore months and held-out zones.
3. Point to the 1% fault review budget. Reserving alerts finds clean-history faults but gives up some total hits. Open **Fault alerts** to compare budgets and policies.
4. Show **Charging overview** for sessions, energy, estimated peak, utilization, and the underlying charts. Explain the city label and the estimate beside each measure.

These cards are computed from saved CSVs whenever the dashboard entry page is regenerated; they are not typed-in result numbers. Run `EVAnalytics/dashboard_entry.py` to refresh the entry page after changing saved results.

## Why this problem?

An average forecast may look accurate while missing the hours when charging zones are busiest. A fault model may catch many recorded failures while overlooking a fault at a post that previously appeared healthy.

EV Sentinel tests those trade-offs. It compares methods at the same forecasting horizon or alert-review budget, examines difficult cases, and reports where a proposed method performs worse as well as where it improves.

## Two datasets, two research tracks

| Track | Data | Question | Evaluation |
| --- | --- | --- | --- |
| **Charging demand** | UrbanEV hourly observations from Shenzhen | How occupied will a charging zone be in the next hour? | MAE, RMSE, busy-hour errors, large misses and interval coverage |
| **Fault investigation** | Jiaxing charging transactions | Which plug-in sessions should receive limited review attention? | Precision, recall and detected faults at fixed review budgets |

The datasets describe **different cities and different units of observation**. Individual Jiaxing sessions are not joined to Shenzhen zone-hours as if they came from the same station.

## What EV Sentinel does

1. **Builds the foundation:** Reads the original dataset ZIPs, audits records, creates SQLite tables and calculates sessions, delivered energy, utilization measures, recorded termination causes and estimated hourly load.
2. **Establishes baselines:** Compares simple occupancy forecasts with gradient boosting and compares fault-alert rankings at equal review budgets.
3. **Tests adaptive forecasting:** Chooses among the latest observation, a boosted forecast and their blend according to recent operating conditions.
4. **Investigates difficult cases:** Examines large forecast misses, busy hours, anomaly filtering and faults following previously clean charging-post histories.
5. **Checks how much to trust the results:** Produces grouped Shapley explanations, empirical prediction intervals, illustrative cost scenarios and paired statistical comparisons across multiple test periods and held-out entities.

### An interesting trade-off in the saved experiments

Across three monthly tests on seen zones, adaptive selection reduced average forecast MAE from **2.386 to 2.216 occupancy percentage points**. Its busy-hour MAE, however, increased from **3.018 to 3.258**.

At a 1% fault-review budget across three quarterly tests on seen posts, reserving 10% of alerts for clean-history cases found **40 such faults**. Total detected faults changed from **1,299 to 1,226**.

These results make the central research question more useful: **which errors and missed faults matter for the decision being made?**

## Project structure

```text
EV/
├── README.md
├── .gitignore
├── data/                         Original dataset ZIPs; ignored by Git
└── EVAnalytics/
    ├── run.py                    Core ingestion, KPIs and models
    ├── verify.py                 Core output checks
    ├── report.py, paper.py       Core reporting
    ├── dashboard_entry.py       One entry page for both views
    ├── powerbi.py, *.sql         Power BI generator and SQLite queries
    ├── templates/
    │   ├── core.html             Charging overview template
    │   └── research.html         Research view template
    ├── build/                    Generated database, predictions and website
    │   ├── ev.db
    │   ├── dashboard.html        OPEN THIS FILE
    │   ├── core.html
    │   └── research.html
    └── ResearchV2/
        ├── run_research.py       Extended experiment runner
        ├── forecast.py, fault.py Monthly and quarterly experiments
        ├── evaluate.py           Saved-prediction checks
        ├── publish.py            Research outputs and unified entry refresh
        ├── common.py, powerbi.py Shared logic and Power BI generator
        ├── Methods.md, Slides.tex, analysis.sql
        └── results/              Generated models, metrics and paper draft
```

Generated `build/`, `results/` and `PowerBI/` are kept local and ignored by Git.
The website pages do not display personal or college identification.

## Run in VS Code

1. Put the original Jiaxing and UrbanEV dataset ZIPs under `data/` without
   extracting them. The loader looks for `Charging_Data.csv` and `occupancy.csv`
   inside those archives.
2. Use Python 3.12 and install both requirement lists:

   ```powershell
   py -3.12 -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r EVAnalytics\requirements.txt -r EVAnalytics\ResearchV2\requirements.txt
   ```

3. Select `.venv\Scripts\python.exe` in VS Code. Run `EVAnalytics/run.py`, then
   `EVAnalytics/verify.py`, then `EVAnalytics/ResearchV2/run_research.py`.
4. Open `EVAnalytics/build/dashboard.html`.

To refresh documents and pages from existing results, run `EVAnalytics/report.py`
and `EVAnalytics/ResearchV2/publish.py` in that order. The research runner reads
the core `build/ev.db`. Power BI project files are generated with local paths;
refresh them in Desktop or import the summary CSVs directly.

## Explore the outputs

- **Research view:** Forecasts, fault alerts, anomaly impact, uncertainty, explanations and statistical tests.
- **Report and paper draft:** `EVAnalytics/ResearchV2/results/Report.md` and `Paper.md`.
- **SQL databases:** `EVAnalytics/build/ev.db` and `EVAnalytics/ResearchV2/results/research.db`. Python’s `sqlite3` is sufficient; no separate database server is needed.
- **Power BI:** The scripts generate local `PowerBI/EV.pbip` projects. Refresh the CSV imports in Power BI Desktop after running the pipelines. These generated projects have not been verified in Desktop here.
- **Presentation:** `Slides.tex` needs the original Overleaf style and logo assets to compile.

## Interpretation and limits

Occupancy errors are measured in **percentage points**. Alert scores rank **recorded outcomes**; they do not diagnose a physical fault or prove that a failure was prevented. Estimated peak load is reconstructed from session energy and duration, not measured directly at the grid connection. Cost weights are illustrative scenarios.

Held-out zones and posts can have historical observations, and the spatial test does not represent an entirely unseen city or district. The manuscript is an **exploratory draft** for mentor review and further independent validation.
