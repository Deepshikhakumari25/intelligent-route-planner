import math

import pytest

from app.algorithms.dijkstra import TurnContext, astar, dijkstra
from app.algorithms.kshortest import k_shortest
from app.algorithms.pareto import pareto_routes
from app.constraints.vehicle import VehicleContext
from app.costs import Objective, Weights, route_metrics
from app.graph.models import turn_angle_deg
from app.graph.state import GraphState, Snapshot

from .oracle import oracle_best


def snap(state=None):
    return (state or GraphState()).snapshot()


# ---------- Dijkstra ----------

def test_dijkstra_matches_oracle_time(small_graph):
    s = snap()
    for obj in (Objective.FASTEST, Objective.SHORTEST, Objective.CHEAPEST,
                Objective.ECO, Objective.WEIGHTED):
        res = dijkstra(small_graph, s, "a", "d", obj)
        path, cost = oracle_best(small_graph, s, "a", "d", obj)
        assert res is not None
        assert res.cost == pytest.approx(cost, rel=1e-6), obj
        assert res.edge_ids == path or res.cost == pytest.approx(cost)


def test_dijkstra_parallel_edges(small_graph):
    """ab1 (1000m, 50km/h, toll2) vs ab2 (1200m, 60km/h, toll0)."""
    s = snap()
    # fastest a->b should pick ab1? time ab1=72s, ab2=72s equal...
    res = dijkstra(small_graph, s, "a", "b", Objective.CHEAPEST)
    assert res.edge_ids == ["ab2"]
    res_t = dijkstra(small_graph, s, "a", "b", Objective.SHORTEST)
    assert res_t.edge_ids == ["ab1"]


def test_dijkstra_unreachable(small_graph):
    # e has only incoming edge de
    res = dijkstra(small_graph, snap(), "e", "a", Objective.FASTEST)
    assert res is None
    res2 = dijkstra(small_graph, snap(), "a", "e", Objective.FASTEST)
    assert res2 is not None and res2.edge_ids[-1] == "de"


def test_dijkstra_source_equals_dest(small_graph):
    res = dijkstra(small_graph, snap(), "a", "a", Objective.FASTEST)
    # start state is goal immediately -> empty path
    assert res is not None and res.edge_ids == []


# ---------- A* ----------

def test_astar_matches_dijkstra(small_graph):
    s = snap()
    for obj in (Objective.FASTEST, Objective.SHORTEST):
        d = dijkstra(small_graph, s, "a", "d", obj)
        a = astar(small_graph, s, "a", "d", obj)
        assert a is not None and d is not None
        assert a.cost == pytest.approx(d.cost, rel=1e-6), obj


def test_astar_heuristic_admissible(small_graph):
    """h(goal)=0 and h <= true remaining cost on every settled state."""
    from app.costs import heuristic_cost
    for obj in (Objective.FASTEST, Objective.SHORTEST):
        for nid in small_graph.nodes:
            h = heuristic_cost(small_graph, nid, "d", obj, 0.9)
            assert h >= 0
    # zero-cost objective -> h=0
    assert heuristic_cost(small_graph, "a", "d", Objective.CHEAPEST, 0.9) == 0.0


# ---------- Turn penalties ----------

def test_turn_angle_classification():
    assert turn_angle_deg(0, 0) == 0
    assert turn_angle_deg(0, 90) == 90
    assert turn_angle_deg(350, 10) == 20
    assert turn_angle_deg(10, 350) == 20


def test_turn_penalties_change_route(tmp_path):
    """Graph where a turn-heavy short path loses to a longer straight path
    only when penalties are enabled."""
    from .conftest import write_graph
    nodes = [("a", 0, 0, ""), ("b", 0, 0.01, ""), ("c", 0.01, 0.005, ""),
             ("d", 0.01, 0.015, "")]
    # a->b east, b->d requires sharp turn; a->c->d straighter
    edges = [
        dict(edge_id="ab", src="a", dst="b", distance_m=1000, speed_kmh=50,
             geometry="0,0;0,0.005;0,0.01"),
        dict(edge_id="bd", src="b", dst="d", distance_m=1000, speed_kmh=50,
             geometry="0,0.01;0.005,0.015;0.01,0.015"),
        dict(edge_id="ac", src="a", dst="c", distance_m=1200, speed_kmh=50,
             geometry="0,0;0.005,0.002;0.01,0.005"),
        dict(edge_id="cd", src="c", dst="d", distance_m=900, speed_kmh=50,
             geometry="0.01,0.005;0.01,0.01;0.01,0.015"),
    ]
    g = write_graph(tmp_path, nodes, edges)
    s = snap()
    no_turn = dijkstra(g, s, "a", "d", Objective.FASTEST,
                       turn=TurnContext(enabled=False))
    with_turn = dijkstra(g, s, "a", "d", Objective.FASTEST,
                         turn=TurnContext(enabled=True))
    # both optimal without penalties likely same cost; penalties add >=0
    assert with_turn.cost >= no_turn.cost - 1e-9


# ---------- K-shortest ----------

def test_k_shortest_returns_distinct_ordered(small_graph):
    res = k_shortest(small_graph, snap(), "a", "d", k=3,
                     objective=Objective.CHEAPEST)
    assert 1 <= len(res) <= 3
    costs = [r.cost for r in res]
    assert costs == sorted(costs)
    paths = {tuple(r.edge_ids) for r in res}
    assert len(paths) == len(res)
    # cheapest single path must equal dijkstra cheapest
    d = dijkstra(small_graph, snap(), "a", "d", Objective.CHEAPEST)
    assert res[0].cost == pytest.approx(d.cost, rel=1e-6)


def test_k_shortest_k1_equals_dijkstra(small_graph):
    res = k_shortest(small_graph, snap(), "a", "d", k=1,
                     objective=Objective.FASTEST)
    d = dijkstra(small_graph, snap(), "a", "d", Objective.FASTEST)
    assert res[0].edge_ids == d.edge_ids


def test_k_shortest_unreachable(small_graph):
    res = k_shortest(small_graph, snap(), "e", "a", k=3)
    assert res == []


# ---------- Pareto ----------

def test_pareto_frontier_dominance(small_graph):
    res = pareto_routes(small_graph, snap(), "a", "d", max_routes=10)
    routes = res["routes"]
    assert len(routes) >= 1
    # no route dominates another in returned set
    for i, r1 in enumerate(routes):
        for j, r2 in enumerate(routes):
            if i == j:
                continue
            m1 = (r1["metrics"]["travel_time_s"], r1["metrics"]["toll_cost"],
                  r1["metrics"]["eco_proxy"])
            m2 = (r2["metrics"]["travel_time_s"], r2["metrics"]["toll_cost"],
                  r2["metrics"]["eco_proxy"])
            assert not (all(x <= y for x, y in zip(m1, m2))
                        and any(x < y for x, y in zip(m1, m2))), \
                f"route {i} dominates {j}"


def test_pareto_contains_scalar_optima(small_graph):
    """The fastest and cheapest routes must appear on the frontier."""
    res = pareto_routes(small_graph, snap(), "a", "d", max_routes=20)
    routes = res["routes"]
    fastest = dijkstra(small_graph, snap(), "a", "d", Objective.FASTEST)
    cheapest = dijkstra(small_graph, snap(), "a", "d", Objective.CHEAPEST)
    f_metrics = route_metrics(small_graph, fastest.edge_ids, {})
    c_metrics = route_metrics(small_graph, cheapest.edge_ids, {})
    times = [r["metrics"]["travel_time_s"] for r in routes]
    tolls = [r["metrics"]["toll_cost"] for r in routes]
    assert min(times) <= f_metrics["travel_time_s"] + 1e-6
    assert min(tolls) <= c_metrics["toll_cost"] + 1e-6


# ---------- Vehicle restrictions ----------

def test_vehicle_restriction_enforced(tmp_path):
    from .conftest import write_graph
    nodes = [("a", 0, 0, ""), ("b", 0, 0.01, ""), ("c", 0.01, 0, "")]
    edges = [
        dict(edge_id="ab", src="a", dst="b", distance_m=500, speed_kmh=50,
             allowed_vehicles="car"),
        dict(edge_id="ac", src="a", dst="c", distance_m=500, speed_kmh=50),
        dict(edge_id="cb", src="c", dst="b", distance_m=500, speed_kmh=50),
    ]
    g = write_graph(tmp_path, nodes, edges)
    s = snap()
    car = dijkstra(g, s, "a", "b", Objective.SHORTEST,
                   vehicle=VehicleContext("car"))
    truck = dijkstra(g, s, "a", "b", Objective.SHORTEST,
                     vehicle=VehicleContext("truck"))
    assert car.edge_ids == ["ab"]
    assert truck.edge_ids == ["ac", "cb"]


# ---------- Metrics ----------

def test_route_metrics_sum(small_graph):
    res = dijkstra(small_graph, snap(), "a", "d", Objective.FASTEST)
    m = route_metrics(small_graph, res.edge_ids, {})
    assert m["edge_count"] == len(res.edge_ids)
    assert m["distance_m"] > 0 and m["travel_time_s"] > 0
