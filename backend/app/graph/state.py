"""Versioned dynamic routing state.

The static Graph (nodes/edges/geometry) is immutable. Dynamic conditions —
traffic factors, road closures, and vehicle context — live in GraphState,
which is guarded by a lock. Every read produces an immutable Snapshot so
concurrent requests cannot observe torn state.
"""

from __future__ import annotations

import threading
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Snapshot:
    """Immutable view of dynamic routing state at a given version."""

    version: int
    # edge_id -> effective traffic factor (only edges with overrides present)
    traffic_overrides: dict[str, float]
    closed_edges: frozenset[str]

    def traffic_factor(self, edge) -> float:
        return self.traffic_overrides.get(edge.edge_id, edge.traffic_factor)

    def is_open(self, edge_id: str) -> bool:
        return edge_id not in self.closed_edges


class GraphState:
    """Thread-safe holder of dynamic routing state.

    Base travel times are never modified: traffic overrides multiply the
    stored base traffic factor, and closures are a separate set so roads can
    always be reopened without touching the static graph.
    """

    def __init__(self):
        self._lock = threading.RLock()
        self._version = 0
        self._traffic: dict[str, float] = {}   # edge_id -> override factor
        self._closed: set[str] = set()

    @property
    def version(self) -> int:
        with self._lock:
            return self._version

    def snapshot(self) -> Snapshot:
        with self._lock:
            return Snapshot(
                version=self._version,
                traffic_overrides=dict(self._traffic),
                closed_edges=frozenset(self._closed),
            )

    def _bump(self):
        self._version += 1

    # ---- traffic ----

    # Bounds keep the A* travel-time heuristic provably admissible:
    # no override may make traffic faster than MIN_TRAFFIC_FLOOR.
    MIN_TRAFFIC_FLOOR = 0.25
    MAX_TRAFFIC_CEIL = 5.0

    def set_traffic(self, edge_id: str, factor: float) -> Snapshot:
        self._validate_factor(factor, edge_id)
        with self._lock:
            self._traffic[edge_id] = factor
            self._bump()
            return self.snapshot()

    def _validate_factor(self, factor: float, edge_id: str):
        if not (self.MIN_TRAFFIC_FLOOR <= factor <= self.MAX_TRAFFIC_CEIL):
            raise ValueError(
                f"Traffic factor for {edge_id} must be in "
                f"[{self.MIN_TRAFFIC_FLOOR}, {self.MAX_TRAFFIC_CEIL}], got {factor}"
            )

    def update_traffic_batch(self, updates: dict[str, float]) -> Snapshot:
        for eid, f in updates.items():
            self._validate_factor(f, eid)
        with self._lock:
            self._traffic.update(updates)
            self._bump()
            return self.snapshot()

    def clear_traffic(self, edge_id: str | None = None) -> Snapshot:
        """Remove overrides (edge_id=None clears all -> recovery)."""
        with self._lock:
            if edge_id is None:
                self._traffic.clear()
            else:
                self._traffic.pop(edge_id, None)
            self._bump()
            return self.snapshot()

    # ---- closures ----

    def close_edge(self, edge_id: str) -> Snapshot:
        with self._lock:
            self._closed.add(edge_id)
            self._bump()
            return self.snapshot()

    def open_edge(self, edge_id: str) -> Snapshot:
        with self._lock:
            self._closed.discard(edge_id)
            self._bump()
            return self.snapshot()

    def effective_traffic_map(self, graph) -> dict[str, float]:
        """Full edge_id -> effective traffic factor map for a snapshot."""
        snap = self.snapshot()
        return {
            eid: snap.traffic_overrides.get(eid, e.traffic_factor)
            for eid, e in graph.edges.items()
        }
