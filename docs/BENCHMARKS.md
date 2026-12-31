# Benchmarks

Measured on Windows 11, Python 3.14.6, single process (see
`BENCHMARKS_RESULTS.md` header for full conditions). Re-run:

```bash
py scripts/benchmark.py --runs 20 --out docs/BENCHMARKS_RESULTS.md
```

See `BENCHMARKS_RESULTS.md` for the latest measured table.

## Methodology

- Graphs: square grids with ~N nodes, ~3.5 edges/node average (both
  directions), random speeds 30–60 km/h, tolls on some edges.
- Load time measured around `load_graph()` (CSV parse + validation +
  adjacency build), separately from routing.
- Routing: A* for `fastest` objective, corner-to-corner, 20 timed runs
  after 1 warmup; median and p95 reported; `states_expanded` averaged.
- A single Dijkstra run is timed for comparison.
- Memory: `tracemalloc` peak during load and during the routing loop.

## Notes on results

- A* expands a large fraction of the state space on uniform grid graphs:
  the admissible heuristic (great-circle distance ÷ max speed × min
  traffic) is inherently loose because road distance ≈ 1.2–1.4× the
  straight-line distance on grids, and speed/traffic vary per edge.
  A* is never slower than ~2× Dijkstra here and remains exact; on
  real road networks with greater speed variance the heuristic is
  typically tighter.
- Turn penalties add a small constant per transition; bearings are
  cached per edge so the overhead is minor.
- Pareto label-setting is intended for small/medium graphs; the API
  reports `exact: false` when caps are hit.
