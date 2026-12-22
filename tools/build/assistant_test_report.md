# EV Sentinel — fixed-question assistant

The assistant accepts a fixed menu of supported questions. There is no text box, free-form submit control, fuzzy matching or greeting-to-recommendation fallback. Driver and Operator menus are separate.

## Interface

Driver has 9 questions: recommendation, why this recommendation, closest checked road route, quietest zone, most estimated free ports, compare zones, zone details, best archived forecast hour and reliability.

Operator has 8 questions: briefing, highest pressure, spare capacity, previous-hour changes, later archived pressure, zone details, errors so far and reliability.

Questions requiring a zone use dropdowns populated from loaded zone data. Compare requires two different zones. Show answer stays disabled until all required selections are valid. Questions and Clear all stay above the scrollable conversation.

Clear all clears both modes' conversation histories, the automatic summary and pending assistant replies or car-placement targets. It cancels pending automatic drive starts. It preserves the existing map selection and route. A later replay-context change can generate a fresh summary; clearing alone does not immediately repopulate messages.

The existing forecast math, data permissions, navigation and offline script loader are retained. All answers still show their archive date, hour and lead. No model or data files were changed and no dependency was added.

## Changed since the previous full package

- app/js/chat.js
- app/css/chat.css
- tools/build/test_chat.mjs
- tools/build/chat_test_results.json
- tools/build/assistant_test_report.md

The update ZIP also includes the previously corrected app/index.html and existing app/js/app.js bridge, so the Assistant button and helpers are installed together.

## Tests

Run `node tools/build/test_chat.mjs` from the EV project directory. The default browser probe reports a missing browser as blocked, not passed. `CHROME_EXE` can point to an existing compatible Chrome installation.

Latest assistant run: **29 passed, 0 failed, 1 blocked**. JavaScript syntax checks passed.

Coverage includes actual HTML controls and script references; three dates/hours, both leads and modes; every fixed question; invalid selections and arbitrary-text rejection; clear/reset races; native selection/route tokens; no-car and route-failure cases; real bundled-graph recommendations; closed-chat inactivity; and simulated DOM button wiring and history clearing.

**Real file:// browser rendering, mobile layout and GPU animation are not verified in this environment.** The local Chromium binary is unavailable and the cloud browser policy blocks file URLs. UI event tests use a small DOM double, not a real browser. The optional browser test is retained for a machine with Chrome.

The existing pipeline run previously passed all 16 tests, and 8 standalone suites passed. Eight legacy browser/DOM/map suites were blocked by missing Chrome, happy-dom or Shapely. Those results are retained below; they were not rerun for this interface-only change.

## Latest assistant checks

- PASS: actual HTML includes assistant controls, panel and local assets
- PASS: data 2022-11-05 8:00 h1 driver
- PASS: data 2022-11-05 8:00 h1 operator
- PASS: data 2022-11-05 8:00 h24 driver
- PASS: data 2022-11-05 8:00 h24 operator
- PASS: data 2022-12-09 12:00 h1 driver
- PASS: data 2022-12-09 12:00 h1 operator
- PASS: data 2022-12-09 12:00 h24 driver
- PASS: data 2022-12-09 12:00 h24 operator
- PASS: data 2023-02-02 23:00 h1 driver
- PASS: data 2023-02-02 23:00 h1 operator
- PASS: data 2023-02-02 23:00 h24 driver
- PASS: data 2023-02-02 23:00 h24 operator
- PASS: unsupported questions and unknown zone in both modes
- PASS: driver never reads hidden actuals; revealed driver reads selected hour only
- PASS: operator reveal state does not authorize driver actuals
- PASS: operator error ranking never reads future actuals
- PASS: operator midnight uses preceding replay hour
- PASS: recommendation routing shortlist and shortest road path
- PASS: compromise, no car, empty radius and no successful routes
- PASS: best archived hour, comparison and later pressure
- PASS: navigation success, failure, pending car and rapid different-zone clicks
- PASS: Navigate uses native selection and route tokens; failures never drive
- PASS: stale recommendation is discarded after replay changes
- PASS: fixed catalogs offer only nine Driver and eight Operator questions
- PASS: free text cannot be guessed into an unrelated answer
- PASS: reset cancels pending answers, car targets and automatic driving
- PASS: chat closed is inert; real chat button handlers select and retain zones
- PASS: recommendation runs on the bundled road graph without selecting a map zone

## Latest captured output

```text
PASS actual HTML includes assistant controls, panel and local assets
PASS data 2022-11-05 8:00 h1 driver
PASS data 2022-11-05 8:00 h1 operator
PASS data 2022-11-05 8:00 h24 driver
PASS data 2022-11-05 8:00 h24 operator
PASS data 2022-12-09 12:00 h1 driver
PASS data 2022-12-09 12:00 h1 operator
PASS data 2022-12-09 12:00 h24 driver
PASS data 2022-12-09 12:00 h24 operator
PASS data 2023-02-02 23:00 h1 driver
PASS data 2023-02-02 23:00 h1 operator
PASS data 2023-02-02 23:00 h24 driver
PASS data 2023-02-02 23:00 h24 operator
PASS unsupported questions and unknown zone in both modes
PASS driver never reads hidden actuals; revealed driver reads selected hour only
PASS operator reveal state does not authorize driver actuals
PASS operator error ranking never reads future actuals
PASS operator midnight uses preceding replay hour
PASS recommendation routing shortlist and shortest road path
PASS compromise, no car, empty radius and no successful routes
PASS best archived hour, comparison and later pressure
PASS navigation success, failure, pending car and rapid different-zone clicks
PASS Navigate uses native selection and route tokens; failures never drive
PASS stale recommendation is discarded after replay changes
PASS fixed catalogs offer only nine Driver and eight Operator questions
PASS free text cannot be guessed into an unrelated answer
PASS reset cancels pending answers, car targets and automatic driving
PASS chat closed is inert; real chat button handlers select and retain zones
PASS recommendation runs on the bundled road graph without selecting a map zone
BLOCKED file:// browser UI and actual navigation Browser check disabled by EV_SKIP_BROWSER: Local Chromium binary is missing; cloud browser policy blocks file URLs.
29 passed, 0 failed, 1 blocked.
```

### Existing suites

| Suite | Final status |
| --- | --- |
| test_3d.mjs | BLOCKED (missing prerequisite) |
| test_app.mjs | BLOCKED (missing prerequisite) |
| test_basemap.py | BLOCKED (missing prerequisite) |
| test_dom.mjs | BLOCKED (missing prerequisite) |
| test_expressway.mjs | PASS |
| test_map_browser.py | BLOCKED (missing prerequisite) |
| test_map_style.mjs | BLOCKED (missing prerequisite) |
| test_pbf_routing.py | PASS |
| test_read_pbf.py | PASS |
| test_road_levels.mjs | PASS |
| test_routing.mjs | PASS |
| test_shortest_path.mjs | PASS |
| test_strict_route.mjs | PASS |
| test_terrain.py | BLOCKED (missing prerequisite) |
| test_waypoint_regression.mjs | PASS |
| test_world_dom.mjs | BLOCKED (missing prerequisite) |
| pipeline unittest discovery | PASS |

The initial full routing sweep reached the 180-second harness limit. Its unrestricted rerun passed: 275 pairs, 255 mapped routes and 20 unavailable routes, with one-way, topology and grade checks intact.

### test_3d.mjs

```text
node:internal/modules/esm/resolve:272
    throw new ERR_MODULE_NOT_FOUND(
          ^

Error [ERR_MODULE_NOT_FOUND]: Cannot find module '/workspace/scratch/a4db1d4a1f0a/EV/C:/workspace/ev-test-dom/node_modules/happy-dom/lib/index.js' imported from /workspace/scratch/a4db1d4a1f0a/EV/tools/build/test_3d.mjs
    at finalizeResolution (node:internal/modules/esm/resolve:272:11)
    at moduleResolve (node:internal/modules/esm/resolve:879:10)
    at defaultResolve (node:internal/modules/esm/resolve:1006:11)
    at #cachedDefaultResolve (node:internal/modules/esm/loader:705:20)
    at #resolveAndMaybeBlockOnLoaderThread (node:internal/modules/esm/loader:725:38)
    at ModuleLoader.resolveSync (node:internal/modules/esm/loader:763:56)
    at #resolve (node:internal/modules/esm/loader:687:17)
    at ModuleLoader.getOrCreateModuleJob (node:internal/modules/esm/loader:607:35)
    at node:internal/modules/esm/loader:636:32
    at TracingChannel.tracePromise (node:diagnostics_channel:370:14) {
  code: 'ERR_MODULE_NOT_FOUND',
  url: 'file:///workspace/scratch/a4db1d4a1f0a/EV/C:/workspace/ev-test-dom/node_modules/happy-dom/lib/index.js'
}

Node.js v24.24.0
```

### test_app.mjs

```text
node:events:505
    throw er; // Unhandled 'error' event
    ^

Error: spawn C:/Program Files/Google/Chrome/Application/chrome.exe ENOENT
    at ChildProcess._handle.onexit (node:internal/child_process:316:19)
    at onErrorNT (node:internal/child_process:554:16)
    at process.processTicksAndRejections (node:internal/process/task_queues:90:21)
Emitted 'error' event on ChildProcess instance at:
    at ChildProcess._handle.onexit (node:internal/child_process:322:12)
    at onErrorNT (node:internal/child_process:554:16)
    at process.processTicksAndRejections (node:internal/process/task_queues:90:21) {
  errno: -2,
  code: 'ENOENT',
  syscall: 'spawn C:/Program Files/Google/Chrome/Application/chrome.exe',
  path: 'C:/Program Files/Google/Chrome/Application/chrome.exe',
  spawnargs: [
    '--headless=new',
    '--disable-gpu',
    '--no-first-run',
    '--no-default-browser-check',
    '--remote-debugging-port=9338',
    '--user-data-dir=C:/workspace/ev-sentinel-test-1797934004118',
    '--window-size=1440,900',
    'about:blank'
  ]
}

Node.js v24.24.0
```

### test_basemap.py

```text
Traceback (most recent call last):
  File "/workspace/scratch/a4db1d4a1f0a/EV/tools/build/test_basemap.py", line 7, in <module>
    from shapely.geometry import LineString
ModuleNotFoundError: No module named 'shapely'
```

### test_dom.mjs

```text
node:internal/modules/esm/resolve:272
    throw new ERR_MODULE_NOT_FOUND(
          ^

Error [ERR_MODULE_NOT_FOUND]: Cannot find module '/workspace/scratch/a4db1d4a1f0a/EV/C:/workspace/ev-test-dom/node_modules/happy-dom/lib/index.js' imported from /workspace/scratch/a4db1d4a1f0a/EV/tools/build/test_dom.mjs
    at finalizeResolution (node:internal/modules/esm/resolve:272:11)
    at moduleResolve (node:internal/modules/esm/resolve:879:10)
    at defaultResolve (node:internal/modules/esm/resolve:1006:11)
    at #cachedDefaultResolve (node:internal/modules/esm/loader:705:20)
    at #resolveAndMaybeBlockOnLoaderThread (node:internal/modules/esm/loader:725:38)
    at ModuleLoader.resolveSync (node:internal/modules/esm/loader:763:56)
    at #resolve (node:internal/modules/esm/loader:687:17)
    at ModuleLoader.getOrCreateModuleJob (node:internal/modules/esm/loader:607:35)
    at node:internal/modules/esm/loader:636:32
    at TracingChannel.tracePromise (node:diagnostics_channel:370:14) {
  code: 'ERR_MODULE_NOT_FOUND',
  url: 'file:///workspace/scratch/a4db1d4a1f0a/EV/C:/workspace/ev-test-dom/node_modules/happy-dom/lib/index.js'
}

Node.js v24.24.0
```

### test_expressway.mjs

```text
{
  road: 'Wuhan-Shenzhen Expressway',
  source: 'Sampled cached OSM motorway geometry, not the exact screenshot position',
  total: 29,
  available: 29,
  unavailable: 0,
  improvedByOppositeCarriageway: 12
}
```

### test_map_browser.py

```text
Traceback (most recent call last):
  File "/workspace/scratch/a4db1d4a1f0a/EV/tools/build/test_map_browser.py", line 60, in <module>
    browser=pw.chromium.launch(headless=True)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/opt/codex/runtimes/codex-primary-runtime/dependencies/python/lib/python3.12/site-packages/playwright/sync_api/_generated.py", line 16702, in launch
    self._sync(
  File "/opt/codex/runtimes/codex-primary-runtime/dependencies/python/lib/python3.12/site-packages/playwright/_impl/_sync_base.py", line 115, in _sync
    return task.result()
           ^^^^^^^^^^^^^
  File "/opt/codex/runtimes/codex-primary-runtime/dependencies/python/lib/python3.12/site-packages/playwright/_impl/_browser_type.py", line 97, in launch
    await self._channel.send(
  File "/opt/codex/runtimes/codex-primary-runtime/dependencies/python/lib/python3.12/site-packages/playwright/_impl/_connection.py", line 76, in send
    return await self._connection.wrap_api_call(
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/opt/codex/runtimes/codex-primary-runtime/dependencies/python/lib/python3.12/site-packages/playwright/_impl/_connection.py", line 632, in wrap_api_call
    raise rewrite_error(error, f"{parsed_st['apiName']}: {error}") from None
playwright._impl._errors.Error: BrowserType.launch: Executable doesn't exist at /home/agent/.cache/ms-playwright/chromium_headless_shell-1234/chrome-headless-shell-linux64/chrome-headless-shell
╔════════════════════════════════════════════════════════════╗
║ Looks like Playwright was just installed or updated.       ║
║ Please run the following command to download new browsers: ║
║                                                            ║
║     playwright install                                     ║
║                                                            ║
║ <3 Playwright Team                                         ║
╚════════════════════════════════════════════════════════════╝
```

### test_map_style.mjs

```text
node:internal/modules/esm/resolve:272
    throw new ERR_MODULE_NOT_FOUND(
          ^

Error [ERR_MODULE_NOT_FOUND]: Cannot find module '/workspace/scratch/a4db1d4a1f0a/EV/C:/workspace/ev-test-dom/node_modules/happy-dom/lib/index.js' imported from /workspace/scratch/a4db1d4a1f0a/EV/tools/build/test_map_style.mjs
    at finalizeResolution (node:internal/modules/esm/resolve:272:11)
    at moduleResolve (node:internal/modules/esm/resolve:879:10)
    at defaultResolve (node:internal/modules/esm/resolve:1006:11)
    at #cachedDefaultResolve (node:internal/modules/esm/loader:705:20)
    at #resolveAndMaybeBlockOnLoaderThread (node:internal/modules/esm/loader:725:38)
    at ModuleLoader.resolveSync (node:internal/modules/esm/loader:763:56)
    at #resolve (node:internal/modules/esm/loader:687:17)
    at ModuleLoader.getOrCreateModuleJob (node:internal/modules/esm/loader:607:35)
    at node:internal/modules/esm/loader:636:32
    at TracingChannel.tracePromise (node:diagnostics_channel:370:14) {
  code: 'ERR_MODULE_NOT_FOUND',
  url: 'file:///workspace/scratch/a4db1d4a1f0a/EV/C:/workspace/ev-test-dom/node_modules/happy-dom/lib/index.js'
}

Node.js v24.24.0
```

### test_pbf_routing.py

```text
Via-way no/only, barrier, access and topology tests passed.
Routing graph: 5 nodes; 5 segments; 738 bytes; turn restrictions: {'relations': 1, 'applied': 1, 'via_way_applied': 1, 'unsupported': 0, 'conditional_skipped': 0, 'barriers': 0, 'forbidden_pairs': 0, 'forbidden_sequences': 1}
Routing graph: 5 nodes; 5 segments; 738 bytes; turn restrictions: {'relations': 1, 'applied': 1, 'via_way_applied': 1, 'unsupported': 0, 'conditional_skipped': 0, 'barriers': 0, 'forbidden_pairs': 0, 'forbidden_sequences': 1}
Routing graph: 5 nodes; 5 segments; 743 bytes; turn restrictions: {'relations': 0, 'applied': 0, 'via_way_applied': 0, 'unsupported': 0, 'conditional_skipped': 0, 'barriers': 1, 'forbidden_pairs': 1, 'forbidden_sequences': 0}
```

### test_read_pbf.py

```text
PBF  42.0% | 4 local nodes | 0 road ways | 0 turn relations
  PBF  70.1% | 4 local nodes | 2 road ways | 0 turn relations
  PBF 100.0% | 4 local nodes | 2 road ways | 1 turn relations
Extracted 2 road ways, 1 barriers, 1 turn relations.
PBF raw/zlib, dense/plain nodes, coordinates, tags, way refs and relation member tests passed.
```

### test_road_levels.mjs

```text
{
  gradeSegments: 31493,
  counts: {
    '1': 20630,
    '2': 5124,
    '3': 1389,
    '4': 229,
    '5': 29,
    '-1': 3404,
    '-3': 326,
    '-2': 302,
    '-4': 60
  },
  checked: 20,
  checkedSegments: 5213,
  bridgeSegmentsOnTestRoutes: 425,
  interchangeElevated: 16,
  interchangeMaxLevel: 2,
  interchangeBacktracking: 0,
  graphEdgeIdsAndDirections: 'verified',
  explicitPickedEdge: true,
  note: 'Height is schematic from OSM layer tags, not measured deck elevation.'
}
```

### test_routing.mjs

```text
{
  graphNodes: 512400,
  graphSegments: 552315,
  syntheticRoadTurns: true,
  oneWayRejection: true,
  disconnectedRejection: true,
  realPairs: 275,
  mappedRoutes: 255,
  unavailable: 20,
  directedEdgesValidated: 81809,
  alternativeAccessRoutes: 163,
  shorterThanNearestOnly: 170,
  strictNearestUnavailable: 35,
  largeDetoursFlagged: 0,
  oppositeCarriagewayAlternatives: 51,
  syntheticCarriagewaySelection: true,
  differentGradeRejection: true,
  reviewRequired: 91,
  junctionStarts: 1
}
```

### test_shortest_path.mjs

```text
{
  checked: 12,
  independentDijkstra: 'shortest directed path between selected access points with forbidden turn sequences',
  maximumErrorMapUnits: 5.684341886080802e-14,
  restriction_patterns: 4652,
  scope: 'Mapped graph only; no guarantee for omitted roads or unsupported restrictions.'
}
{
  origin_assumed: [ 114.0081, 22.616 ],
  origin_snapped: [ 114.00813412667776, 22.615998739902647 ],
  destination: {
    id: '343',
    ports: 28,
    longitude: 113.994306,
    latitude: 22.59737,
    poi_type: 'cluster_0'
  },
  clicked: {
    road_km: 4.099816197808797,
    endpoint_gap_km: 0.09311089482357886,
    backtrack_projected_metres: 0,
    detour_ratio: 1.669715350414162,
    independent_shortest_path_error: 0,
    start_edge: 523889,
    end_edge: 538398
  },
  either: {
    road_km: 4.099816197808797,
    endpoint_gap_km: 0.09311089482357886,
    backtrack_projected_metres: 0,
    detour_ratio: 1.669715350414162,
    independent_shortest_path_error: 0,
    start_edge: 523889,
    end_edge: 538398
  },
  scope: 'Approximate screenshot reconstruction; shortest legal path between selected access points in imported graph, not verified real-world navigation.'
}
```

### test_strict_route.mjs

```text
{
  shortestUnrestricted: true,
  forbiddenTurnRejection: true,
  legalDetourToReachableEndpoint: true,
  differentGradeCrossingRejected: true,
  detourReview: true
}
```

### test_terrain.py

```text
Traceback (most recent call last):
  File "/workspace/scratch/a4db1d4a1f0a/EV/tools/build/test_terrain.py", line 6, in <module>
    from shapely.geometry import box
ModuleNotFoundError: No module named 'shapely'
```

### test_waypoint_regression.mjs

```text
{
  zone_origins: 275,
  valid: 258,
  unavailable: 17,
  review: 180,
  backtracking_flagged: 20,
  max_geometry_error: 1.6342482922482304e-13,
  partial_coverage: false,
  note: 'Nearest other zone from each zone-derived mapped road origin; not live navigation or proof of complete roads.'
}
```

### test_world_dom.mjs

```text
node:internal/modules/esm/resolve:272
    throw new ERR_MODULE_NOT_FOUND(
          ^

Error [ERR_MODULE_NOT_FOUND]: Cannot find module '/workspace/scratch/a4db1d4a1f0a/EV/C:/workspace/ev-test-dom/node_modules/happy-dom/lib/index.js' imported from /workspace/scratch/a4db1d4a1f0a/EV/tools/build/test_world_dom.mjs
    at finalizeResolution (node:internal/modules/esm/resolve:272:11)
    at moduleResolve (node:internal/modules/esm/resolve:879:10)
    at defaultResolve (node:internal/modules/esm/resolve:1006:11)
    at #cachedDefaultResolve (node:internal/modules/esm/loader:705:20)
    at #resolveAndMaybeBlockOnLoaderThread (node:internal/modules/esm/loader:725:38)
    at ModuleLoader.resolveSync (node:internal/modules/esm/loader:763:56)
    at #resolve (node:internal/modules/esm/loader:687:17)
    at ModuleLoader.getOrCreateModuleJob (node:internal/modules/esm/loader:607:35)
    at node:internal/modules/esm/loader:636:32
    at TracingChannel.tracePromise (node:diagnostics_channel:370:14) {
  code: 'ERR_MODULE_NOT_FOUND',
  url: 'file:///workspace/scratch/a4db1d4a1f0a/EV/C:/workspace/ev-test-dom/node_modules/happy-dom/lib/index.js'
}

Node.js v24.24.0
```

### pipeline unittest discovery

```text
test_future_perturbation (test_gate2.Gate2Tests.test_future_perturbation) ... ok
test_holidays (test_gate2.Gate2Tests.test_holidays) ... ok
test_regime_only_completed_days (test_gate2.Gate2Tests.test_regime_only_completed_days) ... ok
test_run_flags_are_retrospective (test_gate2.Gate2Tests.test_run_flags_are_retrospective) ... ok
test_calendar_and_incident_prefix (test_gate3.Gate3Tests.test_calendar_and_incident_prefix) ... ok
test_horizons_future_invariance (test_gate3.Gate3Tests.test_horizons_future_invariance) ... ok
test_profile_cluster_future_invariance (test_gate3.Gate3Tests.test_profile_cluster_future_invariance) ... ok
test_asof_training_mask_prefix_invariance (test_gate4.Gate4Tests.test_asof_training_mask_prefix_invariance) ... ok
test_calendar_subsets (test_gate4.Gate4Tests.test_calendar_subsets) ... ok
test_export_if_complete (test_gate4.Gate4Tests.test_export_if_complete) ... ok
test_scaled_median_future_invariance (test_gate4.Gate4Tests.test_scaled_median_future_invariance) ... ok
test_switch_causal (test_gate4.Gate4Tests.test_switch_causal) ... ok
test_gate3_residual_precision_regression (test_gate4_primary.PrimaryExportTests.test_gate3_residual_precision_regression) ... ok
test_low_confidence_asof_separation (test_gate4_primary.PrimaryExportTests.test_low_confidence_asof_separation) ... ok
test_primary_export (test_gate4_primary.PrimaryExportTests.test_primary_export) ... ok
test_profile_future_invariance (test_gate4_primary.PrimaryExportTests.test_profile_future_invariance) ... ok

----------------------------------------------------------------------
Ran 16 tests in 19.971s

OK
```
