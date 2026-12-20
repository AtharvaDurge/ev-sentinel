<div align="center">

# EV Sentinel

### Replay Shenzhen's EV chargers, one hour at a time.

Pick a moment. See what the model *thought* would happen. Then see what *actually* did.

![EV Sentinel](docs/screenshots/drivermain.png)

**[Run it](#run-it)** · **[What I found](#what-i-found)** 

</div>

---

## Two ways in

<table>
  <tr>
    <td width="60%"><img src="docs/screenshots/homepage.png" alt="Start screen"></td>
    <td width="40%"><img src="docs/screenshots/driver1.png" alt="Zone drawer"></td>
  </tr>
</table>

**🚗 Driver:** *Where should I have charged?* Click a mapped road to place your car. Explore every charging zone within a selectable distance radius, sort by distance or predicted busyness, and click a result to locate it and open its forecast.

**🔌 Operator:** *Where was capacity under pressure?* See busy and idle zones across the city, ranked by size.

Both are one switch apart, and both come with an **Evidence Lab** that shows how far to trust each forecast.

![Operator](docs/screenshots/operatormain.png)

## What I found

Built on 275 charging zones and 1.19 million hourly readings from Shenzhen (Sep 2022 to Feb 2023).

- **Beats the simple guesses, modestly.** About 15% better than "same as last hour" for the next hour, and about 8% better a day ahead.
- **"Same as last week" is a bad guess.** It was the worst baseline by far, because holidays break the pattern.
- **Festivals aren't "more crowd".** Spring Festival dropped network occupancy by about 5.6 points.
- **Weather and price barely mattered** once recent occupancy was known.
- **The data has weird days.** On 9 Dec 2022, ports looked 55% busy while almost nothing was charging. I flagged it and didn't hide it.
- **It's weakest when zones are nearly full**, so the app shows a warning there instead of a confident band.

Things that failed (a saturation classifier, an adaptive switch) are documented too.

## Run it

No Python, no internet, no install.

1. Download the repo and **extract it** to a normal folder.
2. Double-click **`index.html`**.

If the page is blank, double-click **`Run.cmd`** and open `http://127.0.0.1:8765/index.html`.

`Space` play/pause · `←` `→` step by hour · `Esc` close panel

## Good to know

- It's a **historical replay**, not a live station finder.
- One city, six months, one Spring Festival. Treat holiday results as hints.
- "Occupancy" means busy ports, not how many people wanted to charge.

## Under the hood

Python for the research (data audit, calendar, factor tests, gradient boosting forecasts). Vanilla JS + D3 for the app. The map is pre-rendered from OpenStreetMap and Copernicus terrain, so everything works offline.

```
app/        the web app + data + map layers
pipeline/   research code with tests
reports/    every number shown in the app
docs/       research notes
```
### Driver map interaction
- Click a visible mapped motor road in the Shenzhen view; the car snaps to cached OpenStreetMap road geometry. Zoom in to select smaller mapped roads. Off-road clicks are rejected.
- The default 15 km radius includes all matching zones (not only the quietest). Distances and dotted connectors are straight-line estimates, not routes. Selecting a zone does not move your car.
- Road geometry is bundled in the app; if regenerating the basemap, the index is generated too. To rebuild it independently from an existing Overpass cache: `python build/make_road_index.py`.
- The road index covers the road classes included in the original OSM map, not every residential street or driveway; it is not a navigation-grade road network. No live GPS is used.

### Offline road routes
When a driver places a car on a mapped road and selects a zone, EV Sentinel calculates a road route through the bundled OpenStreetMap road graph. The blue line follows the road geometry; dashed endpoint links denote access gaps to the zone centroid. The nearby list uses straight-line distance, while the selected zone shows road-route distance. This is illustrative historical replay, not turn-by-turn navigation: only the cached road classes are included, current closures/turn restrictions and exact charger entrances are not known. A missing connection is reported rather than inventing a route. Rebuild using `python build/make_routing_graph.py` with the original Overpass cache.

The driver marker scales with the projected road width: a location dot at wide zoom and a compact isometric EV at closer zoom. This is an illustrative marker, not a physical scale or measured vehicle heading.

Routing checks directed road topology and compares nearby destination access points rather than blindly snapping the zone to a single road. Large legal/mapped detours are labelled; exact charger entrances, minor roads and turn restrictions are not present in the cached source. The car stays on its original road.

Driver routing can compare the clicked carriageway with an opposite one-way carriageway of the same named road and grade, within 45 projected metres. A substantially shorter route may assume departure on that other side; the displayed car shifts to that start and the drawer explains the assumption. Use “Keep clicked road side” to prohibit it. No crossing connector is invented. This is not live vehicle heading or legal turn guidance.
