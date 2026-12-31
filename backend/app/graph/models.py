"""Core graph data model: nodes, directed edges, and the road graph."""

from __future__ import annotations

import math
from dataclasses import dataclass, field

EARTH_RADIUS_M = 6371000.0


def haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance in meters between two lat/lon points."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * EARTH_RADIUS_M * math.asin(math.sqrt(min(1.0, a)))


def bearing_deg(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Initial bearing from point 1 to point 2, in degrees [0, 360)."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dl = math.radians(lon2 - lon1)
    y = math.sin(dl) * math.cos(p2)
    x = math.cos(p1) * math.sin(p2) - math.sin(p1) * math.cos(p2) * math.cos(dl)
    return (math.degrees(math.atan2(y, x)) + 360.0) % 360.0


def turn_angle_deg(in_bearing: float, out_bearing: float) -> float:
    """Absolute turn angle in [0, 180]; 0 = straight, 180 = U-turn."""
    d = abs(out_bearing - in_bearing) % 360.0
    return d if d <= 180.0 else 360.0 - d


@dataclass(frozen=True)
class Node:
    node_id: str
    lat: float
    lon: float
    name: str = ""


@dataclass(frozen=True)
class Edge:
    """A single directed road segment. Parallel edges have distinct ids."""

    edge_id: str
    src: str
    dst: str
    distance_m: float
    speed_kmh: float
    toll_cost: float = 0.0
    road_class: str = "residential"
    one_way: bool = False
    traffic_factor: float = 1.0
    geometry: tuple[tuple[float, float], ...] = ()  # (lat, lon) waypoints
    allowed_vehicles: frozenset[str] | None = None  # None => all vehicles
    max_weight_t: float | None = None

    @property
    def base_time_s(self) -> float:
        """Uncongested travel time in seconds."""
        return self.distance_m / (self.speed_kmh / 3.6)

    def entry_geometry(self, node: Node, next_node: Node) -> list[tuple[float, float]]:
        """Waypoints used for turn-bearing calculation at entry.

        Returns (lat, lon) points describing the edge's initial direction.
        """
        if self.geometry:
            return list(self.geometry[:2])
        return [(node.lat, node.lon), (next_node.lat, next_node.lon)]


@dataclass
class Graph:
    """Directed weighted road graph. Immutable after construction."""

    nodes: dict[str, Node] = field(default_factory=dict)
    edges: dict[str, Edge] = field(default_factory=dict)
    # adjacency: node_id -> list of edges leaving that node
    adjacency: dict[str, list[Edge]] = field(default_factory=dict)
    max_speed_kmh: float = 1.0
    min_base_traffic: float = 1.0
    min_effective_traffic: float = 1.0

    def edge_endpoints(self, edge: Edge) -> tuple[Node, Node]:
        return self.nodes[edge.src], self.nodes[edge.dst]

    def edge_full_geometry(self, edge: Edge) -> list[tuple[float, float]]:
        """Full (lat, lon) polyline for an edge including endpoints."""
        src = self.nodes[edge.src]
        dst = self.nodes[edge.dst]
        pts = [(src.lat, src.lon)]
        for lat, lon in edge.geometry:
            pts.append((lat, lon))
        pts.append((dst.lat, dst.lon))
        # de-duplicate consecutive identical points
        out = [pts[0]]
        for p in pts[1:]:
            if p != out[-1]:
                out.append(p)
        return out

    def path_geometry(self, edge_ids: list[str]) -> list[tuple[float, float]]:
        """Concatenated (lat, lon) polyline for a sequence of edges."""
        pts: list[tuple[float, float]] = []
        for eid in edge_ids:
            edge = self.edges[eid]
            geom = self.edge_full_geometry(edge)
            if pts and geom and pts[-1] == geom[0]:
                pts.extend(geom[1:])
            elif geom:
                pts.extend(geom)
        return pts

    def stats(self) -> dict:
        return {
            "node_count": len(self.nodes),
            "edge_count": len(self.edges),
            "directed": True,
            "max_speed_kmh": self.max_speed_kmh,
            "min_base_traffic": self.min_base_traffic,
        }
