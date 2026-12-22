"""Plan the drones one by one with reservations on (zone, turn)."""

import heapq
from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass
from itertools import product

from new_graph import HubData, PathError

State = tuple[str, int]  # (zone, turn)
Cost = tuple[int, int]  # tie-break between paths arriving on the same turn


@dataclass(frozen=True)
class Move:
    """One movement written on the line of a turn."""

    turn: int
    drone: int
    label: str


class Scheduler:
    """Plan every drone, respecting what the previous ones booked."""

    def __init__(self, hubs: dict[str, HubData],
                 link_capacity: dict[frozenset[str], int],
                 nb_drones: int, start: str, end: str) -> None:
        """Store the map and the number of drones."""
        self.hubs = hubs
        self.link_capacity = link_capacity
        self.nb_drones = nb_drones
        self.start = start
        self.end = end
        self.horizon = 4 * (len(hubs) + nb_drones)
        self.zone_use: Counter[State] = Counter()
        self.link_use: Counter[tuple[frozenset[str], int]] = Counter()
        self.wait_at_start = self.use_priority = True

    def _zone_free(self, name: str, turn: int) -> bool:
        """Tell if a zone has room at the end of a turn."""
        return (name in (self.start, self.end)
                or self.zone_use[name, turn] < self.hubs[name].max_drones)

    def _successors(self, zone: str,
                    turn: int) -> Iterator[tuple[State, Cost]]:
        """Yield the states reachable from (zone, turn) and their cost."""
        if self._zone_free(zone, turn + 1):
            away = self.wait_at_start and zone != self.start
            yield (zone, turn + 1), (int(away), 0)
        for name in self.hubs[zone].connection:
            hub = self.hubs.get(name)
            if hub is None or hub.zone == "blocked":
                continue
            turns = 2 if hub.zone == "restricted" else 1
            arrival = turn + turns
            key = frozenset((zone, name))
            link_free = all(
                self.link_use[key, t] < self.link_capacity.get(key, 1)
                for t in range(turn + 1, arrival + 1))
            if link_free and self._zone_free(name, arrival):
                yield (name, arrival), (
                    turns if self.wait_at_start else 0,
                    int(self.use_priority and hub.zone != "priority"))

    def _search(self) -> list[State]:
        """Return the earliest path of one drone (Dijkstra)."""
        best: dict[State, Cost] = {(self.start, 0): (0, 0)}
        previous: dict[State, State] = {}
        heap = [(0, (0, 0), self.start)]
        while heap:
            turn, cost, zone = heapq.heappop(heap)
            if cost > best[zone, turn]:
                continue
            if zone == self.end:
                path = [(zone, turn)]
                while path[-1] in previous:
                    path.append(previous[path[-1]])
                return path[::-1]
            if turn >= self.horizon:
                continue
            for state, (away, steps) in self._successors(zone, turn):
                new = (cost[0] + away, cost[1] + steps)
                if state not in best or new < best[state]:
                    best[state] = new
                    previous[state] = (zone, turn)
                    heapq.heappush(heap, (state[1], new, state[0]))
        raise PathError("no path found within the time horizon")

    def _reserve(self, drone: int, path: list[State]) -> list[Move]:
        """Book the zones and links of a path, return its moves."""
        moves: list[Move] = []
        for (z1, t1), (z2, t2) in zip(path, path[1:]):
            self.zone_use[z2, t2] += 1
            if z1 == z2:
                continue
            for turn in range(t1 + 1, t2 + 1):
                self.link_use[frozenset((z1, z2)), turn] += 1
            if t2 - t1 == 2:  # first turn of a flight
                moves.append(Move(t1 + 1, drone, f"{z1}-{z2}"))
            moves.append(Move(t2, drone, z2))
        return moves

    def _plan_with(self, wait_at_start: bool,
                   use_priority: bool) -> list[Move]:
        """Plan all the drones with one tie-break strategy."""
        self.wait_at_start = wait_at_start
        self.use_priority = use_priority
        self.zone_use, self.link_use = Counter(), Counter()
        return [move for drone in range(1, self.nb_drones + 1)
                for move in self._reserve(drone, self._search())]

    def plan(self) -> list[Move]:
        """Return the shortest plan among the four strategies."""
        return min((self._plan_with(wait, priority)
                    for wait, priority in product((True, False), repeat=2)),
                   key=self.duration)

    def _details(self, moves: list[Move]) -> list[str]:
        """Return the zones and connections used on every turn."""
        where = dict.fromkeys(range(1, self.nb_drones + 1), self.start)
        lines: list[str] = []
        for turn in range(1, self.duration(moves) + 1):
            used: Counter[frozenset[str]] = Counter()
            names: dict[frozenset[str], str] = {}
            for move in (m for m in moves if m.turn == turn):
                before = where[move.drone]
                link = next((p for p in (before, move.label) if "-" in p),
                            f"{before}-{move.label}")
                key = frozenset(link.split("-"))
                used[key] += 1
                names.setdefault(key, link.replace("-", " - "))
                where[move.drone] = move.label
            lines.append(f"Turn {turn}:")
            for zone, count in Counter(where.values()).items():
                if "-" not in zone:
                    size = (self.nb_drones if zone in (self.start, self.end)
                            else self.hubs[zone].max_drones)
                    lines.append(f"  {zone} = {count}/{size} drones")
            for key, count in used.items():
                lines.append(f"  {names[key]} = {count}/"
                             f"{self.link_capacity.get(key, 1)} capacity used")
        return lines

    @staticmethod
    def duration(moves: list[Move]) -> int:
        """Return the number of turns of a plan."""
        return max((move.turn for move in moves), default=0)

    def format_turns(self, moves: list[Move], check) -> list[str]:
        """Return the zones and connections used on every turn."""
        where = dict.fromkeys(range(1, self.nb_drones + 1), self.start)
        lines: list[str] = []
        for turn in range(1, self.duration(moves) + 1):
            used: Counter[frozenset[str]] = Counter()
            names: dict[frozenset[str], str] = {}
            for move in (m for m in moves if m.turn == turn):
                before = where[move.drone]
                link = next((p for p in (before, move.label) if "-" in p),
                            f"{before}-{move.label}")
                key = frozenset(link.split("-"))
                used[key] += 1
                names.setdefault(key, link.replace("-", " - "))
                where[move.drone] = move.label
            lines.append(f"Turn {turn}:")
            for zone, count in Counter(where.values()).items():
                if "-" not in zone:  # flying drones are on a connection
                    size = (self.nb_drones if zone in (self.start, self.end)
                            else self.hubs[zone].max_drones)
                    lines.append(f"  {zone} = {count}/{size} drones")
            for key, count in used.items():
                lines.append(f"  {names[key]} = {count}/"
                             f"{self.link_capacity.get(key, 1)} capacity used")
        turns = self.duration(moves)
        for turn in range(1, turns + 1):
            todo = sorted((m for m in moves if m.turn == turn),
                          key=lambda m: m.drone)
            lines.append(" ".join(f"D{m.drone}-{m.label}" for m in todo))
        output = lines[len(lines) - turns:]
        return output
