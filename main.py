"""Entry point: parse a map, plan the drones, print and show the plan.

Usage:
    python main.py <map_file> [--no-gui]
"""

import sys

from new_graph import HubData, PathError
from new_visual import Visualisation
from new_online_scheduler import OnlineScheduler
from parsing import (Inventory, ParseError, ParsingData, ParsingValidator,
                     ValidatorParserConnection, ValidatorParserDrone,
                     ValidatorParserHub)
from scheduler import Move, Scheduler
from validator import Validator


class Application:
    """Load a map, plan the drones and report the result."""

    def __init__(self, path: str, show: bool = True) -> None:
        """Remember the map file and whether to open the window."""
        self.path = path
        self.show = show
        self.hubs: dict[str, HubData] = {}
        self.link_capacity: dict[frozenset[str], int] = {}
        self.nb_drones = 0
        self.start = ""
        self.end = ""

    @staticmethod
    def _adjacency(value: Inventory) -> dict[str, list[str]]:
        """Return the neighbours of each zone (links go both ways)."""
        zones = value["hubs"]
        adjacency: dict[str, list[str]] = {name: [] for name in zones}
        for link in value["connections"]:
            a, b = link["a"], link["b"]
            for name in (a, b):
                if name not in zones:
                    raise ParseError(
                        f"[ERROR] connection {a}-{b}: unknown zone {name!r}")
            adjacency[a].append(b)
            adjacency[b].append(a)
        return adjacency

    @staticmethod
    def _capacities(value: Inventory) -> dict[frozenset[str], int]:
        """Return max_link_capacity of every link."""
        capacities: dict[frozenset[str], int] = {}
        for link in value["connections"]:
            capacity = int(link["capacity"])
            if capacity <= 0:
                raise ParseError(
                    f"[ERROR] connection {link['a']}-{link['b']}: "
                    "max_link_capacity must be a positive integer")
            capacities[frozenset((link["a"], link["b"]))] = capacity
        return capacities

    def _find(self, hub_type: str) -> str:
        """Return the name of the zone having this type."""
        for hub in self.hubs.values():
            if hub.type == hub_type:
                return hub.name
        raise PathError(f"[ERROR] no {hub_type!r} found")

    def load(self) -> None:
        """Read, validate and convert the map file."""
        validator = ParsingValidator()
        text = validator.read_file(self.path)
        validator.check_data(text, ValidatorParserDrone,
                             ValidatorParserHub, ValidatorParserConnection)
        value = ParsingData().pick_data(text)
        adjacency = self._adjacency(value)
        self.link_capacity = self._capacities(value)
        self.hubs = {name: HubData(name, dict(info), adjacency)
                     for name, info in value["hubs"].items()}
        self.nb_drones = value["nb_drones"]
        self.start = self._find("start_hub")
        self.end = self._find("end_hub")
        for hub in self.hubs.values():
            if hub.type == "hub" and hub.max_drones <= 0:
                raise ParseError(f"[ERROR] zone {hub.name!r}: max_drones "
                                 "must be a positive integer")

    def plan(self) -> list[Move]:
        """Return the plan with the fewest turns of the two planners."""
        online = OnlineScheduler(self.hubs, self.link_capacity,
                                 self.nb_drones, self.start, self.end)
        reservation = Scheduler(self.hubs, self.link_capacity,
                                self.nb_drones, self.start, self.end)
        return min((online.plan(), reservation.plan()),
                   key=Scheduler.duration)

    def run(self) -> int:
        """Run the whole program, return the exit code."""
        try:
            self.load()
            moves = self.plan()
        except (ParseError, PathError) as error:
            print(error, file=sys.stderr)
            return 1
        new = Scheduler(self.hubs, self.link_capacity,
                        self.nb_drones, self.start, self.end)
        lines = new.format_turns(moves)
        for line in lines:
            print(line)
        checker = Validator(self.hubs, self.link_capacity,
                            self.nb_drones, self.start, self.end)
        errors = checker.check(lines)
        for error_text in errors:
            print(f"[INVALID] {error_text}", file=sys.stderr)
        print(f"[INFO] {len(lines)} turns for {self.nb_drones} drones",
              file=sys.stderr)
        if self.show:
            Visualisation(self.hubs, self.link_capacity, moves,
                          self.nb_drones).run()
        return 2 if errors else 0


def main() -> int:
    """Read the command line and run the application."""
    args = sys.argv[1:]
    show = "--no-gui" not in args
    paths = [arg for arg in args if arg != "--no-gui"]
    if len(paths) != 1:
        print("usage: make run <map_file> [--no-gui]", file=sys.stderr)
        return 1
    return Application(paths[0], show).run()


if __name__ == "__main__":
    sys.exit(main())
