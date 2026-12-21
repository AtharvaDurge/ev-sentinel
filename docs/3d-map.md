# Interactive 3D Shenzhen

Open the existing `index.html` as usual, choose Driver or Operator, and press **3D** at the bottom of the map. Press **2D** at any time to restore the original map. No server, browser extension, CDN or new Python installation is needed. The bundled WebGL renderer and terrain assets are loaded on demand.

- Drag to orbit; choose Pan or hold Shift while dragging to move the camera. Scroll, use +/− or use Shenzhen to reset. World returns to the 2D world map.
- In Driver mode, zoom in and click a mapped road. Select a nearby zone to display the existing estimated road route. Drive route animates the green EV along the mapped route (14-second visual replay, not travel time). Dashed access segments are not verified driving roads.
- In Operator mode, Metric columns encodes the currently selected forecast/error/free-port metric by height; colour remains the existing legend. Marker footprint size uses installed ports.
- The original dates, predictions, uncertainty, evidence and SQL pipeline are unchanged. This remains a historical replay, not live navigation.
- The terrain is genuine Copernicus DEM sampled to 256 × 133 points and vertically exaggerated threefold for readability. OSM road textures share the original Web Mercator projection. The detailed mesh covers the existing Shenzhen basemap only. Buildings are extruded from 28 cached real OSM footprints; missing heights are estimates, not a surveyed skyline. Route/vehicle heights are terrain-draped; bridges and tunnels do not have separate surveyed elevations.
- WebGL unavailable or graphics-context loss: the application stays usable in 2D.

## Optional: rebuild the 3D terrain

From the project root, after the existing basemap build has populated the DEM and OSM caches:

```cmd
python tools\build\make_3d_assets.py
```

Requires the same Pillow and NumPy dependencies as the existing basemap builder. For more building coverage, optionally download genuine OSM building ways, then regenerate. This can take a long time, requires internet, and is not required to use the delivered 3D scene:

```cmd
python tools\build\make_3d_assets.py --fetch-buildings --endpoint https://overpass-api.de/api/interpreter --tile 0.08
```

The optional downloader caches successful tiles, retries and splits unsuccessful tiles. Restarting reuses successful downloads. Failed tiles remain missing; no fictional footprints are used. The renderer is capped at 8,000 largest footprints for performance. No online download is performed by the web app. OSM and Copernicus attribution remains visible on the map.

## Validation

Real Brave browser via file://: verified the initial 3D terrain, both colour palettes, zoom, road placement (nearby list populated), selection/route geometry, route-animation start, operator view and metric columns. GPU FPS and exhaustive bridge/tunnel alignment have not been measured. A later route-height correction changed the terrain interpolation to match the actual triangle mesh, and renders dashed access links separately. Automated WebGL-API-mock validation checks 275 markers, fallback, camera projection, lazy texture loading, view/palette controls and metric columns. See `tools/build/terrain3d_test_results.json`.

The existing replay regression was also run in a DOM simulator: 10 sampled zone-hours × 4 fields, saturated warning, evidence tabs and 2D road selection passed after adjusting its stale car-size assertion from 33 to the current existing renderer's 44-pixel cap. These are not new ML tests; no model was retrained.

## Refinement: smoother 3D and a stronger routing network

This revision replaces the floating 3D map tile with a full-screen terrain view over the bundled regional geography. The detailed surface ends at the original Shenzhen extent; beyond it the context geography is lower resolution and flat. Chargers have a larger capacity-scaled geometry, a high-contrast front, and a selected marker ring. Pan is the default; hold Shift to orbit. Scroll zoom has a cursor anchor and eased transitions. Station/route geometry is cached in zoom buckets; browser GPU FPS remains device-dependent and was not formally measured.

The route search now minimizes the mapped road distance plus the actual estimated access gap rather than the previous 3× gap and fixed penalty. It considers all candidate approaches within the bounded search area and chooses a shorter valid opposite carriageway when warranted and explicitly labelled. The road network is indexed spatially. Shortest here means *within the available directed graph and eligible access points*, not a verified real-world route.

The included graph has 255,716 nodes and 272,736 segments but only nine local-road line segments in the existing cache. The missing residential, unclassified, living-street and service ways explain many apparent detours. To extend the graph and the 2D/3D close-zoom road layers, run from the project root with internet:

```cmd
python tools\build\expand_road_network.py --endpoint https://overpass-api.de/api/interpreter --tile 0.08
```

If the endpoint returns 502 or times out, rerun (successful tiles are reused), optionally with a different compatible Overpass endpoint. The downloader splits failing tiles and preserves successful caches. It rebuilds only the routing graph and map road index; forecasts and SQL files are unaffected. Reload the browser when complete. The additional local roads become visible at close zoom. Downloading can take many minutes and is not necessary for the visual update, but is recommended to improve routing coverage. No claim is made that this resolves all detours: charging zone coordinates are centroids, OSM access/coverage is incomplete and turn restrictions are not encoded.

Validation on the cached network: 272 of 275 zone pairs connected, three unavailable; 252 shorter road paths than the strict nearest-road-only approach. Twelve selected access-point routes independently matched Dijkstra to floating-point tolerance. See tools/build/routing_test_results.json and tools/build/shortest_path_check.json. The regional view and enlarged chargers were inspected in Brave via file://; 2D replay and 3D API regression checks passed.

## Strict routing update

The route engine evaluates all plausible mapped departure edges on the same named road or at a shared OSM junction, and all eligible local-road access candidates within the bounded zone-centroid access envelope. It ranks the sum of mapped driving distance and actual estimated access gaps, without arbitrary motorway/route length penalties. Start/end offsets are disclosed; no route is fabricated across an unmapped connection. A* also supports OSM node-via no-turn and only-turn restrictions when present in the graph.

A route is withheld from the blue overlay if its projected length exceeds 1.65 times its straight-line distance by more than 220 m, if its unverified end gap exceeds 250 m, or if its estimated entrance is on a controlled-access road more than 40 m away. These are conservative review rules, not proof of an illegal or erroneous route. The user may inspect the mapped detour explicitly; it is not presented as a confirmed route.

The included graph was rebuilt using the existing cache: 255,716 nodes, 272,736 segments, 9 local-road display segments, 0 cached turn-restriction relations. The one-time road-network expansion now fetches all modeled street classes and supported turn-restriction relations, using a primary and fallback endpoint and resumable tiles. It stops after repeated failures instead of waiting indefinitely. Run from your actual project folder:

    python tools\build\expand_road_network.py

If it stops due to unavailable tiles, run the same command another time. Cached successful tiles are retained, and the output report identifies partial coverage. Node-via restrictions with supported motorcar tags are encoded; via-way/conditional restrictions, exact station entrances, time-dependent access and live conditions are not guaranteed.

Validation: 275 real zone pairs; 272 mapped routes, 3 unavailable. 81 mapped routes met the conservative review threshold. 12 selected access-point shortest paths matched independent Dijkstra; synthetic tests verify an actual shortcut, a forbidden turn, an available legal detour, false crossing rejection, and the review guard. DOM/WebGL API simulation verified that the blue route and Drive route button are withheld until a flagged detour is explicitly inspected. Forecasts and SQL data remain unchanged. See reports under tools/build/.
