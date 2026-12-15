# EV Sentinel ⚡

### Can a charging network anticipate its next busy hour—and decide which suspicious session deserves attention first?

EV Sentinel investigates two practical EV charging decisions: **forecasting charging-zone occupancy** and **prioritizing recorded charger faults when only a small number of sessions can be reviewed**.

Built by **Atharva Durge** at **Veermata Jijabai Technological Institute (VJTI)**, this is a retrospective research project using Python, pandas, NumPy, scikit-learn, SciPy, SQLite, offline dashboards and locally generated Power BI files.

> **Start with the research dashboard:** `EVAnalytics/ResearchV2/Dashboard.html`.  
> `EVAnalytics/build/dashboard.html` is the separate core analytics dashboard.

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
├── data/                              # Original dataset ZIPs; ignored by Git
│   ├── Dataset.zip                    # Jiaxing
│   └── UrbanEV-main.zip               # Shenzhen/UrbanEV
└── EVAnalytics/
    ├── run.py                         # Core data pipeline, KPIs and models
    ├── verify.py                      # Checks core outputs
    ├── report.py, paper.py            # Core dashboard and documents
    ├── powerbi.py                     # Core Power BI generator
    ├── *.sql                          # SQLite summary queries
    ├── dashboard.html                 # Core dashboard template
    ├── requirements.txt
    ├── build/                         # Generated database and core dashboard
    └── ResearchV2/
        ├── run_research.py            # Run the research experiments
        ├── forecast.py                # Monthly forecasting experiments
        ├── fault.py                   # Quarterly fault-alert experiments
        ├── evaluate.py                # Prediction checks and comparisons
        ├── common.py                  # Shared data and explanation helpers
        ├── publish.py, powerbi.py     # Research outputs and Power BI generator
        ├── analysis.sql               # Research result queries
        ├── Methods.md                 # Protocol and related work
        ├── Slides.tex                 # Presentation source
        ├── dashboard.template         # Research dashboard template
        ├── requirements.txt
        ├── Dashboard.html             # Generated research dashboard
        └── results/                   # Generated predictions, models and drafts
```

The datasets, fitted models, databases and generated results stay local and are excluded by `.gitignore`. A fresh clone needs the original dataset archives before it can rebuild the results.

## Run in VS Code

**Requirements:** Windows, Python 3.12 (64-bit), and the original Jiaxing and UrbanEV ZIP archives. Put the ZIPs under `data/` **without extracting them**. The loader looks inside them for `Charging_Data.csv` and `occupancy.csv`.

1. Open the `EV` folder in VS Code and select **Terminal → New Terminal**.
2. Create an environment and install the dependencies:

   ```powershell
   py -3.12 -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r EVAnalytics\requirements.txt -r EVAnalytics\ResearchV2\requirements.txt
   ```

3. Choose `.venv\Scripts\python.exe` in **Python: Select Interpreter**.
4. Open `EVAnalytics/run.py` and click **Run Python File**. Then run `EVAnalytics/verify.py`. View `EVAnalytics/build/dashboard.html` for the core overview.
5. Open `EVAnalytics/ResearchV2/run_research.py` and click **Run Python File**. View `EVAnalytics/ResearchV2/Dashboard.html` for the research analysis.

Run the core pipeline first: the research extension reads its `build/ev.db`. The runs may take several minutes and replace generated outputs.

## Explore the outputs

- **Research dashboard:** Forecasts, fault alerts, anomaly impact, uncertainty, explanations and statistical tests.
- **Report and paper draft:** `EVAnalytics/ResearchV2/results/Report.md` and `Paper.md`.
- **SQL databases:** `EVAnalytics/build/ev.db` and `EVAnalytics/ResearchV2/results/research.db`. Python’s `sqlite3` is sufficient; no separate database server is needed.
- **Power BI:** The scripts generate local `PowerBI/EV.pbip` projects. Refresh the CSV imports in Power BI Desktop after running the pipelines. These generated projects have not been verified in Desktop here.
- **Presentation:** `Slides.tex` needs the original VJTI Overleaf style and logo assets to compile.

## Interpretation and limits

Occupancy errors are measured in **percentage points**. Alert scores rank **recorded outcomes**; they do not diagnose a physical fault or prove that a failure was prevented. Estimated peak load is reconstructed from session energy and duration, not measured directly at the grid connection. Cost weights are illustrative scenarios.

Held-out zones and posts can have historical observations, and the spatial test does not represent an entirely unseen city or district. The manuscript is an **exploratory draft** for mentor review and further independent validation.
