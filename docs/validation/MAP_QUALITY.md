# Map upgrade acceptance record

- Frozen data: original 240 daily shards, 1,584,000 zone-hour rows, unchanged. See data_verification.json.
- UI logic: 10 random zone-hours, 40 exact prediction/actual/interval fields, forecast-time warning on a saturated case, 8 Evidence sections and Day/Night defaults all passed in the simulated DOM. Zero simulated console errors. See dom_test_results.json.
- Geometry: independent EPSG:3857 math for five actual zone locations passed (< 1e-8 pixels); synthetic coastline orientation, tag classification, and all 24 test SVGs passed. Synthetic geometry is NOT distributed as Shenzhen geography. See basemap_test_results.json.
- Network: Overpass endpoint HTTP 406/429/non-JSON/502 at capacity. No geographic layers published. Placeholder + explicit schematic fallback included.
- Real-browser tests: headless Chrome debugger did not become reachable. The previous file:// browser-policy restriction remains. Actual browser screenshots, visual alignment with roads, FPS, and viewport geometry checks are not verified here. Run tools/build/test_map_browser.py after successfully generating the real OSM layers. It records actual browser screenshots, FPS and acceptance results, and does not report a synthetic measurement as browser FPS.
