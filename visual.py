"""Simple pygame replay of a Fly-in simulation.

SPACE: play / pause    LEFT / RIGHT: previous / next turn
R: restart             ESC: quit
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import pygame

if TYPE_CHECKING:
    from graph import HubData
    from scheduler import Move

Point = tuple[float, float]

TURN_MS = 700
BACKGROUND = pygame.Color(18, 20, 28)
TEXT = pygame.Color(230, 230, 235)
EDGE = pygame.Color(95, 100, 120)
GREY = pygame.Color(120, 125, 140)


class Visualisation:
    """Window showing the network and the drones turn by turn."""

    def __init__(self, hubs: dict[str, HubData],
                 link_capacity: dict[frozenset[str], int],
                 moves: list[Move], nb_drones: int) -> None:
        """Compute the screen positions and the frames to replay.

        Args:
            hubs (dict[str, HubData]): Zones by name.
            link_capacity (dict[frozenset[str], int]): Links of the map.
            moves (list[Move]): Movements of the plan.
            nb_drones (int): Number of drones.
        """
        pygame.init()
        screen = pygame.display.Info()
        self.width, self.height = screen.current_w, screen.current_h
        self.unit = self.height / 720
        self.hubs = hubs
        self.links = list(link_capacity)
        self.points = self._screen_points()
        self.frames = self._frames(moves, nb_drones)
        self.position = 0.0
        self.playing = True

    def _screen_points(self) -> dict[str, Point]:
        """Fit the map in the window, y axis pointing up.

        Returns:
            dict[str, Point]: Screen position of each zone.
        """
        xs = [hub.pos_x for hub in self.hubs.values()]
        ys = [hub.pos_y for hub in self.hubs.values()]
        margin = 70 * self.unit
        scale = min((self.width - 2 * margin) / max(1, max(xs) - min(xs)),
                    (self.height - 2 * margin) / max(1, max(ys) - min(ys)))
        self.radius = max(8.0, min(22 * self.unit, scale * 0.35))
        mid_x = (min(xs) + max(xs)) / 2
        mid_y = (min(ys) + max(ys)) / 2
        return {name: (self.width / 2 + (hub.pos_x - mid_x) * scale,
                       self.height / 2 - (hub.pos_y - mid_y) * scale)
                for name, hub in self.hubs.items()}

    def _frames(self, moves: list[Move],
                nb_drones: int) -> list[list[Point]]:
        """Compute the drone positions at the end of every turn.

        Args:
            moves (list[Move]): Movements of the plan.
            nb_drones (int): Number of drones.

        Returns:
            list[list[Point]]: Drone positions for each turn.
        """
        start = next(name for name, hub in self.hubs.items()
                     if hub.type == "start_hub")
        current = [self.points[start]] * nb_drones
        frames = [current.copy()]
        for turn in range(1, max((m.turn for m in moves), default=0) + 1):
            for move in moves:
                if move.turn != turn:
                    continue
                ends = [self.points[n] for n in move.label.split("-")]
                current[move.drone - 1] = (
                    sum(x for x, _ in ends) / len(ends),
                    sum(y for _, y in ends) / len(ends))
            frames.append(current.copy())
        return frames

    def _handle(self, key: int) -> None:
        """React to a key press.

        Args:
            key (int): Code of the pressed key.
        """
        last = len(self.frames) - 1
        if key == pygame.K_SPACE:
            if self.position >= last:
                self.position = 0.0
                self.playing = True
            else:
                self.playing = not self.playing
        elif key in (pygame.K_LEFT, pygame.K_RIGHT):
            step = 1 if key == pygame.K_RIGHT else -1
            self.position = float(max(0, min(last, int(self.position) + step)))
            self.playing = False
        elif key == pygame.K_r:
            self.position = 0.0
            self.playing = True

    def _draw(self, screen: pygame.Surface, font: pygame.font.Font) -> None:
        """Draw links, hubs, drones and the turn number.

        Args:
            screen (pygame.Surface): Surface to draw on.
            font (pygame.font.Font): Font of the texts.
        """
        screen.fill(BACKGROUND)
        for link in self.links:
            a, b = link
            pygame.draw.line(screen, EDGE, self.points[a], self.points[b],
                             max(2, round(2 * self.unit)))
        for name, hub in self.hubs.items():
            x, y = self.points[name]
            try:
                color = pygame.Color(hub.color or "")
            except ValueError:
                color = GREY
            pygame.draw.circle(screen, color, (x, y), self.radius)
            label = font.render(name, True, TEXT)
            screen.blit(label, label.get_rect(midtop=(x, y + self.radius + 4)))
        index = int(self.position)
        part = self.position - index
        after = self.frames[min(index + 1, len(self.frames) - 1)]
        for ident, (p, q) in enumerate(zip(self.frames[index], after), 1):
            x = p[0] + (q[0] - p[0]) * part + (ident % 5 - 2) * self.radius / 3
            y = p[1] + (q[1] - p[1]) * part + (ident % 3 - 1) * self.radius / 3
            pygame.draw.circle(screen, TEXT, (x, y), self.radius * 0.45)
            number = font.render(str(ident), True, BACKGROUND)
            screen.blit(number, number.get_rect(center=(x, y)))
        title = f"Turn {index}/{len(self.frames) - 1}"
        screen.blit(font.render(title, True, TEXT), (16, 16))

    def run(self) -> None:
        """Open the window and replay until the user quits."""
        try:
            screen = pygame.display.set_mode((self.width, self.height),
                                             pygame.FULLSCREEN)
            pygame.display.set_caption("Fly-in")
            font = pygame.font.Font(None, round(22 * self.unit))
            clock = pygame.time.Clock()
            running = True
            while running:
                elapsed = clock.tick(60)
                for event in pygame.event.get():
                    if event.type == pygame.QUIT:
                        running = False
                    elif event.type == pygame.KEYDOWN:
                        if event.key == pygame.K_ESCAPE:
                            running = False
                        self._handle(event.key)
                if self.playing:
                    self.position = min(len(self.frames) - 1,
                                        self.position + elapsed / TURN_MS)
                self._draw(screen, font)
                pygame.display.flip()
        except KeyboardInterrupt:
            print("program Interrupted by user")
        finally:
            pygame.quit()
