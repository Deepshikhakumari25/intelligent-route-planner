"""Exhaustive oracle: enumerate all simple paths and pick min cost."""

from itertools import combinations

from app.costs import Objective, Weights, edge_costs, scalar_cost
from app.graph.models import Graph
from app.graph.state import Snapshot
from app.algorithms.dijkstra import TurnContext, edge_step_cost
from app.constraints.vehicle import VehicleContext


def oracle_best(graph: Graph, snap: Snapshot, source: str, goal: str,
                objective: Objective, weights: Weights | None = None,
                vehicle: VehicleContext | None = None,
                turn: TurnContext | None = None,
                banned_edges=None, banned_nodes=None,
                initial_prev_edge_id=None):
    """Return (edge_ids, cost) of the min-cost walk found by DFS over simple
    node paths. Exact for small graphs."""
    weights = weights or Weights()
    vehicle = vehicle or VehicleContext()
    turn = turn or TurnContext(enabled=True)
    best = {"cost": float("inf"), "path": None}

    def cost_of(path_edges):
        total = 0.0
        prev = graph.edges.get(initial_prev_edge_id) if initial_prev_edge_id else None
        for eid in path_edges:
            e = graph.edges[eid]
            tf = snap.traffic_factor(e)
            total += edge_step_cost(graph, snap, e, prev, objective, weights, turn)
            prev = e
        return total

    def dfs(node, path_edges, visited):
        if node == goal:
            c = cost_of(path_edges)
            if c < best["cost"]:
                best["cost"] = c
                best["path"] = list(path_edges)
            return
        for e in graph.adjacency.get(node, []):
            if not snap.is_open(e.edge_id):
                continue
            if banned_edges and e.edge_id in banned_edges:
                continue
            if e.dst in visited:
                continue
            if banned_nodes and e.dst in banned_nodes:
                continue
            from app.constraints.vehicle import edge_allows
            if not edge_allows(e, vehicle):
                continue
            visited.add(e.dst)
            path_edges.append(e.edge_id)
            dfs(e.dst, path_edges, visited)
            path_edges.pop()
            visited.discard(e.dst)

    dfs(source, [], {source})
    return best["path"], best["cost"]
