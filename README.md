<div align="center">

# EV Sentinel

### Replay Shenzhen's EV chargers, one hour at a time.

Pick a moment. See what the model *thought* would happen. Then see what *actually* did.

![EV Sentinel](docs/screenshots/drivermain.png)

**[Run it](#run-it)** · **[What I found](#what-i-found)** · **[Research notes](docs/RESEARCH_NOTES.md)**

</div>

---

## Two ways in

<table>
  <tr>
    <td width="60%"><img src="docs/screenshots/homepage.png" alt="Start screen"></td>
    <td width="40%"><img src="docs/screenshots/driver1.png" alt="Zone drawer"></td>
  </tr>
</table>

**🚗 Driver:** *Where should I have charged?* Click anywhere on the map and get the five quietest chargers nearby.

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

