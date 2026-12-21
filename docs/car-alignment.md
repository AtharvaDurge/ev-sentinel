# 3D EV alignment and zoom update

- The 3D map stores the direction of the selected road segment rather than applying an arbitrary heading. The selected route supplies its directed segment heading, including during drive animation.
- The vehicle model uses a nominal 4.5 m length and 1.88 m width; a limited readability enlargement remains within the estimated road width. Wheels follow the surface and the car follows the road slope.
- At wide zoom a compact green directional location marker replaces the car model. Closer zoom reveals the 3D car; switching uses hysteresis to avoid flicker.
- Estimated widths depend on road class, not measured lane geometry. Before a route is selected the heading is an axis of the selected segment, not a validation of permitted travel direction. Terrain and grade heights are schematic.
- Existing routing graph and datasets are unchanged.

Verification: JavaScript syntax checks plus Chrome WebGL checks of mapped-road clicks, close and wide zoom, camera orbit, and initial route heading. See tools/build/car_alignment_check.json. This is not a validation of every mapped road or a performance benchmark.
