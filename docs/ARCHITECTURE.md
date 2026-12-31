# Architecture

## Overview

```
React SPA ──/api proxy──> FastAPI ──> RoutingService ──> algorithms
                              │            │
                              │            ├── Graph (immutable)
                              │            └── GraphState (versioned)
                              ├── TrafficService
                              └── SQLite EventLog
```

## Layers

### Graph (`app/graph/`)

- `models.py` — `Node`, `Edge` (frozen dataclasses), `Graph`.
  `Edge` is a **directed** segment; parallel roads are distinct edges with
  unique `edge_id`s. Geometry is a `(lat, lon)` waypoint tuple.
- `loader.py` — CSV loading with strict validation: positive distance /
  speed / traffic bounds, known endpoints, no self-loops, unique ids.
  Nothing is silently dropped.
- `state.py` — `GraphState` holds dynamic conditions (traffic overrides,
  closed-edge set) behind a lock. `snapshot()` returns an immutable
  `Snapshot{version, traffic_overrides, closed_edges}` so concurrent
  requests never observe torn state. Base edge data is never mutated;
  recovery is exact by construction.

### Costs (`app/costs.py`)

- `Objective` enum: fastest, shortest, cheapest, eco, weighted, pareto.
- `edge_costs()` returns raw metrics: `time_s = distance/(speed)×traffic`,
  `distance_m`, `toll`, `eco` (proxy = class emission factor × km ×
  congestion multiplier — explicitly an estimate).
- `scalar_cost()` picks/combines metrics; weighted uses fixed
  normalization constants (`NORM_*`) so heterogeneous units combine
  sanely. `Weights` validates non-negativity and non-zero sum.
- `heuristic_cost()` provides **provably admissible** A* heuristics only
  for `fastest` (straight-line distance ÷ max speed × min effective
  traffic) and `shortest` (great-circle distance). All other objectives
  get h = 0 (correct, Dijkstra-equivalent).

### Algorithms (`app/algorithms/`)

All searches run over the state space `(node_id, prev_edge_id)` so turn
penalties can depend on the incoming edge. Parallel edges are handled
naturally because edge identity is part of the state.

- `dijkstra.py` — heapq-based label-correcting search (re-opening allowed,
  so it is correct even with inconsistent heuristics). `astar()` shares
  the machinery with a heuristic. `TurnContext` maps turn angle
  (straight/slight/right/left/U-turn) to second penalties, converted to
  the objective's cost units.
- `kshortest.py` — Yen's algorithm over the same state space; spur
  searches inherit the root path's last edge for correct turn penalties.
  Returns loopless paths in increasing cost.
- `pareto.py` — multi-criteria label setting over `(time, toll, eco)`.
  Labels are pruned by Pareto dominance at each state; the result is
  flagged `exact` only if no cap (`MAX_LABELS_PER_STATE`,
  `MAX_TOTAL_EXPANSIONS`) was hit.

### Services

- `RoutingService` (`app/routing/service.py`) — validates nodes,
  objective, weights, vehicle; picks A* vs Dijkstra; builds response
  payloads (metrics, GeoJSON `[lon, lat]` geometry, state version).
- `TrafficService` (`app/traffic/service.py`) — single/batch traffic
  updates bounded to `[0.25, 5.0]` (keeps the A* heuristic admissible),
  seeded congestion simulation, per-edge/global recovery.
- `VehicleContext` (`app/constraints/vehicle.py`) — enforces
  `allowed_vehicles` and `max_weight_t` **only where metadata exists**.

### API (`app/api/routes.py`)

FastAPI app with Pydantic request/response models, exception handlers
mapping domain errors to 404/422/500, CORS for the dev frontend, request
logging, and a `GET /graph/edges` endpoint that ships the whole network
(nodes + edges + live traffic/closure flags) for map rendering.

### Persistence (`app/database/db.py`)

SQLite event log (`backend/data/irp_events.db`) recording traffic and
closure mutations with state versions — audit trail, not a graph store.

## Consistency model

- Static graph: immutable after `load_graph`.
- Dynamic state: single `GraphState` guarded by `RLock`; every request
  takes one `snapshot()` and uses it for the whole computation →
  serializable, consistent reads.
- `state_version` is returned in every route response so clients can
  detect stale results after traffic/closure changes.
