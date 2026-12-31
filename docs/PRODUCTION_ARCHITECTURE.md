# Production Architecture (target state)

Phase 1 is a modular monolith suitable for development and demos. A
production deployment would evolve as follows.

## Proposed evolution

```
┌──────────┐   ┌────────────┐   ┌──────────────┐   ┌─────────────┐
│ React SPA│──>│ API Gateway│──>│ Routing svc  │──>│ Graph store │
│ (CDN)    │   │ (auth,rl)  │   │ (stateless)  │   │ (PostGIS /  │
└──────────┘   └────────────┘   └──────┬───────┘   │  partitioned│
                                      │           │  edge table) │
                              ┌───────┴────────┐  └─────────────┘
                              │ Traffic svc    │
                              │ (provider      │
                              │  adapters)     │
                              └───────┬────────┘
                              ┌───────┴────────┐
                              │ Event bus /    │
                              │ state versions │
                              └────────────────┘
```

## Key changes vs. Phase 1

- **Graph storage**: move from CSV to PostGIS or a partitioned edge table;
  keep the immutable-snapshot read model but version snapshots
  (content hash) instead of an in-memory counter.
- **Stateless routing workers**: multiple uvicorn workers; graph +
  snapshot published via a versioned cache (Redis) so traffic updates
  propagate consistently.
- **Traffic**: provider adapter interface (`TrafficProvider` protocol)
  with the simulator as the default implementation; per-edge TTL caches.
- **AuthN/Z**: API keys/OAuth at the gateway; per-user quotas.
- **Observability**: structured logs (already JSON-able), metrics
  (Prometheus) for latency/expansions, tracing per request.
- **Frontend**: code-split map chunks, service worker caching of the
  static graph, WebSocket channel for live traffic/closure events.
- **Data pipeline**: OSM import job (osmium/osmnx) → validated edge
  table → graph snapshots; CI validation of CSV/graph invariants.

## What stays the same

- The `(node, prev_edge)` state-space formulation and cost functions.
- Snapshot-based consistent reads (versioned, immutable).
- Honest algorithm labeling (exact vs. approximate Pareto).
