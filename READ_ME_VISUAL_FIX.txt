EV Sentinel — map appearance and colour update

Extract into the existing EV_Sentinel_Map_Upgrade project and replace files. Open app/index.html and press Ctrl+F5. This patch adds the real Natural Earth regional roads, lakes, rivers and built-up areas, removes the visible rectangular Shenzhen map at intermediate zoom, and blends the existing OSM / terrain layers with feathered edges as you zoom close. World and Shenzhen buttons remain available.

The legend shows four fixed occupancy categories: quiet <20%, moderate 20–<50%, busy 50–<80%, near full 80–100%. Colours also apply to operator free port and forecast error modes, with metric-specific legend thresholds. These are display categories only, not ML thresholds. All forecast data is unchanged.

Tested application logic with simulated DOM, including world / regional / Shenzhen views, the 4 colour categories, 10 spot-checks and saturated warning. Real-browser visual verification still required. No network connection or data generation needed for use.
