# Roadmap

## Phase 1 (this delivery) — complete

- [x] Synthetic grid city generator (deterministic, configurable size)
- [x] Directed graph model with parallel edges, one-way, geometry,
      tolls, road classes, vehicle restrictions
- [x] CSV loader with strict validation
- [x] Cost functions: time, distance, toll, eco proxy, weighted
- [x] Dijkstra + A* (admissible heuristics where proven)
- [x] Turn-aware state-space routing
- [x] Yen's K-shortest alternatives
- [x] Pareto label-setting with exactness flagging
- [x] Dynamic traffic, congestion simulation, recovery
- [x] Road close/reopen with versioned snapshots
- [x] FastAPI backend + React/Leaflet frontend
- [x] pytest suite + API tests + reproducible benchmarks
- [x] Documentation set

## Phase 2 — data & scale

- [ ] OSM import pipeline (osmium → edge table → graph snapshots)
- [ ] PostGIS / partitioned graph storage
- [ ] ALT landmarks or CH for large-graph performance
- [ ] Real traffic provider adapter (simulator remains default)

## Phase 3 — richer routing

- [ ] Time-dependent (FIFO) routing
- [ ] EV battery-state + charging optimization
- [ ] Multimodal transit (GTFS)
- [ ] Isochrones and reachability analysis

## Phase 4 — productization

- [ ] Auth, quotas, API versioning
- [ ] WebSocket live updates
- [ ] Playwright CI E2E suite
- [ ] Hosted demo deployment
