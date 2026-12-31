"""Traffic management: updates, congestion simulation, recovery.

Base travel times live on the immutable edges; traffic state only stores
multiplicative overrides, so recovery is always exact.
"""

from __future__ import annotations

import logging
import random

from ..graph.models import Graph
from ..graph.state import GraphState, Snapshot

logger = logging.getLogger(__name__)


class TrafficService:
    def __init__(self, graph: Graph, state: GraphState):
        self.graph = graph
        self.state = state

    def _check_edges(self, edge_ids: list[str]) -> None:
        unknown = [e for e in edge_ids if e not in self.graph.edges]
        if unknown:
            raise KeyError(f"Unknown edge ids: {unknown}")

    def set_factor(self, edge_id: str, factor: float) -> Snapshot:
        if edge_id not in self.graph.edges:
            raise KeyError(f"Unknown edge id: {edge_id!r}")
        try:
            return self.state.set_traffic(edge_id, factor)
        except ValueError as e:
            raise ValueError(str(e))

    def batch_update(self, updates: dict[str, float]) -> Snapshot:
        self._check_edges(list(updates.keys()))
        return self.state.update_traffic_batch(updates)

    def recover(self, edge_id: str | None = None) -> Snapshot:
        if edge_id is not None and edge_id not in self.graph.edges:
            raise KeyError(f"Unknown edge id: {edge_id!r}")
        return self.state.clear_traffic(edge_id)

    def simulate_congestion(self, edge_ids: list[str] | None = None,
                            factor: float = 1.8,
                            fraction: float = 0.3,
                            seed: int | None = None) -> dict:
        """Simulate congestion on a random subset (or given edges).

        Returns the applied updates. factor is clamped to state bounds.
        """
        factor = max(GraphState.MIN_TRAFFIC_FLOOR,
                     min(GraphState.MAX_TRAFFIC_CEIL, factor))
        if edge_ids:
            self._check_edges(edge_ids)
            targets = list(edge_ids)
        else:
            rng = random.Random(seed)
            all_ids = list(self.graph.edges.keys())
            count = max(1, int(len(all_ids) * fraction))
            targets = rng.sample(all_ids, count)
        updates = {eid: factor for eid in targets}
        snap = self.state.update_traffic_batch(updates)
        logger.info("Simulated congestion on %d edges (factor=%.2f, v%d)",
                    len(targets), factor, snap.version)
        return {"updated_edges": targets, "factor": factor,
                "state_version": snap.version}

    def recover_all(self) -> Snapshot:
        return self.state.clear_traffic(None)
