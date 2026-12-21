# Grade-separated 3D roads

The existing offline routing graph is preserved. The grade metadata is generated from the same locally imported Guangdong PBF, with its node and edge arrays compared byte-for-byte to the current routing graph. No additional download or dependencies are required.

- Road-level data covers 31,493 tagged segments. Positive OSM layers become raised deck strips with side faces and connected approach roads. Negative layers use dashed schematic guides on the terrain (no underground terrain cutaway).
- The layer height uses an illustrative 7 m per OSM layer, multiplied by the existing terrain exaggeration. This is not a measured bridge height or clearance. OSM layer labels describe relative levels and may be incomplete.
- The exact routing edge ID accompanies each waypoint segment, so the ribbon, directional arrows and animated EV use the corresponding road grade rather than snapping to an unrelated overlapping road.
- In 3D, clicking a visible raised road is projected to the deck and the selected road edge is passed to the router. The simulated either-carriageway mode may still reposition to a valid alternative as before.
- Ground roads and elevated roads use separate cached GPU meshes. Street-level deck detail appears on zoom-in; actual basemap imagery remains the existing terrain texture.
- Existing OSM one-way and turn restrictions remain unchanged. No shortcut is invented simply because roads appear to cross.

## Regeneration

The new full PBF builder writes all three road assets together. For the existing graph, regenerate grade metadata alone using:
    python -S tools/build/make_road_levels.py
or supply --pbf with the same extract used for routing. Export fails before publishing if the node/edge arrays do not match. The app warns when the grade file is missing.

## Checks

- 31,493 grade records checked against exact imported edge coordinates.
- 20 full-graph route samples, 5,213 waypoint segments, correct endpoint alignment and directed traversal.
- Approximate Fulong Road / Liuxian Boulevard screenshot reconstruction to Zone 343: 16 elevated edges, maximum OSM level 2; road distance 4.10 km; zero detected backtracking.
- Independent Dijkstra matches the current A* on 12 sampled selected-access routes and both departure options at the reconstructed interchange.
- Actual Chrome WebGL smoke test: 31,493 grade records loaded, raised decks and route meshes rendered, zero JavaScript exceptions. Final interchange screenshot inspected at street zoom. Hardware performance on other PCs is not benchmarked.
- New full PBF builder integration has been syntax checked; the grade export itself was run against the complete local PBF.
