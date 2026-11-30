from .graph import HubData
from .parsing import ParsingData, ParsingValidator, ValidatorParserConnection,ValidatorParserDrone,ValidatorParserHub
import pygame


class Visualisation:
    def __init__(self, marge: int = 50) -> None:
        self.marge = marge

    def resize_maps(self, all_posit):
        cx = [p[0] for p in all_posit]
        cy = [p[1] for p in all_posit]
        return ((min(cx) + max(cx)) / 2, (min(cy) + max(cy)) / 2)

    def size_graph(self, all_posit):
        w_graph = max(p[0] for p in all_posit) - min(p[0] for p in all_posit)
        h_graph = max(p[1] for p in all_posit) - min(p[1] for p in all_posit)
        return (w_graph, h_graph)

    def scalling(self, width, height, w_graph, h_graph):
        return (min((width - 2 * 50) / w_graph, (height - 2 * 50) / h_graph))

    def to_screen(self, all_posit, width, height):
        cx, cy = self.resize_maps(all_posit)
        w_graph, h_graph = self.size_graph(all_posit)
        ech = self.scalling(width, height, w_graph, h_graph)
        return [((x - cx) * ech + width / 2,
                 (y - cy) * ech + height / 2)
                 for x, y in all_posit]

if __name__ == "__main__":

    try:
        test = ParsingValidator()
        valid_drone = ValidatorParserDrone
        valid_hub = ValidatorParserHub
        valid_connection = ValidatorParserConnection
        data = test.read_file("config.txt")
        test2 = ParsingData()
        test.check_data(data, valid_drone, valid_hub, valid_connection)
        value = test2.pick_data(data)
    except BaseException as error:
        print(error)


    hubs = [HubData(name, info) for name, info in value['hubs'].items()]
    positions = [(h.pos_x, h.pos_y) for h in hubs]

    name = [h.name for h in hubs]
    print(name)

    WIDTH, HEIGHT = 800, 600
    vis = Visualisation()
    points_ecran = vis.to_screen(positions, WIDTH, HEIGHT)

    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("Fly-in 42")

    police = pygame.font.Font(None, 36)

    background = pygame.transform.scale(
        pygame.image.load("src/asset/back.jpg"), (WIDTH, HEIGHT))

    running = True
    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False

        # le dessin est HORS de la boucle des événements
        screen.blit(background, (0, 0))
        for x, y in points_ecran:
            # on soustrait la moitié de l'image pour la centrer sur le point
            pygame.draw.circle(screen, "blue", (x -25, y -25), 10)

            #screen.blit(plateform, (x - 25, y - 25))

        pygame.display.flip()

    pygame.quit()

    #r = Visualisation()
    #dis = []
    #for i, j in value['hubs'].items():
    #    k = HubData(i, j)
    #    summ = k.pos_x, k.pos_y
    #    dis.append(summ)
    #r.resize_maps(dis)
    #x, y = r.size_graph(dis)
    #r.scalling(800, 600, x, y)
    ##ger = []
    ##for i, j in value['hubs'].items():
    ##    k = HubData(i, j)
    ##    ger.append(k)
    ##print([ger[i].pos_x for i in range(len(ger))])

    #pygame.init()

    #screen = pygame.display.set_mode((800, 600))
    #pygame.display.set_caption("Fly-in 42")

    #running = True
    #background = pygame.image.load("src/asset/back.jpg")
    #background = pygame.transform.scale(background, (800, 600))

    #plateform = pygame.image.load("src/asset/test.jpeg")
    #plateform = pygame.transform.scale(plateform, (50,50))
    #while running:
    #    for event in pygame.event.get():
    #        if event.type == pygame.QUIT:
    #            running = False

    #        screen.blit(background, (0,0))
    #        pygame.draw.circle(screen, (255, 0, 0), (k.pos_x, k.pos_y), 50)
    #        screen.blit(plateform, (k.pos_x, k.pos_y))
    #    pygame.display.flip()
    #pygame.quit()

