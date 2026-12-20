EV Sentinel - compact basemap fix

Extract the contents of this ZIP directly into EV_Sentinel_Map_Upgrade, not a new nested folder. Allow replacement of existing files. Open app/index.html and press Ctrl+F5. No internet or model rerun is required.

This patch includes the completed real OSM geographic layers and Copernicus DEM relief, recovered from your staged build. All 28 layers are preserved in 14.34 MB, using transparent PNGs for geometry and SVG for labels. Data/model results unchanged.

For a future oversized build, run python build/publish_staged_map.py from the project root after the original builder completes staging. That command requires the original make_basemap.py, terrain.py, Pillow and NumPy, and does not download anything.
