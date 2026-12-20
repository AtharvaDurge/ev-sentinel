# EV Sentinel

**An offline, map-first EV charging occupancy forecasting system for Shenzhen.**

EV Sentinel turns historical charging-network observations into a visual replay of how busy 275 charging zones were expected to be. Drivers can compare quieter places and times to charge; operators can explore congestion, spare capacity and forecast uncertainty. The Evidence Lab exposes the evaluation behind every forecast.

> **Historical replay, not live availability.** The source observations span **1 Sep 2022 – 28 Feb 2023**. Forecasts in the app cover **1 Nov 2022 – 28 Feb 2023**, at 1-hour and 24-hour lead times. No connection to live chargers or reservation system is provided.

## Explore the app

| Driver | Operator | Evidence Lab |
| --- | --- | --- |
| Find quieter nearby zones | Explore pressure and spare capacity | Compare models against baselines |
| Replay a day on the map | Review daily network activity | Inspect factor ablations and holiday effects |
| Compare two charging zones | Examine forecast errors and incidents | Review interval coverage and limitations |
| Reveal recorded occupancy | Inspect individual zone predictions | Trace numerical corrections and rejected experiments |

The map includes offline Shenzhen terrain and streets, regional and world context, Day/Night palettes, zoomable markers and readable place names. Geographic context outside Shenzhen does not imply forecast coverage there.

## Run locally

**Windows: double-click `index.html`** after cloning or extracting the repository. The app uses locally bundled JavaScript, maps and prediction files; no build step, internet, Docker or model training is required.

If your browser restricts local scripts, run `Run.cmd` and open `http://127.0.0.1:8765/index.html`. Python must be installed for this optional local server.

- Choose Driver or Operator; select the forecast target date, hour and lead time.
- Press **Space** to play the day, **Left/Right** to step through hours, and **Esc** to close the zone drawer.
- Use **World** to zoom out and **Shenzhen** to return. Scroll to zoom, drag to pan and select a zone for its time series.

See [Demo guide](docs/demo.md) for a short walkthrough.

## Project at a glance

| Parameter | Value |
| --- | --- |
| Source dataset | UrbanEV, Shenzhen |
| Spatial coverage | 275 charging zones |
| Source date range | September 2022 – February 2023 (181 days) |
| Prediction replay | November 2022 – February 2023 (120 days) |
| Prediction target | Occupied ports / installed port capacity |
| Forecast horizons | 1 hour and 24 hours |
| Primary model | Histogram Gradient Boosting Regression of occupancy residuals |
| Validation | Monthly expanding chronological training, clean and all-row evaluation |
| Delivery | Static offline HTML, CSS, JavaScript and D3 |

Each replay month uses a model fitted on earlier eligible data. At any target hour the forecast uses information available at its issue time, not target-hour observations. The app shows the frozen standalone ML forecast; actual occupancy is displayed separately for retrospective comparison. Estimated free ports are not reservations.

## Forecast performance

Pooled clean test rows (729,184 per horizon); mean absolute error in **occupancy percentage points**, lower is better.

| Method | 1 hour ahead | 24 hours ahead |
| --- | ---: | ---: |
| Latest available observation | 2.956 | 6.535 |
| Same hour last week | 7.959 | 7.959 |
| Day-type median | 6.317 | 6.317 |
| Scaled similar-day reference | 5.030 | 6.276 |
| Adaptive selector | 2.695 | 5.876 |
| **Standalone ML** | **2.524** | **5.777** |

Source: [pooled evaluation results](reports/gate4/pooled_metrics.csv), clean overall rows. Standalone ML is the primary forecast because it outperformed the adaptive experiment on these pooled clean comparisons. These are retrospective results for one city, not guarantees of future performance. The nominal 90% intervals have weaker measured coverage at some high-occupancy conditions; forecasts near capacity are marked with a caution.

Read the [final numerical and interval audit](reports/gate4/PRIMARY_REVISION.md) for the corrected floating-point comparison and calibration discussion. The saturation classifier was not shipped because it did not meet the acceptance criterion.

## Architecture

```mermaid
flowchart LR
    A[UrbanEV observations] --> B[Data audit and quality flags]
    B --> C[Chronological feature engineering]
    C --> D[Baseline and ML evaluation]
    D --> E[Frozen predictions and intervals]
    E --> F[Offline data compiler]
    F --> G[Driver and Operator maps]
    D --> H[Evidence Lab]
```

## Repository structure

```text
ev-sentinel/
├── app/                       # Offline web application
│   ├── basemap/                # Shenzhen map layers and attribution
│   ├── css/                    # Interface styling
│   ├── data/                   # Frozen exports and runtime data shards
│   ├── js/                     # UI, map, Evidence Lab and bundled D3
│   └── index.html              # Application entry point
├── pipeline/                  # Data audit, feature models and ML experiments
├── reports/                   # Reproducible evaluation evidence
│   ├── gate2/                  # Dataset quality and event analysis
│   ├── gate3/                  # Factor and baseline experiments
│   └── gate4/                  # Final models, metrics and uncertainty audits
├── build/                     # Data/map generation and verification scripts
├── docs/                      # Demo, methodology, map maintenance and history
├── scripts/                   # Optional map-generation launcher
├── .gitignore
├── README.md
├── requirements.txt           # Research pipeline dependencies
├── Run.cmd                    # Optional offline HTTP launcher
└── index.html                 # Double-click entry point
```

## Reproducibility and documentation

- [Research methodology and reproduction](docs/methodology.md)
- [Map maintenance and geographic sources](docs/map.md)
- [Quality checks](docs/validation/QUALITY.md) and [map checks](docs/validation/MAP_QUALITY.md)
- [Gate 3 experiments](reports/gate3/RESULTS.md) and [Gate 4 results](reports/gate4/RESULTS.md)
- [Final map UI test results](build/map_style_test_results.json)

The frozen app data and map assets are intentionally versioned so a fresh clone works offline. Raw UrbanEV archives, temporary map downloads, model binaries and Python caches are excluded by `.gitignore`. Regenerating the research models requires the original source archive; it is not necessary to run the website.

## Data and map credits

- **UrbanEV**: historical charging observations, zone inventory and associated variables. See the methodology and archived research notes for source and protocol details.
- **OpenStreetMap contributors**: detailed Shenzhen geography; attribution and license information in [map credits](app/basemap/CREDITS.txt).
- **Natural Earth**: offline regional and world geography.
- **Copernicus DEM**: terrain relief. Source, notice and disclaimer in the map credits.
- **D3**: locally bundled visualisation library; [license](app/js/vendor/LICENSE-D3.txt).

The basemap is contemporary geography used to locate historical zone observations, not a reconstruction of 2022 streets. The forecast concerns observed occupancy, not unconstrained demand, waiting queues or real-time charger status.
