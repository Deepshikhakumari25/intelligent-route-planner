# API Documentation

Base URL: `http://localhost:8000` (frontend calls it via `/api` proxy).

All request bodies are JSON with Pydantic validation. Errors return
`{"detail": "..."}` with status 404 (unknown node/edge, unreachable),
422 (validation/domain), or 500.

## GET /health

Liveness + current state version.

```json
{"status": "ok", "state_version": 0}
```

## POST /route

Single optimal route.

Request:

| Field | Type | Default | Notes |
|---|---|---|---|
| source | string | — | node id, required |
| destination | string | — | node id, required |
| objective | enum | `fastest` | fastest, shortest, cheapest, eco, weighted |
| weights | object | defaults | `{time, distance, toll, eco}` each ≥ 0, not all 0 |
| vehicle | enum | `car` | car, truck, ev |
| turn_penalties | bool | true | |

`objective: "pareto"` is rejected here (422) — use `/alternatives`.

Response `RouteResponse`:

```json
{
  "algorithm": "astar",
  "objective": "fastest",
  "node_ids": ["n0_0", "...", "n4_4"],
  "edge_ids": ["e0", "..."],
  "metrics": {"distance_m": 5820.9, "travel_time_s": 433.9,
              "toll_cost": 9.76, "eco_proxy": 1543.0, "edge_count": 8},
  "geometry": [[lon, lat], ...],
  "state_version": 0,
  "vehicle": "car"
}
```

`geometry` is GeoJSON order `[longitude, latitude]`.

## POST /alternatives

Request adds:

| Field | Type | Default |
|---|---|---|
| k | int 1–20 | 3 |
| mode | enum | `k_shortest` (or `pareto`) |
| objective | enum | `fastest` |

`mode=k_shortest` → Yen's algorithm; each route scored by `objective`.
`mode=pareto` (or `objective=pareto`) → Pareto frontier over
`(time, toll, eco)`; response includes `exact` (bool) and `frontier_size`.

## POST /traffic/update

```json
{"edge_id": "e10", "factor": 2.0}
```

Factor must be in `[0.25, 5.0]` (keeps A* admissible). Returns new
`state_version`.

## POST /traffic/batch

```json
{"updates": {"e10": 2.0, "e11": 1.5}}
```

## POST /traffic/congestion

```json
{"edge_ids": ["e10"], "factor": 1.8, "fraction": 0.3, "seed": 42}
```

`edge_ids` optional — if omitted, a seeded random `fraction` of all edges
is congested. Response lists `updated_edges`.

## POST /traffic/recover

Body optional: `{"edge_id": "e10"}` recovers one edge; empty body `{}`
recovers all overrides.

## POST /roads/close · POST /roads/open

```json
{"edge_id": "e10"}
```

Closures never delete graph data — reopening restores the original edge.

## POST /route/recalculate

Same body as `/route`; recomputes against the current `state_version`.
Response adds `"recalculated": true`.

## GET /graph/info

Node/edge counts, speed/traffic bounds, state version, counts of closed
roads and traffic overrides, `data_source: "synthetic"`.

## GET /graph/edges

Full network for rendering: `nodes[]` (id, lat, lon, name) and
`edges[]` (id, src, dst, road_class, one_way, distance_m, speed_kmh,
toll_cost, effective traffic_factor, closed flag, geometry as
`[lon, lat]` pairs).
