"""Cost functions for routing objectives.

All functions return the cost of traversing a single edge in consistent
units for their objective. The weighted objective normalizes each metric
by fixed reference scales before combining.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from enum import Enum

from .graph.models import Edge, Graph

# Reference scales used to normalize heterogeneous units for weighted routing.
# Chosen so that a typical 10 km trip contributes ~O(1) per metric.
NORM_TIME_S = 600.0       # 10 minutes
NORM_DISTANCE_M = 10_000.0
NORM_TOLL = 10.0          # currency units
NORM_ECO = 2_000.0        # eco-proxy units

# Estimated CO2 proxy emission factors (grams per km) by road class and
# representative speed band. This is an ESTIMATE, not measured emissions.
_ECO_FACTOR_BY_CLASS = {
    "motorway": 210.0,
    "primary": 240.0,
    "secondary": 280.0,
    "tertiary": 320.0,
    "residential": 350.0,
}

# Stop-and-go penalty factor applied to slow edges for the eco proxy.
_ECO_SPEED_PENALTY_KMH = 15.0


class Objective(str, Enum):
    FASTEST = "fastest"          # minimize travel time
    SHORTEST = "shortest"        # minimize distance
    CHEAPEST = "cheapest"        # minimize toll cost
    ECO = "eco"                  # minimize eco proxy
    WEIGHTED = "weighted"        # normalized multi-criteria
    PARETO = "pareto"            # Pareto-optimal set (time, toll, eco)


@dataclass(frozen=True)
class Weights:
    """Normalized combination weights. Must be non-negative, not all zero."""

    time: float = 0.4
    distance: float = 0.1
    toll: float = 0.2
    eco: float = 0.3

    def __post_init__(self):
        vals = (self.time, self.distance, self.toll, self.eco)
        if any(v < 0 or not math.isfinite(v) for v in vals):
            raise ValueError("Weights must be finite and non-negative")
        if sum(vals) <= 0:
            raise ValueError("At least one weight must be positive")


@dataclass(frozen=True)
class EdgeCosts:
    """Per-edge metric values (un-normalized) used by metrics and weighted cost."""

    time_s: float
    distance_m: float
    toll: float
    eco: float


def eco_proxy(edge: Edge, traffic_factor: float = 1.0) -> float:
    """Estimated eco proxy score for an edge (lower = greener).

    Proxy = emission factor (g/km by road class) x distance (km) x a
    congestion multiplier. NOT actual CO2 measurement.
    """
    factor = _ECO_FACTOR_BY_CLASS.get(edge.road_class, 300.0)
    speed = edge.speed_kmh
    if speed < _ECO_SPEED_PENALTY_KMH:
        factor *= 1.0 + (_ECO_SPEED_PENALTY_KMH - speed) / _ECO_SPEED_PENALTY_KMH
    congestion = 1.0 + 0.5 * max(0.0, traffic_factor - 1.0)
    return factor * (edge.distance_m / 1000.0) * congestion


def edge_costs(edge: Edge, traffic_factor: float) -> EdgeCosts:
    """Compute all raw metrics for traversing an edge."""
    time_s = edge.base_time_s * traffic_factor
    return EdgeCosts(
        time_s=time_s,
        distance_m=edge.distance_m,
        toll=edge.toll_cost,
        eco=eco_proxy(edge, traffic_factor),
    )


def scalar_cost(costs: EdgeCosts, objective: Objective, weights: Weights) -> float:
    """Scalarize an edge's metrics for the given objective."""
    if objective == Objective.FASTEST:
        return costs.time_s
    if objective == Objective.SHORTEST:
        return costs.distance_m
    if objective == Objective.CHEAPEST:
        return costs.toll
    if objective == Objective.ECO:
        return costs.eco
    if objective == Objective.WEIGHTED:
        return (
            weights.time * costs.time_s / NORM_TIME_S
            + weights.distance * costs.distance_m / NORM_DISTANCE_M
            + weights.toll * costs.toll / NORM_TOLL
            + weights.eco * costs.eco / NORM_ECO
        )
    raise ValueError(f"Objective {objective} has no scalar cost")


def heuristic_cost(graph: Graph, node_id: str, goal: str,
                   objective: Objective, min_traffic: float) -> float:
    """Admissible A* heuristic in the same units as scalar_cost.

    Only defined for objectives with a proven lower bound:
      - SHORTEST: great-circle distance to goal (road distance >= straight line)
      - FASTEST: straight-line distance / max possible speed * min traffic
    For other objectives returns 0.0 (Dijkstra-equivalent, still correct).
    `min_traffic` must be a true lower bound on effective traffic factors
    for the current snapshot.
    """
    if objective == Objective.SHORTEST:
        n, g = graph.nodes[node_id], graph.nodes[goal]
        return haversine_between(n.lat, n.lon, g.lat, g.lon)
    if objective == Objective.FASTEST:
        n, g = graph.nodes[node_id], graph.nodes[goal]
        dist_m = haversine_between(n.lat, n.lon, g.lat, g.lon)
        # lower bound: fastest possible speed, least possible congestion
        return dist_m / (graph.max_speed_kmh / 3.6) * min_traffic
    return 0.0


def haversine_between(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    from .graph.models import haversine_m
    return haversine_m(lat1, lon1, lat2, lon2)


def route_metrics(graph: Graph, edge_ids: list[str],
                  traffic: dict[str, float]) -> dict:
    """Aggregate metrics for a route (list of edge ids)."""
    total_time = 0.0
    total_dist = 0.0
    total_toll = 0.0
    total_eco = 0.0
    for eid in edge_ids:
        e = graph.edges[eid]
        tf = traffic.get(eid, e.traffic_factor)
        c = edge_costs(e, tf)
        total_time += c.time_s
        total_dist += c.distance_m
        total_toll += c.toll
        total_eco += c.eco
    return {
        "distance_m": round(total_dist, 1),
        "travel_time_s": round(total_time, 1),
        "toll_cost": round(total_toll, 2),
        "eco_proxy": round(total_eco, 1),
        "edge_count": len(edge_ids),
    }
