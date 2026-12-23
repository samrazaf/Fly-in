"""Plan the drones one by one with reservations on (zone, turn)."""

import heapq
from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass
from itertools import product

from graph import HubData, PathError

State = tuple[str, int]
Cost = tuple[int, int]


@dataclass(frozen=True)
class Move:
    """One movement written on the line of a turn."""

    turn: int
    drone: int
    label: str


class Scheduler:
    """Plan drones with reservations on (zone, turn)."""

    def __init__(self, hubs: dict[str, HubData],
                 link_capacity: dict[frozenset[str], int],
                 nb_drones: int, start: str, end: str) -> None:
        """Store the map and the number of drones.

        Args:
            hubs (dict[str, HubData]): Zones by name.
            link_capacity (dict[frozenset[str], int]): Link limits.
            nb_drones (int): Number of drones.
            start (str): Name of the start zone.
            end (str): Name of the end zone.
        """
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
        """Tell if a zone has room at the end of a turn.

        Args:
            name (str): Name of the zone.
            turn (int): Turn to check.

        Returns:
            bool: True if a drone can be there.
        """
        return (name in (self.start, self.end)
                or self.zone_use[name, turn] < self.hubs[name].max_drones)

    def _successors(self, zone: str,
                    turn: int) -> Iterator[tuple[State, Cost]]:
        """Get the states reachable from a zone at a turn.

        Args:
            zone (str): Current zone.
            turn (int): Current turn.

        Yields:
            tuple[State, Cost]: Next state and its cost.
        """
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
        """Find the earliest path of one drone (Dijkstra).

        Raises:
            PathError: If no path is found within the horizon.

        Returns:
            list[State]: Path as (zone, turn) states.
        """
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
        """Book the zones and links of a path.

        Args:
            drone (int): Number of the drone.
            path (list[State]): Path of the drone.

        Returns:
            list[Move]: Movements of the drone.
        """
        moves: list[Move] = []
        for (z1, t1), (z2, t2) in zip(path, path[1:]):
            self.zone_use[z2, t2] += 1
            if z1 == z2:
                continue
            for turn in range(t1 + 1, t2 + 1):
                self.link_use[frozenset((z1, z2)), turn] += 1
            if t2 - t1 == 2:
                moves.append(Move(t1 + 1, drone, f"{z1}-{z2}"))
            moves.append(Move(t2, drone, z2))
        return moves

    def _plan_with(self, wait_at_start: bool,
                   use_priority: bool) -> list[Move]:
        """Plan all the drones with one tie-break strategy.

        Args:
            wait_at_start (bool): Prefer waiting at the start.
            use_priority (bool): Prefer the priority zones.

        Returns:
            list[Move]: Movements of all the drones.
        """
        self.wait_at_start = wait_at_start
        self.use_priority = use_priority
        self.zone_use, self.link_use = Counter(), Counter()
        return [move for drone in range(1, self.nb_drones + 1)
                for move in self._reserve(drone, self._search())]

    def plan(self) -> list[Move]:
        """Plan the drones with the four strategies.

        Returns:
            list[Move]: The shortest plan.
        """
        return min((self._plan_with(wait, priority)
                    for wait, priority in product((True, False), repeat=2)),
                   key=self.duration)

    @staticmethod
    def duration(moves: list[Move]) -> int:
        """Count the turns of a plan.

        Args:
            moves (list[Move]): Movements of the plan.

        Returns:
            int: Number of the last turn.
        """
        return max((move.turn for move in moves), default=0)

    def follow_drones(
        self, moves: list[Move]
    ) -> list[tuple[str, Counter[str], Counter[str]]]:
        """Follow the drones turn by turn.

        Args:
            moves (list[Move]): Movements of the plan.

        Returns:
            list[tuple[str, Counter[str], Counter[str]]]:
                Subject line, zones and links of each turn.
        """
        where = dict.fromkeys(range(1, self.nb_drones + 1), self.start)
        data = []
        for turn in range(1, self.duration(moves) + 1):
            todo = sorted((m.drone, m.label) for m in moves if m.turn == turn)
            links: Counter[str] = Counter()
            for drone, after in todo:
                before = where[drone]
                ends = before if "-" in before else f"{before}-{after}"
                links[after if "-" in after else ends] += 1
                where[drone] = after
            line = " ".join(f"D{drone}-{zone}" for drone, zone in todo)
            zones = Counter(z for z in where.values() if "-" not in z)
            data.append((line, zones, links))
        return data

    def format_turns(
        self, data: list[tuple[str, Counter[str], Counter[str]]]
    ) -> list[str]:
        """Describe the zones and links used on every turn.

        Args:
            data (list[tuple[str, Counter[str], Counter[str]]]):
                Result of follow_drones().

        Returns:
            list[str]: Lines of the report.
        """
        lines: list[str] = []
        for turn, (moved, zones, links) in enumerate(data, 1):
            lines.append(f"Turn {turn}:")
            lines.append(f"> {moved}")
            for zone, count in zones.items():
                size = (self.nb_drones if zone in (self.start, self.end)
                        else self.hubs[zone].max_drones)
                lines.append(f"{zone}, {count}, {size}")
            for link, count in links.items():
                cap = self.link_capacity.get(frozenset(link.split("-")), 1)
                lines.append(f"{link}, {count}, {cap}")
        return lines

    @staticmethod
    def _output(report: list[str]) -> list[str]:
        """Extract the subject's lines from the report.

        Args:
            report (list[str]): Result of format_turns().

        Returns:
            list[str]: One line of movements per turn.
        """
        return [line[2:] for line in report if line.startswith("> ")]
