*This project has been created as part of the 42 curriculum by josamba-.*

# Fly-in

## Description

Fly-in is a drone routing simulator written in Python. A fleet of drones starts on a
single `start_hub` and must reach a single `end_hub` by moving through a graph of
connected zones. The goal is to deliver **every drone in as few simulation turns as
possible** while respecting all of the map's constraints:

- **Zone types**: `normal` (1 turn), `restricted` (2 turns, the drone stays on the
  connection during transit), `priority` (1 turn, preferred when choosing between
  paths), and `blocked` (cannot be entered).
- **Zone capacity** (`max_drones`): how many drones a zone can hold on the same turn.
  The start and end zones have no limit.
- **Connection capacity** (`max_link_capacity`): how many drones can use a connection on
  the same turn.

The program reads a map file, validates it, plans a collision-free schedule for every
drone, and prints the simulation turn by turn with colored terminal output.

The project is fully object-oriented, type-annotated, and checked with `flake8` and
`mypy`. No graph library is used: the graph and all pathfinding algorithms are
implemented from scratch.

## Instructions

### Requirements

- Python 3.10 or later
- [uv](https://docs.astral.sh/uv/), used to manage the virtual environment and the dev
  dependencies (`flake8`, `mypy`)

### Installation

```bash
make install
```

### Running

```bash
make run                                   # runs the default map (maps/easy/01_linear_path.txt)
make run MAP=maps/hard/02_capacity_hell.txt
```

or directly:

```bash
uv run python3 map.py <path/to/map.txt>
```

### Other Makefile rules

| Rule               | Description                                                  |
|--------------------|--------------------------------------------------------------|
| `make debug`       | Runs the program under `pdb` (accepts `MAP=...` as well)     |
| `make lint`        | Runs `flake8` and `mypy` with the flags required by the subject |
| `make lint-strict` | Runs `flake8` and `mypy --strict`                            |
| `make clean`       | Removes `__pycache__` and `.mypy_cache`                      |

### Project layout

| File       | Content                                                                 |
|------------|-------------------------------------------------------------------------|
| `map.py`   | Entry point (`main`) and the map file parser                            |
| `config.py`| Data classes (`ZoneType`, `Hub`, `Connection`, `Drone`, `Map`), the `Graph` class with the pathfinding and simulation logic, and terminal colors |
| `maps/`    | The maps provided with the subject (easy, medium, hard, challenger)     |

## Map file format

```text
nb_drones: 4

start_hub: start 0 0 [color=green]
hub: junction 1 0 [color=yellow max_drones=2]
hub: path_a 2 1 [color=blue]
hub: path_b 2 -1 [color=blue]
end_hub: goal 3 0 [color=red]

connection: start-junction [max_link_capacity=2]
connection: junction-path_a
connection: junction-path_b
connection: path_a-goal
connection: path_b-goal
```

The parser rejects, with the line number and the cause:

- a missing or non-positive `nb_drones`, or one that is not on the first line
- a missing or duplicated `start_hub` / `end_hub`
- duplicated zone names or duplicated coordinates
- a connection to an undefined zone, a zone connected to itself, or a duplicated
  connection (`a-b` and `b-a` count as duplicates)
- an unknown field, an unknown metadata key, a malformed `[...]` block, an invalid zone
  type, or a non-positive capacity

A map that is valid but has no path from start to end is detected before the simulation
starts and reported as `Unsolvable map : end not reachable from start`.

## Algorithm and implementation strategy

### 1. Graph representation

`Graph` builds an adjacency list `dict[str, list[tuple[str, int]]]`. Each zone maps to
its neighbors and the **cost of entering that neighbor** (1, or 2 for a restricted
zone). Connections are bidirectional, so every connection is added in both directions.
A second dictionary indexes each `Connection` object under both `a-b` and `b-a`.

### 2. Reachability check: DFS

Before planning, a depth-first search (`Graph.dfs`) collects every zone reachable from
the start while skipping blocked zones. If the end zone is not among them, the program
stops with a clear message instead of searching forever.

### 3. Static shortest path: Dijkstra

`Graph.shortest_path` is a classic Dijkstra on zones using a binary heap (`heapq`). The
priority is the tuple `(distance, priority_score)`. Distance comes first, and between
two paths of equal length, the one that goes through more `priority` zones wins.
Blocked zones are never relaxed. This gives the best route for a drone flying alone on
the map.

### 4. Multi-drone scheduling: Dijkstra in space-time with a reservation table

A static shortest path ignores the other drones, so the actual schedule is computed by
`Graph.find_path`. It uses the idea of *cooperative pathfinding* (see Resources):

- **State = (zone, turn).** Being on `junction` at turn 2 and on `junction` at turn 3
  are two different states, because a zone can be full at one turn and free at the
  next.
- **Reservation table.** `occupancy_table: dict[tuple[str, int], list[Drone]]` records,
  for every `(zone or connection, turn)`, the drones already planned there.
- **Drones are planned one after the other.** For each drone, `find_path` runs a
  Dijkstra where the "distance" is the **turn**. From every popped state, two kinds of
  moves are tried:
  - **Wait**: go to `(same zone, turn + 1)` if the zone still has room at `turn + 1`.
  - **Move**: go to `(neighbor, turn + cost)` if the neighbor is not blocked, the
    connection has room at `turn + 1`, and the neighbor has room at `turn + cost`.
- Ties on the turn are broken by the number of non-priority zones crossed, so priority
  zones are preferred whenever they are not slower.
- The first time the end zone is popped from the heap, it is the earliest possible
  arrival for this drone given the drones already scheduled. The path is rebuilt by
  following a `previous` dictionary backwards.
- The resulting path is then **reserved** (every zone, plus the connection used, at
  the matching turn) so the next drone sees those places as taken.
- A `limit` (last reserved turn + 2 × number of zones) bounds the search so that
  waiting can never loop forever.

With this approach, the subject's requirements follow naturally:

- **Distribution across multiple paths**: when the shortest route is full, the next
  drone takes a parallel route if it arrives earlier.
- **Strategic waiting**: if every route is full, waiting on the current zone is just
  another move in the search.
- **No conflicts or deadlocks**: a drone can only use a place that is still free in the
  reservation table, and since drones are planned sequentially, no two drones can
  wait on each other.
- **Restricted zones**: the drone reserves the connection at `turn + 1` and the zone at
  `turn + 2`. It cannot stay on the connection, and the connection is free again on
  the turn the drone arrives.

### Complexity

Let *V* be the number of zones, *E* the number of connections, *D* the number of drones
and *T* the time horizon (`limit`).

- `shortest_path`: O((V + E) log V).
- `find_path`, for one drone: at most V × T states, each pushing up to deg + 1 entries,
  so O((V + E) · T · log(V · T)).
- The whole schedule: D calls to `find_path`, so O(D · (V + E) · T · log(V · T)).
- Memory: the reservation table holds one entry per zone or connection per turn for
  each drone, so O(D × path length). Each `find_path` only keeps its own heap,
  `visited` set and `previous` dictionary.

Paths are not cached between drones: each drone is planned against the up-to-date
reservation table, which is what lets later drones adapt to earlier ones.

### Results on the provided maps

| Map                         | Drones | Optimum | Fly-in |
|-----------------------------|:------:|:-------:|:------:|
| easy/01 Linear path         | 2      | 4       | 4      |
| easy/02 Simple fork         | 4      | 4       | 4      |
| easy/03 Basic capacity      | 4      | 4       | 4      |
| medium/01 Dead end trap     | 5      | 8       | 8      |
| medium/02 Circular loop     | 6      | 10      | 10     |
| medium/03 Priority puzzle   | 5      | 6       | 6      |
| hard/01 Maze nightmare      | 8      | 13      | 13     |
| hard/02 Capacity hell       | 12     | 16      | 16     |
| hard/03 Ultimate challenge  | 15     | 26      | 26     |
| challenger/01 Impossible dream | 25  | 43      | 43     |

## Visual representation

The simulation is shown in the terminal:

- **Colored moves**: each `D<ID>-<zone>` token is printed in the color given by the
  destination zone's `color=` metadata. Named colors are mapped to 256-color ANSI codes.
  Unknown colors fall back to plain text, and colors are disabled automatically when
  the output is not a terminal (for example when it is piped into a file), so the
  output keeps the exact required format.
- **Zone status line**: after each turn, a line shows the occupancy of every zone as
  `name : current/max`. This makes capacity limits visible: you can see a bottleneck
  fill up and drones queue behind it.
- **Planned paths**: before the simulation, the program prints the schedule chosen for
  each drone as `(zone, turn)` pairs, which shows when a drone waits and which
  branch it was sent on.

Together, these make it easy to check by eye that no zone ever goes over its capacity
and to understand why a drone waited or took a detour.

## Example

Input: `maps/easy/02_simple_fork.txt` (the map shown in [Map file format](#map-file-format)).

```bash
make run MAP=maps/easy/02_simple_fork.txt
```

Output:

```text
D1-junction D2-junction
D1-path_a D2-path_b D3-junction D4-junction
D1-goal D2-goal D3-path_a D4-path_b
D3-goal D4-goal
```

`junction` holds 2 drones, so D1 and D2 enter it together, then split between `path_a`
and `path_b`. D3 and D4 wait one turn on `start` (a wait is not printed) and follow the
same pattern. All 4 drones are delivered in 4 turns, which is the optimum.

## Resources

### References

- [Dijkstra's algorithm — Wikipedia](https://en.wikipedia.org/wiki/Dijkstra%27s_algorithm)
- [Dijkstra's algorithm in Python — DataCamp](https://www.datacamp.com/tutorial/dijkstra-algorithm-in-python)
- [`heapq` — Heap queue algorithm (Python docs)](https://docs.python.org/3/library/heapq.html)
- [PriorityQueue with objects of the same priority — Stack Overflow](https://stackoverflow.com/questions/15731967/priorityqueue-has-objects-with-the-same-priority)
- David Silver, *Cooperative Pathfinding*, AIIDE 2005: the space-time reservation table
  approach used for multi-drone scheduling
- [Python sets — W3Schools](https://www.w3schools.com/python/python_sets.asp)
- [PEP 257 — Docstring Conventions](https://peps.python.org/pep-0257/)
- [mypy documentation](https://mypy.readthedocs.io/)

### Use of AI

AI (Claude) was used as a learning and review tool. The code was written by me.

- **Understanding the algorithms**: step-by-step explanations of Dijkstra (role of the
  `distances` table, the heap, `visited`), of how `heapq` works, and of the space-time
  search in `find_path`, using hand-traced examples on small maps.
- **Code review**: pointing out issues and possible improvements (early exit when the
  end is reached, unused `heapify`, tie-breaking in `previous`), which I then fixed
  myself where relevant.