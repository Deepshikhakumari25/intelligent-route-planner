"""CSV loading and validation for the road network graph."""

from __future__ import annotations

import csv
import logging
from pathlib import Path

from .models import Edge, Graph, Node, haversine_m

logger = logging.getLogger(__name__)

MAX_SPEED_KMH = 300.0
MAX_DISTANCE_M = 200_000.0
MIN_TRAFFIC = 0.05
MAX_TRAFFIC = 10.0


def _parse_float(value: str, field: str, row: int) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        raise ValueError(f"Row {row}: invalid numeric value for {field}: {value!r}")


def _parse_geometry(raw: str) -> tuple[tuple[float, float], ...]:
    """Parse 'lat,lon;lat,lon;...' into tuple of (lat, lon)."""
    if not raw or not raw.strip():
        return ()
    pts = []
    for part in raw.strip().split(";"):
        bits = part.split(",")
        if len(bits) != 2:
            raise ValueError(f"Malformed geometry point: {part!r}")
        pts.append((float(bits[0]), float(bits[1])))
    return tuple(pts)


def load_graph(nodes_csv: str | Path, edges_csv: str | Path) -> Graph:
    """Load and validate a graph from CSV files.

    Raises ValueError on any invalid record. Parallel edges are preserved
    because each row carries a unique edge_id.
    """
    nodes: dict[str, Node] = {}
    edges: dict[str, Edge] = {}

    with open(nodes_csv, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            nid = row["node_id"].strip()
            if not nid:
                raise ValueError("Node row missing node_id")
            if nid in nodes:
                raise ValueError(f"Duplicate node_id: {nid}")
            lat = _parse_float(row["lat"], "lat", reader.line_num)
            lon = _parse_float(row["lon"], "lon", reader.line_num)
            if not (-90 <= lat <= 90) or not (-180 <= lon <= 180):
                raise ValueError(f"Node {nid}: lat/lon out of range ({lat}, {lon})")
            nodes[nid] = Node(nid, lat, lon, row.get("name", "").strip())

    with open(edges_csv, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            ln = reader.line_num
            eid = row["edge_id"].strip()
            if not eid:
                raise ValueError(f"Row {ln}: missing edge_id")
            if eid in edges:
                raise ValueError(f"Row {ln}: duplicate edge_id {eid!r}")
            src = row["src"].strip()
            dst = row["dst"].strip()
            if src not in nodes:
                raise ValueError(f"Edge {eid}: unknown source node {src!r}")
            if dst not in nodes:
                raise ValueError(f"Edge {eid}: unknown destination node {dst!r}")
            if src == dst:
                raise ValueError(f"Edge {eid}: self-loop not allowed")

            dist = _parse_float(row["distance_m"], "distance_m", ln)
            speed = _parse_float(row["speed_kmh"], "speed_kmh", ln)
            toll = _parse_float(row.get("toll_cost") or "0", "toll_cost", ln)
            traffic = _parse_float(row.get("traffic_factor") or "1", "traffic_factor", ln)

            if not (0 < dist <= MAX_DISTANCE_M):
                raise ValueError(f"Edge {eid}: invalid distance_m {dist}")
            if not (0 < speed <= MAX_SPEED_KMH):
                raise ValueError(f"Edge {eid}: invalid speed_kmh {speed}")
            if toll < 0:
                raise ValueError(f"Edge {eid}: negative toll_cost {toll}")
            if not (MIN_TRAFFIC <= traffic <= MAX_TRAFFIC):
                raise ValueError(f"Edge {eid}: traffic_factor {traffic} out of range")

            allowed_raw = (row.get("allowed_vehicles") or "").strip()
            allowed = frozenset(v.strip() for v in allowed_raw.split(",") if v.strip()) or None
            restr_raw = (row.get("vehicle_restrictions") or "").strip()
            max_weight = None
            if restr_raw:
                for part in restr_raw.split(";"):
                    k, _, v = part.partition("=")
                    if k.strip() == "max_weight_t":
                        max_weight = _parse_float(v, "max_weight_t", ln)

            one_way = row.get("one_way", "0").strip() in ("1", "true", "True", "yes")
            edges[eid] = Edge(
                edge_id=eid,
                src=src,
                dst=dst,
                distance_m=dist,
                speed_kmh=speed,
                toll_cost=toll,
                road_class=row.get("road_class", "residential").strip() or "residential",
                one_way=one_way,
                traffic_factor=traffic,
                geometry=_parse_geometry(row.get("geometry", "")),
                allowed_vehicles=allowed,
                max_weight_t=max_weight,
            )

    # sanity: edge distance should not be wildly below straight-line distance
    for e in edges.values():
        a, b = nodes[e.src], nodes[e.dst]
        straight = haversine_m(a.lat, a.lon, b.lat, b.lon)
        if e.distance_m < straight * 0.5:
            logger.warning("Edge %s distance %.1f m is below 50%% of straight-line %.1f m",
                           e.edge_id, e.distance_m, straight)

    adjacency: dict[str, list[Edge]] = {nid: [] for nid in nodes}
    max_speed = 1.0
    min_traffic = MAX_TRAFFIC
    for e in edges.values():
        adjacency[e.src].append(e)
        max_speed = max(max_speed, e.speed_kmh)
        min_traffic = min(min_traffic, e.traffic_factor)

    graph = Graph(
        nodes=nodes,
        edges=edges,
        adjacency=adjacency,
        max_speed_kmh=max_speed,
        min_base_traffic=min_traffic,
        # Admissibility floor: dynamic overrides are bounded below by
        # GraphState.MIN_TRAFFIC_FLOOR (0.25).
        min_effective_traffic=min(min_traffic, 0.25),
    )
    logger.info("Loaded graph: %d nodes, %d edges", len(nodes), len(edges))
    return graph
