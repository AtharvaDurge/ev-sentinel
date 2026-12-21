# Research methodology and reproduction

## Forecast protocol

The UrbanEV observation interval is 1 September 2022 to 28 February 2023. There are 275 zones with hourly occupancy and utilisation observations. The replay exports both 1-hour and 24-hour forecasts for the four months November 2022 through February 2023. The source date and hour identify a target observation, not a live request.

The target is occupied port count divided by installed filtered capacity. Models learn a residual relative to the latest available occupancy using histogram gradient boosting with absolute-error loss. The candidate feature families and controlled experiments cover calendar, zone profile, lagged occupancy, data-quality signals, weather and tariff information. Weather at a future target hour is not assumed known. Training uses chronological prefixes, excludes the identified bad rows according to the fold's as-of mask, and tests on subsequent monthly target rows. The 24-hour folds have an earlier cutoff to respect feature availability and forecast lead. November's training begins on eligible rows from 8 September, with the first source week retained to support lagged features.

Final standalone ML models are fitted on all eligible clean training rows. Hyperparameters are selected using earlier chronological tuning data. Prediction intervals use prior held-out absolute errors, optionally conditioned on calendar day type. The nominal coverage is 90%, but temporal dependence and final refitting mean there is no exact conformal guarantee. Coverage is measured on each test subset.

## Experiments and evidence

- Gate 2: flatlines, capacity censoring, holidays, calendar-adjusted demand changes and anomaly audits.
- Gate 3: factor ablations, permutation importance, held-out zones, baselines and zone profile clustering.
- Gate 4: expanding-month evaluation at two horizons, full-row final training, prediction intervals and an adaptive comparison. A controlled precision correction is documented in `analytics/reports/gate4/PRIMARY_REVISION.md`.
- App: the standalone ML point forecasts and intervals are the primary immutable replay values. The adaptive selector remains an experiment. The saturation classifier is rejected. Retrospective flags and observed outcomes are distinct from forecast-time features.

See the actual result tables and original historical notes for precise details and source references: [Gate 3 results](../analytics/reports/gate3/RESULTS.md), [Gate 4 results](../analytics/reports/gate4/RESULTS.md), [final audit](../analytics/reports/gate4/PRIMARY_REVISION.md), [archive](archive/README_before_reorganization.md).

## Optional research reproduction

Use Python 3.12; the original UrbanEV archive is required. The app does not require these commands. Run from the repository root; substitute the correct path to the archive.

```powershell
python -m pip install -r requirements.txt
python -m unittest discover -s analytics/pipeline -p "test_gate*.py" -v
python analytics/pipeline/gate2.py --archive "C:/path/UrbanEV-main.zip"
python analytics/pipeline/gate3.py --archive "C:/path/UrbanEV-main.zip"
python analytics/pipeline/gate4.py --archive "C:/path/UrbanEV-main.zip"
python analytics/pipeline/gate4_diagnose.py --archive "C:/path/UrbanEV-main.zip"
python analytics/pipeline/gate4_primary.py --archive "C:/path/UrbanEV-main.zip"
python analytics/pipeline/summarize_gate4.py
python tools/build/make_data_js.py
python tools/build/verify_data.py
```

These computations can take considerable time. Run on a separate working copy if you need to preserve the original frozen replay exports and result files. The older README in `docs/archive/` is retained as a historical record; some instructions describe earlier, superseded project versions.
