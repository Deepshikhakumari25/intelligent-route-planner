# Intelligent Route Planner

A full-stack routing application that finds efficient routes through a road
network using classical graph algorithms — Dijkstra, A*, Yen's K-shortest
paths, and exact Pareto-frontier label setting — with dynamic traffic,
road closures, turn penalties, and vehicle restrictions.

All map data is a **deterministic synthetic city**; all traffic is
**simulated**. No paid APIs or cloud services are required.

## Problem statement

Given a weighted directed road graph where edge weights depend on the
routing objective (travel time, distance, toll, eco proxy, or a weighted
combination), find:

- the optimal route for a chosen objective,
- alternative routes (K-shortest, Yen's algorithm),
- the Pareto-optimal set of routes trading off time / toll / eco impact,

under dynamic conditions: simulated congestion, temporary road closures,
turn penalties, and per-vehicle access restrictions.

## Features (implemented)

- Directed weighted graph with parallel edges, one-way roads, per-edge
  geometry, road classes, tolls, speed limits, and vehicle restrictions.
- Cost functions: travel time (`distance/speed × traffic`), distance,
  toll, eco-friendly **proxy** (estimated, not measured CO₂), and a
  normalized weighted combination.
- Algorithms: Dijkstra (from scratch, `heapq`), A* (admissible heuristics
  for time/distance objectives only), Yen's K-shortest loopless paths,
  exact Pareto label-setting with dominance pruning and truncation
  detection, turn-aware state-space search `(node, previous edge)`.
- Dynamic state: versioned, thread-safe snapshots; traffic overrides,
  congestion simulation, recovery, road close/reopen — all without
  mutating the static graph.
- FastAPI backend with Pydantic validation, structured errors, logging.
- React + Vite + Leaflet dashboard with OpenStreetMap tiles: route
  calculation, alternatives, route comparison stats, traffic simulation,
  road closure controls, recalculation.
- SQLite event log for traffic/closure changes.
- pytest suite (37 tests) covering algorithms, dynamic state, and API.
- Reproducible benchmarks (`scripts/benchmark.py`).

## Architecture

```
frontend/   React + Vite + Leaflet dashboard (proxies /api -> :8000)
backend/    FastAPI app
  app/graph/       immutable graph model, CSV loader/validation, state
  app/costs.py     cost functions + normalization
  app/algorithms/  dijkstra, astar, kshortest (Yen), pareto
  app/routing/     RoutingService orchestration
  app/traffic/     TrafficService (congestion, recovery)
  app/constraints/ vehicle restrictions
  app/api/         REST endpoints
  app/database/    SQLite event log
data/synthetic_city/  nodes.csv, edges.csv (generated)
scripts/    generate_city.py, benchmark.py
docs/       architecture, algorithms, API, testing, benchmarks
```

See `docs/ARCHITECTURE.md` for details.

## Technology stack

- Backend: Python 3.14, FastAPI, Pydantic v2, SQLite (stdlib), pytest
- Algorithms: hand-written Dijkstra/A*/Yen/Pareto — no routing libraries
- Frontend: React 18, Vite 5, Leaflet 1.9, OpenStreetMap tiles
- Testing: pytest + FastAPI TestClient; Playwright E2E specs provided
  (see `docs/TESTING.md`)

## Installation

Backend (Python ≥3.11):

```bash
cd backend
pip install -r requirements.txt
```

Frontend (Node ≥18):

```bash
cd frontend
npm install
```

Regenerate the synthetic city (optional):

```bash
py scripts/generate_city.py --size 5 --output data/synthetic_city
```

## Run

Backend (from `backend/`):

```bash
py -m uvicorn app.api.routes:app --host 127.0.0.1 --port 8000
```

Frontend (from `frontend/`):

```bash
npm run dev   # http://localhost:5173, proxies /api -> :8000
```

## API examples

```bash
# fastest route
curl -X POST http://localhost:8000/route -H 'Content-Type: application/json' \
  -d '{"source":"n0_0","destination":"n4_4","objective":"fastest"}'

# 3 cheapest alternatives
curl -X POST http://localhost:8000/alternatives -H 'Content-Type: application/json' \
  -d '{"source":"n0_0","destination":"n4_4","k":3,"objective":"cheapest"}'

# Pareto frontier
curl -X POST http://localhost:8000/alternatives -H 'Content-Type: application/json' \
  -d '{"source":"n0_0","destination":"n4_4","mode":"pareto","k":5}'

# simulate congestion, close a road, recalculate
curl -X POST http://localhost:8000/traffic/congestion -H 'Content-Type: application/json' \
  -d '{"fraction":0.3,"factor":2.0,"seed":42}'
curl -X POST http://localhost:8000/roads/close -H 'Content-Type: application/json' \
  -d '{"edge_id":"e10"}'
curl -X POST http://localhost:8000/route/recalculate -H 'Content-Type: application/json' \
  -d '{"source":"n0_0","destination":"n4_4","objective":"fastest"}'
```

Full endpoint reference: `docs/API_DOCUMENTATION.md`.

## Application Screenshots

Real captures of the running application (FastAPI backend + React
frontend live, synthetic city data, simulated traffic):

### Dashboard & network

![Dashboard](docs/screenshots/01_dashboard.png)

![Full road network](docs/screenshots/02_network.png)

### Routing

![Fastest route](docs/screenshots/03_fastest_route.png)

![Alternative routes comparison](docs/screenshots/04_alternatives.png)

### Dynamic routing

![Traffic congestion + recalculation](docs/screenshots/05_congestion.png)

![Road selected for closure](docs/screenshots/06_road_selected.png)

![Road closed](docs/screenshots/07_road_closed.png)

![Road reopened](docs/screenshots/08_road_reopened.png)

Regenerate with `node frontend/scripts/capture_screenshots.js`
(both servers must be running).

## Portfolio Assets

Marketing cards generated from real project data
(`scripts/generate_social_images.py`). All figures shown are measured or
verified — no fabricated metrics.

### LinkedIn (1200×1500)

![LinkedIn 1 — project overview](docs/social/linkedin-1.png)
![LinkedIn 2 — algorithms](docs/social/linkedin-2.png)
![LinkedIn 3 — dynamic routing](docs/social/linkedin-3.png)
![LinkedIn 4 — benchmarks](docs/social/linkedin-4.png)
![LinkedIn 5 — architecture & honesty](docs/social/linkedin-5.png)

### Instagram (1080×1350)

![Instagram 1 — hero](docs/social/instagram-1.png)
![Instagram 2 — routing objectives](docs/social/instagram-2.png)
![Instagram 3 — algorithm deep-dive](docs/social/instagram-3.png)
![Instagram 4 — dynamic routing](docs/social/instagram-4.png)
![Instagram 5 — benchmarks](docs/social/instagram-5.png)
![Instagram 6 — quality & roadmap](docs/social/instagram-6.png)

> **Scope note:** the road network is synthetic and all traffic is
> simulated. Eco-friendly routing is an estimated proxy, not measured
> emissions. OSM import, live traffic, EV battery routing, and multimodal
> transit are planned future work — see `docs/ROADMAP.md`.

## Testing

```bash
cd backend
py -m pytest tests -q
```

See `docs/TESTING.md` for coverage details and E2E instructions.

## Benchmarks

Measured on this machine — see `docs/BENCHMARKS.md` and the generated
`docs/BENCHMARKS_RESULTS.md`. Graph load time is measured separately from
route latency (median / p95) and explored-state counts.

## Current limitations

- Synthetic grid city only (no real OSM import yet).
- Eco score is an **estimated proxy**, not measured emissions.
- A* heuristics exist only for time/distance objectives; other objectives
  run Dijkstra-equivalent search.
- Pareto label-setting is exact on small graphs but is capped
  (`MAX_LABELS_PER_STATE`, `MAX_TOTAL_EXPANSIONS`); large graphs return
  `exact: false` (flagged, never silently wrong).
- Traffic is simulated; no live provider integration.
- Turn penalties are bearing-based estimates from edge geometry.

## Future improvements (not implemented)

See `docs/ADVANCED_EXTENSIONS.md` and `docs/ROADMAP.md`: real OSM import,
EV battery/charging routing, multimodal transit, time-dependent routing.
