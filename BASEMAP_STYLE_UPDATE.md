# Illustrated Shenzhen v2: relief and map styling

Update this source patch in the **existing** EV_Sentinel_Map_Upgrade folder. Stop the old build first (or let it finish). Keep build/osm_cache and the original prediction data. The patch intentionally does not contain or replace any generated maps or cached OSM tiles. No model code or model result is changed.

## Style direction

Aerial cartography with a desaturated turquoise coast, blue-grey mapped urban land-use areas, sage and evergreen vegetation, and a subtle light coastline stroke. Fine pale road network and stronger motorway/trunk hierarchy are rendered from actual OSM geometry. The coastline strip is a graphic treatment of the coast, not a claim that the coast is sandy. OSM greens are land-use polygons, while the green elevation tint is cartographic and does not identify vegetation. No fictional districts, game map art, game fonts, or invented bathymetry. Night palette keeps the same geography with navy water and muted forest/slate land. Day and Night share the existing cyan/amber zone overlay.

## Terrain

Copernicus DEM GLO-30 Public is a 30 m nominal **digital surface model** (trees, buildings and ground) distributed as public GeoTIFFs. Source: https://copernicus-dem-30m.s3.amazonaws.com/readme.html . For the UrbanEV bounding box two one-degree tiles are required (N22 E113 and N22 E114). They are cached under build/dem_cache. The renderer samples the real elevation raster into the exact EPSG:3857 projected bounds of the OSM layers. It uses a smoothed northwest-lit hillshade with muted green hypsometric tint; relief is masked to OSM land, removed from inland water, and suppressed over OSM built-up areas. It is visual context only, not an input to forecasting.

Four transparent PNG overlays (two palettes x two zoom levels) are inserted between parks and roads. The total map budget remains 15 MB, including terrain. The original six vector layers remain; if the elevation download or decoding fails, dependencies are unavailable, the land coverage is insufficient, the total size exceeds the budget, or --no-terrain is specified, the app publishes a valid OSM-only map. The map renderer also tolerates missing individual terrain PNGs. Credits and the derived-data notice are generated to app/basemap/CREDITS.txt and exposed in the map corner. Copernicus license: https://documentation.dataspace.copernicus.eu/APIs/SentinelHub/Data/DEM/resources/license/License-COPDEM-30.pdf .

## Run on Windows

From existing EV_Sentinel_Map_Upgrade, install the lightweight packages (no GDAL or rasterio required):

```powershell
python -m pip install requests shapely numpy pillow
python build/make_basemap.py --endpoint https://overpass.private.coffee/api/interpreter --tile 0.12
```

Keep the SAME OSM tile size as before so completed tiles are reused. Complete subdivided tiles are also reused. If all OSM tiles previously downloaded, try:

```powershell
python build/make_basemap.py --tile 0.12 --cache-only
```

This makes **no Overpass requests**, but will still try to download elevation. If it reports a missing OSM tile, resume using the first command. To generate a flat illustrated map without elevation:

```powershell
python build/make_basemap.py --tile 0.12 --cache-only --no-terrain
```

If elevation fails, no manual action is necessary; the OSM-only map publishes normally. The elevation tiles may take a few extra minutes to download, depending on network speed; future builds reuse valid cached TIFFs. No extra downloads are needed to view the map offline after publication. Open index.html again once the terminal says Published.

## Validation

Run `python build/test_terrain.py` to check the pixel-centre affine, projection, water mask, translucent PNG output and disabled-terrain fallback using a temporary synthetic raster (not distributed as a map). The existing data and geometry tests are unchanged. Actual browser rendering and live geographic alignment still require opening the completed OSM + elevation build on your PC.

Actual source verification: both Shenzhen DEM GeoTIFFs were downloaded, decoded and reprojected with full coverage; the four transparent PNGs rendered successfully with a synthetic full-extent test mask. See build/elevation_source_test.json. The real geographic mask and actual map screenshots remain pending the completed OSM download. To avoid downloading the elevation tiles again on this PC, copy the two TIFF files from C:/workspace/EV_Sentinel_DEM_cache into build/dem_cache before running. Keep the source credit file with them.
