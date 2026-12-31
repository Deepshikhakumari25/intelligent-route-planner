# Testing

## Backend — pytest

```bash
cd backend
py -m pytest tests -q
```

Current suite: **37 tests**, all passing.

### Coverage

| File | What it verifies |
|---|---|
| `test_algorithms.py` | Dijkstra vs. exhaustive oracle (all 5 scalar objectives), parallel-edge selection, unreachable nodes, A*/Dijkstra cost equality, heuristic admissibility (h ≥ 0, h=0 for non-metric objectives), turn-angle classification, Yen's K-shortest (ordering, distinctness, k=1 ≡ Dijkstra, unreachable), Pareto dominance + frontier contains scalar optima, vehicle restrictions, route metrics |
| `test_state.py` | traffic update → cost change, recovery restores base cost, factor bounds, closure detour + reopen, close-all unreachable, snapshot isolation, concurrent snapshot consistency, vehicle weight override |
| `test_api.py` | health, all objectives, 404/422 paths, alternatives (k-shortest + pareto), traffic update/batch bounds, congestion simulation, close/open, recalculate, graph info, GeoJSON shape |
| `conftest.py` | deterministic small graphs written as CSV and loaded through the real loader |
| `oracle.py` | independent exhaustive simple-path enumerator used as ground truth |

Graph loading/validation edge cases (bad distances, duplicate ids, unknown
endpoints) are exercised implicitly through `write_graph` + `load_graph`;
add explicit negative CSV tests in `test_graph.py` if extended.

## Frontend

- `npm run build` verifies the bundle compiles.
- Manual/E2E workflow: open `http://localhost:5173`, select source and
  destination, calculate a route, request alternatives, simulate
  congestion, close a road via map click, recalculate.

### Playwright E2E — verified

Chromium binaries installed via `npx playwright install chromium`
(playwright 1.66.1). `playwright.config.js` auto-starts backend and
frontend (reusing already-running servers). Latest run:

```
3 passed (28.7s)
  ✓ dashboard loads graph and computes a route
  ✓ alternatives returns multiple routes
  ✓ traffic simulation updates state version
```

Screenshots of the running app are captured by
`frontend/scripts/capture_screenshots.js` into `docs/screenshots/`.

## Benchmarks

`scripts/benchmark.py` generates deterministic grid graphs (25–5000
nodes), measures CSV load time separately from A* latency over N runs,
and reports median/p95, expanded states, and tracemalloc peak memory.
Results are written to `docs/BENCHMARKS_RESULTS.md` — never fabricated;
re-run the script to regenerate.
