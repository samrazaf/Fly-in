from parsing import ParsingData, ParsingValidator, ParseError
from graph import HubData, Pathfinding

def main():
    try:
        parse = ParsingValidator()
        pick = ParsingData()
        data = parse.read_file("config.txt")
        value = pick.pick_data(data)
        connection = pick.let_graph(value)
        #print(connection)
        test = Pathfinding(value, connection)
        test.dijkstra()

        #print(test.let_graph(value))
        #print(value)
        #for i, j in value['hubs'].items():
        #    check = HubData(i, j)
        #    print(check.name)

    except BaseException as error:
        print(error)


if __name__ == "__main__":
    main()
