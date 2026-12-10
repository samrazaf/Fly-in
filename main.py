from parsing import ParsingData, ParsingValidator, ParseError
from graph import HubData, Pathfinding

def main():
    try:
        parse = ParsingValidator()
        pick = ParsingData()
        data = parse.read_file("/home/samrazaf/Fly-in/maps/challenger/01_the_impossible_dream.txt")
        value = pick.pick_data(data)
        connection = pick.let_graph(value)
        #print(connection)
        test = Pathfinding(value, connection)
        #print(test.dijkstra())
        #scheduler = Scheduler(test.hubs, link_capacity, nb_drones, start, end)
        #for line in scheduler.format_turns(scheduler.plan()):
            #print(line)

        #print(test.let_graph(value))
        #print(value)
        #for i, j in value['hubs'].items():
        #    check = HubData(i, j)
        #    print(check.name)

    except BaseException as error:
        print(error)


if __name__ == "__main__":
    main()
