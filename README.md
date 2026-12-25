<div align="center">

# ⚡ EV SENTINEL

### An electric city, replayed one hour at a time.

**Explore Shenzhen's charging network in 3D. Find a quieter charger. Rewind the city. Test the prediction against reality.**

<br />

[**How to run**](#how-to-run) · [Explore the experience](#the-experience) · [See the model results](#the-numbers-behind-the-map) · [Under the hood](#under-the-hood)

<br />

<img src="docs/screenshots/shenzhen-3d.png" alt="EV Sentinel 3D Shenzhen map with coloured charging-zone clusters and hourly replay controls" width="100%" />

<br />

<sub>Shenzhen, China · Historical charging replay · Works offline</sub>

</div>

<br />

| **275** | **1.19 million** | **1.58 million** | **552,315** |
| :---: | :---: | :---: | :---: |
| Charging zones | Source zone-hour observations | Archived forecasts | Mapped road segments |

> A charging dashboard shouldn't just tell you how busy a station is. It should let you explore **where** the congestion was, **when** it might ease, and **how much to trust** the prediction.

EV Sentinel combines machine learning, SQL analytics, geospatial rendering and offline road routing. The result is an interactive reconstruction of Shenzhen's EV charging network—not a static spreadsheet of metrics.

---

## How to run

**The dashboard is ready to run.** All historical replay data, map assets and offline routing files are included. You do not need to install Python, MySQL, or download datasets just to explore the dashboard.

### Option 1 — Download and open (easiest)

1. On this GitHub repository, click **Code → Download ZIP**.
2. Extract the ZIP into a folder on your computer.
3. Open the extracted `ev-sentinel-main` folder.
4. Double-click **`index.html`** to launch EV Sentinel in a modern desktop browser.
5. Choose **Driver** or **Operator**, select a replay date and time, and click **3D** in the map toolbar.

### Option 2 — Clone using Git

Open CMD, PowerShell or a terminal in the folder where you want the project:

```bash
git clone https://github.com/AtharvaDurge/ev-sentinel.git
cd ev-sentinel
```

Open `index.html` from that folder. On Windows, you can also run:

```cmd
start index.html
```

### If the dashboard does not load

Some browsers restrict opening local files. If this happens, use the included local-server launcher (requires [Python](https://www.python.org/downloads/)):

1. Double-click **`Run.cmd`** in the project root and keep the CMD window open.
2. Visit **[http://127.0.0.1:8765/index.html](http://127.0.0.1:8765/index.html)** in your browser.
3. Press **Ctrl + C** in the server window when you are finished.

Alternatively, from the project root:

```bash
python -m http.server 8765 --bind 127.0.0.1 --directory app
```

> A browser with WebGL support is recommended for 3D mode. The 2D view is available if WebGL is unsupported. MySQL is optional and intended for SQL analytics; the replay itself runs offline. See [advanced setup](#advanced-setup-and-controls) to import the database or reproduce the research.

---

## The experience

### 🚗 Drive through the charging network

<img src="docs/screenshots/sports-ev-route.png" alt="Green sports EV, selected charging zone and estimated road route inside the 3D driver view" width="100%" />

Place your EV on a mapped road, choose a search radius, and compare nearby zones by distance or predicted busyness. Select a zone to see the available mapped route, estimated free ports, hourly occupation profile and forecast range.

**Battery-aware charge planner:** enter your current battery %, edit the vehicle assumptions, and compare the nearest, cheapest and quietest reachable zones. The recommended mapped route is selected automatically. See estimated arrival charge, travel and charging times, total cost in yuan using the replay-hour UrbanEV tariffs, and predicted free ports. The planner uses a 5% reserve and checks nearby zones in batches of 12. [Planner calculations and tariff converter](docs/charging-planner.md).

- Switch between **2D and 3D**, day and night.
- Play back a historical day, one hour at a time.
- Zoom and orbit around the terrain; a green sports EV stays aligned to the road.
- Drive the estimated route with an animated car.
- Reveal the actual occupancy and see whether the forecast was right.

The nearby list uses straight-line distances; the selected route uses the road network. Estimated free ports are not reservations.

### 🛰️ See the city like an operator

<img src="docs/screenshots/operator-3d.png" alt="Operator view of Shenzhen, with a city-wide view of charging zones and network metrics" width="100%" />

Instead of navigating to a charger, monitor the entire network: port-weighted occupancy, utilisation, clusters of pressured or underused zones, calendar heatmaps and forecasting errors. Individual 3D charging stations appear at closer zoom, and optional metric columns show relative intensity.

### 🔬 Open the Evidence Lab

<img src="docs/screenshots/evidence-lab.png" alt="Evidence Lab showing model comparisons and forecasting error metrics" width="100%" />

Every primary forecast has a historical counterpart. The Evidence Lab exposes baseline comparisons, feature ablation experiments, holiday effects, anomaly audits and the scenarios where prediction intervals fail. It is designed to make the modelling choices inspectable, including experiments that were rejected.

---

## The numbers behind the map

**Dataset:** UrbanEV Shenzhen — 275 charging zones, hourly observations from **1 September 2022 to 28 February 2023**. The interactive replay covers **1 November 2022 to 28 February 2023**, with 1-hour and 24-hour lead forecasts.

The primary model is scikit-learn's **Histogram Gradient Boosting Regressor**, learning a residual relative to the latest available occupancy. Calendar, recent observations and zone features are evaluated chronologically rather than randomly shuffling time-series data.

### Does the model actually beat simple baselines?

| Forecasting method | 1 hour MAE ↓ | 24 hours MAE ↓ |
| :--- | ---: | ---: |
| Latest available occupancy | 2.956 | 6.535 |
| Same time last week | 7.959 | 7.959 |
| Similar-day scaled baseline | 5.030 | 6.276 |
| **Primary ML model** | **2.524** | **5.777** |
| Experimental adaptive selector | 2.695 | 5.876 |

<sub>MAE in occupancy percentage points, pooled across 729,184 clean test rows per horizon over four chronological monthly folds. Lower is better. [Full results](analytics/reports/gate4/RESULTS.md) · [Numerical audit](analytics/reports/gate4/PRIMARY_REVISION.md).</sub>

The primary model reduces error by **14.6%** against the latest-observation baseline at 1 hour and **8.0%** against the strongest tested simple 24-hour baseline.

### What the data taught us

- Last week's occupancy is a poor universal predictor: holidays disrupt repeating patterns.
- Recent occupancy is particularly informative; weather and tariffs add little incremental forecasting value in these experiments.
- The adaptive selector and saturation classifier did not justify replacing the standalone model.
- Nominal 90% forecast intervals cover about **89.5%** and **89.4%** of clean observations at 1 and 24 hours respectively, but coverage degrades sharply near saturation. Uncertainty is shown rather than hidden.

[Read the research methodology](docs/methodology.md) · [Factor analysis](analytics/reports/gate3/RESULTS.md)

---

## Under the hood

<table>
<tr>
<td width="50%" valign="top">

### The mapping engine

**WebGL + JavaScript** render Copernicus elevation, real OpenStreetMap road geometry and a regional Natural Earth context. The map transitions from grouped charging zones to individual station models as you zoom.

</td>
<td width="50%" valign="top">

### The routing engine

**Offline A*** searches a directed road graph with mapped turn restrictions, barriers and access rules. Grade separation distinguishes bridge decks from ground-level roads; route distances and endpoint access gaps are shown separately.

</td>
</tr>
<tr>
<td valign="top">

### The forecasting engine

**Python, pandas, NumPy and scikit-learn** support data auditing, lagged features, chronological model training, comparison against baselines, and frozen forecasts.

</td>
<td valign="top">

### The data engine

**MySQL** stores relational zone, time, observation, forecast and evaluation data. SQL joins, indexed queries, window functions and views power an optional verified export back to the offline application.

</td>
</tr>
</table>

### From data to dashboard

```mermaid
flowchart LR
    A["UrbanEV dataset"] --> B["Data audit and feature engineering"]
    B --> C["Chronological ML forecasts"]
    C --> D["Frozen replay and model metrics"]
    A -. optional raw import .-> E[("MySQL analytics")]
    D -. import and verify .-> E
    E -. verified export .-> F["Local data compiler"]
    D --> F
    F --> G["EV Sentinel"]
    H["OSM road graph + Copernicus DEM"] --> G
    G --> I["Driver / Operator / Evidence Lab"]
```

Rendering and routing stay on the device. Precomputed spatial road tiles, cached geometry, terrain culling, marker clustering and a background routing worker reduce work during camera motion and path selection. The worker has a synchronous fallback if browser policy blocks it.

**Routing snapshot:** 512,400 nodes · 552,315 graph segments · 4,575 forbidden turn pairs · 77 forbidden sequences. [Import report](tools/build/pbf_routing_report.json) · [3D performance](docs/3d-performance.md) · [Road levels](docs/grade-separated-roads.md).

### Technology stack

| Layer | Technology |
| :--- | :--- |
| Data science | Python 3.12, pandas, NumPy |
| Machine learning | scikit-learn — histogram gradient boosting |
| Database | MySQL 8, SQL, mysql-connector-python |
| Frontend and charts | HTML, CSS, vanilla JavaScript, D3.js |
| Geospatial rendering | Canvas 2D, native WebGL, geographic projections |
| Maps and terrain | OpenStreetMap, Copernicus DEM, Natural Earth |
| Routing and performance | A* search, directed road graph, spatial tiles, Web Workers |
| Testing & reproduction | Python unittest, Node.js regression checks, Chrome WebGL checks |

---

## Advanced setup and controls

| Action | Control |
| :--- | :--- |
| Play / pause replay | Space |
| Step through hours | Left / right arrow |
| Zoom map | Scroll wheel or + / − |
| Orbit 3D terrain | Shift + drag |
| Move across map | Drag |
| Locate a charging zone | Select a nearby list item or a map icon |

<details>
<summary><strong>Optional: set up MySQL and inspect the data yourself</strong></summary>

<br />

Start your local MySQL 8 server, then run from the repository root:

```cmd
tools\scripts\Setup_MySQL.cmd
```

For the original six-month source archive as well:

```cmd
tools\scripts\Setup_MySQL.cmd --archive "C:\path\UrbanEV-authors-processed-data.zip"
```

Enter your existing MySQL password at the prompt. It is not saved in the repository.

Open [analytics/database/analysis.sql](analytics/database/analysis.sql) in MySQL Workbench. The schema includes **792,000 replay observations** and **1,584,000 forecast rows** across both horizons. The optional raw archive adds 1,194,600 source zone-hours.

For example, find the five quietest predicted zones at a particular replay moment:

```sql
SELECT zone_id, predicted_occupancy, estimated_free_ports
FROM ev_sentinel.v_replay
WHERE horizon = 1
  AND target_at = '2022-11-05 08:00:00'
ORDER BY predicted_occupancy
LIMIT 5;
```

The tested SQL round-trip regenerated all 250 compiled JavaScript data files byte-for-byte in the original validation, without changing the original model results. The later folder reorganization only changed the evidence source path labels. [Database guide](docs/database.md) · [SQL validation](analytics/database/validation.json).

</details>

<details>
<summary><strong>Optional: reproduce the research or regenerate maps</strong></summary>

<br />

Use the original UrbanEV source archive and the [research reproduction guide](docs/methodology.md) for chronological training, data audits and evaluation. Rebuilding geographic assets requires additional source data; normal replay does not.

- [Map maintenance](docs/map.md)
- [3D terrain setup and controls](docs/3d-map.md)
- [Full OSM road import](docs/full-road-routing.md)
- [Dependency-free PBF importer on Windows](docs/pbf-import-recovery.md)

</details>

---

## Project layout

```text
ev-sentinel/
├── app/                 Interactive replay, 3D map and frozen data
├── analytics/
│   ├── pipeline/        Data audits, forecasting and research tests
│   ├── database/        MySQL schema, import/export and SQL analysis
│   └── reports/         Forecast metrics, ablations and audits
├── tools/
│   ├── build/           Map and data compilers, routing and validation
│   └── scripts/         Windows setup launchers
├── docs/                Methodology, screenshots and technical guides
├── .gitignore
├── README.md
├── Run.cmd              Optional local server
├── index.html           Application entry point
└── requirements.txt
```

## Scope & attribution

- This is a **historical research replay**, not a live EV charger finder, reservation service or turn-by-turn navigation product.
- Zone IDs are the original dataset identifiers; each marker represents an aggregate zone, not a verified individual station entrance.
- Road routes are estimates within the imported graph. Regional road completeness, restrictions, current accessibility and exact bridge heights are not guaranteed. Contemporary geography is not a verified reconstruction of 2022–23 roads.
- Results cover one city and a limited observation period; they do not establish general accuracy for other cities or future traffic.
- Map data: [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), [Copernicus DEM and Natural Earth credits](app/basemap/CREDITS.txt). [Data and methodology](docs/methodology.md).

---

<div align="center">

**EV Sentinel** · Where data science meets the electric city.

<sub>Built to explore, measure and question—not just display.</sub>

</div>
