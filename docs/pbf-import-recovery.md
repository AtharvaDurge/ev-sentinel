# Windows PBF import recovery (no external dependencies)

The original road importer used the compiled osmium module. Some Windows Application Control policies block its DLL. This replacement reads ordinary raw/zlib OSM PBF extracts using Python's standard library only; it does not import osmium or use the network.

The Guangdong PBF downloaded previously is retained at tools/build/osm_cache/guangdong-latest.osm.pbf. Do not delete or redownload it.

After extracting the recovery ZIP into the project root, run:

    python -S tools\build\build_full_road_graph.py

The -S option skips third-party site-package initialization. No pip install is needed. No Windows security settings need to change.

The importer reports byte progress, then writes routing-graph.js, road-geometry.js and tools/build/pbf_routing_report.json only after the existing coverage checks pass. The app's forecasting models, landing screen and database are not changed. The PBF reader expects a type-sorted ordinary OSM PBF with raw or zlib blobs.

Test the parser separately:

    python -S tools\build\test_read_pbf.py

The real Guangdong PBF was observed to parse its dense nodes through 45.2% of the file in this environment; full import was not verified here. The local synthetic raw/zlib, node/way/relation and barrier tests passed. Run the full import on your PC and send the final report for routing verification.
