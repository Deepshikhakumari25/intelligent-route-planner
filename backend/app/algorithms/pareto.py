"""Pareto-optimal multi-criteria routing.

Label-setting (multi-criteria label correcting) over (node, prev_edge)
states with metrics (travel_time_s, toll_cost, eco_proxy). A label is
dominated if another label at the same state is <= in every metric and
< in at least one. The algorithm is EXACT when it terminates without
hitting the label cap; otherwise results are flagged approximate.
"""

from __future__ import annotations

import heapq
import math
from dataclasses import dataclass, field

from ..constraints.vehicle import VehicleContext, edge_allows
from ..costs import edge_costs
from ..graph.models import Edge, Graph
from ..graph.state import Snapshot
from .dijkstra import State, TurnContext, _edge_traversable, edge_bearings, turn_category

MetricVector = tuple[float, float, float]  # (time_s, toll, eco)

# cap on stored labels per state to bound memory/time
MAX_LABELS_PER_STATE = 64
MAX_TOTAL_EXPANSIONS = 500_000


@dataclass
class ParetoLabel:
    state: State
    metrics: MetricVector
    edge_path: tuple[str, ...] = ()
    prev: "ParetoLabel | None" = field(default=None, compare=False)

    def dominates(self, other: "ParetoLabel") -> bool:
        a, b = self.metrics, other.metrics
        return all(x <= y for x, y in zip(a, b)) and any(x < y for x, y in zip(a, b))

    def __lt__(self, other):
        return sum(self.metrics) < sum(other.metrics)


def _turn_penalty_s(graph: Graph, snap: Snapshot, prev_edge: Edge | None,
                    edge: Edge, turn: TurnContext) -> float:
    if not turn.enabled or prev_edge is None:
        return 0.0
    _, prev_out = edge_bearings(graph, prev_edge)
    edge_in, _ = edge_bearings(graph, edge)
    cat = turn_category(prev_out, edge_in)
    return turn.penalties.get(cat, 0.0)


def pareto_routes(graph: Graph, snap: Snapshot, source: str, goal: str,
                  vehicle: VehicleContext | None = None,
                  turn: TurnContext | None = None,
                  max_routes: int = 10,
                  banned_edges: set[str] | None = None,
                  banned_nodes: set[str] | None = None) -> dict:
    """Compute the Pareto frontier over (time, toll, eco) at the goal.

    Returns dict with 'routes' (list of edge-id lists, nondominated),
    'exact' flag, and 'expansions'. Routes are simple in state space but
    may revisit nodes via different incoming edges.
    """
    vehicle = vehicle or VehicleContext()
    # Turn penalties (seconds) are added to the time metric when enabled.
    turn = turn or TurnContext(enabled=False)

    start: State = (source, None)
    labels_at: dict[State, list[ParetoLabel]] = {start: [ParetoLabel(start, (0.0, 0.0, 0.0))]}
    heap: list[tuple[float, int, ParetoLabel]] = [(0.0, 0, labels_at[start][0])]
    counter = 1
    expanded = 0
    truncated = False
    goal_labels: list[ParetoLabel] = []

    while heap:
        _, _, label = heapq.heappop(heap)
        node, prev_eid = label.state
        # skip if this label was superseded/dominated since push? We keep all
        # nondominated labels; check label still present.
        if label not in labels_at.get(label.state, []):
            continue
        if node == goal:
            goal_labels.append(label)
            continue
        expanded += 1
        if expanded > MAX_TOTAL_EXPANSIONS:
            truncated = True
            break

        prev_edge = graph.edges.get(prev_eid) if prev_eid else None
        for edge in graph.adjacency.get(node, []):
            if not _edge_traversable(graph, snap, edge, vehicle,
                                     banned_edges, banned_nodes):
                continue
            tf = snap.traffic_factor(edge)
            c = edge_costs(edge, tf)
            pen = _turn_penalty_s(graph, snap, prev_edge, edge, turn)
            new_metrics = (label.metrics[0] + c.time_s + pen,
                           label.metrics[1] + c.toll,
                           label.metrics[2] + c.eco)
            nstate: State = (edge.dst, edge.edge_id)
            new_label = ParetoLabel(
                state=nstate,
                metrics=new_metrics,
                edge_path=label.edge_path + (edge.edge_id,),
                prev=label,
            )
            existing = labels_at.setdefault(nstate, [])
            # dominance check both ways
            if any(l.dominates(new_label) for l in existing):
                continue
            existing[:] = [l for l in existing if not new_label.dominates(l)]
            if len(existing) >= MAX_LABELS_PER_STATE:
                truncated = True
                continue
            existing.append(new_label)
            heapq.heappush(heap, (sum(new_metrics), counter, new_label))
            counter += 1

    # collect nondominated goal labels (across all prev_edge states at goal)
    all_goal: list[ParetoLabel] = []
    for (n, _), labs in labels_at.items():
        if n == goal:
            all_goal.extend(labs)
    frontier: list[ParetoLabel] = []
    for l in all_goal:
        if not any(o.dominates(l) for o in all_goal if o is not l):
            frontier.append(l)
    frontier.sort(key=lambda l: l.metrics)

    routes = []
    seen = set()
    for l in frontier[:max_routes]:
        path = list(l.edge_path)
        key = tuple(path)
        if key not in seen:
            seen.add(key)
            routes.append({
                "edge_ids": path,
                "metrics": {
                    "travel_time_s": round(l.metrics[0], 1),
                    "toll_cost": round(l.metrics[1], 2),
                    "eco_proxy": round(l.metrics[2], 1),
                },
            })
    return {
        "routes": routes,
        "exact": not truncated,
        "expansions": expanded,
        "frontier_size": len(frontier),
    }
