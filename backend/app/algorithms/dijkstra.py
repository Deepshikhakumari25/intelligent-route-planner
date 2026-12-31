"""State-space shortest path search.

The search state is (node_id, prev_edge_id) so that turn penalties can be
applied when transitioning between edges. prev_edge_id=None at the source.
All algorithms in this module share this machinery.
"""

from __future__ import annotations

import heapq
import math
from dataclasses import dataclass, field

from ..constraints.vehicle import VehicleContext, edge_allows
from ..costs import Objective, Weights, edge_costs, heuristic_cost, scalar_cost
from ..graph.models import Edge, Graph, turn_angle_deg
from ..graph.state import Snapshot

State = tuple[str, str | None]  # (node_id, prev_edge_id)

# Turn penalty table in seconds, indexed by turn category.
TURN_PENALTIES = {
    "straight": 0.0,
    "slight": 2.0,
    "right": 5.0,
    "left": 8.0,
    "u_turn": 25.0,
}

_U_TURN_DEG = 150.0
_SLIGHT_DEG = 60.0


def turn_category(in_bearing: float, out_bearing: float) -> str:
    """Classify a turn from bearings. Positive bearing delta = right turn."""
    delta = (out_bearing - in_bearing + 540.0) % 360.0 - 180.0
    angle = abs(delta)
    if angle >= _U_TURN_DEG:
        return "u_turn"
    if angle < 10.0:
        return "straight"
    if angle < _SLIGHT_DEG:
        return "slight"
    return "right" if delta > 0 else "left"


def edge_bearings(graph: Graph, edge: Edge) -> tuple[float, float]:
    """(entry bearing, exit bearing) of an edge from its geometry.

    Results are cached on the graph object (keyed by edge_id) since edge
    geometry is immutable.
    """
    cache = getattr(graph, "_bearing_cache", None)
    if cache is None:
        cache = graph._bearing_cache = {}
    if edge.edge_id in cache:
        return cache[edge.edge_id]
    src, dst = graph.nodes[edge.src], graph.nodes[edge.dst]
    pts = graph.edge_full_geometry(edge)
    if len(pts) >= 2:
        b_in = bearing_of(pts[0], pts[1])
        b_out = bearing_of(pts[-2], pts[-1])
    else:
        b = bearing_of((src.lat, src.lon), (dst.lat, dst.lon))
        b_in = b_out = b
    cache[edge.edge_id] = (b_in, b_out)
    return b_in, b_out


def bearing_of(p1, p2) -> float:
    from ..graph.models import bearing_deg
    return bearing_deg(p1[0], p1[1], p2[0], p2[1])


@dataclass
class TurnContext:
    """Configuration for turn-aware routing."""

    enabled: bool = True
    penalties: dict[str, float] = field(default_factory=lambda: dict(TURN_PENALTIES))

    def penalty_seconds(self, graph: Graph, prev_edge: Edge | None,
                        edge: Edge) -> float:
        """Turn penalty (seconds) entering `edge` from `prev_edge`."""
        if not self.enabled or prev_edge is None:
            return 0.0
        # bearing leaving the previous edge at the shared node
        _, prev_out = edge_bearings(graph, prev_edge)
        edge_in, _ = edge_bearings(graph, edge)
        cat = turn_category(prev_out, edge_in)
        return self.penalties.get(cat, 0.0)


def penalty_to_cost_units(penalty_s: float, objective: Objective,
                          weights: Weights | None) -> float:
    """Convert a seconds-based turn penalty into the objective's cost units."""
    if objective in (Objective.FASTEST,):
        return penalty_s
    if objective == Objective.WEIGHTED and weights is not None:
        return weights.time * penalty_s / 600.0  # NORM_TIME_S
    # other objectives: small normalized contribution so turns still matter
    return penalty_s / 600.0


@dataclass
class SearchResult:
    edge_ids: list[str]
    node_ids: list[str]
    cost: float
    states_expanded: int
    algorithm: str

    @property
    def reachable(self) -> bool:
        return bool(self.edge_ids) or self.node_ids == [] or True


def _snapshot_min_traffic(graph: Graph, snap: Snapshot) -> float:
    """Lower bound on effective traffic factor across all edges."""
    overrides = snap.traffic_overrides
    if overrides:
        return min(graph.min_base_traffic, min(overrides.values()))
    return graph.min_base_traffic


def _edge_traversable(graph: Graph, snap: Snapshot, edge: Edge,
                      vehicle: VehicleContext,
                      banned_edges: set[str] | None,
                      banned_nodes: set[str] | None) -> bool:
    if not snap.is_open(edge.edge_id):
        return False
    if banned_edges and edge.edge_id in banned_edges:
        return False
    if banned_nodes and edge.dst in banned_nodes:
        return False
    if not edge_allows(edge, vehicle):
        return False
    return True


def edge_step_cost(graph: Graph, snap: Snapshot, edge: Edge,
                   prev_edge: Edge | None, objective: Objective,
                   weights: Weights | None, turn: TurnContext) -> float:
    """Total scalar cost of traversing `edge` (incl. turn penalty)."""
    tf = snap.traffic_factor(edge)
    # compute only the metric(s) the objective needs
    if objective == Objective.FASTEST:
        base = edge.base_time_s * tf
    elif objective == Objective.SHORTEST:
        base = edge.distance_m
    elif objective == Objective.CHEAPEST:
        base = edge.toll_cost
    elif objective == Objective.ECO:
        from ..costs import eco_proxy
        base = eco_proxy(edge, tf)
    else:  # WEIGHTED needs all metrics
        from ..costs import edge_costs, scalar_cost
        base = scalar_cost(edge_costs(edge, tf), objective, weights or Weights())
    pen_s = turn.penalty_seconds(graph, prev_edge, edge) if turn.enabled else 0.0
    return base + penalty_to_cost_units(pen_s, objective, weights)


def dijkstra(graph: Graph, snap: Snapshot, source: str, goal: str,
             objective: Objective = Objective.FASTEST,
             weights: Weights | None = None,
             vehicle: VehicleContext | None = None,
             turn: TurnContext | None = None,
             banned_edges: set[str] | None = None,
             banned_nodes: set[str] | None = None,
             initial_prev_edge_id: str | None = None,
             max_expansions: int = 2_000_000) -> SearchResult | None:
    """Dijkstra over (node, prev_edge) states. Returns None if unreachable."""
    vehicle = vehicle or VehicleContext()
    turn = turn or TurnContext()
    weights = weights or Weights()

    start_prev = initial_prev_edge_id
    start_state: State = (source, start_prev)
    dist: dict[State, float] = {start_state: 0.0}
    prev_map: dict[State, tuple[State, Edge]] = {}
    heap: list[tuple[float, int, State]] = [(0.0, 0, start_state)]
    counter = 1
    expanded = 0

    while heap:
        g, _, state = heapq.heappop(heap)
        if g > dist.get(state, math.inf) + 1e-9:
            continue
        node, prev_eid = state
        if node == goal:
            return _reconstruct(prev_map, state, g, expanded)
        expanded += 1
        if expanded > max_expansions:
            break

        prev_edge = graph.edges.get(prev_eid) if prev_eid else None
        for edge in graph.adjacency.get(node, []):
            if not _edge_traversable(graph, snap, edge, vehicle,
                                     banned_edges, banned_nodes):
                continue
            step = edge_step_cost(graph, snap, edge, prev_edge,
                                  objective, weights, turn)
            nstate: State = (edge.dst, edge.edge_id)
            ng = g + step
            if ng < dist.get(nstate, math.inf) - 1e-9:
                dist[nstate] = ng
                prev_map[nstate] = (state, edge)
                heapq.heappush(heap, (ng, counter, nstate))
                counter += 1
    return None


def astar(graph: Graph, snap: Snapshot, source: str, goal: str,
          objective: Objective = Objective.FASTEST,
          weights: Weights | None = None,
          vehicle: VehicleContext | None = None,
          turn: TurnContext | None = None,
          banned_edges: set[str] | None = None,
          banned_nodes: set[str] | None = None,
          initial_prev_edge_id: str | None = None,
          max_expansions: int = 2_000_000) -> SearchResult | None:
    """A* over (node, prev_edge) states with an admissible heuristic.

    The heuristic is only non-zero for SHORTEST and FASTEST objectives,
    where a proven lower bound exists. For other objectives it degenerates
    to Dijkstra (h = 0), which is still correct.
    """
    vehicle = vehicle or VehicleContext()
    turn = turn or TurnContext()
    weights = weights or Weights()
    min_tf = _snapshot_min_traffic(graph, snap)
    h_cache: dict[str, float] = {}

    def h_of(node_id: str) -> float:
        h = h_cache.get(node_id)
        if h is None:
            h = heuristic_cost(graph, node_id, goal, objective, min_tf)
            h_cache[node_id] = h
        return h

    start_state: State = (source, initial_prev_edge_id)
    dist: dict[State, float] = {start_state: 0.0}
    prev_map: dict[State, tuple[State, Edge]] = {}
    heap: list[tuple[float, float, int, State]] = [
        (h_of(source), 0.0, 0, start_state)
    ]
    counter = 1
    expanded = 0

    while heap:
        f, g, _, state = heapq.heappop(heap)
        if g > dist.get(state, math.inf) + 1e-9:
            continue
        node, prev_eid = state
        if node == goal:
            return _reconstruct(prev_map, state, g, expanded)
        expanded += 1
        if expanded > max_expansions:
            break

        prev_edge = graph.edges.get(prev_eid) if prev_eid else None
        for edge in graph.adjacency.get(node, []):
            if not _edge_traversable(graph, snap, edge, vehicle,
                                     banned_edges, banned_nodes):
                continue
            step = edge_step_cost(graph, snap, edge, prev_edge,
                                  objective, weights, turn)
            nstate: State = (edge.dst, edge.edge_id)
            ng = g + step
            if ng < dist.get(nstate, math.inf) - 1e-9:
                dist[nstate] = ng
                prev_map[nstate] = (state, edge)
                h = h_of(edge.dst)
                heapq.heappush(heap, (ng + h, ng, counter, nstate))
                counter += 1
    return None


def _reconstruct(prev_map: dict[State, tuple[State, Edge]],
                 goal_state: State, cost: float,
                 expanded: int) -> SearchResult:
    edge_ids: list[str] = []
    node_ids: list[str] = []
    state = goal_state
    while state in prev_map:
        pstate, edge = prev_map[state]
        edge_ids.append(edge.edge_id)
        node_ids.append(edge.src)
        state = pstate
    edge_ids.reverse()
    node_ids.reverse()
    node_ids.append(goal_state[0])
    return SearchResult(edge_ids=edge_ids, node_ids=node_ids,
                        cost=cost, states_expanded=expanded,
                        algorithm="state-space-search")
