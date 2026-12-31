import pytest

from app.graph.loader import load_graph
from app.graph.models import Edge, Graph, Node
from app.graph.state import GraphState


def write_graph(tmp_path, nodes, edges):
    """nodes: list of (id, lat, lon, name); edges: list of dicts."""
    import csv
    nc = tmp_path / "nodes.csv"
    ec = tmp_path / "edges.csv"
    with open(nc, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["node_id", "lat", "lon", "name"])
        for nid, lat, lon, name in nodes:
            w.writerow([nid, lat, lon, name])
    with open(ec, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["edge_id", "src", "dst", "distance_m", "speed_kmh",
                    "toll_cost", "road_class", "one_way", "traffic_factor",
                    "geometry", "allowed_vehicles", "vehicle_restrictions"])
        for e in edges:
            w.writerow([e["edge_id"], e["src"], e["dst"], e["distance_m"],
                        e["speed_kmh"], e.get("toll_cost", 0),
                        e.get("road_class", "residential"),
                        int(e.get("one_way", False)),
                        e.get("traffic_factor", 1.0), e.get("geometry", ""),
                        e.get("allowed_vehicles", "car,truck,ev"),
                        e.get("vehicle_restrictions", "")])
    return load_graph(nc, ec)


@pytest.fixture
def small_graph(tmp_path):
    """Diamond graph: a->b->d, a->c->d, plus a->d direct, b->c link.

    Coordinates roughly collinear so turn penalties stay small.
    """
    nodes = [
        ("a", 0.0, 0.0, "A"),
        ("b", 0.0, 0.01, "B"),
        ("c", 0.01, 0.005, "C"),
        ("d", 0.01, 0.015, "D"),
        ("e", 0.02, 0.02, "E isolated-ish"),
    ]
    edges = [
        dict(edge_id="ab1", src="a", dst="b", distance_m=1000, speed_kmh=50,
             toll_cost=2.0, traffic_factor=1.0),
        dict(edge_id="ab2", src="a", dst="b", distance_m=1200, speed_kmh=60,
             toll_cost=0.0, traffic_factor=1.0),  # parallel edge
        dict(edge_id="bc", src="b", dst="c", distance_m=900, speed_kmh=40,
             toll_cost=1.0),
        dict(edge_id="bd", src="b", dst="d", distance_m=1100, speed_kmh=45,
             toll_cost=3.0),
        dict(edge_id="cd", src="c", dst="d", distance_m=800, speed_kmh=50,
             toll_cost=0.5),
        dict(edge_id="ad", src="a", dst="d", distance_m=2500, speed_kmh=70,
             toll_cost=8.0),
        dict(edge_id="cb", src="c", dst="b", distance_m=900, speed_kmh=40),
        dict(edge_id="de", src="d", dst="e", distance_m=700, speed_kmh=30),
    ]
    return write_graph(tmp_path, nodes, edges)


@pytest.fixture
def one_way_graph(tmp_path):
    nodes = [("a", 0, 0, ""), ("b", 0, 0.01, "")]
    edges = [
        dict(edge_id="ab", src="a", dst="b", distance_m=500, speed_kmh=50,
             one_way=True),
    ]
    return write_graph(tmp_path, nodes, edges)


@pytest.fixture
def state():
    return GraphState()
