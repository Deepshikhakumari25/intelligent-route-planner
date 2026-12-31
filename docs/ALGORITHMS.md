# Algorithms

## Search state space

All algorithms search over `(node_id, prev_edge_id)` rather than plain
nodes. This makes turn penalties exact: the cost of entering an edge
depends on which edge was used to arrive. `prev_edge_id = None` at the
source. Because edge identity is in the state, **parallel edges** are
distinguished correctly, and predecessor tracking reconstructs the exact
edge sequence (not just nodes).

## Dijkstra

`app/algorithms/dijkstra.py::dijkstra`

- Binary heap (`heapq`) over `(cost, counter, state)`.
- Label-correcting: a state may be re-opened if a cheaper path is found
  (safe even if a heuristic were inconsistent).
- Edge costs are non-negative by construction (validated distances,
  speeds, traffic bounds; penalties ≥ 0).
- Predecessor map stores `(prev_state, edge)`; reconstruction walks back
  from the goal state to emit `edge_ids` and `node_ids`.
- Unreachable goal → returns `None` → API responds 404.

## A*

`astar` shares the same expansion loop with priority `f = g + h`.

Heuristics (`app/costs.py::heuristic_cost`) — **only where proven**:

| Objective | Heuristic | Admissibility argument |
|---|---|---|
| fastest | `great_circle_m / (max_speed_kmh/3.6) × min_effective_traffic` | remaining time ≥ straight-line distance ÷ fastest possible speed × lowest possible congestion |
| shortest | `great_circle_m` | road distance ≥ great-circle distance |
| cheapest / eco / weighted | `0` | no proven lower bound in heterogeneous units → degenerates to Dijkstra |

`min_effective_traffic` is computed per snapshot as
`min(min_base_traffic, min(override values))`; overrides are bounded to
`[0.25, 5.0]` so the bound stays valid under dynamic updates.

Because re-opening is allowed, A* remains optimal even if a heuristic were
inconsistent.

## Turn-aware routing

`TurnContext.penalty_seconds` computes the turn category from bearings:

- entry bearing of the next edge vs. exit bearing of the previous edge
  (both derived from edge geometry, cached per edge),
- categories: straight (<10°), slight (<60°), right/left by signed delta,
  U-turn (≥150°),
- penalties (default seconds): straight 0, slight 2, right 5, left 8,
  U-turn 25 — configurable via `TurnContext.penalties`.

Penalties are converted to the objective's cost units
(`penalty_to_cost_units`): seconds for `fastest`, normalized weighted
units for `weighted`, `seconds/600` for the others.

## K-shortest alternative routes — Yen's algorithm

`app/algorithms/kshortest.py::k_shortest`

1. `A[0]` = shortest path (state-space Dijkstra/A*).
2. For each spur position `i` of the latest path: root path = first `i`
   edges; ban the edge each known path takes at the spur node when it
   shares the root; ban root nodes; run a spur search whose initial
   `prev_edge` is the root's last edge (turn penalties stay correct).
3. Candidates go on a heap; the cheapest unseen candidate is appended.

Returns **loopless** paths in increasing scalar cost. Complexity is
`O(k · n · (E + V log V))`-ish; `k` is capped at 20 by the API.

## Pareto-optimal routes

`app/algorithms/pareto.py::pareto_routes`

Multi-criteria label setting over `(time_s, toll, eco_proxy)`:

- Each label carries a metric vector and its edge path.
- A new label is discarded if any existing label at the same state
  dominates it (≤ in all metrics, < in one); existing dominated labels
  are removed.
- Goal-state labels are filtered to the nondominated frontier.

**Exactness:** the algorithm is exact if it finishes without hitting
`MAX_LABELS_PER_STATE` (64) or `MAX_TOTAL_EXPANSIONS` (500k). On large
graphs it may truncate — the response then reports `exact: false`. It
never claims completeness it doesn't have. Turn penalties (seconds) are
added to the time metric when enabled.

## Oracle-based correctness testing

`backend/tests/oracle.py` enumerates all simple paths via DFS and scores
them with the same cost function — an independent check that Dijkstra/A*
match the true optimum on small deterministic graphs for every scalar
objective.
