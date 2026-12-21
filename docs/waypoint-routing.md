# Waypoint routing update

This patch replaces only routing/UI code and the road downloader. It does not change the forecasts, data exports, basemap assets, MySQL database or trained models.

## Required one-time rebuild (Windows)

Open Command Prompt in the EV project directory:

    python tools\build\expand_road_network.py --tile 0.06 --timeout 90

This downloads OSM residential, unclassified, living-street, service, and major road ways, plus turn relations, into tools/build/osm_cache. It resumes saved tiles and keeps the old graph if any required tiles fail. Run the same command again after a failure. It writes app/js/routing-graph.js and app/js/road-geometry.js only after validating local-road coverage. Internet is needed only for this rebuild; the resulting app works offline.

If the main endpoint fails, try:

    python tools\build\expand_road_network.py --tile 0.06 --timeout 90 --endpoint https://overpass.private.coffee/api/interpreter --fallback https://overpass-api.de/api/interpreter

Do not switch tile size mid-run unless necessary, as tile cache filenames depend on bounds. Expected runtime depends on Overpass and connectivity.

## Routing behaviour

- Uses shortest mapped path on directed OSM topology for candidate road access points. A road crossed visually is not automatically a legal junction.
- The start can move to a nearby connected junction approach or a matching opposite carriageway, because the car is a simulated starting position. Select "Keep clicked road side" to keep the originally chosen side.
- Destination candidates are bounded and access gaps explicitly penalised. If the nearest approaches are disconnected, other nearby road approaches are tested.
- Blue: normal mapped path. Amber: unusually long mapped detour, reversal overlap, controlled-access road, or uncertain charger entrance. A dashed gap is not a drivable road. If there is no connected road path, only a neutral dashed direction indicator is shown.
- 2D and 3D render the same route and car departure; the 3D charger click target includes its height, and the view fits the selected route.
- The route is NOT certified road navigation: OSM data can omit or misrepresent roads, traffic restrictions, lane directions, and actual charging entrances. A charging zone centre is not a verified driveway. Node-via restrictions are supported; conditional/via-way restrictions are not fully represented.

## Verification

From the project root with Node installed:

    node tools/build/test_strict_route.mjs
    node tools/build/test_shortest_path.mjs
    node tools/build/test_expressway.mjs
    node tools/build/test_waypoint_regression.mjs

Included test JSON was generated on the incomplete pre-rebuild graph, not the future download. 3D test uses a simulated DOM/WebGL API; it is not a real GPU test.
