*This project has been created as part of the 42 curriculum by samrazaf.*

# Fly-in

## Description

Fly-in moves a fleet of drones from a start zone to an end zone through a
network of connected zones, in as few turns as possible.

The program reads a map file, validates it, plans every movement, prints one
line per turn, checks its own output and replays it in a pygame window.

The rules of the simulation are:

- A movement to a `normal` or `priority` zone takes 1 turn.
- A movement to a `restricted` zone takes 2 turns. The drone spends the first
  turn on the connection and must arrive on the next one.
- A `blocked` zone cannot be entered.
- A zone holds at most `max_drones` drones (default 1). The start and end
  zones have no limit.
- A connection carries at most `max_link_capacity` drones per turn
  (default 1).

## Instructions

### Requirements

- Python 3.10 to 3.13
- [uv](https://docs.astral.sh/uv/)

### Installation

```bash
make install
```

### Execution

```bash
make run                              # default map, with the window
make run MAP=path/to/map.txt          # another map
make run--no-gui MAP=path/to/map.txt  # text output only
```

The default map is `maps/easy/02_simple_fork.txt`.

### Other rules

| Command | Effect |
|---|---|
| `make debug` | Run the program with `pdb` |
| `make lint` | Run `flake8` and `mypy` with the subject's flags |
| `make lint-strict` | Run `flake8` and `mypy --strict` |
| `make clean` | Remove the caches and the `.venv` folder |

Run `make install` again after `make clean`.

## Map format

```text
nb_drones: <positive integer>
start_hub: <name> <x> <y> [color=<word> max_drones=<int> zone=<type>]
hub: <name> <x> <y> [...]
end_hub: <name> <x> <y> [...]
connection: <name>-<name> [max_link_capacity=<positive integer>]
```

- `nb_drones` must be the first meaningful line.
- There is exactly one `start_hub` and one `end_hub`.
- Zone names are unique and contain no spaces or dashes.
- Metadata between brackets is optional, in any order.
- Lines starting with `#` are comments.

An invalid map stops the program with an error message that describes the
problem.

## Algorithm and implementation strategy

Two planners are run on every map, and the plan with the fewest turns is kept.

### 1. Reservation planner (`scheduler.py`)

Drones are planned **one after the other**. For each drone, Dijkstra's
algorithm searches states of the form `(zone, turn)` instead of zones only.

- From a state, a drone can wait, or move to a neighbour zone (1 or 2 turns).
- A move is allowed only if the connection and the arrival zone still have
  room at the turns concerned.
- Once a path is found, its zones and connections are booked, so the next
  drones cannot exceed any capacity.
- Ties between paths arriving on the same turn are broken in four ways,
  combining "wait at the start or not" and "prefer priority zones or not".
  The shortest of the four plans is kept.
- The search stops after `4 * (zones + drones)` turns.

Waiting is an ordinary move and reservations guarantee the capacities, so this
planner cannot create a deadlock between drones.

### 2. Online planner (`online_scheduler.py`)

The simulation advances turn by turn, and every waiting drone is **replanned**
with Dijkstra at each turn.

- The cost of a step is its number of turns, plus penalties for crowded zones
  and connections, and a small bonus for priority zones.
- Drones closest to the end are served first. The first two steps of each
  chosen path count as traffic for the following drones.
- Moves are retried while a departing drone frees room for another one.
- If no drone can move, or the turn limit is reached, the reservation planner
  is used instead.

This planner can spread drones over several routes. It is a heuristic, which
is why its result is compared with the first planner. Neither one is proven to
give the shortest possible plan.

### 3. Validation (`validator.py`)

The printed lines are replayed independently of the planners. Connections,
blocked and restricted zones, capacities and delivery of every drone are
checked. Violations are printed with the `[INVALID]` prefix.

### Project structure

| File | Role |
|---|---|
| `main.py` | Entry point and `Application` class |
| `parsing.py` | Map validation and data extraction |
| `graph.py` | `HubData` zone class and `PathError` |
| `scheduler.py` | Reservation planner and output formatting |
| `online_scheduler.py` | Turn-by-turn planner |
| `validator.py` | Rule checker |
| `visual.py` | pygame replay |

## Visual representation

The plan is replayed in a **full-screen** pygame window.

| Feature | What it brings to the user |
|---|---|
| Map scaled to the screen | The whole network is visible at once |
| Zones drawn with their map color and name | Zones are easy to identify |
| Numbered drones | Each drone can be followed individually |
| Smooth movement between turns | Directions and simultaneous moves are clear |
| Drones shown mid-connection | Flights to restricted zones are visible |
| Turn counter | The progress of the simulation is known |
| Pause and step by step | A turn can be examined or reviewed |

| Key | Action |
|---|---|
| `Space` | Play or pause |
| `Left` / `Right` | Previous or next turn |
| `R` | Restart |
| `Esc` | Quit |

## Example

### Input

```text
nb_drones: 3
start_hub: start 0 0 [color=green]
hub: junction 1 0 [max_drones=2]
hub: tunnel 2 0 [zone=restricted]
end_hub: goal 3 0 [color=red]
connection: start-junction [max_link_capacity=2]
connection: junction-tunnel
connection: tunnel-goal
```

### Output

```text
D1-junction D2-junction
D1-junction-tunnel D3-junction
D1-tunnel
D1-goal D2-junction-tunnel
D2-tunnel
D2-goal D3-junction-tunnel
D3-tunnel
D3-goal
```

Each line is one turn. `D<ID>-<zone>` means that the drone reaches the zone.
`D<ID>-<zone1>-<zone2>` means that it is flying toward a restricted zone.
Drones that do not move are not written. The summary
`[INFO] 8 turns for 3 drones` is printed on the error output.

## Resources

### References

- [Dijkstra's algorithm](https://en.wikipedia.org/wiki/Dijkstra%27s_algorithm)
- [D. Silver, *Cooperative Pathfinding* (2005)](https://ojs.aaai.org/index.php/AIIDE/article/view/18726)
- [Python `heapq` documentation](https://docs.python.org/3/library/heapq.html)
- [pygame documentation](https://www.pygame.org/docs/)
- [PEP 257, Docstring Conventions](https://peps.python.org/pep-0257/)
- [mypy documentation](https://mypy.readthedocs.io/)

### Use of AI

An AI assistant (Claude, by Anthropic) was used for the following tasks:

- Writing the docstrings of the Python files.
- Shortening and refactoring the planners, the validator, the graph module
  and the visual representation.
- Writing the turn-by-turn description and output methods.
- Fixing `flake8` and `mypy` errors, including a bug in the detection of
  duplicate lines.
- Improving the `Makefile` and writing this README.
