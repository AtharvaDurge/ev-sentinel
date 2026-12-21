# 3D performance and overview

The city-wide view uses screen-space clusters, with counts indicating the number of zones and colours derived from the selected metric (port-weighted group average). Click a cluster to zoom toward its members. At street zoom individual charger models return, in both driver and operator modes. Optional operator metric columns are visible at close zoom. Roads and routes retain grade-aware rendering.

The road index is now partitioned into 3,797 precomputed tiles (524,593 segments, checked exactly against the original index). Tile geometry is decoded and built progressively, then cached in GPU buffers; no whole-network scan occurs in 3D on zoom. Only visible terrain chunks are drawn at street zoom; the original terrain data and routing topology remain unchanged. Rendering resolution adapts during camera movement and recovers when still. Graph construction and path search execute in a Blob Web Worker when browser policy allows. A synchronous fallback remains for browsers that block workers. Rapid route selection supersedes queued requests.

The update includes road-tiles.js, generated from the installed road geometry. Future full PBF rebuilds also regenerate the tiles. To regenerate separately:
    python -S tools/build/make_road_tiles.py

## Validation
- Real Chrome WebGL (software graphics) browser run: 138 overview markers/groups for 271 visible zones, no 3D marker vertices at overview.
- Reconstructed grade-separated interchange: 2,048 of 67,320 terrain triangles drawn, 23 road tiles loaded, 9 nearby charger models, route drawn, repeated zoom reused tile cache.
- Offline Web Worker verified; no JS exceptions. Route topology and result unchanged.
- Average software-renderer frame interval varied around 42 ms during the zoom test. This is not a guarantee of 60 FPS on every device; hardware and browser settings matter. First load still requires parsing local assets. 2D renderer remains unchanged except background routing.
- Geographic detail is still limited by existing terrain and map data; bridge heights remain schematic.
