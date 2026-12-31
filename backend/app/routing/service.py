"""Routing service: turns requests into algorithm calls and route payloads."""

from __future__ import annotations

import logging

from ..algorithms.dijkstra import TurnContext, astar, dijkstra
from ..algorithms.kshortest import k_shortest
from ..algorithms.pareto import pareto_routes
from ..constraints.vehicle import VehicleContext, validate_vehicle
from ..costs import Objective, Weights, route_metrics
from ..graph.models import Graph
from ..graph.state import GraphState, Snapshot

logger = logging.getLogger(__name__)

# Objectives that have a proven admissible heuristic -> use A*
ASTAR_OBJECTIVES = {Objective.FASTEST, Objective.SHORTEST}


class RoutingError(Exception):
    def __init__(self, message: str, status_code: int = 422):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


class RoutingService:
    def __init__(self, graph: Graph, state: GraphState):
        self.graph = graph
        self.state = state

    # ---------- helpers ----------

    def _check_nodes(self, source: str, destination: str) -> None:
        if source not in self.graph.nodes:
            raise RoutingError(f"Unknown source node: {source!r}", 404)
        if destination not in self.graph.nodes:
            raise RoutingError(f"Unknown destination node: {destination!r}", 404)
        if source == destination:
            raise RoutingError("Source and destination must differ", 422)

    def _vehicle(self, vehicle_type: str) -> VehicleContext:
        try:
            validate_vehicle(vehicle_type)
        except ValueError as e:
            raise RoutingError(str(e), 422)
        return VehicleContext(vehicle_type=vehicle_type)

    def _weights(self, w: dict | None) -> Weights:
        if w is None:
            return Weights()
        try:
            return Weights(time=w.get("time", 0.4), distance=w.get("distance", 0.1),
                           toll=w.get("toll", 0.2), eco=w.get("eco", 0.3))
        except (TypeError, ValueError) as e:
            raise RoutingError(f"Invalid weights: {e}", 422)

    def _turn(self, enabled: bool) -> TurnContext:
        return TurnContext(enabled=enabled)

    def _payload(self, snap: Snapshot, result, objective: Objective,
                 algorithm: str, vehicle: str) -> dict:
        return self._payload_from_edges(
            snap, result.edge_ids, result.node_ids, objective, algorithm, vehicle)

    def _payload_from_edges(self, snap: Snapshot, edge_ids: list[str],
                            node_ids: list[str], objective: Objective,
                            algorithm: str, vehicle: str) -> dict:
        metrics = route_metrics(self.graph, edge_ids, snap.traffic_overrides)
        geometry = self.graph.path_geometry(edge_ids)
        return {
            "algorithm": algorithm,
            "objective": objective.value,
            "node_ids": node_ids,
            "edge_ids": edge_ids,
            "metrics": metrics,
            "geometry": [[round(lon, 6), round(lat, 6)] for lat, lon in geometry],
            "state_version": snap.version,
            "vehicle": vehicle,
        }

    # ---------- endpoints ----------

    def find_route(self, source: str, destination: str,
                   objective: str = "fastest",
                   weights: dict | None = None,
                   vehicle_type: str = "car",
                   turn_penalties: bool = True) -> dict:
        self._check_nodes(source, destination)
        try:
            obj = Objective(objective)
        except ValueError:
            raise RoutingError(f"Unknown objective: {objective!r}", 422)
        if obj == Objective.PARETO:
            raise RoutingError(
                "objective 'pareto' returns a set; use POST /alternatives "
                "with mode='pareto'", 422)
        w = self._weights(weights)
        veh = self._vehicle(vehicle_type)
        turn = self._turn(turn_penalties)
        snap = self.state.snapshot()

        use_astar = obj in ASTAR_OBJECTIVES
        algo = astar if use_astar else dijkstra
        result = algo(self.graph, snap, source, destination, obj, w, veh, turn)
        if result is None:
            raise RoutingError(
                f"No route found from {source!r} to {destination!r} "
                f"(check closures, vehicle restrictions, one-way roads)",
                404)
        algo_name = "astar" if use_astar else "dijkstra"
        return self._payload(snap, result, obj, algo_name, vehicle_type)

    def find_alternatives(self, source: str, destination: str, k: int = 3,
                          objective: str = "fastest",
                          mode: str = "k_shortest",
                          weights: dict | None = None,
                          vehicle_type: str = "car",
                          turn_penalties: bool = True) -> dict:
        self._check_nodes(source, destination)
        try:
            obj = Objective(objective)
        except ValueError:
            raise RoutingError(f"Unknown objective: {objective!r}", 422)
        w = self._weights(weights)
        veh = self._vehicle(vehicle_type)
        turn = self._turn(turn_penalties)
        snap = self.state.snapshot()

        if mode == "pareto" or obj == Objective.PARETO:
            res = pareto_routes(self.graph, snap, source, destination,
                                vehicle=veh, turn=turn, max_routes=max(k, 10))
            routes = []
            for r in res["routes"][:k]:
                edge_ids = r["edge_ids"]
                payload = self._payload_from_edges(
                    snap, edge_ids, self._nodes_of(edge_ids, source),
                    Objective.FASTEST, "pareto-label-setting", vehicle_type)
                payload["metrics"].update({
                    "pareto_time_s": r["metrics"]["travel_time_s"],
                    "pareto_toll": r["metrics"]["toll_cost"],
                    "pareto_eco": r["metrics"]["eco_proxy"],
                })
                routes.append(payload)
            return {
                "mode": "pareto",
                "exact": res["exact"],
                "frontier_size": res["frontier_size"],
                "state_version": snap.version,
                "routes": routes,
            }

        if not (1 <= k <= 20):
            raise RoutingError("k must be between 1 and 20", 422)
        results = k_shortest(self.graph, snap, source, destination, k,
                             obj, w, veh, turn)
        if not results:
            raise RoutingError(
                f"No route found from {source!r} to {destination!r}", 404)
        routes = [self._payload(snap, r, obj, "yen-k-shortest", vehicle_type)
                  for r in results]
        return {
            "mode": "k_shortest",
            "k": len(routes),
            "state_version": snap.version,
            "routes": routes,
        }

    def _nodes_of(self, edge_ids: list[str], source: str) -> list[str]:
        nodes = [source]
        for eid in edge_ids:
            nodes.append(self.graph.edges[eid].dst)
        return nodes

    def recalculate(self, source: str, destination: str, **kwargs) -> dict:
        """Recompute a route against the current state version."""
        payload = self.find_route(source, destination, **kwargs)
        payload["recalculated"] = True
        return payload
