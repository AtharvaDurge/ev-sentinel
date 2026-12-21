# Seamless regional 3D overview

The city terrain image gradually blends into the larger Natural Earth regional layer with a soft perimeter mask. At regional distances the terrain image is disabled completely, so its rectangular bounds are not exposed. The regional context plane is extended to five city widths by seven city heights, with coordinated day/night coastal, urban, water and regional road styling.

District labels transition to regional city labels at large camera distances. Labels avoid dashboard panels and prefer positions with fewer marker collisions. A subtle leader preserves the map anchor when a city name is offset. Regional data is generalized; it is not a street-level map outside Shenzhen, and the World button continues to use the existing 2D world view.

Tested using Chrome WebGL in day and night at city, regional and route zoom. All 275 charging zones were included in the regional overview, detailed terrain returned on zooming in, and the grade-aware road route remained available. The regional view rendered zero detailed terrain triangles; no JavaScript exceptions were recorded. No dataset, prediction, route graph or database changes.
