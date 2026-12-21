# Interchange routing audit

The user screenshot appears to show Changlingpi Great Bridge / Fulong Road to Zone 343 near Xueyuan Boulevard. The reconstructed origin is approximate (114.0081, 22.616); it is not an exact click coordinate.

The imported road graph and cached OSM feature geometry show one-way trunk links 392827334, 1057905802, 1057905803, 399662408 and 399662405 connecting the elevated trunk road to Liuxian Boulevard. The ramp is not an invented loop. Crossing roads without a shared graph node cannot be treated as junctions.

The approximate route has 4.10 km mapped road length and 93 m unverified zone-centre gap. Independent Dijkstra agrees with A* for both clicked and either-side departure options. No overlapping reversal was detected. The shortest-path comparison is for chosen access points in the imported, directed graph, not real-world turn-by-turn navigation. The full data includes unsupported restrictions, and the latest survey may not match historical dates.

## Changes
- Crisp major, minor and local road vectors at street zoom in 2D.
- Route direction arrows in 2D and 3D.
- Longer mapped routes are explicitly identified; ramps/grade separation are explained.
- Existing route geometry and full PBF remain untouched.

## Validation
- JavaScript syntax checks passed for all three changed files.
- 2D local browser route and route-card smoke check passed (zero JS exceptions).
- Independent directed shortest-path check: 12 sampled routes plus both options for reconstructed interchange.
- 3D arrows syntax checked but not separately visually verified.
- Broader earlier full-graph sweep: 258 valid and 17 unavailable zone-derived routes; 180 flagged for review, including 20 geometric backtracking flags. These flags are not necessarily routing errors; graph coverage and entrance uncertainty remain.
