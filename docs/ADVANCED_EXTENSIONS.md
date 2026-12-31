# Advanced Extensions

## Implemented in Phase 1

- Dynamic traffic simulation (seeded congestion, per-edge/batch updates,
  recovery) — clearly labeled **simulated** in UI and docs.
- Turn-aware routing via `(node, prev_edge)` state space and bearing-based
  turn classification.
- K-shortest alternative routes (Yen's algorithm).
- Pareto-optimal routing (exact label-setting with dominance pruning;
  truncation honestly flagged via `exact: false`).
- Vehicle restrictions enforced only where edge metadata exists
  (`allowed_vehicles`, `max_weight_t`).
- Versioned graph-state snapshots for consistent concurrent reads.

## Planned (NOT implemented)

These are documented for future phases and are **not** part of the
current system:

- **Real OpenStreetMap graph import** — parse OSM XML/PBF into the same
  `nodes.csv`/`edges.csv` schema (or a direct importer); add real
  geometries, speed limits, turn restrictions.
- **Live traffic provider** — e.g. TomTom/HERE free tiers replacing the
  simulated congestion model.
- **EV battery-state routing** — state-augmented search
  `(node, prev_edge, soc)` with charging stations as refuel nodes.
- **Charging station optimization** — detour cost vs. charge time trade-off.
- **Multimodal public transportation** — GTFS timetable integration,
  transfer penalties, mode-specific costs.
- **Time-dependent transit / routing** — FIFO time-dependent Dijkstra for
  scheduled services and live traffic profiles.
- **ALT landmarks / contraction hierarchies** — faster heuristics and
  query times for large graphs.
- **Isochrones / reachability surfaces** — multi-target forward searches.
- **Map matching / GPS traces** — snap noisy traces to the edge set.
