# Battery-aware charging planner

In Driver mode, click a road to place the EV, enter current battery percentage and select **Find reachable zones**. Expand Vehicle & charging assumptions to edit the defaults: target 80%, capacity 50 kWh, full range 350 km, average speed 30 km/h, charger power 60 kW. The planner requires 5 percentage points of battery remaining on arrival. A battery below 20% displays a warning.

The planner first checks the 12 geographically nearest zones within the current search radius. Each candidate is checked using the existing mapped road router, with its selected road-side policy. Only valid road routes leaving at least the reserve qualify. **Check more nearby zones** extends the shortlist in batches of 12. No reachable zone means none of the checked candidates qualified, not that the entire city has no reachable zone.

- **Nearest:** minimum mapped road distance.
- **Cheapest:** minimum estimated charging cost to reach the target, using the price for the selected replay date and hour.
- **Quietest:** lowest predicted occupancy percentage. Ties favor more predicted free ports and shorter road distance.
- **Recommended:** the fastest estimated travel plus charging time among those three options with at least one predicted free port, when available. Otherwise the fastest option is offered with its availability warning. The recommended route is drawn automatically when the user plans again; manually selecting an alternative draws that route instead. Changing replay time refreshes scores without moving the user's selected route, while explicit replanning or expanding the shortlist can select a new recommendation.

The drawer displays road kilometres, estimated travel minutes, arrival battery, energy needed, charging minutes, total minutes, cost, and predicted free ports. A manually selected road route can also be inspected, with a warning when it does not leave the reserve.

## Calculations

- Arrival (%) = current (%) - (road km / full range km × 100)
- Energy (kWh) = capacity kWh × max(0, target (%) - arrival (%)) / 100
- Charging time (minutes) = energy / charger power × 60
- Travel time (minutes) = road km / speed × 60
- Total time = travel + charging
- Cost (yuan) = energy × (e_price + s_price), yuan/kWh

## Offline tariff data

The included `app/data/generated/prices.js` contains 792,000 zone-hour totals (120 replay days × 24 hours × 275 original zone IDs), derived from the author's processed UrbanEV CSVs. Both files are matched by timestamp and original zone ID, not column position. The generator checks the full replay date range; valid nonnegative tariff components are summed and encoded as little-endian Float64. Missing/invalid components are represented as unavailable, not free. The compiled file loads only when the planner is used.

Rebuild from the original ZIP, from the repository root:

    python tools/build/make_prices_js.py --archive "C:\path\UrbanEV-authors-processed-data.zip"

Or from the two extracted files:

    python tools/build/make_prices_js.py --e-price "C:\path\e_price.csv" --s-price "C:\path\s_price.csv"

No internet or database connection is needed to run the planner. Run its calculations/decoding tests with:

    node tools/build/test_charge_planner.mjs

## Limitations

This is a **historical replay**, not a live navigation or pricing system. All displayed travel/charging times, costs, and free ports are estimates. The selected replay hour is used for price and occupancy, not an inferred arrival hour. Constant speed, range and charger power are assumed. Waiting, charging losses, charge taper, seasonal range variation, changes in rates during the session, physical station access, and reservations are not modeled. Road distance is the mapped path, excluding an unverified gap to the zone centroid; existing route warnings remain visible. A zone is an aggregate of charging stations, not one charger. The 5% reserve is an illustrative simulation setting, not a safety guarantee.
