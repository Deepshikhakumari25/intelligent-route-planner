"""Reproducible routing benchmarks on generated grid graphs.

Measures graph load time separately from route computation, over
multiple runs, reporting median and p95 latency plus explored states
and peak memory (tracemem).

Usage (from repo root):
    py scripts/benchmark.py [--sizes 25 100 500 1000 5000] [--runs 30]
    py scripts/benchmark.py --out docs/BENCHMARKS_RESULTS.md
"""

import argparse
import csv
import json
import math
import random
import statistics
import sys
import tempfile
import time
import tracemalloc
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.algorithms.dijkstra import astar, dijkstra  # noqa: E402
from app.costs import Objective  # noqa: E402
from app.graph.loader import load_graph  # noqa: E402
from app.graph.state import GraphState  # noqa: E402


def gen_graph_files(n_nodes_target: int, seed: int = 7):
    """Generate a grid graph with ~n_nodes_target nodes into temp CSVs."""
    side = max(2, round(math.sqrt(n_nodes_target)))
    rng = random.Random(seed)
    tmp = Path(tempfile.mkdtemp(prefix="irp_bench_"))
    nc, ec = tmp / "nodes.csv", tmp / "edges.csv"
    with open(nc, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["node_id", "lat", "lon", "name"])
        for i in range(side):
            for j in range(side):
                w.writerow([f"n{i}_{j}",
                            34.0 + i * 0.005 + rng.uniform(-0.0005, 0.0005),
                            -118.0 + j * 0.006 + rng.uniform(-0.0005, 0.0005),
                            f"{i},{j}"])
    eid = 0
    with open(ec, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["edge_id", "src", "dst", "distance_m", "speed_kmh",
                    "toll_cost", "road_class", "one_way", "traffic_factor",
                    "geometry", "allowed_vehicles", "vehicle_restrictions"])
        for i in range(side):
            for j in range(side):
                for di, dj in ((0, 1), (1, 0)):
                    ni, nj = i + di, j + dj
                    if ni >= side or nj >= side:
                        continue
                    for _ in range(2):  # forward + reverse (sometimes)
                        dist = 500 + rng.uniform(0, 300)
                        speed = rng.choice([30, 40, 50, 60])
                        w.writerow([f"e{eid}", f"n{i}_{j}", f"n{ni}_{nj}",
                                    round(dist, 1), speed,
                                    round(rng.uniform(0, 5), 2),
                                    rng.choice(["residential", "primary"]),
                                    0, round(rng.uniform(0.9, 1.5), 2),
                                    "", "car,truck,ev", ""])
                        eid += 1
                        if rng.random() < 0.15:
                            break  # occasional one-way (missing reverse)
    return nc, ec, side * side


def percentile(vals, p):
    if not vals:
        return 0.0
    s = sorted(vals)
    k = max(0, min(len(s) - 1, int(math.ceil(p / 100 * len(s))) - 1))
    return s[k]


def bench_size(n_target, runs, seed):
    nc, ec, n_actual = gen_graph_files(n_target, seed)

    tracemalloc.start()
    t0 = time.perf_counter()
    graph = load_graph(nc, ec)
    load_s = time.perf_counter() - t0
    _, peak_load = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    state = GraphState()
    snap = state.snapshot()
    src, dst = "n0_0", f"n{int(math.sqrt(n_actual))-1}_{int(math.sqrt(n_actual))-1}"

    tracemalloc.start()
    times, expanded = [], []
    # warmup
    astar(graph, snap, src, dst, Objective.FASTEST)
    for _ in range(runs):
        t0 = time.perf_counter()
        res = astar(graph, snap, src, dst, Objective.FASTEST)
        times.append((time.perf_counter() - t0) * 1000)
        expanded.append(res.states_expanded if res else -1)
    _, peak_route = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    # dijkstra comparison (single run; may be slow on large graphs)
    t0 = time.perf_counter()
    dijkstra(graph, snap, src, dst, Objective.FASTEST)
    dij_ms = (time.perf_counter() - t0) * 1000

    return {
        "target_nodes": n_target,
        "actual_nodes": n_actual,
        "actual_edges": len(graph.edges),
        "load_time_s": round(load_s, 3),
        "astar_median_ms": round(statistics.median(times), 3),
        "astar_p95_ms": round(percentile(times, 95), 3),
        "astar_mean_expanded": round(statistics.mean(expanded), 1),
        "dijkstra_once_ms": round(dij_ms, 1),
        "peak_mem_load_mb": round(peak_load / 1e6, 2),
        "peak_mem_route_mb": round(peak_route / 1e6, 2),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sizes", type=int, nargs="+",
                    default=[25, 100, 500, 1000, 5000])
    ap.add_argument("--runs", type=int, default=30)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--out", type=Path, default=None)
    args = ap.parse_args()

    results = []
    for size in args.sizes:
        print(f"Benchmarking ~{size} nodes ({args.runs} runs)...", flush=True)
        r = bench_size(size, args.runs, args.seed)
        results.append(r)
        print(json.dumps(r, indent=2), flush=True)

    if args.out:
        lines = ["# Benchmark Results (auto-generated)", "",
                 "| Nodes | Edges | Load(s) | A* median(ms) | A* p95(ms) | "
                 "A* expanded | Dijkstra once(ms) | Peak mem route(MB) |",
                 "|---|---|---|---|---|---|---|---|"]
        for r in results:
            lines.append(
                f"| {r['actual_nodes']} | {r['actual_edges']} | "
                f"{r['load_time_s']} | {r['astar_median_ms']} | "
                f"{r['astar_p95_ms']} | {r['astar_mean_expanded']:.0f} | "
                f"{r['dijkstra_once_ms']} | {r['peak_mem_route_mb']} |")
        args.out.write_text("\n".join(lines) + "\n")
        print(f"Wrote {args.out}")
    else:
        print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
