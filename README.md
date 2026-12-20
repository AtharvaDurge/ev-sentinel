<div align="center">

# EV Sentinel

**A time machine for Shenzhen's EV chargers.**
Pick any hour from Nov 2022 to Feb 2023, see what the model forecast for every charging zone, then reveal what really happened.

![Python](https://img.shields.io/badge/python-3.12-3776AB?logo=python&logoColor=white)
![D3](https://img.shields.io/badge/D3.js-7.9-F9A03C?logo=d3dotjs&logoColor=white)
![Offline](https://img.shields.io/badge/runs-100%25%20offline-2ea44f)
![Data](https://img.shields.io/badge/data-UrbanEV%20Shenzhen-0a7ea4)
![License](https://img.shields.io/badge/license-MIT-lightgrey)

![EV Sentinel driver mode](docs/screenshots/drivermain.png)

</div>

---

## The idea

Most EV dashboards are a wall of charts for nobody in particular. This one starts with a question:

> **Are you a driver, or do you run the chargers?**

| 🚗 Driver mode | 🔌 Operator mode |
|---|---|
| *Where should I have charged, and when?* | *Where will I be overloaded, and where am I wasting capacity?* |
| City map coloured by predicted busyness | Same map, sized by installed ports |
| Five quietest zones near any point you click | Port-weighted network occupancy, ranked zones |
| Plain-language zone cards, no jargon | Forecast vs actual with an uncertainty band |
| "Show me what really happened" reveal | Calendar heatmap that re-renders the whole city |

And behind both is the **Evidence Lab**, where every claim in the project has to survive being checked.

> It is a **historical replay**, not a live station finder. The predictions cover 1 Nov 2022 to 28 Feb 2023 and nothing in it talks to a real charger.

## Screenshots

<table>
  <tr>
    <td width="62%"><img src="docs/screenshots/homepage.png" alt="Start screen"><br><b>Start:</b> two audiences, one switch</td>
    <td width="38%"><img src="docs/screenshots/driver1.png" alt="Zone drawer"><br><b>Zone drawer:</b> forecast, typical day and estimated range</td>
  </tr>
</table>

![Operator mode](docs/screenshots/operatormain.png)

**Operator:** network pulse, pressured and underused zones, calendar heatmap and forecast quality, all one click away.

<!-- Add these when you have the files, then remove the comment markers:
![Calendar](docs/screenshots/calendar-heatmap.png)
![Map styles](docs/screenshots/map-styles.png)
![Play the day](docs/screenshots/play-the-day.gif)
-->

## What the project found

The app is the front end of a research study on Shenzhen's [UrbanEV](https://datadryad.org/dataset/doi:10.5061/dryad.np5hqc04z) data: **275 charging zones, 1,362 stations, 17,532 ports, 4,344 hours, about 1.19 million zone-hour readings** (1 Sep 2022 to 28 Feb 2023).

**The model beats the simple baselines, by a modest margin.**

| Forecast | Same hour last week | Last hour / best baseline | Gradient boosting |
|---|---:|---:|---:|
| Next hour (MAE, % points) | 7.96 | 2.96 | **2.52** |
| Same time tomorrow (MAE, % points) | 7.96 | 6.28 | **5.78** |

That is about 15% better than "same as the last hour" for the next hour, and about 8% better than the best baseline a day ahead. Evaluated chronologically on clean data (Nov 2022 to Feb 2023, 729,184 zone-hours). "Same as last week" is the worst option by far, which was the original reason for the project: last week may have been a festival.

**Festivals don't mean "more crowd".** During Spring Festival (21 to 27 Jan 2023) network occupancy dropped about 5.6 points. Golden Week went *up* in lifestyle zones and *down* in business/residential ones. There is only one of each holiday in the data, so these are associations, not laws.

**What matters depends on how far ahead you look.**

- *Next hour:* the gap between "occupied" and "actually charging" is the most useful signal (+0.19 pp when kept).
- *Day ahead:* a zone's own history and time-of-day patterns take over.
- *Weather and price:* add little once recent occupancy is known. That is not the same as "they don't affect charging", it means the last reading already carries most of their effect.

**The data has odd days, and the app shows them instead of hiding them.**

- **9 Dec 2022:** reported occupancy jumped to 55% while actual charging activity fell to under 4%. Possible reporting problem, cause unconfirmed.
- **1 to 3 Feb 2023:** 46 zones (1,230 ports) flipped from busy to zero at midnight, and 38 stayed at zero for three days.
- About **7.5%** of all readings sit in long flat runs that look like upstream forward-filling and are excluded from evaluation.

### What didn't work (and is in the repo anyway)

- **Saturation-risk classifier:** rejected. It beat persistence in three of four months, not February, so it is not shipped.
- **Adaptive forecaster** (switches between three methods by data quality): implemented, but standalone ML is better overall. Kept as an optional comparison.
- **Prediction intervals:** the 90% band covers about 90% on clean data, but only ~51% when occupancy is above 80% and ~21% at full capacity. The app shows a "less reliable, zone close to full" warning there instead of a confident band.
- **A numerical bug:** an early result of 2.27 pp turned out to be a float32/float64 mismatch that created fake non-zero residuals. Corrected to 2.63 pp, the final model sits at 2.52. Details in [`reports/gate4/PRIMARY_REVISION.md`](reports/gate4/PRIMARY_REVISION.md).

## Run it

You don't need Python, Docker, a server or internet.

1. Download or clone the repo. **Extract it to a normal folder** if you downloaded a zip.
2. Double-click **`index.html`** in the project root.
3. Pick *I'm driving* or *I run chargers*, choose a date (1 Nov 2022 to 28 Feb 2023), then an hour and a lead time.

**If your browser blocks local scripts** (some do), start the tiny built-in server:

```bash
# Windows: double-click Run.cmd, then open http://127.0.0.1:8765/index.html
# macOS / Linux:
cd app && python3 -m http.server 8765 --bind 127.0.0.1
```

**Keys:** `Space` play/pause · `←` `→` step by hour · `Esc` close the drawer · drag between two points (or *Compare zones*) to compare.

## How the "which past days count as normal?" part works

Your mentor's question, answered in the Evidence Lab:

- Every date is tagged: working day, weekend, public holiday, make-up working day, pre-holiday, anomaly. Dates come from the State Council's 2022 and 2023 notices.
- A baseline can be built from similar past days instead of "same hour last week", with a transparent list of which days were used and which were excluded.
- Models never see the future. Features use only what was known when the forecast was issued, and a leakage test suite enforces it.
- Weather is a *lagged* input. A separate "perfect weather" run exists only to show it would have changed almost nothing.
- Hand-picked factors are tested one group at a time by removing them and retraining, across four expanding monthly folds.

The full factor scorecard (1-hour and 24-hour) is in the app and in [`reports/gate4/factor_scorecard.csv`](reports/gate4/factor_scorecard.csv).

## How it's built

```
UrbanEV CSVs ─▶ cleaning + calendar + anomaly masks ─▶ factor tests ─▶ forecasts
                      (pipeline/gate2-4)                              │
                                                                      ▼
OpenStreetMap + Copernicus DEM ─▶ stylised basemap layers ─▶  offline web app
                (build/make_basemap.py)                       (vanilla JS + D3)
```

- **Model:** histogram gradient boosting that predicts a *correction* to the latest known occupancy, trained on all clean rows, retrained at each monthly cutoff.
- **Target:** occupied ports ÷ installed ports per zone (the raw file stores port counts, not percentages).
- **Intervals:** empirical residual quantiles from held-out weeks. Honest, not guaranteed.
- **App data:** 240 daily shards (one per test date and horizon) compiled to small `.js` files that load on demand, so nothing needs `fetch()` and `file://` works.
- **Map:** no tiles, no internet. Layers are pre-rendered from OpenStreetMap and a hillshade from Copernicus DEM, then panned and zoomed together with the zone dots.

## Repo layout

```
index.html           opens the app
Run.cmd              optional local server (Windows)
app/                 the web app, data shards and basemap layers
pipeline/            research code, gates 2 to 4, with unit tests
build/               data compiler, basemap builder, verification and tests
reports/             every number the Evidence Lab shows (CSV + notes)
docs/                research notes, screenshots
```

Deep technical notes (feature contract, leakage rules, evaluation policy) are in [`docs/RESEARCH_NOTES.md`](docs/RESEARCH_NOTES.md). A 10-step walkthrough is in [`DEMO_SCRIPT.txt`](DEMO_SCRIPT.txt).

## Reproduce the research (optional)

The app already contains frozen results. To rerun the pipeline you need the raw UrbanEV archive, which is **not** included here. Download it from the [UrbanEV dataset page](https://datadryad.org/dataset/doi:10.5061/dryad.np5hqc04z).

```bash
pip install -r requirements.txt
python -m unittest discover -s pipeline -p "test_gate*.py" -v
python pipeline/gate2.py --archive path/to/UrbanEV-main.zip
python pipeline/gate3.py --archive path/to/UrbanEV-main.zip
python pipeline/gate4.py --archive path/to/UrbanEV-main.zip
python pipeline/gate4_primary.py --archive path/to/UrbanEV-main.zip
python build/make_data_js.py        # rebuild app data shards
python build/verify_data.py         # check every shard value against the export
```

Rebuilding the basemap (`Build_Basemap.cmd` / `build/make_basemap.py`) needs internet, takes a while, and is **not** needed to run the app because the layers are committed.

## Limitations, plainly

- One city, six months, **one Spring Festival**. Holiday effects cannot be generalised.
- The UrbanEV files were already forward-filled upstream, so some leakage upstream can't be ruled out.
- "Occupancy" is how many ports are busy, **not** demand. When a zone is full, unmet demand is invisible.
- Forecasts are replayed from history. This is not a live service and shows no real-time availability or reservations.
- February was reviewed during analysis, so it is not a completely blind test month.
- Zone dots use the average of station coordinates in each zone, not polygon centroids. The dashed hull on the map is a schematic extent, not a city boundary.

## Credits

- **Data:** UrbanEV (Shenzhen). Check the dataset page for its licence and citation before reusing it.
- **Map:** © [OpenStreetMap](https://www.openstreetmap.org/copyright) contributors; terrain from Copernicus WorldDEM-30 (© DLR e.V. and © Airbus Defence and Space GmbH, provided under COPERNICUS by the EU and ESA); regional context from [Natural Earth](https://www.naturalearthdata.com/) (public domain). Full text in [`app/basemap/CREDITS.txt`](app/basemap/CREDITS.txt).
- **Charts:** [D3.js](https://d3js.org/) 7.9.0, bundled locally with its licence.
- Mentor feedback shaped the two-audience design and the factor study.

## Author

**Atharva Durge** · [@AtharvaDurge](https://github.com/AtharvaDurge)

## License

Code is released under the [MIT License](LICENSE). Data and map layers keep the licences listed above.
