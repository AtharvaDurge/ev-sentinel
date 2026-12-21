# Full road-network fix (offline app)

The previous cached graph had mostly arterial roads and no turn restrictions. A path can be mathematically shortest within an incomplete graph and still take a detour that a real local road would avoid. This patch must be paired with the full road import.

## Windows one-time import

In Command Prompt, in your EV project:

    python -m pip install "osmium>=3.7,<5"
    python build\build_full_road_graph.py

The importer downloads the official Geofabrik Guangdong OSM PBF, about 169 MB at the time of this update. It checks the published MD5, resumes partial downloads, parses using pyosmium and imports only roads around Shenzhen into the existing map coordinate system.

If the Python download fails, download the PBF manually from:

https://download.geofabrik.de/asia/china/guangdong.html

Then run:

    python build\build_full_road_graph.py --pbf "C:\path\to\guangdong-latest.osm.pbf"

The download is saved in build/osm_cache by default. Keep this large source file out of Git. For example:

    *.osm.pbf
    *.pbf.part
    *.pbf.checksum

The script checks for substantial residential/service-road coverage and turn restrictions. It does not replace the routing files until both new files and these checks succeed. Review build/pbf_routing_report.json after successful import: complete_import should be true, with the local segments count and restriction counts reported.

## What changes

- One-way roads, directed graph topology, node-via and unambiguous via-way no/only restrictions, blocked barriers and restricted motor access.
- A* search state tracks both the incoming arc and restricted sequence.
- Candidate arrival roads are searched together over a bounded neighborhood, rather than forcing a single nearby road; access-gap distance is penalized. No geometry-only road joins.
- At 3D street zoom the displayed road linework uses the same real OSM vector geometry as the route index.
- Unusually long or reversing paths from the old partial graph are refused as driving routes instead of displaying them as actionable navigation; direct separation is shown dashed. Realistic detours from the full import can still be necessary for one-way roads, bridges or restrictions.

## Limitations

An imported road graph cannot establish perfect real-world accuracy: the source may omit roads and restrictions, conditional/time-dependent restrictions are not fully evaluated, restricted-access roads are conservatively excluded, and the graph is clipped to Shenzhen map bounds. The destination is an UrbanEV **zone centroid**, not a verified station driveway. This is an offline historical replay with estimated road routes, not a live navigation product. The source extract is contemporary rather than a verified reconstruction of 2022–23 roads.

## Regression tests

    python build\test_pbf_routing.py
    node build/test_strict_route.mjs
    node build/test_shortest_path.mjs
    node build/test_expressway.mjs
    node build/test_waypoint_regression.mjs

The attached results from the original cached graph must not be interpreted as results from the future PBF import. Rerun after successful import.
