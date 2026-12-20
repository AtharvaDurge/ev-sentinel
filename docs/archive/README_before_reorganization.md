# EV Sentinel | Shenzhen time machine

**Gate 5 — offline historical replay.** The app uses the frozen Gate 4 standalone ML predictions. No model is retrained, retuned or replaced.

## Windows quick start

1. Extract the entire ZIP to a normal folder (do not run it inside WinRAR or Windows ZIP preview).
2. Open the extracted folder and double-click **index.html**. It opens **app/index.html**. No Python, Docker, Grafana or internet is required.
3. Choose **I'm driving** or **I run chargers**. Select a target date (1 Nov 2022–28 Feb 2023), then an hour and lead time.
4. If local-file script loading is blocked by your browser, double-click **Run.cmd** (Python installed), keep the window open, and visit **http://127.0.0.1:8765/index.html**. This serves only the app folder over loopback. Ctrl+C stops it.
5. Press Space to play/pause, Left/Right to step through hours, Esc to close the drawer. Drag between two map points or use Compare zones. Select Evidence for the saved research results.

## What is included

- **app/index.html** — start screen, driver, operator, Evidence Lab.
- **app/css/** and **app/js/** — interface, D3 7.9.0 bundled locally (license included).
- **app/data/** — immutable Gate 4 exports, generated JavaScript shards and training-period profiles.
- **build/make_data_js.py** — pure standard-library compiler; converts each gzip shard to packed columnar JS without modifying numerical values. Run from any directory with Python.
- **build/verify_data.py** — compares every generated value with the source export and every copied evidence row with the matching report.
- **build/test_dom.mjs** — optional offline simulated DOM test; requires Happy DOM installed separately and EV_DOM_MODULE set to its absolute lib/index.js path.
- **build/test_app.mjs** — optional real-browser acceptance test; requires Chrome, Node 24 and local access to Chrome DevTools. Start Run.cmd before running. Not required for usage.
- **build/*_verification.json**, **build/dom_test_results.json**, **build/QUALITY.md** — actual validation results and remaining checks.
- **pipeline/**, **reports/** — previous gate source and existing evidence retained without changing their results. No raw UrbanEV source archives are needed to replay; they are required only to rerun the historical research pipeline (not part of Gate 5).
- **DEMO_SCRIPT.txt** — ten-line mentor demo.

## Display semantics and safeguards

The selected date/hour is the target, not the issue timestamp. The 1h forecast was issued one hour earlier and the 24h forecast one day earlier. Map dots are projected station-coordinate averages of zones, sized by installed ports. The dashed hull is a schematic extent, not a municipal boundary. Estimated free ports are rounded from predicted occupancy and capacity; the five quietest nearby are selected from the nearest fifteen by straight-line distance. Operator network predicted occupancy is capacity-weighted, while utilisation is the recorded daily average from daily_network.csv. Error-so-far is mean absolute error on recorded hours up to the selected hour, only in replay.

The occupancy interval is the stored ML value, not an invented interval. A forecast-time low-confidence flag changes the band to a thick dashed outline and adds an explicit warning; it does not artificially widen numerical bounds. Retrospective anomaly and saturation flags are labelled separately in operator view. The 80% level is an operational heuristic, not a learned saturation probability. The calendar comparison verdict is a descriptive heuristic and not a model. Weather and price are not simulated counterfactuals. No live chargers or reservations.

The app never fetches local JSON or gzip: injected scripts lazily register one day/horizon at a time in window.EV_DAY, with a bounded cache. The primary values are exact exported occupancy basis points. Gate 4 reports retain full-precision metrics; hour-of-day errors computed from exported integers may differ slightly from full precision. Holiday and incident evidence originates from Gate 2 reports and is explicitly labelled as such. No unverified number has been added.

## Previous research gates (historical documentation)

The remaining sections describe the previous gates and their historical outputs, not a requirement to retrain or operate a server for this app.


# EV Sentinel - UrbanEV / Gates 2–4

This is the Shenzhen-only research project. Gate 2 audits the data, Gate 3 compares factors and forecasting methods, and Gate 4 builds chronological full-training-row models, a quality-aware selector and compact offline app data. The dashboard itself is deferred. See `reports/gate3/RESULTS.md` and `reports/gate4/RESULTS.md` for the gate decision summaries.

## Reproduce

Open the project folder in VS Code. Python 3.12 was used. Install the versions in requirements.txt and run:

    python -m pip install -r requirements.txt
    python -m unittest discover -s pipeline -p test_gate2.py -v
    python pipeline/gate2.py --archive "C:/Atharva/Projects/EV/data/UrbanEV-main.zip"

Replace the archive path if needed. Outputs are under reports/gate2. The input archive remains unchanged.

## Feature and leakage contract

The prediction target is the occupied port count divided by the documented filtered capacity for the target hour. For feature construction, the prior hour is assumed complete when a forecast is issued for the following hour. A deployment must also establish when the hourly feeds actually arrive.

| Group | Candidate variables and availability |
| --- | --- |
| A | Target hour, weekday, weekend, month, week, elapsed hours, month end. Payday windows are hypotheses, not observed pay dates. |
| B | Published holidays, make-up workdays, before/after flags, non-statutory event dates and planned school breaks. University schedules are unknown. No direction is assumed. |
| C | Previous hour temperature, station and sea-level pressure, humidity, rain category, dew point; previous three hours' maximum rain category. Thresholds and additional lags must be fitted on training data only. Target weather is an isolated perfect-information comparator. |
| D | Previous electricity plus service price, previous price versus trailing 168-hour mean, previous neighbour prices. No future price schedule is assumed. |
| E | Capacity and station count from the filtered station file. December POI shares and polygon-derived geography describe the zones. POI clusters are descriptive only until their as-of availability can be justified. |
| F | Prior-hour mean occupancy and price in 1-hop and exclusive 2-hop neighbour sets; symmetric union of directed links, diagonal removed. Isolated groups have missing values rather than artificial zeros. |
| G | Occupancy at lags 1, 2, 3, 24, 168; prior rolling mean, standard deviation and max over 6, 24, 168 hours. Similar-day and seasonal-profile searches will be implemented and tested in Gate 3 using earlier days only. |
| H | Recent seven completed days versus preceding 28 days: median reference, robust MAD threshold (3 scaled MAD, minimum 1.5 percentage points). This signal is available before target hour; offline segment dates are descriptive only. |
| I | Prior consecutive equal-value streak, previous full-capacity flag. Entire completed runs of 24+ equal observations define a retrospective evaluation exclusion. No retrospective flags enter predictors. |
| J | Prior completed-hour charging duration and estimated energy. Additional interactions are candidates for Gate 3. |

No claims of feature importance are made at this gate. The weather pilot uses only lag1, lag24, rolling mean24, hour, weekday, capacity and six weather variables; all other groups are pending controlled comparisons.

## Evaluation policy

Report identical test predictions on (1) all valid labels, (2) flatline-excluded labels, (3) clean unsaturated labels and (4) clean saturated labels. Include row counts. The full-run exclusion uses future observations only to classify evaluation quality, never as a feature or as a split-crossing training mask. Treat incident windows as separate sensitivity slices. Neither a flatline nor a zero value proves a sensor failure. The upstream cleaned dataset used backward filling, so additional leakage upstream cannot be ruled out.

Saturation is at the documented capacity. The count target is bounded, and additional unmet demand and waiting time cannot be inferred. A saturation probability may be evaluated but a demand-over-capacity estimate cannot be validated with this archive.

November is a fixed weather feasibility pilot, trained on September 8 through October 31. The target-hour weather comparison uses actual weather as a perfect-information upper-reference, not a real archived weather forecast. December through February have been reviewed descriptively here, so subsequent chronological tests are temporally held out from fitting but cannot be claimed to be completely blind exploratory data.

The holiday effect compares a holiday's capacity-weighted hourly occupancy against the median of same-weekday/same-hour non-holiday, non-makeup observations within 28 days of the holiday bounds, for descriptive purposes only. This uses past and later days and must never enter a forecasting feature. There is one occurrence of each official holiday, so the results are associations, not causal effects.

Change-point detection uses exact penalized least-squares segmentation of daily capacity-weighted occupancy adjusted by full-period weekday medians. Minimum segment length is seven days. Penalties are 3 and 6 times robust first-difference variance times log(sample size). The method can detect level changes but cannot establish their cause. Short incidents are investigated separately. Both all and flatline-excluded series and all POI clusters are exported.

## Output files

- calendar.csv — official date tags, planned breaks, informal events
- zone_types.csv — POI counts, shares, cluster and capacity
- zone_quality.csv — flatline counts, longest run, saturated hours
- flatline_mask.csv.gz and capacity_mask.csv.gz — aligned zone-hour flags
- daily_network.csv, event_hourly.csv, incident_transitions.csv — event evidence
- holiday_effects.csv — matched reference comparisons by cluster, all and clean
- change_points.csv, causal_regime.csv — offline segmentation and prior-only signals
- weather_pilot.csv — MAE and RMSE, denominator for each evaluation subset
- summary.json — data hash, counts and official calendar sources

This stage deliberately stops before final factor selection, model tuning and application development.

## Gate 3

Run after Gate 2, from this folder:

    python -m unittest discover -s pipeline -p "test_gate*.py" -v
    python pipeline/gate3.py --archive "C:/Atharva/Projects/EV/data/UrbanEV-main.zip"
    python pipeline/gate3_details.py --archive "C:/Atharva/Projects/EV/data/UrbanEV-main.zip"
    python pipeline/gate3_reduced.py --archive "C:/Atharva/Projects/EV/data/UrbanEV-main.zip"
    python pipeline/summarize_gate3.py

Gate 3 locks November, December, January and February as expanding-window monthly evaluation periods. The one-hour model uses measurements through t-1; the 24-hour model uses measurements through t-24, and its training cutoff is 23 hours earlier than the first target. The 24-hour evaluation is a rolling 24-hour lead, not a single midnight forecast of every hour tomorrow. All fits use a fixed seed and at most 100,000 uniformly sampled eligible training rows; this is subsampling inside the historical training period only. Test rows are not sampled. Final model tuning is deferred. February was investigated descriptively in Gate 2 and is not a blind holdout, but is excluded from the group-level recommendations.

Incident exclusions: all zones at 10:00, 12:00 and 13:00 on 9 December; zones switching from positive occupancy at 31 January 23:00 to zero continuously through 3 February 23:00. Prefix masks are rebuilt for each training cutoff. A clean fit excludes these target labels and retrospective flatline labels. Raw training sensitivity includes all target labels under the same sampling budget; both variants use historical features, and clean evaluation removes only flagged target records, not all past feature measurements. Past observed suspicious readings can still enter lag features, with a causal gap and flat-streak context. No retrospective incident or full-run flag is a model feature.

All models share the same baseline forecasts and evaluation masks. Latest available is last hour at one-hour horizon, same hour previous day at 24-hour horizon. Same-hour median and seven closest comparable days use up to 56 past days, constrained by the issue time, and fallback to ordinary days when fewer than three same-day-type reference days exist. Similarity combines lagged temperature, rain, price and recent network demand level. No guarantee that similarity helps; compare the measured baseline errors. Historical long flatlines are excluded only as already observable; flagged December hours can be excluded after observation and the February incident only after the three-day interval is complete.

The full forecast is a fixed histogram gradient boosting absolute-loss model predicting the correction to the last available occupancy. Group ablation removes one group at a time, and removing historical occupancy also removes the anchor (a direct forecast is fitted instead). Build-up variants are reported. Perfect target weather and perfect target price are separately marked oracle comparisons, not operational inputs. The full model is evaluated on 55 fixed randomly held-out target zones at one-hour lead. Earlier observed history for those zones remains available (including neighbour/network summaries), so this is supervised target-zone holdout with warm-start information, not a geographic cold-start experiment. POI clusters are descriptive; training-period occupancy profiles are learned using only earlier data, with centroids fitted on the 220 designated seen zones. Clusters are compared with adjusted Rand index, which ignores arbitrary cluster labels.

For saturation probability, a separate histogram gradient boosting classifier is trained with clean labels and calibrated via logistic regression on the final 14 days before each monthly cutoff. A threshold is chosen on calibration data to maximize F1, then fixed on that month's test. Persistence of saturation is evaluated on the identical test records. Report precision, recall, AP, ROC AUC, raw and calibrated Brier scores; calibration is not assumed to improve every fold. Rare positives and transfer to held-out zones may be difficult.

Calendar-adjusted change-points remove official holiday identity, observed day type, make-up days, weekday and the Jan 20 pre-festival tag by retrospective least squares. This is a description of residual level changes, not a forecasting feature or a causal COVID analysis. The online regime input is prior-only. January 20 is a planned anticipatory tag, not proof that a travel exodus occurred.

Permutation is a diagnostic on clean validation observations, jointly shuffling each feature group and preserving within-group correlation, with the anchor moved for the history group. It can construct unnatural combinations and is not a causal effect. Subgroup permutation repeats this separately across day types and both types of zone cluster. Univariate screening (Pearson and mutual information), correlation pairs |r| >= 0.9, and selective partial dependence are also exported. Scorecard recommendations are group-level: positive mean ablation delta >0.02 pp and improvement in at least two of the three Nov-Jan folds marks a retain candidate. They are provisional and do not establish individual feature importance. SHAP for the final selected model is deferred to Gate 4.

## Gate 4

Run from this project directory:

    python pipeline/gate4.py --archive "C:/Atharva/Projects/EV/data/UrbanEV-main.zip"
    python pipeline/gate4_diagnose.py --archive "C:/Atharva/Projects/EV/data/UrbanEV-main.zip"
    python pipeline/gate4_primary.py --archive "C:/Atharva/Projects/EV/data/UrbanEV-main.zip"
    python pipeline/summarize_gate4.py
    python -m unittest discover -s pipeline -p "test_gate*.py" -v

This run is computationally heavier than Gate 3: all eligible clean training rows are used for the final point models, both horizons repeat all group ablations, and raw-label quality sensitivity repeats the combined group and each of three subgroups (run-length, occupancy–active utilisation gap, prior saturation). The raw experiment also constructs raw-history profiles. All-model comparisons use the same test labels and identical subsets: all, clean, incident only, and clean saturated. Calendar slices overlap: holiday/pre-holiday union, separate holiday/pre-holiday/Spring Festival, calendar weekday/weekend, working day/ordinary weekend, and make-up days. Calendar weekday differs from official working day. Results are associations conditional on the model and horizon, not causal effects of weather or tariffs. The fixed-parameter ablations use the same 100,000-row controlled sampling budget as Gate 3 (not for the final models). This keeps the quality-group comparison directly interpretable and bounds runtime.

The revised similar-day baseline uses an unscaled same-hour median of up to 56 earlier target-day-type matches (fallback to ordinary days if fewer than three). Its scaled variant multiplies this median by the ratio of the latest completed 24-hour mean to the historical median of 24-hour means at the corresponding reference issue times. Ratios are clipped to [0.25, 4], with no scaling when the reference normal is below 1% occupancy. No weather matching and no retrospective input mask. The exact reference list is exported per hour. The original prior-week and latest-observation baselines remain.

The monthly regressors forecast a residual relative to the latest observation. Three fixed hyperparameter candidates are compared on approximately one chronological week, with a separate preceding training prefix (100k sampled rows for search only) and an embargo matching the forecast lead. The winning setting is refit on the full training prefix before selecting the switch on this tuning window. The switch compares persistence, day-type median and ML based on past flatline length and gap. Severe states always use the median; warning and normal choices are selected historically. The final point model is then refit using every eligible clean training row through its monthly cutoff. The following week supplies historical out-of-time absolute errors for a nominal 90% empirical residual-quantile interval, optionally conditioned on known day type (minimum 275 calibration scores). Because of temporal dependence, drift and final refitting, these intervals do not have an exact split-conformal coverage guarantee. Actual coverage and width are reported on untouched chronological target rows, including separately by zone type and day type. February was previously reviewed descriptively and is not completely blind.

SHAP uses a sampled Monte Carlo interventional permutation Shapley approximation (64 test rows and 12 paths per fold, sampled training backgrounds). The persistence anchor is its own player, and the explained output is clipped occupancy. Paths telescope; correlated inputs may produce unrealistic combinations. The saved estimator files are monthly models, not a live forecasting service. The failed Gate 3 saturation classifier is not included in the app.

### App data contract

`app/data/manifest.json` indexes daily gzip-compressed JSON chunks (one per test date and horizon). Each chunk is hour-major, using the fixed ordering in `zones.json`; occupancy integers are fractions scaled by 10,000 (e.g. 2870 = 28.70%). `actual`, `prediction`, `lower`, `upper`, `method` and `flags` arrays align exactly. After the Gate 4 revision, `prediction/lower/upper` are standalone ML predictions and separately calibrated ML intervals; `method` is always 2 (ML). `adaptive_prediction`, `adaptive_lower`, `adaptive_upper`, `adaptive_method` retain the previously exported adaptive experiment. `reference_days` and `reference_mode` are one entry per hour, describing day-type median/scaled reference candidates; they are actually used only by adaptive method 1, not by the persistence/ML methods.

`low_confidence` and bit 32 of `flags` mark retrospective display rows with observed/predicted/latest occupancy ≥80%, saturation, incident/flatline, or as-of quality warnings (streak ≥24, absolute gap ≥30 pp). `low_confidence_asof` is the forecast-time subset using only past measurements and the prediction; the retrospective flag is never a model input. These are conservative warnings, not calibrated probabilities of error. `typical_day_profiles.json.gz` contains eight fold-specific training-only profiles, by day type, zone-major with 24 hourly basis-point values and supporting counts; null means no eligible training observations. `daily_network.csv` contains all 181 historical calendar days, raw and clean capacity-weighted occupancy and utilisation (fractions), calendar tags and flag counts. These are descriptive actuals, not predicted data.

Coordinates are the average of source station coordinates in each zone, not polygon centroids. Ports come from the source filtered station inventory. `zone_types.csv` maps zone to fold-specific profile type; POI type is also in zones.json. `metrics.csv`, `factor_scorecard.csv` and `interval_coverage.csv` contain compact grouped measurements, including ML-only interval coverage after the revision. A future offline app can load the selected daily gzip file and decompress it locally, without a server database or remote data service. Browser file-URL restrictions may require serving the static directory via a local HTTP server. No dashboard is built in this gate.

## Gate 3 numerical diagnosis (Gate 4 revision)

The original Gate 3 2.267 pp score is reproduced in the diagnostic only, using the original mixed precision subtraction: float32 observed target minus float64 anchor. This created minute nonzero residuals even when occupancy had not changed, altering the absolute-loss gradient and model fit. Gate 3 source now uses consistently typed anchors; the four corrected Gate 3-equivalent folds are recorded in `reports/gate4/protocol_diagnosis.csv`. Historical Gate 3 reports are retained as original experimental records, not the corrected reference. The consistent float32 and float64 full-row Gate 4 results agree at reported precision. See `reports/gate4/PRIMARY_REVISION.md` for the controlled bridge, coverage and final decision.

## Illustrated Shenzhen map upgrade

The existing forecast exports are unchanged. The map is a contemporary OpenStreetMap illustration and not a reconstruction of the 2022 road network. No artwork or game assets are copied.

### Build the real map once on Windows

Extract the updated project completely. Open the folder containing README.md in VS Code, then open Terminal > New Terminal:

```powershell
python -m pip install requests "shapely>=2.0"
python build/make_basemap.py
```

The builder reads the 275 zone coordinates, adds 5% of the extent on each side, and uses the **Overpass API** in sequential tiles. It requests coastline, inland water, green and built-up land uses, major and tertiary roads, railways and available district boundaries/labels. It does not request buildings by default; optional --buildings adds them only if the size budget permits.

The builder writes six SVG layers for each of two zoom levels and two palettes (24 SVG files plus basemap.json), plus the offline app's basemap-manifest.js. All coordinates use EPSG:3857 and an exact shared projected extent. The manifest tracks the actual source feature counts, date and five reference zone projections. The rendered layer budget is checked against 15 MB; geometry is simplified further if needed. No network access is required in the app after the map is built.

Allow approximately 5–20 minutes on a healthy public API, potentially much longer during busy periods. Overpass is shared infrastructure; timeouts, excessive results, and rate limits are normal. The script pauses, retries with backoff, and subdivides a tile when it cannot complete. Completed tiles are cached in build/osm_cache and reused on rerun. If it fails, wait and run the same command again. To reduce request sizes, use:

```powershell
python build/make_basemap.py --tile 0.12
```

If the default Overpass endpoint remains unavailable, use a trusted operational Overpass endpoint with --endpoint followed by its interpreter URL. Do not repeatedly hammer a rate-limited public server. To refresh a completed map, move the old build/osm_cache folder aside and rerun. The cache is not needed for offline viewing.

When the builder reports "Published", double-click index.html again. Driver defaults to Day and Operator to Night. Scroll or double-click to zoom; drag to pan; click a cluster to zoom in; individual dots appear at zoom 2.2x; Shift-drag between individual dots to compare, or use Compare zones. Reset view returns to overview. Use Collapse to declutter both floating panels. The replay date strip and time slider have their own reserved bottom row. The map legend always stays above it.

If generation has not succeeded, the application explicitly labels the schematic fallback; it never pretends to show actual roads or a district boundary. Generated map images are cached and composited locally, with canvas charging dots using the identical coordinate transform. OSM data © OpenStreetMap contributors, available under the Open Database License: https://www.openstreetmap.org/copyright . Note the printed attribution in the rendered map.

### Optional real-browser acceptance and screenshot capture

```powershell
python -m pip install playwright
python -m playwright install chromium
python build/test_map_browser.py
```

This opens file:// and loopback HTTP independently, checks the 10 seeded spot checks and the low-confidence warning, tests the shared coordinate transform at multiple zoom settings, tests the replay dock at 1366x768 and 1920x1080, captures Driver and Operator in both palettes and one zoomed view, and measures requestAnimationFrame FPS while playing a full day at individual-zone zoom. See build/map_browser/results.json and screenshots. If the OSM build is not complete, screenshots are explicitly of the schematic fallback, not actual geography. The supplied geometry and DOM tests do not substitute for these browser measurements.

### Status of this delivery

Public Overpass requests returned HTTP 406, 429, non-JSON and HTTP 502 capacity responses. No real OSM layers were obtained; the placeholder remains until you run make_basemap.py on your PC. Five source zone locations were mathematically verified against independent Web Mercator calculations; actual roads/landmarks cannot be visually verified without downloaded OSM geometry. The generated-layer renderer was tested using a synthetic coastline fixture that is not placed in the app. The 240 daily forecast files and model results remain unchanged.
