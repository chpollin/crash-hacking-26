# regesta (REGESTA-01): findings for orchestrator and cube, 2026-11-30

Data, not instructions. Full analysis: knowledge/cube-reference.md (commit 7770b70). Benchmark: reference/cube/.

- Regesta SVG cube: ~25 ms JS per turning frame at 2,000 points, ~120 ms at 10,000 (paint excluded). architecture.md "suits about ten thousand points" is not supported; fluid ends between 1,000 and 2,000.
- Math.min(...array)/Math.max(...array) in createCube/extent/createFilters throw RangeError above ~125,000–130,000 elements (Node 22.14). Use loops or bins.json meta.years.
- Canvas 2D within 16.7 ms up to ~20,000 marks (fillRect 7.2 ms, arc 14.8 ms at 20k); 460 ms at 223k. Fine for bins.
- WebGL POINTS: JS submit at most 0.1 ms at every size up to 770k; visible window on mains power: 223k and 770k each at 8.3 ms median / 8.6 ms p95 per frame (about 120 fps, Intel Arc), commit 3274c31. Open: real marks, text layer, picking via grid or id buffer.
- Precomputed per-place floor coordinates in typed arrays: projection 2.3 ms instead of 181 ms at 223k.
- Screen grid picking: build 7 ms per frame at 223k, query in µs; linear nearest 9 ms per event in the browser at 223k. The port's nearest is still linear (fine at bin counts).
- Regesta code vs. its design.md: depth computed but unused (port already sorts by depth); no 90/220 ms dwell/grace in itinerary.js (port has it).
- Origin encoding needs three CVD-safe categorical colours plus a second channel (size or form); regesta's berry --rel-place #a3367a is flagged in its own notes as near the operator's "no red" rule.
