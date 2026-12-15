# EV Sentinel - research package

Open `EVAnalytics/ResearchV2/Dashboard.html` to see the completed research analysis. The CSVs, fitted model files, SQLite summary database, report and manuscript draft are in `EVAnalytics/ResearchV2/results/`.

This archive includes the source and completed research outputs. The original dataset ZIPs and large core `build/ev.db` are omitted to keep the download small; use the datasets already in `C:/Atharva/Projects/EV/data/`. To reproduce from scratch, run `EVAnalytics/run.py`, then `EVAnalytics/verify.py`, then `EVAnalytics/ResearchV2/run_research.py` in VS Code with Python 3.12 and the listed requirements installed.

The core Power BI generator in this archive is corrected to read the core summary CSVs. Generated Power BI project paths are machine-specific; run the corresponding `powerbi.py` after extraction. Results are retrospective and the paper is an exploratory draft.
