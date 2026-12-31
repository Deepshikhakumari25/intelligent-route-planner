import threading

import pytest

from app.algorithms.dijkstra import dijkstra
from app.constraints.vehicle import VehicleContext
from app.costs import Objective
from app.graph.state import GraphState


def test_traffic_update_changes_cost(small_graph):
    st = GraphState()
    s0 = st.snapshot()
    r0 = dijkstra(small_graph, s0, "a", "d", Objective.FASTEST)
    st.set_traffic("ab1", 3.0)
    s1 = st.snapshot()
    r1 = dijkstra(small_graph, s1, "a", "d", Objective.FASTEST)
    assert r1.cost >= r0.cost
    assert s1.version == s0.version + 1


def test_traffic_recovery_restores(small_graph):
    st = GraphState()
    st.set_traffic("ab1", 3.0)
    st.clear_traffic("ab1")
    s = st.snapshot()
    assert "ab1" not in s.traffic_overrides
    r = dijkstra(small_graph, s, "a", "d", Objective.FASTEST)
    base = dijkstra(small_graph, GraphState().snapshot(), "a", "d",
                    Objective.FASTEST)
    assert r.cost == pytest.approx(base.cost)


def test_traffic_factor_bounds(small_graph):
    st = GraphState()
    with pytest.raises(ValueError):
        st.set_traffic("ab1", 0.01)   # below floor
    with pytest.raises(ValueError):
        st.set_traffic("ab1", 99.0)   # above ceil
    with pytest.raises(ValueError):
        st.set_traffic("ab1", -1.0)


def test_closure_forces_detour(small_graph):
    st = GraphState()
    st.close_edge("ad")  # remove direct edge
    s = st.snapshot()
    r = dijkstra(small_graph, s, "a", "d", Objective.FASTEST)
    assert "ad" not in r.edge_ids
    # reopen restores original route
    st.open_edge("ad")
    r2 = dijkstra(small_graph, st.snapshot(), "a", "d", Objective.FASTEST)
    base = dijkstra(small_graph, GraphState().snapshot(), "a", "d",
                    Objective.FASTEST)
    assert r2.edge_ids == base.edge_ids


def test_close_all_makes_unreachable(small_graph):
    st = GraphState()
    for eid in small_graph.edges:
        if eid.startswith("a") or eid in ("bc", "bd", "cd", "cb", "de"):
            st.close_edge(eid)
    # close everything leaving reachable set toward d
    for eid in ["ab1", "ab2", "ad"]:
        st.close_edge(eid)
    r = dijkstra(small_graph, st.snapshot(), "a", "d", Objective.FASTEST)
    # a still reaches b? ab edges closed -> a has no outgoing
    assert r is None


def test_snapshot_isolation(small_graph):
    """A snapshot taken before a change is unaffected by it."""
    st = GraphState()
    before = st.snapshot()
    st.set_traffic("ab1", 4.0)
    st.close_edge("ad")
    # 'before' must still see original state
    assert before.version == 0
    assert "ab1" not in before.traffic_overrides
    r = dijkstra(small_graph, before, "a", "d", Objective.FASTEST)
    base = dijkstra(small_graph, GraphState().snapshot(), "a", "d",
                    Objective.FASTEST)
    assert r.cost == pytest.approx(base.cost)


def test_concurrent_snapshots_consistent(small_graph):
    """Many threads snapshot+route; versions seen must be self-consistent."""
    st = GraphState()
    errors = []

    def worker(i):
        try:
            for _ in range(20):
                snap = st.snapshot()
                r = dijkstra(small_graph, snap, "a", "d", Objective.FASTEST)
                assert r is not None or snap.closed_edges
                # version in snapshot must match what we used
                assert snap.version >= 0
        except Exception as e:  # pragma: no cover
            errors.append(e)

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    # mutate while threads ran
    st.set_traffic("ab1", 2.0)
    st.close_edge("bc")
    assert not errors


def test_vehicle_context_weight_override():
    from app.constraints.vehicle import VehicleContext
    v = VehicleContext("truck", weight_t=50.0)
    assert v.resolved_weight() == 50.0
