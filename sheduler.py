import heapq
from dataclasses import dataclass
from parsing import (ParsingData, ParsingValidator,
                     ValidatorParserConnection,
                     ValidatorParserDrone,
                     ValidatorParserHub)
from typing import Any
from parsing import Inventory
import heapq
from graph import HubData, PathError

@dataclass(frozen=True)
class Move:
    """One movement written on the line of a turn."""

    turn: int
    drone: int
    label: str


State = tuple[str, int]  # (zone, time)


class Scheduler:
    """Plan every drone with reservations on (zone, time)."""

    def __init__(self, hubs: dict[str, "HubData"],
                 link_capacity: dict[frozenset[str], int],
                 nb_drones: int, start: str, end: str) -> None:
        self.hubs = hubs
        self.link_capacity = link_capacity
        self.nb_drones = nb_drones
        self.start = start
        self.end = end
        self.horizon = 4 * (len(hubs) + nb_drones)
        self.zone_use: dict[State, int] = {}
        self.link_use: dict[tuple[frozenset[str], int], int] = {}

    def _zone_free(self, name: str, time: int) -> bool:
        """Is there room in `name` after turn `time`?"""
        hub = self.hubs[name]
        if hub.type in ("start_hub", "end_hub"):
            return True
        return self.zone_use.get((name, time), 0) < hub.max_drones

    def _link_free(self, a: str, b: str, first: int, last: int) -> bool:
        """Is the link a-b free from turn `first` to `last` included?"""
        key = frozenset((a, b))
        cap = self.link_capacity.get(key, 1)
        return all(self.link_use.get((key, t), 0) < cap
                   for t in range(first, last + 1))

    def _successors(self, zone: str,
                    time: int) -> list[tuple[str, int, int]]:
        """Return (zone, time, penalty) reachable from (zone, time)."""
        result: list[tuple[str, int, int]] = []
        if self._zone_free(zone, time + 1):
            result.append((zone, time + 1, 1))  # wait
        for name in self.hubs[zone].connection:
            nxt = self.hubs.get(name)
            if nxt is None or nxt.zone == "blocked":
                continue
            cost = 2 if nxt.zone == "restricted" else 1
            arrival = time + cost
            if (self._link_free(zone, name, time + 1, arrival)
                    and self._zone_free(name, arrival)):
                penalty = 0 if nxt.zone == "priority" else 1
                result.append((name, arrival, penalty))
        return result

    def _search(self) -> list[State]:
        """Earliest-arrival path for one drone, given reservations."""
        origin: State = (self.start, 0)
        best: dict[State, int] = {origin: 0}
        previous: dict[State, State] = {}
        heap: list[tuple[int, int, str]] = [(0, 0, self.start)]
        while heap:
            time, penalty, zone = heapq.heappop(heap)
            if penalty > best[(zone, time)]:
                continue
            if zone == self.end:
                return self._rebuild(previous, origin, (zone, time))
            if time >= self.horizon:
                continue
            for nxt, arrival, pen in self._successors(zone, time):
                state = (nxt, arrival)
                new_pen = penalty + pen
                if state not in best or new_pen < best[state]:
                    best[state] = new_pen
                    previous[state] = (zone, time)
                    heapq.heappush(heap, (arrival, new_pen, nxt))
        raise PathError("no path found within the time horizon")

    @staticmethod
    def _rebuild(previous: dict[State, State], origin: State,
                 goal: State) -> list[State]:
        """Walk back through `previous` to build the timeline."""
        states = [goal]
        while states[-1] != origin:
            states.append(previous[states[-1]])
        states.reverse()
        return states

    def _reserve(self, drone: int, states: list[State]) -> list[Move]:
        """Book zones and links of a timeline, return its moves."""
        moves: list[Move] = []
        for (z1, t1), (z2, t2) in zip(states, states[1:]):
            self.zone_use[(z2, t2)] = self.zone_use.get((z2, t2), 0) + 1
            if z1 == z2:
                continue  # waiting
            key = frozenset((z1, z2))
            for t in range(t1 + 1, t2 + 1):
                self.link_use[(key, t)] = self.link_use.get((key, t), 0) + 1
            if t2 - t1 == 2:  # restricted: in flight first
                moves.append(Move(t1 + 1, drone, f"{z1}-{z2}"))
            moves.append(Move(t2, drone, z2))
        return moves

    def plan(self) -> list[Move]:
        """Plan all drones, one after the other."""
        moves: list[Move] = []
        for drone in range(1, self.nb_drones + 1):
            moves.extend(self._reserve(drone, self._search()))
        return moves

    @staticmethod
    def format_turns(moves: list[Move]) -> list[str]:
        """Return one output line per turn."""
        last = max((m.turn for m in moves), default=0)
        lines = []
        for turn in range(1, last + 1):
            todo = sorted((m for m in moves if m.turn == turn),
                          key=lambda m: m.drone)
            lines.append(" ".join(f"D{m.drone}-{m.label}" for m in todo))
        return lines
