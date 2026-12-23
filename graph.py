"""Zones of the network and path error."""

from typing import Any


class PathError(Exception):
    """Error raised when no valid path exists."""

    def __init__(self, msg: str = "No path found") -> None:
        """Initialize the error.

        Args:
            msg (str): Error message.
        """
        super().__init__(msg)


class HubData:
    """Data of one zone."""

    def __init__(self, name: str, value: dict[str, Any],
                 connection: dict[str, list[str]]) -> None:
        """Build a zone from the parsed map.

        Args:
            name (str): Name of the zone.
            value (dict[str, Any]): Parsed data of the zone.
            connection (dict[str, list[str]]): Neighbours of each zone.
        """
        options = value['options']
        self.name = name
        self.type: str = value['type']
        self.pos_x = int(value['x'])
        self.pos_y = int(value['y'])
        self.color: str | None = options['color']
        self.zone: str = options['zone']
        self.max_drones = int(options['max_drones'])
        self.connection = connection.get(name, [])
