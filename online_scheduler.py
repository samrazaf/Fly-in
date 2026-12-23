"""Online planning: every drone is replanned with Dijkstra at each turn."""

import heapq
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass

from graph import HubData, PathError
from scheduler import Move, Scheduler

Link = frozenset[str]
UNLIMITED = 10 ** 9


class LockedError(Exception):
    """Error raised when the simulation cannot go on."""

    def __init__(self, args: str = "invalid hub") -> None:
        """Initialize the error.

        Args:
            args (str): Error message.
        """
        super().__init__(args)


@dataclass
class Drone:
    """State of one drone."""

    ident: int
    zone: str
    flying_to: str | None = None


class OnlineScheduler:
    """Move all the drones from start to end."""

    def __init__(self, hubs: dict[str, HubData],
                 link_capacity: dict[Link, int],
                 nb_drones: int, start: str, end: str) -> None:
        """Store the map and the usable neighbours of each zone.

        Args:
            hubs (dict[str, HubData]): Zones by name.
            link_capacity (dict[Link, int]): Capacity of each link.
            nb_drones (int): Number of drones.
            start (str): Name of the start zone.
            end (str): Name of the end zone.

        Raises:
            PathError: If there is no path from start to end.
        """
        self.hubs = hubs
        self.capacity = link_capacity
        self.nb_drones = nb_drones
        self.start, self.end = start, end
        self.graph = {
            name: [n for n in hub.connection
                   if n in hubs and hubs[n].zone != "blocked"]
            for name, hub in hubs.items()
        }
        self.remaining, _ = self._dijkstra(
            self.end, lambda cur, nxt: self._turns(cur))
        if self.start not in self.remaining:
            raise PathError(f"[ERROR] no path from {self.start!r} "
                            f"to {self.end!r}")
        self.occupied: Counter[str] = Counter()
        self.link_now: Counter[Link] = Counter()
        self.link_next: Counter[Link] = Counter()

    def _turns(self, name: str) -> int:
        """Get the turns needed to enter a hub.

        Args:
            name (str): Name of the hub.

        Returns:
            int: 2 for a restricted zone, else 1.
        """
        return 2 if self.hubs[name].zone == "restricted" else 1

    def _cap(self, name: str) -> int:
        """Get the capacity of a hub.

        Args:
            name (str): Name of the hub.

        Returns:
            int: Maximum number of drones.
        """
        if name in (self.start, self.end):
            return UNLIMITED
        return self.hubs[name].max_drones

    def _is_full(self, name: str) -> bool:
        """Tell if a hub has no place left.

        Args:
            name (str): Name of the hub.

        Returns:
            bool: True if the hub is full.
        """
        return self.occupied[name] >= self._cap(name)

    def _dijkstra(
        self, source: str, cost_of: Callable[[str, str], int]
    ) -> tuple[dict[str, int], dict[str, str]]:
        """Find the cheapest costs from a zone.

        Args:
            source (str): Zone where the search begins.
            cost_of (Callable[[str, str], int]): Cost of one step.

        Returns:
            tuple: Cost of each zone and its previous zone.
        """
        best = {source: 0}
        previous: dict[str, str] = {}
        heap = [(0, source)]
        while heap:
            cost, cur = heapq.heappop(heap)
            if cost > best[cur]:
                continue
            for nxt in self.graph[cur]:
                new = cost + cost_of(cur, nxt)
                if nxt not in best or new < best[nxt]:
                    best[nxt], previous[nxt] = new, cur
                    heapq.heappush(heap, (new, nxt))
        return best, previous

    def _plan(self, drones: list[Drone]) -> list[tuple[Drone, str]]:
        """Choose the next zone of each drone.

        Args:
            drones (list[Drone]): Drones not yet delivered.

        Returns:
            list[tuple[Drone, str]]: Drones and next zone.
        """
        load_zone: Counter[str] = Counter()
        load_link: Counter[Link] = Counter()

        def cost_of(cur: str, nxt: str) -> int:
            """Compute the cost of a step, with congestion.

            Args:
                cur (str): Current zone.
                nxt (str): Neighbour zone.

            Returns:
                int: Cost of the step.
            """
            key = frozenset((cur, nxt))
            return (100 * self._turns(nxt)
                    + (self.hubs[nxt].zone != "priority")
                    + 100 * load_zone[nxt] // self._cap(nxt)
                    + 100 * self._is_full(nxt)
                    + 100 * load_link[key] // self.capacity.get(key, 1))

        plans = []
        for drone in drones:
            _, previous = self._dijkstra(drone.zone, cost_of)
            if self.end not in previous:
                continue
            path = [self.end]
            while path[-1] != drone.zone:
                path.append(previous[path[-1]])
            path.reverse()
            plans.append((drone, path[1]))
            for a, b in zip(path[:2], path[1:3]):
                load_zone[b] += 1
                load_link[frozenset((a, b))] += self._turns(b)
        return plans

    def _try_move(self, drone: Drone, nxt: str, turn: int,
                  moves: list[Move]) -> bool:
        """Move a drone if the capacities allow it.

        Args:
            drone (Drone): Drone to move.
            nxt (str): Next zone of the drone.
            turn (int): Current turn number.
            moves (list[Move]): Movements, completed in place.

        Returns:
            bool: True if the drone moved.
        """
        key = frozenset((drone.zone, nxt))
        flight = self._turns(nxt) == 2
        limit = self.capacity.get(key, 1)
        if (self._is_full(nxt) or self.link_now[key] >= limit
                or (flight and self.link_next[key] >= limit)):
            return False
        self.occupied[drone.zone] -= 1
        self.occupied[nxt] += 1
        self.link_now[key] += 1
        if flight:
            self.link_next[key] += 1
            drone.flying_to = nxt
            moves.append(Move(turn, drone.ident, f"{drone.zone}-{nxt}"))
        else:
            drone.zone = nxt
            moves.append(Move(turn, drone.ident, nxt))
        return True

    def _play_turn(self, drones: list[Drone], turn: int,
                   moves: list[Move]) -> None:
        """Land the flying drones, then move the others.

        Args:
            drones (list[Drone]): Drones not yet delivered.
            turn (int): Current turn number.
            moves (list[Move]): Movements, completed in place.
        """
        self.link_now, self.link_next = self.link_next, Counter()
        waiting = []
        for drone in drones:
            if drone.flying_to is None:
                waiting.append(drone)
                continue
            drone.zone, drone.flying_to = drone.flying_to, None
            moves.append(Move(turn, drone.ident, drone.zone))
        waiting.sort(key=lambda d: (self.remaining[d.zone], d.ident))
        pending = self._plan([d for d in waiting if d.zone != self.end])
        changed = True
        while changed:
            changed = False
            for plan in list(pending):
                if self._try_move(*plan, turn, moves):
                    pending.remove(plan)
                    changed = True

    def _simulate(self) -> list[Move]:
        """Simulate turns until all drones are delivered.

        Raises:
            LockedError: If the drones cannot finish.

        Returns:
            list[Move]: Movements of the plan.
        """
        self.occupied, self.link_next = Counter(), Counter()
        drones = [Drone(i, self.start) for i in range(1, self.nb_drones + 1)]
        moves: list[Move] = []
        for turn in range(1, 4 * (len(self.hubs) + self.nb_drones) + 1):
            before = len(moves)
            self._play_turn(drones, turn, moves)
            drones = [d for d in drones
                      if d.zone != self.end or d.flying_to is not None]
            if not drones:
                return moves
            flying = any(d.flying_to is not None for d in drones)
            if len(moves) == before and not flying:
                raise LockedError("no drone can move")
        raise LockedError("horizon exceeded")

    def plan(self) -> list[Move]:
        """Plan the drones, with a fallback on deadlock.

        Returns:
            list[Move]: Movements of the plan.
        """
        try:
            return self._simulate()
        except LockedError:
            return Scheduler(self.hubs, self.capacity, self.nb_drones,
                             self.start, self.end).plan()
