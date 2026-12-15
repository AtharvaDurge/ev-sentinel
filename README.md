# EV Sentinel

EV charging analytics research project by Atharva Durge, VJTI. It processes the Jiaxing charging transactions and the processed UrbanEV Shenzhen zone series, builds a local SQLite database, compares forecasting and fault-ranking models, and produces offline dashboards, reports and a Power BI project.

This repository contains **the implemented source code**. It is a retrospective research prototype. It does not connect to live chargers, measure instantaneous grid peak directly, or establish that a paper has been accepted.

## Folder map

```text
ev-sentinel/
  EVAnalytics/
    run.py                 Core ingestion, KPIs, baselines and models
    report.py, paper.py    Core HTML dashboard and report generation
    verify.py              Checks the core run
    *.sql                  SQLite summary queries
    dashboard.html         Core dashboard template
    presentation.tex       VJTI presentation source template
    PowerBI/               Generated locally; ignored by Git
    build/                 Generated locally; ignored by Git
    ResearchV2/
      run_research.py      Extended experiments after the core run
      forecast.py          Monthly forecast and adaptive selector tests
      fault.py             Quarterly alert policy tests
      evaluate.py          Prediction checks and paired comparisons
      publish.py           Research dashboard and report generation
      common.py            Shared data and explanation helpers
      Methods.md           Exploratory manuscript and literature notes
      Slides.tex           Presentation source
      dashboard.template   Research dashboard template
      analysis.sql         Queries for the research results database
      results/             Generated locally; ignored by Git
      PowerBI/             Generated locally; ignored by Git
  Research and stuff/      Your source ZIPs and four papers; ignored by Git
```

The two datasets have different grains and cities. Do not join individual Jiaxing transactions to Shenzhen zone-hours as though they measured the same station.

## Start in VS Code

1. Open the `ev-sentinel` folder in VS Code. Install Python 3.12 (64-bit) and select it in **Python: Select Interpreter**.
2. Place the original Jiaxing and UrbanEV dataset ZIP archives anywhere under `Research and stuff/`, without extracting them. The core loader locates archives by their CSV member names. Research-paper PDFs may stay in this ignored folder as well.
3. Open the VS Code terminal (**Terminal > New Terminal**) and create a local environment:

   ```powershell
   py -3.12 -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r EVAnalytics\requirements.txt -r EVAnalytics\ResearchV2\requirements.txt
   ```

4. Select `.venv\Scripts\python.exe` as the VS Code interpreter. Open `EVAnalytics/run.py` and click **Run Python File**. This builds `EVAnalytics/build/ev.db` and `EVAnalytics/build/dashboard.html`. Run `EVAnalytics/verify.py` to check the core outputs.
5. Open `EVAnalytics/ResearchV2/run_research.py` and click **Run Python File**. It reads the local core SQLite database, runs the extended experiments, checks the saved predictions, and generates its dashboard and report.
6. Open `EVAnalytics/ResearchV2/Dashboard.html` in a browser. Its `results/Report.md` and `results/Paper.md` are generated explanatory drafts. The core dashboard is `EVAnalytics/build/dashboard.html`.

The core run may take several minutes; the research run also takes time and replaces its generated results. Close Power BI and SQLite viewers before rerunning. To regenerate presentation/report outputs after changing source templates, run `report.py` or `publish.py` using the same interpreter. To reproduce the VJTI slides, supply the original Overleaf logo and style files referenced in `Slides.tex`.

## What is evaluated

- Core: sessions, energy, utilization, estimated hourly load, recorded termination causes, occupancy forecasts, charger-side fault rankings, and simple baselines.
- Research extension: adaptive forecast selection, extreme and busy-hour errors, anomaly filtering impact, grouped Shapley explanations, review-budget and cost scenarios, clean-history faults, paired block bootstrap comparisons, monthly/quarterly tests, held-out entities, and empirical prediction intervals.
- The forecast metric is MAE in occupancy percentage points; alert precision and recall depend on a fixed review budget. Reported costs are scenarios, not measured money. A held-out zone/post has historical observations available. Spatial holdout is at entity level, not a whole unseen district.

See `EVAnalytics/ResearchV2/Methods.md` for the protocol and citations. The current paper is an exploratory draft requiring mentor review, independent replication and literature verification before submission.

## SQL and Power BI

`EVAnalytics/build/ev.db` holds the processed source tables. The core SQL summaries are in `EVAnalytics/*.sql`; the extended summaries are in `EVAnalytics/ResearchV2/analysis.sql` and its generated `results/research.db`. Python's `sqlite3` is sufficient.

Both runs generate Power BI project folders with local absolute CSV paths. They are ignored because they must be regenerated on each computer. Open the corresponding `PowerBI/EV.pbip` in Power BI Desktop, refresh it, and check the imported tables. These PBIP files have not been verified in Desktop here. If Desktop cannot open a generated project, import the summary CSVs from `build/` or `ResearchV2/results/` using **Get Data > Text/CSV**.

## GitHub upload

See [PUSH_TO_GITHUB.md](PUSH_TO_GITHUB.md). Check `git status` and `git ls-files` before pushing; raw data, PDFs and generated predictions are intentionally excluded.
