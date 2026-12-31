"""Generate a deterministic synthetic city road network.

Produces nodes.csv and edges.csv for a grid city with jittered,
realistic-looking coordinates. All data is synthetic.

Usage:
    py scripts/generate_city.py [--size N] [--output data/synthetic_city]
"""

import argparse
import csv
import math
import random
from pathlib import Path

# Road classes: (speed_kmh range, fraction)
ROAD_CLASSES = [
    ("motorway", 90, 110, 0.08),
    ("primary", 50, 70, 0.22),
    ("secondary", 35, 50, 0.30),
    ("tertiary", 25, 35, 0.25),
    ("residential", 20, 30, 0.15),
]

VEHICLE_SETS = [
    ("car,truck,ev", 0.70),
    ("car,ev", 0.15),
    ("car,truck,ev", 0.05),
    ("car", 0.10),
]

TOLL_ROAD_CLASSES = {"motorway", "primary"}


def haversine_m(lat1, lon1, lat2, lon2):
    r = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--size", type=int, default=5, help="grid is size x size nodes")
    parser.add_argument("--output", type=Path, default=Path("data/synthetic_city"))
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--center-lat", type=float, default=34.0522)
    parser.add_argument("--center-lon", type=float, default=-118.2437)
    parser.add_argument("--spacing-m", type=float, default=600.0)
    args = parser.parse_args()

    rng = random.Random(args.seed)
    n = args.size
    out = args.output
    out.mkdir(parents=True, exist_ok=True)

    # Node coordinates: jittered grid. Jitter kept small enough that
    # grid adjacency remains meaningful.
    nodes = {}
    for i in range(n):
        for j in range(n):
            nid = f"n{i}_{j}"
            # base position in meters offset, convert to degrees
            base_x = j * args.spacing_m + rng.uniform(-60, 60)
            base_y = i * args.spacing_m + rng.uniform(-60, 60)
            lon = args.center_lon + base_x / (111320.0 * math.cos(math.radians(args.center_lat)))
            lat = args.center_lat + base_y / 110540.0
            name = f"Node {i},{j}"
            if (i, j) == (n // 2, n // 2):
                name = "Central Plaza"
            elif j == 0 and i == n // 2:
                name = "West Gate"
            elif j == n - 1 and i == n // 2:
                name = "East Gate"
            nodes[nid] = (lat, lon, name)

    edges = []
    edge_id = 0

    def pick_class(r):
        x = r.random()
        acc = 0.0
        for name, lo, hi, frac in ROAD_CLASSES:
            acc += frac
            if x <= acc:
                return name, lo, hi
        return ROAD_CLASSES[-1][0], ROAD_CLASSES[-1][1], ROAD_CLASSES[-1][2]

    def make_edge(src, dst, bidirectional=True):
        nonlocal edge_id
        lat1, lon1, _ = nodes[src]
        lat2, lon2, _ = nodes[dst]
        dist = haversine_m(lat1, lon1, lat2, lon2) * rng.uniform(1.05, 1.35)
        cls, slo, shi = pick_class(rng)
        speed = round(rng.uniform(slo, shi), 1)
        # geometry: straight line with one mid jitter waypoint
        mid_lat = (lat1 + lat2) / 2 + rng.uniform(-0.0004, 0.0004)
        mid_lon = (lon1 + lon2) / 2 + rng.uniform(-0.0004, 0.0004)
        geom = f"{lat1:.6f},{lon1:.6f};{mid_lat:.6f},{mid_lon:.6f};{lat2:.6f},{lon2:.6f}"
        toll = round(rng.uniform(1.5, 6.0), 2) if cls in TOLL_ROAD_CLASSES and rng.random() < 0.5 else 0.0
        traffic = round(rng.uniform(0.9, 1.6), 2)
        one_way = rng.random() < 0.08
        # arterial roads (motorway/primary) always allow all vehicle types
        # so every vehicle class retains connectivity
        if cls in ("motorway", "primary"):
            vehicles = "car,truck,ev"
        else:
            vehicles = rng.choices(
                [v for v, _ in VEHICLE_SETS],
                weights=[w for _, w in VEHICLE_SETS])[0]
        # 12% chance of a parallel second carriageway between same nodes
        rows = [(f"e{edge_id}", src, dst, round(dist, 1), speed, toll, cls,
                 int(one_way), traffic, geom, vehicles, "")]
        edge_id += 1
        if bidirectional and not one_way and rng.random() < 0.85:
            # reverse direction edge (distinct id)
            rows.append((f"e{edge_id}", dst, src, round(dist * rng.uniform(0.97, 1.03), 1),
                         round(speed * rng.uniform(0.95, 1.05), 1), toll, cls, 0,
                         round(rng.uniform(0.9, 1.6), 2), geom, vehicles, ""))
            edge_id += 1
        # occasional parallel edge (dual carriageway)
        if bidirectional and rng.random() < 0.12:
            rows.append((f"e{edge_id}", src, dst, round(dist * rng.uniform(0.9, 1.1), 1),
                         round(speed * rng.uniform(0.9, 1.1), 1), toll, cls, int(one_way),
                         round(rng.uniform(0.9, 1.6), 2), geom, vehicles, ""))
            edge_id += 1
        return rows

    all_edges = []
    for i in range(n):
        for j in range(n):
            nid = f"n{i}_{j}"
            if j + 1 < n:
                all_edges.extend(make_edge(nid, f"n{i}_{j+1}"))
            if i + 1 < n:
                all_edges.extend(make_edge(nid, f"n{i+1}_{j}"))

    with open(out / "nodes.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["node_id", "lat", "lon", "name"])
        for nid, (lat, lon, name) in nodes.items():
            w.writerow([nid, f"{lat:.6f}", f"{lon:.6f}", name])

    with open(out / "edges.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["edge_id", "src", "dst", "distance_m", "speed_kmh", "toll_cost",
                    "road_class", "one_way", "traffic_factor", "geometry",
                    "allowed_vehicles", "vehicle_restrictions"])
        for row in all_edges:
            w.writerow(row)

    print(f"Wrote {len(nodes)} nodes, {len(all_edges)} directed edges to {out}")


if __name__ == "__main__":
    main()
