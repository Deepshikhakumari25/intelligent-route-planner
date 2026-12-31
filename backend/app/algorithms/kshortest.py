"""K-shortest loopless paths via Yen's algorithm.

Operates on the same (node, prev_edge) state space as the base search, so
turn penalties, traffic, closures, and vehicle restrictions are respected
in every candidate path. Candidate paths are scored by the selected
scalar objective.
"""

from __future__ import annotations

import heapq
from dataclasses import dataclass

from ..constraints.vehicle import VehicleContext
from ..costs import Objective, Weights
from ..graph.models import Graph
from ..graph.state import Snapshot
from .dijkstra import SearchResult, TurnContext, dijkstra


@dataclass(frozen=True)
class Candidate:
    cost: float
    edge_ids: tuple[str, ...]

    def __lt__(self, other):
        return self.cost < other.cost


def _path_cost(graph: Graph, snap: Snapshot, edge_ids: list[str],
               objective: Objective, weights: Weights,
               vehicle: VehicleContext, turn: TurnContext) -> float:
    """Score a full edge-id path including turn penalties."""
    from .dijkstra import edge_step_cost
    total = 0.0
    prev_edge = None
    for eid in edge_ids:
        edge = graph.edges[eid]
        total += edge_step_cost(graph, snap, edge, prev_edge,
                                objective, weights, turn)
        prev_edge = edge
    return total


def _nodes_of_path(graph: Graph, source: str, edge_ids: list[str]) -> list[str]:
    nodes = [source]
    for eid in edge_ids:
        nodes.append(graph.edges[eid].dst)
    return nodes


def k_shortest(graph: Graph, snap: Snapshot, source: str, goal: str, k: int,
               objective: Objective = Objective.FASTEST,
               weights: Weights | None = None,
               vehicle: VehicleContext | None = None,
               turn: TurnContext | None = None) -> list[SearchResult]:
    """Yen's algorithm. Returns up to k loopless paths in increasing cost.

    Each SearchResult carries the scalar objective cost and edge/node ids.
    """
    if k <= 0:
        return []
    weights = weights or Weights()
    vehicle = vehicle or VehicleContext()
    turn = turn or TurnContext()

    first = dijkstra(graph, snap, source, goal, objective, weights,
                     vehicle, turn)
    if first is None:
        return []

    A: list[tuple[list[str], float]] = [(first.edge_ids, first.cost)]
    B: list[Candidate] = []
    seen_paths: set[tuple[str, ...]] = {tuple(first.edge_ids)}

    for _ in range(1, k):
        prev_edges, _ = A[-1]
        prev_nodes = _nodes_of_path(graph, source, prev_edges)

        for i in range(len(prev_edges)):
            spur_node = prev_nodes[i]
            root_edges = prev_edges[:i]
            root_cost = _path_cost(graph, snap, root_edges, objective,
                                   weights, vehicle, turn) if root_edges else 0.0

            # edges to ban: the edge each existing A-path takes at spur_node
            # when it shares the same root prefix
            banned_edges: set[str] = set()
            for p_edges, _ in A:
                if len(p_edges) > i and p_edges[:i] == root_edges:
                    banned_edges.add(p_edges[i])
            # also ban candidate edges from B sharing the root (standard Yen)
            for cand in B:
                ce = list(cand.edge_ids)
                if len(ce) > i and ce[:i] == root_edges:
                    banned_edges.add(ce[i])

            banned_nodes = set(prev_nodes[:i])  # root nodes except spur

            spur_prev = root_edges[-1] if root_edges else None
            spur = dijkstra(graph, snap, spur_node, goal, objective, weights,
                            vehicle, turn, banned_edges=banned_edges,
                            banned_nodes=banned_nodes,
                            initial_prev_edge_id=spur_prev)
            if spur is None:
                continue
            total_edges = root_edges + spur.edge_ids
            key = tuple(total_edges)
            if key in seen_paths:
                continue
            seen_paths.add(key)
            total_cost = root_cost + spur.cost
            heapq.heappush(B, Candidate(total_cost, key))

        if not B:
            break
        # pop until a candidate not already in A is found
        best = None
        while B:
            cand = heapq.heappop(B)
            if not any(tuple(a[0]) == cand.edge_ids for a in A):
                best = cand
                break
        if best is None:
            break
        A.append((list(best.edge_ids), best.cost))

    results = []
    for edge_ids, cost in A[:k]:
        nodes = _nodes_of_path(graph, source, edge_ids)
        results.append(SearchResult(
            edge_ids=edge_ids, node_ids=nodes, cost=cost,
            states_expanded=0, algorithm="yen-k-shortest"))
    return results
