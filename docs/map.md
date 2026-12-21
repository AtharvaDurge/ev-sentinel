# Map maintenance

The map is shipped fully generated. Do not rebuild it merely to run the application. It is contemporary OpenStreetMap geography overlaid with historical charging observations, using the same EPSG:3857 projection as the world and regional Natural Earth layers. The terrain comes from Copernicus DEM. The app handles missing local map imagery with a fallback.

## Optional rebuild

For a fresh map build, internet access and Python packages are required. From the repository root:

```powershell
python -m pip install requests "shapely>=2.0" pillow numpy rasterio
python tools/build/make_basemap.py --tile 0.12
```

Overpass may time out or rate-limit large queries. Completed tiles are cached under `tools/build/osm_cache/`. Retry with the same arguments to reuse the cache; a trusted alternate endpoint can be specified with `--endpoint`. If the generator completes staging but exceeds the 15 MB layer budget, use `python tools/build/publish_staged_map.py` to compact the staged layers. Avoid overwriting the working generated map if input downloads are incomplete.

The optional `tools/scripts/Build_Basemap.cmd` launcher performs this setup and starts the builder. World and regional data can be regenerated using `python tools/build/make_world_geography.py` and `python tools/build/make_region_detail.py` when the relevant source caches and published map are available. Runtime data are loaded from the local files; no network calls are required while using the app.

## Verification

`python tools/build/verify_data.py` verifies compiled forecasts against the frozen source exports and evidence. See [validation notes](validation/MAP_QUALITY.md) and `tools/build/map_style_test_results.json` for previous checks. The simulated DOM tests do not establish real-browser rendering or FPS. For a real-browser check, install Playwright and its Chromium browser, then run `python tools/build/test_map_browser.py`. The script was designed for the original local map, so review its expectations if the map UI changes.

Map data sources and attribution: [credits](../app/basemap/CREDITS.txt).
