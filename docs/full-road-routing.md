# Full road-network fix (offline app)

The previous cached graph had mostly arterial roads and no turn restrictions. A path can be mathematically shortest within an incomplete graph and still take a detour that a real local road would avoid. This patch must be paired with the full road import.

## Windows one-time import

The app already ships its road graph. Rebuild only if you need to refresh the map.

Download the Guangdong OSM PBF from [Geofabrik](https://download.geofabrik.de/asia/china/guangdong.html) if you have not already done so. Keep it in the ignored `tools/build/osm_cache/` directory, or supply the file explicitly.

From the project root:

    python -S tools\build\build_full_road_graph.py

Or with a specific local file:

    python -S tools\build\build_full_road_graph.py --pbf "C:\path\to\guangdong-latest.osm.pbf"

No third-party PBF parser is needed. The standard-library importer uses the local extract and publishes the graph, road index, road levels and tiles only after its coverage checks pass. Review `tools/build/pbf_routing_report.json` after a successful import.

## What changes

- One-way roads, directed graph topology, node-via and unambiguous via-way no/only restrictions, blocked barriers and restricted motor access.
- A* search state tracks both the incoming arc and restricted sequence.
- Candidate arrival roads are searched together over a bounded neighborhood, rather than forcing a single nearby road; access-gap distance is penalized. No geometry-only road joins.
- At 3D street zoom the displayed road linework uses the same real OSM vector geometry as the route index.
- Unusually long or reversing paths from the old partial graph are refused as driving routes instead of displaying them as actionable navigation; direct separation is shown dashed. Realistic detours from the full import can still be necessary for one-way roads, bridges or restrictions.

## Limitations

An imported road graph cannot establish perfect real-world accuracy: the source may omit roads and restrictions, conditional/time-dependent restrictions are not fully evaluated, restricted-access roads are conservatively excluded, and the graph is clipped to Shenzhen map bounds. The destination is an UrbanEV **zone centroid**, not a verified station driveway. This is an offline historical replay with estimated road routes, not a live navigation product. The source extract is contemporary rather than a verified reconstruction of 2022–23 roads.

## Regression tests

    python tools\build\test_pbf_routing.py
    node tools/build/test_strict_route.mjs
    node tools/build/test_shortest_path.mjs
    node tools/build/test_expressway.mjs
    node tools/build/test_waypoint_regression.mjs

The attached results from the original cached graph must not be interpreted as results from the future PBF import. Rerun after successful import.
