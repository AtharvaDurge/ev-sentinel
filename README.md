<div align="center">

# ⚡ EV Sentinel

### Shenzhen's EV chargers, replayed one hour at a time.

*Pick a moment. See what the model thought would happen. Then see what actually did.*

<br>

![EV Sentinel](docs/screenshots/drivermain.png)

<br>

**[Run it](#run-it)** &nbsp;·&nbsp; **[What I found](#what-i-found)** &nbsp;·&nbsp; **[How it works](#how-it-works)**

</div>

<br>

## Two ways in

<table>
  <tr>
    <td width="60%"><img src="docs/screenshots/homepage.png" alt="Start screen"></td>
    <td width="40%"><img src="docs/screenshots/driver1.png" alt="Zone drawer"></td>
  </tr>
</table>

**🚗 Driver** — *Where should I have charged?*
Drop your car on any mapped road, set a radius, and see every nearby zone ranked by distance or predicted busyness. Tap one and the road route and its forecast open up.

**🔌 Operator** — *Where was capacity under pressure?*
Watch busy and idle zones light up across the city, ranked by size.

Flip between the two anytime. Both come with an **Evidence Lab** that shows how far each forecast can be trusted.

![Operator](docs/screenshots/operatormain.png)

<br>

## What I found

275 zones. 1.19 million hourly readings. Sep 2022 to Feb 2023.

| | |
|---|---|
| **Beats the simple guesses, modestly** | ~15% better than "same as last hour" for the next hour, ~8% better a day ahead |
| **"Same as last week" is a trap** | Worst baseline by far. Holidays break the pattern |
| **Festivals ≠ more crowd** | Spring Festival *dropped* network occupancy by ~5.6 points |
| **Weather and price barely matter** | Once recent occupancy is known, they add almost nothing |
| **Some days are just weird** | On 9 Dec 2022, ports looked 55% busy with almost nothing charging. Flagged, not hidden |
| **Weakest when zones are nearly full** | The app shows a warning there instead of a confident band |

The experiments that failed (a saturation classifier, an adaptive switch) are written up too.

<br>

## Run it

No Python. No internet. No install.

1. Download the repo and extract it.
2. Double-click **`index.html`**.

Blank page? Double-click **`Run.cmd`**, then open `http://127.0.0.1:8765/index.html`.

> `Space` play / pause &nbsp;·&nbsp; `←` `→` step by hour &nbsp;·&nbsp; `Esc` close panel

<br>

## How it works

**Driver mode** snaps your car to the bundled OpenStreetMap road network and routes to the selected zone, fully offline. The list ranks by straight-line distance; the selected zone shows the road distance. It's a replay, not turn-by-turn navigation.

**The research** is Python: data audit, calendar features, factor tests, gradient boosting forecasts. The app is vanilla JS and D3, and the map is pre-rendered from OpenStreetMap and Copernicus terrain, so it all runs offline.

```
app/        web app, data, map layers
pipeline/   research code and tests
reports/    every number shown in the app
docs/       research notes
```

<br>

## Good to know

- A historical replay, not a live station finder.
- One city, six months, one Spring Festival. Read holiday results as hints.
- "Occupancy" means busy ports, not how many people wanted to charge.
## 3D terrain mode

Select **3D** in the map toolbar to explore Shenzhen's real elevation with an orbit camera, charging-zone models, a green EV, route animation and operator metric columns. The original **2D** map remains available. No model results or replay dates have changed.

[3D controls, terrain sources, optional building download and validation](docs/3d-map.md)
