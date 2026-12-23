"""Replay a simulation output and check the rules of the subject."""

from collections import Counter
from collections.abc import Mapping
from typing import Protocol

Link = frozenset[str]


class HubLike(Protocol):
    """What the validator needs to know about a zone."""

    type: str
    zone: str
    max_drones: int
    connection: list[str]


class Validator:
    """Rule checker working on the printed lines."""

    def __init__(self, hubs: Mapping[str, HubLike],
                 link_capacity: dict[Link, int],
                 nb_drones: int, start: str, end: str) -> None:
        """Store the map description.

        Args:
            hubs (Mapping[str, HubLike]): Zones by name.
            link_capacity (dict[Link, int]): Capacity of each link.
            nb_drones (int): Number of drones.
            start (str): Name of the start zone.
            end (str): Name of the end zone.
        """
        self.hubs = hubs
        self.link_capacity = link_capacity
        self.nb_drones = nb_drones
        self.start = start
        self.end = end
        self.state: dict[int, str] = {}
        self.errors: list[str] = []
        self.turn = 0

    def _error(self, message: str) -> None:
        """Record a violation of the current turn.

        Args:
            message (str): Description of the violation.
        """
        self.errors.append(f"turn {self.turn}: {message}")

    def _parse(self, line: str) -> dict[int, str]:
        """Read the movements of one output line.

        Args:
            line (str): Output line of a turn.

        Returns:
            dict[int, str]: Destination of each drone.
        """
        moves: dict[int, str] = {}
        for token in line.split():
            head, sep, label = token.partition("-")
            if not sep or not head.startswith("D") or not head[1:].isdigit():
                self._error(f"bad movement {token!r}")
                continue
            drone = int(head[1:])
            if drone in moves:
                self._error(f"D{drone} moves twice")
            moves[drone] = label
        return moves

    def _move(self, drone: int, label: str) -> Link | None:
        """Move a standing drone and check the rules.

        Args:
            drone (int): Number of the drone.
            label (str): Zone or link written in the output.

        Returns:
            Link | None: Link used, or None if refused.
        """
        origin = self.state[drone]
        first, flight, second = label.partition("-")
        dest = second if flight else label
        hub = self.hubs.get(dest)
        linked = dest in self.hubs[origin].connection
        if flight:
            if not (first == origin and hub and linked
                    and hub.zone == "restricted"):
                self._error(f"D{drone} cannot fly {label!r}")
                return None
        elif hub is None:
            self._error(f"D{drone} unknown zone {label!r}")
            return None
        elif not linked:
            self._error(f"D{drone} {origin} and {label} are not connected")
            return None
        elif hub.zone == "blocked":
            self._error(f"D{drone} enters blocked {label}")
        elif hub.zone == "restricted":
            self._error(f"D{drone} reaches restricted {label} in one turn")
        self.state[drone] = label
        return frozenset((origin, dest))

    def _check_turn(self, moves: dict[int, str]) -> None:
        """Apply one turn and check the capacities.

        Args:
            moves (dict[int, str]): Movements of the turn.
        """
        links: Counter[Link] = Counter()
        flying = {d: p for d, p in self.state.items() if "-" in p}
        for drone, position in flying.items():
            first, _, second = position.partition("-")
            if moves.get(drone) != second:
                self._error(f"D{drone} must arrive in {second} "
                            f"(flight from {first})")
            self.state[drone] = second
            links[frozenset((first, second))] += 1
        for drone, label in moves.items():
            if drone not in self.state:
                self._error(f"unknown drone D{drone}")
            elif drone not in flying:
                used = self._move(drone, label)
                if used:
                    links[used] += 1
        for key, count in links.items():
            cap = self.link_capacity.get(key, 1)
            if count > cap:
                a, b = sorted(key)
                self._error(f"link {a}-{b} carries {count} drones "
                            f"(max_link_capacity={cap})")
        zones = Counter(p for p in self.state.values() if "-" not in p)
        for name, total in zones.items():
            hub = self.hubs[name]
            if (hub.type not in ("start_hub", "end_hub")
                    and total > hub.max_drones):
                self._error(f"zone {name} holds {total} drones "
                            f"(max_drones={hub.max_drones})")

    def check(self, lines: list[str]) -> list[str]:
        """Replay the output and check the rules.

        Args:
            lines (list[str]): One output line per turn.

        Returns:
            list[str]: Violations found, empty if valid.
        """
        self.errors = []
        self.state = dict.fromkeys(range(1, self.nb_drones + 1), self.start)
        for self.turn, line in enumerate(lines, 1):
            self._check_turn(self._parse(line))
        self.errors.extend(f"D{drone} is not delivered"
                           for drone, position in self.state.items()
                           if position != self.end)
        return self.errors
