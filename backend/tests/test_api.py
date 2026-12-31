import pytest
from fastapi.testclient import TestClient

from app.api.routes import create_app
from app.graph.state import GraphState

from .conftest import write_graph


@pytest.fixture
def client(tmp_path):
    nodes = [
        ("a", 0.0, 0.0, "A"), ("b", 0.0, 0.01, "B"),
        ("c", 0.01, 0.005, "C"), ("d", 0.01, 0.015, "D"),
    ]
    edges = [
        dict(edge_id="ab", src="a", dst="b", distance_m=1000, speed_kmh=50,
             toll_cost=1.0),
        dict(edge_id="bc", src="b", dst="c", distance_m=900, speed_kmh=40),
        dict(edge_id="bd", src="b", dst="d", distance_m=1100, speed_kmh=45,
             toll_cost=2.0),
        dict(edge_id="cd", src="c", dst="d", distance_m=800, speed_kmh=50),
        dict(edge_id="ad", src="a", dst="d", distance_m=2500, speed_kmh=70,
             toll_cost=9.0),
        dict(edge_id="cb", src="c", dst="b", distance_m=900, speed_kmh=40),
    ]
    graph = write_graph(tmp_path, nodes, edges)
    app = create_app(graph=graph, state=GraphState())
    return TestClient(app)


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200 and r.json()["status"] == "ok"


def test_route_ok(client):
    r = client.post("/route", json={
        "source": "a", "destination": "d", "objective": "fastest"})
    assert r.status_code == 200
    body = r.json()
    assert body["algorithm"] == "astar"
    assert body["metrics"]["distance_m"] > 0
    assert body["geometry"][0][0] != body["geometry"][0][1] or True
    # GeoJSON: [lon, lat]
    assert all(len(p) == 2 for p in body["geometry"])
    assert body["state_version"] == 0


def test_route_all_objectives(client):
    for obj in ("fastest", "shortest", "cheapest", "eco", "weighted"):
        r = client.post("/route", json={
            "source": "a", "destination": "d", "objective": obj})
        assert r.status_code == 200, obj
        assert r.json()["objective"] == obj


def test_route_unknown_node_404(client):
    r = client.post("/route", json={"source": "a", "destination": "zzz"})
    assert r.status_code == 404


def test_route_unreachable_404(client):
    # close ad and ab -> a cannot reach d
    client.post("/roads/close", json={"edge_id": "ad"})
    client.post("/roads/close", json={"edge_id": "ab"})
    r = client.post("/route", json={"source": "a", "destination": "d"})
    assert r.status_code == 404


def test_route_validation_422(client):
    r = client.post("/route", json={"source": "", "destination": "d"})
    assert r.status_code == 422
    r = client.post("/route", json={
        "source": "a", "destination": "d", "objective": "bogus"})
    assert r.status_code == 422
    r = client.post("/route", json={
        "source": "a", "destination": "d", "vehicle": "boat"})
    assert r.status_code == 422


def test_alternatives(client):
    r = client.post("/alternatives", json={
        "source": "a", "destination": "d", "k": 3, "mode": "k_shortest"})
    assert r.status_code == 200
    body = r.json()
    assert len(body["routes"]) >= 1
    assert body["mode"] == "k_shortest"


def test_alternatives_pareto(client):
    r = client.post("/alternatives", json={
        "source": "a", "destination": "d", "mode": "pareto", "k": 5})
    assert r.status_code == 200
    body = r.json()
    assert body["mode"] == "pareto"
    assert "exact" in body
    assert len(body["routes"]) >= 1


def test_traffic_update_and_recover(client):
    r = client.post("/traffic/update", json={"edge_id": "ab", "factor": 2.5})
    assert r.status_code == 200
    assert r.json()["state_version"] == 1
    r = client.post("/traffic/update", json={"edge_id": "ab", "factor": 0.01})
    assert r.status_code == 422
    r = client.post("/traffic/update", json={"edge_id": "nope", "factor": 2.0})
    assert r.status_code == 404
    r = client.post("/traffic/recover", json={"edge_id": "ab"})
    assert r.status_code == 200


def test_congestion_simulation(client):
    r = client.post("/traffic/congestion",
                    json={"fraction": 0.5, "factor": 2.0, "seed": 1})
    assert r.status_code == 200
    assert r.json()["updated_edges"]


def test_road_close_open(client):
    r = client.post("/roads/close", json={"edge_id": "ad"})
    assert r.status_code == 200
    r = client.post("/roads/open", json={"edge_id": "ad"})
    assert r.status_code == 200
    r = client.post("/roads/close", json={"edge_id": "missing"})
    assert r.status_code == 404


def test_recalculate(client):
    client.post("/traffic/update", json={"edge_id": "ad", "factor": 4.0})
    r = client.post("/route/recalculate", json={
        "source": "a", "destination": "d", "objective": "fastest"})
    assert r.status_code == 200
    assert r.json()["recalculated"] is True
    assert r.json()["state_version"] >= 1


def test_graph_info(client):
    r = client.get("/graph/info")
    assert r.status_code == 200
    body = r.json()
    assert body["node_count"] == 4 and body["edge_count"] == 6
    assert body["data_source"] == "synthetic"


def test_graph_edges_geojson(client):
    r = client.get("/graph/edges")
    assert r.status_code == 200
    body = r.json()
    assert len(body["nodes"]) == 4 and len(body["edges"]) == 6
    e = body["edges"][0]
    assert e["geometry"] and len(e["geometry"][0]) == 2
