from parsing import (ParsingData, ParsingValidator,
                     ValidatorParserConnection,
                     ValidatorParserDrone,
                     ValidatorParserHub)
from typing import Any
from parsing import Inventory
import heapq

class PathError(Exception):
    def __init__(self, msg="No path found") -> None:
        super().__init__(msg)


class HubData:
    def __init__(self, name, value, connection):
        self.name = name
        self.pos_x = value['x']
        self.pos_y = value['y']
        self.type = value['type']
        self.color = value['options']['color']
        self.zone = value['options']['zone']
        self.max_drones = int(value['options']['max_drones'])
        self.connection = connection.get(name, [])


class Pathfinding:
    def __init__(self, data: dict[Any], connection):
        self.hubs = {
            name : HubData(name, value, connection)
            for name, value in data['hubs'].items()
        }
        self.drones = data['nb_drones']

    def _hub_type(self, hub_type: str) -> str:
        for hub in self.hubs.values():
            if hub.type == hub_type:
                return hub.name
        raise PathError(f"[ERROR] no {hub_type!r} found")

    def beginning(self) -> str:
        return self._hub_type("start_hub")

    def ending(self) -> str:
        return self._hub_type("end_hub")

    def _step_cost(self, dest: str) -> tuple[int, int]:
        zone = self.hubs[dest].zone
        cost = 2 if zone == "restricted" else 1
        priority = 0 if zone == "priority" else 1
        return cost, priority

    def dijkstra(self):
        start = self.beginning()
        end = self.ending()

        best = {start: (0, 0)}
        previous : dict[str, str] = {}
        heap = [(0, 0, start)]

        while heap:
            turn, penality, current = heapq.heappop(heap)
            if (turn, penality) > best[current]:
                continue
            if current == end:
                return self._rebuild(previous, start, end)
            for next_name in self.hubs[current].connection:
                neighbor = self.hubs.get(next_name)
                if neighbor is None or neighbor.zone == "blocked":
                    continue
                t, p = self._step_cost(next_name)
                new_cost = (turn + t, penality + p)
                if next_name not in best or new_cost < best[next_name]:
                    best[next_name] = new_cost
                    previous[next_name] = current
                    heapq.heappush(heap, (new_cost[0], new_cost[1], next_name))
        raise PathError(f"[ERROR] no path from {start!r} to {end!r}")

    @staticmethod
    def _rebuild(previous: dict[str, str], start: str, end: str) -> list[str]:
        path = [end]
        while path[-1] != start:
            path.append(previous[path[-1]])
        path.reverse()
        return path



    #def allowed_hub(self) -> list:
    #    allowed = []
    #    for i in range(self.total):
    #        if self.hub[i].zone != "blocked":
    #            allowed.append(self.hub[i].name)
    #    return allowed

    #def beginning(self) -> str:
    #    for i in range(self.total):
    #        if self.hub[i].type == "start_hub":
    #            return self.hub[i].name

    #def ending(self) -> str:
    #    for i in range(self.total):
    #        if self.hub[i].type == "end_hub":
    #            return self.hub[i].name

    #def selection_part(self, next_cur: list) -> str:
    #    priority = []
    #    normal = []
    #    restricted = []
    #    for next in next_cur:
    #        if next.zone == "restricted":
    #            restricted.append(next)
    #        elif next.zone == "normal":
    #            normal.append(next)
    #        else:
    #            priority.append(next)
    #    if priority != []:
    #        return priority[0].name
    #    if normal != []:
    #        print([x.name for x in normal])
    #        return normal[0].name
    #    if restricted != []:
    #        return restricted[0].name

    #def part_dijkstra(self, allowed: list[str], beginning: str) -> str:
    #    new_path = []
    #    if beginning not in allowed:
    #        raise PathError(f"invalid Path of {beginning!r}")
    #    for i in range(self.total):
    #        if self.hub[i].name == beginning:
    #            current = self.hub[i]
    #            new_path.append(beginning)
    #    next_path = current.connection
    #    next_cur = []
    #    for next_name in next_path:
    #        for i in range(self.total):
    #            if next_name == self.hub[i].name and self.hub[i].name in allowed:
    #                next_cur.append(self.hub[i])
    #    if not next_cur:
    #        raise PathError(f"invalid next Path of {current.connection!r}")
    #    next_ = self.selection_part(next_cur)
    #    return next_

    #def dijkstra(self) -> list[str]:
    #    new_path = []
    #    current = self.beginning()
    #    allowed = self.allowed_hub()
    #    next_ = self.part_dijkstra(allowed, current)
    #    end = self.ending()
    #    while True:
    #        new_path.append(current)
    #        allowed.remove(current)
    #        current = next_
    #        if end == current:
    #            new_path.append(next_)
    #            break
    #        next_ = self.part_dijkstra(allowed, current)
    #    print(new_path)






#if __name__ == "__main__":
#    try:
#        test = ParsingValidator()
#        #valid_drone = ValidatorParserDrone
#        #valid_hub = ValidatorParserHub
#        #valid_connection = ValidatorParserConnection
#        data = test.read_file("config.txt")

#        #test.check_data(data, valid_drone, valid_hub, valid_connection)
#        test2 = ParsingData()
#        value = test2.pick_data(data)
#        #ger = []
#        #for i, j in value['hubs'].items():
#        #    k = HubData(i, j)
#        #    ger.append(k)
#        #print([ger[i].pos_x for i in range(len(ger))])
#        test3 = Graph()
#        aa = test3.let_graph(value)
#        #print(type(value))
#        #print(aa)
#        print(test3.starting_point(value))

#    except BaseException as error:
#        print(error)
