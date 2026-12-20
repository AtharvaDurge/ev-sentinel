EV Sentinel: World zoom and place-name update

Extract into the existing EV_Sentinel_Map_Upgrade project, replacing files. Open app/index.html and refresh. Press World for worldwide map, Shenzhen to reset. Scroll to zoom between the levels.

All map layers and forecasts from the compact basemap patch remain untouched. The new data file adds 1.4 MB and uses Natural Earth for world / regional boundaries and existing OSM caches for district and road labels. All forecasts still cover Shenzhen only. No download or build is needed. For regenerating the world layer only: python -m pip install requests shapely; python build/make_world_geography.py (requires original build/osm_cache and published Shenzhen basemap).

The world map uses the same Web Mercator projection as the local basemap; it is flat, not a 3D globe. Place names appear selectively according to available space. Browser drawing was checked via simulated DOM, not a real browser.
