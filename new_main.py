import sys
from parsing import ParsingData, ParsingValidator
from graph import Pathfinding
from sheduler import Scheduler
from new_visual import Visualisation

def main() -> None:
    """Parse the map and print the simulation."""
    if len(sys.argv) != 2:
        print("usage: python main.py <map_file>")
        return
    try:
        parse = ParsingValidator()
        pick = ParsingData()
        data = parse.read_file(sys.argv[1])
        value = pick.pick_data(data)
        connection = pick.let_graph(value)
        link_capacity = pick.link_capacity(value)
        graph = Pathfinding(value, connection)
        #link_capacity: dict[frozenset[str], int] = {}  # voir plus bas
        scheduler = Scheduler(graph.hubs, link_capacity, graph.drones,
                              graph.beginning(), graph.ending())
        moves = scheduler.plan()
        for line in scheduler.format_turns(scheduler.plan()):
            print(line)
        vi = Visualisation(graph.hubs, link_capacity, moves, graph.drones)
        vi.run()

    except Exception as error:
        print(error)


if __name__ == "__main__":
    main()
