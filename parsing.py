"""Validate and parse map files."""

from pydantic import BaseModel, ValidationError, Field
from typing import Annotated, TypedDict
import pathlib
import re


class HubOptions(TypedDict, total=False):
    """Optional metadata of a hub."""

    zone: str
    color: str
    max_drones: int


class HubInfo(TypedDict, total=False):
    """Description of a hub."""

    type: str
    x: int
    y: int
    options: HubOptions


class ConnectionInfo(TypedDict, total=False):
    """Description of a connection between hubs."""

    a: str
    b: str
    capacity: int


class Inventory(TypedDict, total=False):
    """Data extracted from a map file."""

    nb_drones: int
    hubs: dict[str, HubInfo]
    connections: list[ConnectionInfo]


class ParseError(Exception):
    """Error raised on invalid map data."""

    def __init__(self, msg: str = "Invalid data") -> None:
        """Initialize the error.

        Args:
            msg (str): Error message.
        """
        super().__init__(msg)


class ValidatorParserDrone(BaseModel):
    """Format of the nb_drones line."""

    drone: Annotated[str, Field(pattern=(
        r"^nb_drones:"
        r"\x20"
        r"(?:[+])?0*[1-9]\d*"
        r"(?:\s*#+.*)?$"
    ))]


class ValidatorParserHub(BaseModel):
    """Format of a hub line."""

    hub: Annotated[str,
                   Field(pattern=(
                      r"^(?:start_hub|hub|end_hub):"
                      r"\x20"
                      r"[^-\x20]+"
                      r"\x20"
                      r"(?:[+-])?\d+"
                      r"\x20"
                      r"(?:[+-])?\d+"
                      r"(?:\s*#+.*|"
                      r"(?:"
                      r"\x20"
                      r"\["
                      r"(?:zone=[a-zA-Z_]+"
                      r"|color=[^\W\d]+"
                      r"|max_drones=0*\d+)"
                      r"(?:\x20(?:zone=[a-zA-Z_]+"
                      r"|color=[^\W\d]+"
                      r"|max_drones=0*\d+)){0,2}"
                      r"\](?:\s*#+.*)?"
                      r")?)$"
                      ))]


class ValidatorParserConnection(BaseModel):
    """Format of a connection line."""

    connection: Annotated[str,
                          Field(pattern=(
                              r"^connection:\x20"
                              r"[^-\s]+"
                              r"-"
                              r"[^\s-]+"
                              r"(?:\s*#+.*|"
                              r"(?:"
                              r"\x20"
                              r"\["
                              r"max_link_capacity=0*[1-9]\d*"
                              r"\](?:\s*#+.*)?"
                              r")?)$"
                              ))]


class ParsingValidator:
    """Validate the content of a map file."""

    def read_file(self, path: str | pathlib.Path) -> str:
        """Read the map file.

        Args:
            path (str | pathlib.Path): Path of the file.

        Raises:
            ParseError: If the file cannot be read.

        Returns:
            str: Content of the file.
        """
        try:
            with open(path, "r", encoding="utf-8") as file:
                data = file.read()
            return data
        except OSError as error:
            raise ParseError(f"[ERROR] : {error}")

    def check_line(self, data: str) -> bool:
        """Check that nb_drones is defined first.

        Args:
            data (str): Content of the map file.

        Raises:
            ParseError: If the first line is not nb_drones.

        Returns:
            bool: False if there is no meaningful line.
        """
        s = []
        for number, line in enumerate(data.splitlines(), start=1):
            line = line.strip()
            if line == "" or line.startswith('#'):
                continue
            s.append(line)
            if s[0]:
                first_line = s[0]
                if first_line.startswith("nb_drones:"):
                    return True
                else:
                    raise ParseError(f"[ERROR] of line {number} == "
                                     "first line must be "
                                     "define NUMBER OF DRONES")
        return False

    def check_duplicate_line(self, data: str) -> bool:
        """Check that unique lines are not repeated.

        Args:
            data (str): Content of the map file.

        Raises:
            ParseError: If there are too many nb_drones, start or end lines.

        Returns:
            bool: True if the check passes.
        """
        inventory: dict[int, str] = {}
        avalaible = ["nb_drones", "start_hub", "end_hub"]
        for number, line in enumerate(data.splitlines(), start=1):
            line = line.strip()
            if line == "" or line.startswith('#'):
                continue
            if line.startswith(avalaible[0] + ':'):
                inventory[number] = line.split(':')[0]
            if line.startswith(avalaible[1] + ':'):
                inventory[number] = line.split(':')[0]
            if line.startswith(avalaible[2] + ':'):
                inventory[number] = line.split(':')[0]
        if len(inventory) > 3:
            names = list(inventory.values())
            check = max(avalaible, key=names.count)
            found = [str(number) for number, name in inventory.items()
                     if name == check]
            raise ParseError(f"[ERROR] REBOUND of '{check}' in line "
                             f"{' and '.join(found)}")
        return True

    def check_peak_hub(self, data: str) -> bool:
        """Check that mandatory lines exist.

        Args:
            data (str): Content of the map file.

        Raises:
            ParseError: If a mandatory line is missing.

        Returns:
            bool: True if the check passes.
        """
        inventory = []
        avalaible = ["nb_drones", "start_hub", "end_hub", "connection"]
        for line in data.splitlines():
            line = line.strip()
            if line == "" or line.startswith('#'):
                continue
            if line.startswith(avalaible[0] + ':'):
                inventory.append(line.split(':')[0])
            if line.startswith(avalaible[1] + ':'):
                inventory.append(line.split(':')[0])
            if line.startswith(avalaible[2] + ':'):
                inventory.append(line.split(':')[0])
            if line.startswith(avalaible[3] + ':'):
                inventory.append(line.split(':')[0])
        set_inv = set(inventory)
        set_ava = set(avalaible)
        if set_inv != set_ava:
            diff = set_ava - set_inv
            raise ParseError(f"[ERROR] {diff} is not defined")
        return True

    def check_hub(self, data: str, number: int) -> bool:
        """Check that no metadata is repeated.

        Args:
            data (str): Hub line being checked.
            number (int): Number of the line in the file.

        Raises:
            ParseError: If a metadata key appears twice.

        Returns:
            bool: True if the check passes.
        """
        new_data = data
        if re.search(r"#", data):
            new_data = data.split("#")[0]
        value = re.findall(r"(zone|color|max_drones)=", new_data)
        check = set(value)
        if len(value) != len(check):
            raise ParseError(f"[ERROR] of line {number} == Meta"
                             f" data REBOUND: '{data}'")
        return True

    def check_duplicate_pos(self, data: str, line: str, number: int) -> bool:
        """Check that a hub position is unique.

        Args:
            data (str): Content of the map file.
            line (str): Line being checked.
            number (int): Number of the line in the file.

        Raises:
            ParseError: If the position is already used.

        Returns:
            bool: True if the check passes.
        """
        hub_pos = re.findall(r"^(hub|start_hub|end_hub):"
                             r"\x20[^-\x20]+\x20(\d+\x20\d+)",
                             data, re.MULTILINE)
        line_pos = re.findall(r"^(hub|start_hub|end_hub):"
                              r"\x20[^-\x20]+\x20(\d+\x20\d+)", line)
        count = 0
        for new_pos in hub_pos:
            if new_pos in line_pos:
                count += 1
        if count > 1:
            raise ParseError(f"[ERROR] of line {number} == Position"
                             f" data REBOUND: {line}")
        return True

    def check_zone(self, data: str, number: int) -> bool:
        """Check the zone type of a hub.

        Args:
            data (str): Hub line being checked.
            number (int): Number of the line in the file.

        Raises:
            ParseError: If the zone type is unknown.

        Returns:
            bool: True if the check passes.
        """
        if re.findall(r"(zone)", data):
            pass
        else:
            return True
        if re.findall(r"(zone=(restricted|normal|blocked|priority))", data):
            return True
        else:
            raise ParseError(f"[ERROR] of line {number} =="
                             f" unknown zone type: {data!r}")

    def check_connection(self, data: str, line: str, number: int) -> bool:
        """Check that connected hubs exist.

        Args:
            data (str): Content of the map file.
            line (str): Line being checked.
            number (int): Number of the line in the file.

        Raises:
            ParseError: If a hub name is not defined.

        Returns:
            bool: True if the check passes.
        """
        hub = re.findall(r"^(hub|start_hub|end_hub):"
                         r"\x20([^\s-]+)", data, re.MULTILINE)
        value: list[str] = []
        for i in hub:
            _, y = i
            value.append(y)
        hub_connection = re.findall(r"^connection:\x20"
                                    r"([^-\20].*)-([\S]+)", line)
        for hub_value in hub_connection:
            a, b = hub_value
            if a not in value or b not in value:
                raise ParseError(f"[ERROR] in line {number} == invalid"
                                 f" or indefined hub name {line!r}")
        return True

    def check_max_drones(self, line: str, number: int) -> bool:
        """Check that max_drones is not zero.

        Args:
            line (str): Line being checked.
            number (int): Number of the line in the file.

        Raises:
            ParseError: If max_drones is zero.

        Returns:
            bool: True if the check passes.
        """
        hub = re.findall(r"max_drones=(\d+)+", line)
        if hub == []:
            return True
        else:
            value = int(hub[0])
            if value == 0:
                raise ParseError(f"[ERROR] in line {number} =="
                                 " max_drones must be a positive "
                                 f"integer {line!r}")
            else:
                return True

    def check_duplicate_connection(self, data: str, line: str,
                                   number: int) -> bool:
        """Check that a connection is valid and unique.

        Args:
            data (str): Content of the map file.
            line (str): Line being checked.
            number (int): Number of the line in the file.

        Raises:
            ParseError: If it is repeated or links a hub to itself.

        Returns:
            bool: True if the check passes.
        """
        connection = re.findall(r"^connection:\x20([^-\x20].*)"
                                r"-([\S]+)", data, re.MULTILINE)
        connection_line = re.findall(r"^connection:\x20([^-\x20].*)"
                                     r"-([\S]+)", line)
        count: int = 0
        x, y = connection_line[0]
        if x == y:
            raise ParseError(f"[ERROR] in line {number} == connection"
                             f" rebound in one zone {line!r}")
        for connex in connection:
            prim, second = connex
            if ((str(prim)+str(second) == str(x)+str(y))
               or str(prim)+str(second) == str(y)+str(x)):
                count += 1
        if count > 1:
            raise ParseError(f"[ERROR] in line {number} == connection"
                             f" rebound in two zone {line!r}")
        return True

    def check_duplicate_hub_name(self, data: str) -> bool:
        """Check that hub names are unique.

        Args:
            data (str): Content of the map file.

        Raises:
            ParseError: If a hub name is used twice.

        Returns:
            bool: True if the check passes.
        """
        names = re.findall(r"^(hub|start_hub|end_hub):\x20([\S]+)",
                           data, re.MULTILINE)
        list_name = []
        value = []
        for name in names:
            _, hub_name = name
            list_name.append(hub_name)
        set_hub_name = set(list_name)
        list_hub = list(set_hub_name)
        if len(set_hub_name) != len(list_name):
            diff = [x for x in list_hub if list_name.count(x) > 1]
            for number, line in enumerate(data.splitlines(), start=1):
                new_line = line.strip()
                if new_line == "" or new_line.startswith('#'):
                    continue
                if re.findall(r"^(?:hub|start_hub|end_hub):"
                              rf"\x20{re.escape(diff[0])}",
                              line) != []:
                    value.append(number)
            string = (str(value).replace("[", "")
                      .replace("]", "").replace(",", " and"))
            if value != []:
                raise ParseError(f"[ERROR] in line {string} =="
                                 f" name of hub rebound '{diff[0]}'")
        return True

    def check_data(self, data: str,
                   valid_drones: type[ValidatorParserDrone],
                   valid_hub: type[ValidatorParserHub],
                   valid_connection: type[ValidatorParserConnection]
                   ) -> bool:
        """Run all the checks on the map file.

        Args:
            data (str): Content of the map file.
            valid_drones (type[ValidatorParserDrone]): Drone line model.
            valid_hub (type[ValidatorParserHub]): Hub line model.
            valid_connection (type[ValidatorParserConnection]): Link model.

        Raises:
            ParseError: If any check fails.

        Returns:
            bool: True if the data is valid.
        """
        if data == "":
            raise ParseError("Data invalid")

        hub_type = ("start_hub", "end_hub", "hub")

        if self.check_line(data):
            pass

        if self.check_peak_hub(data):
            pass

        if self.check_duplicate_line(data):
            pass

        if self.check_duplicate_hub_name(data):
            pass

        for number, line in enumerate(data.splitlines(), start=1):
            new_line = line.strip()
            if new_line == "" or new_line.startswith('#'):
                continue
            try:
                if new_line.startswith("nb_drones:"):
                    valid_drones(drone=line)
                elif new_line.startswith("connection:"):
                    valid_connection(connection=line)
                    self.check_connection(data, line, number)
                    self.check_duplicate_connection(data, line, number)
                elif new_line.startswith(hub_type):
                    valid_hub(hub=line)
                    if new_line.startswith("hub"):
                        self.check_max_drones(new_line, number)
                    self.check_hub(line, number)
                    self.check_zone(line, number)
                    self.check_duplicate_pos(data, line, number)
                else:
                    raise ParseError(f"[ERROR] of line: {number} == unknown"
                                     f" type of line '{line}'")
            except ValidationError:
                if new_line.startswith("nb_drone"):
                    raise ParseError(f"[ERROR] of line {number} == invalid"
                                     f" format of {line!r}\nCorrect format:"
                                     " 'nb_drones: <posit_int>'")
                if new_line.startswith("connection"):
                    raise ParseError(f"[ERROR] of line {number} == invalid"
                                     f" format of {line!r}\nCorrect format:"
                                     " 'connection: <name>-<name> "
                                     "[max_link_capacity=<posit_int>]'")
                if new_line.startswith(hub_type):
                    raise ParseError(f"[ERROR] of line {number} == invalid"
                                     f" format of {line!r}\nCorrect format:"
                                     " '<hub_type>: <int> <int> [color=<str>"
                                     " max_drones=<posit_int> zone=<str>]'")
                raise ParseError(f"[ERROR] of line: {number} == invalid"
                                 f" format: {line!r}")
        return True


class ParsingData:
    """Convert valid map data into structures."""

    def pick_data(self, data: str) -> Inventory:
        """Extract drones, hubs and connections.

        Args:
            data (str): Validated content of the file.

        Returns:
            Inventory: Extracted data.
        """
        hub_re = re.compile(
            r"(?P<type>hub|start_hub|end_hub):\x20"
            r"(?P<name>[^-\x20]+)\x20"
            r"(?P<x>(?:[-+])?\d+)\x20"
            r"(?P<y>(?:[-+])?\d+)"
            r"(?:\x20\["
            r"(?P<option>[^\]]+)"
            r"\])?"
        )

        connection_re = re.compile(
            r"connection:\x20"
            r"(?P<a>[^-\x20]+)-"
            r"(?P<b>[\S]+)"
            r"(?:\x20\["
            r"max_link_capacity="
            r"(?P<capacity>\d+)"
            r"\])?"
        )

        option_re = re.compile(
            r"(?P<key>zone|color|max_drones)="
            r"(?P<value>[^\x20]+)"
        )

        hub_type = ("start_hub", "end_hub", "hub")
        inventory: Inventory = {}
        hub_name: dict[str, HubInfo] = {}
        connection: list[ConnectionInfo] = []
        for line in data.splitlines():
            new_line = line.strip()

            if new_line == "" or new_line.startswith('#'):
                continue

            if new_line.startswith("nb_drones:"):
                nb = new_line.split(':')
                inventory['nb_drones'] = int(nb[1].strip())

            elif new_line.startswith("connection:"):
                connex = connection_re.search(new_line)
                assert connex is not None
                group_connex: ConnectionInfo = {}
                group_connex['a'] = connex.group("a")
                group_connex['b'] = connex.group("b")

                if connex.group("capacity"):
                    group_connex['capacity'] = int(connex.group("capacity"))
                else:
                    group_connex['capacity'] = 1

                connection.append(group_connex)

            elif new_line.startswith(hub_type):
                hub = hub_re.search(new_line)
                assert hub is not None

                option_value: dict[str, str | int] = {}
                if hub.group("option"):
                    for params in option_re.finditer(hub.group("option")):
                        key = params.group("key")
                        value = params.group("value")
                        if key == "max_drones":
                            option_value[key] = int(value)
                        else:
                            option_value[key] = value

                if "zone" not in option_value.keys():
                    option_value['zone'] = "normal"
                if "color" not in option_value.keys():
                    option_value['color'] = "none"
                if "max_drones" not in option_value.keys():
                    option_value['max_drones'] = 1

                hub_value: HubInfo = {}
                hub_value['type'] = hub.group("type")
                hub_value['x'] = int(hub.group("x"))
                hub_value['y'] = int(hub.group("y"))
                hub_value['options'] = (
                    option_value)  # type: ignore[typeddict-item]

                hub_name[hub.group("name")] = hub_value

        inventory['hubs'] = hub_name
        inventory['connections'] = connection
        return inventory

    def let_graph(self, data: Inventory) -> dict[str, list[str]]:
        """Build the adjacency list of the hubs.

        Args:
            data (Inventory): Data extracted from the map file.

        Returns:
            dict[str, list[str]]: Neighbours of each hub.
        """
        graph: dict[str, list[str]] = {name: [] for name in data['hubs']}
        for c in data['connections']:
            graph[c['a']].append(c['b'])
            graph[c['b']].append(c['a'])
        return graph

    def link_capacity(self, data: Inventory) -> dict[frozenset[str], int]:
        """Get the capacity of each connection.

        Args:
            data (Inventory): Data extracted from the map file.

        Returns:
            dict[frozenset[str], int]: Capacity per link.
        """
        return {frozenset((c['a'], c['b'])): c['capacity']
                for c in data['connections']}
