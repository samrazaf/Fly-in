"""Pygame visualisation of a Fly-in simulation.

The window shows the network (zones and links) and replays the plan
computed by the scheduler, turn by turn, with smooth drone animation.

Controls:
    SPACE       play / pause (restart when finished)
    RIGHT/LEFT  next / previous turn
    UP/DOWN     faster / slower
    R           restart
    ESC or Q    quit
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import TYPE_CHECKING

import pygame

if TYPE_CHECKING:
    from graph import HubData
    from sheduler import Move

Point = tuple[float, float]
Color = tuple[int, int, int]

BACKGROUND: Color = (18, 20, 28)
TEXT: Color = (230, 230, 235)
MUTED: Color = (140, 145, 160)
EDGE: Color = (95, 100, 120)
EDGE_BLOCKED: Color = (70, 50, 55)
FALLBACK: Color = (120, 125, 140)
BLOCKED_FILL: Color = (40, 40, 46)
RESTRICTED_RING: Color = (255, 90, 90)
PRIORITY_RING: Color = (255, 210, 60)
FULL_COLOR: Color = (255, 110, 110)
DRONE_FILL: Color = (250, 250, 250)
DRONE_TEXT: Color = (20, 20, 30)

HUD_HEIGHT = 64
FOOTER_HEIGHT = 34
MARGIN = 70
MAX_SCALE = 140.0
DRONE_RADIUS = 9
DRONE_SPACING = 10.0
GOLDEN_ANGLE = 2.39996


def parse_color(name: str | None) -> Color:
    """Convert a map color name to an RGB tuple (grey if unknown)."""
    if not name or name == "none":
        return FALLBACK
    try:
        color = pygame.Color(name)
    except ValueError:
        return FALLBACK
    return (color.r, color.g, color.b)


def ease(progress: float) -> float:
    """Smoothstep easing of a progress value in [0, 1]."""
    return progress * progress * (3.0 - 2.0 * progress)


@dataclass(frozen=True)
class Frame:
    """State of every drone at the end of one turn (world coordinates)."""

    positions: dict[int, Point]
    zones: dict[int, str | None]  # None while flying on a link


class Timeline:
    """Replay the scheduler moves as a list of frames, one per turn."""

    def __init__(self, hubs: dict[str, "HubData"], moves: list["Move"],
                 nb_drones: int) -> None:
        """Build all frames from the moves (frame 0 = before turn 1)."""
        self.hubs = hubs
        self.nb_drones = nb_drones
        self.start = self._find("start_hub")
        self.end = self._find("end_hub")
        self.frames: list[Frame] = []
        self._build(moves)

    @property
    def turns(self) -> int:
        """Return the total number of simulated turns."""
        return len(self.frames) - 1

    def _find(self, hub_type: str) -> str:
        """Return the name of the zone of the given type."""
        for hub in self.hubs.values():
            if hub.type == hub_type:
                return str(hub.name)
        raise ValueError(f"no {hub_type} zone in the map")

    def _world(self, name: str) -> Point:
        """Return the map coordinates of a zone."""
        hub = self.hubs[name]
        return (float(hub.pos_x), float(hub.pos_y))

    def _snapshot(self, current: dict[int, str],
                  flight: dict[int, tuple[str, str]]) -> Frame:
        """Capture the position of every drone."""
        positions: dict[int, Point] = {}
        zones: dict[int, str | None] = {}
        for drone in range(1, self.nb_drones + 1):
            if drone in flight:
                ox, oy = self._world(flight[drone][0])
                dx, dy = self._world(flight[drone][1])
                positions[drone] = ((ox + dx) / 2, (oy + dy) / 2)
                zones[drone] = None
            else:
                positions[drone] = self._world(current[drone])
                zones[drone] = current[drone]
        return Frame(positions, zones)

    def _build(self, moves: list["Move"]) -> None:
        """Apply the moves turn after turn and store each frame."""
        by_turn: dict[int, list["Move"]] = {}
        for move in moves:
            by_turn.setdefault(move.turn, []).append(move)
        last = max(by_turn, default=0)
        current = {d: self.start for d in range(1, self.nb_drones + 1)}
        flight: dict[int, tuple[str, str]] = {}
        self.frames.append(self._snapshot(current, flight))
        for turn in range(1, last + 1):
            for move in by_turn.get(turn, []):
                if "-" in move.label:  # in flight toward a restricted zone
                    origin, dest = move.label.split("-", 1)
                    flight[move.drone] = (origin, dest)
                else:
                    current[move.drone] = move.label
                    flight.pop(move.drone, None)
            self.frames.append(self._snapshot(current, flight))


class Camera:
    """Convert map coordinates to screen coordinates (y axis pointing up)."""

    def __init__(self, points: list[Point], width: int, height: int) -> None:
        """Fit the bounding box of `points` inside the window."""
        xs = [p[0] for p in points]
        ys = [p[1] for p in points]
        self.cx = (min(xs) + max(xs)) / 2
        self.cy = (min(ys) + max(ys)) / 2
        span_w = max(xs) - min(xs)
        span_h = max(ys) - min(ys)
        avail_w = max(1, width - 2 * MARGIN)
        avail_h = max(1, height - HUD_HEIGHT - FOOTER_HEIGHT - 2 * MARGIN)
        scales = [MAX_SCALE]
        if span_w > 0:
            scales.append(avail_w / span_w)
        if span_h > 0:
            scales.append(avail_h / span_h)
        self.scale = min(scales)
        self.origin_x = width / 2
        self.origin_y = HUD_HEIGHT + (height - HUD_HEIGHT
                                      - FOOTER_HEIGHT) / 2

    def to_screen(self, point: Point) -> Point:
        """Return the screen position of a map point."""
        return (self.origin_x + (point[0] - self.cx) * self.scale,
                self.origin_y - (point[1] - self.cy) * self.scale)


class Visualisation:
    """Interactive window replaying a Fly-in simulation."""

    def __init__(self, hubs: dict[str, "HubData"],
                 link_capacity: dict[frozenset[str], int],
                 moves: list["Move"], nb_drones: int,
                 width: int = 1100, height: int = 720,
                 turn_ms: int = 700) -> None:
        """Prepare the timeline, the links and the fonts."""
        pygame.font.init()
        self.hubs = hubs
        self.link_capacity = link_capacity
        self.nb_drones = nb_drones
        self.width = width
        self.height = height
        self.turn_ms = turn_ms
        self.speed = 1.0
        self.position = 0.0  # fractional turn: 2.5 = halfway turn 2 -> 3
        self.playing = True
        self.timeline = Timeline(hubs, moves, nb_drones)
        self.edges = self._edges()
        self.world_points: list[Point] = [
            (float(h.pos_x), float(h.pos_y)) for h in hubs.values()]
        self.font = pygame.font.Font(None, 22)
        self.small = pygame.font.Font(None, 17)
        self.big = pygame.font.Font(None, 30)

    # ------------------------------------------------------------ setup

    def _edges(self) -> list[tuple[str, str, int]]:
        """Return every link once, with its capacity."""
        seen: set[frozenset[str]] = set()
        edges: list[tuple[str, str, int]] = []
        for hub in self.hubs.values():
            for other in hub.connection:
                key = frozenset((hub.name, other))
                if other not in self.hubs or key in seen:
                    continue
                seen.add(key)
                edges.append((hub.name, other,
                              self.link_capacity.get(key, 1)))
        return edges

    # --------------------------------------------------------- playback

    def _split(self) -> tuple[int, float]:
        """Return (frame index, progress toward the next frame)."""
        total = self.timeline.turns
        index = int(self.position)
        if index >= total:
            return total, 0.0
        return index, self.position - index

    def _shown(self) -> int:
        """Return the frame index displayed in the counters."""
        return min(self.timeline.turns, int(self.position + 0.5))

    def _advance(self, dt_ms: int) -> None:
        """Move the playback position forward."""
        total = self.timeline.turns
        if not self.playing or self.position >= total:
            return
        self.position = min(
            float(total), self.position + dt_ms / self.turn_ms * self.speed)
        if self.position >= total:
            self.playing = False

    def _step(self, delta: int) -> None:
        """Jump to the next (+1) or previous (-1) turn and pause."""
        self.playing = False
        total = self.timeline.turns
        if delta > 0:
            self.position = float(min(total, int(self.position) + 1))
        else:
            self.position = float(max(0, math.ceil(self.position) - 1))

    def _toggle(self) -> None:
        """Play or pause (restart if the simulation is finished)."""
        if self.position >= self.timeline.turns:
            self.position = 0.0
            self.playing = True
        else:
            self.playing = not self.playing

    def _handle(self, event: pygame.event.Event) -> bool:
        """Process one event, return False to quit."""
        if event.type == pygame.QUIT:
            return False
        if event.type != pygame.KEYDOWN:
            return True
        if event.key in (pygame.K_ESCAPE, pygame.K_q):
            return False
        if event.key == pygame.K_SPACE:
            self._toggle()
        elif event.key == pygame.K_RIGHT:
            self._step(1)
        elif event.key == pygame.K_LEFT:
            self._step(-1)
        elif event.key == pygame.K_UP:
            self.speed = min(8.0, self.speed * 1.5)
        elif event.key == pygame.K_DOWN:
            self.speed = max(0.25, self.speed / 1.5)
        elif event.key in (pygame.K_r, pygame.K_HOME):
            self.position = 0.0
            self.playing = True
        return True

    # ----------------------------------------------------------- drawing

    def _text(self, surface: pygame.Surface, font: pygame.font.Font,
              text: str, color: Color, center_x: float, top: float) -> None:
        """Draw `text` horizontally centered at `center_x`."""
        image = font.render(text, True, color)
        rect = image.get_rect(midtop=(int(center_x), int(top)))
        surface.blit(image, rect)

    def _radius(self, camera: Camera) -> int:
        """Return the zone radius for the current zoom level."""
        return max(10, min(26, int(camera.scale * 0.35)))

    def _occupancy(self, index: int) -> dict[str, int]:
        """Count the drones standing in each zone for a frame."""
        counts: dict[str, int] = {}
        for zone in self.timeline.frames[index].zones.values():
            if zone is not None:
                counts[zone] = counts.get(zone, 0) + 1
        return counts

    def _draw_edges(self, surface: pygame.Surface, camera: Camera) -> None:
        """Draw links, thicker when their capacity is higher."""
        for a, b, cap in self.edges:
            blocked = "blocked" in (self.hubs[a].zone, self.hubs[b].zone)
            pa = camera.to_screen((self.hubs[a].pos_x, self.hubs[a].pos_y))
            pb = camera.to_screen((self.hubs[b].pos_x, self.hubs[b].pos_y))
            color = EDGE_BLOCKED if blocked else EDGE
            pygame.draw.line(surface, color, pa, pb, min(8, 1 + cap))
            if cap > 1:
                mid = ((pa[0] + pb[0]) / 2, (pa[1] + pb[1]) / 2)
                self._text(surface, self.small, f"x{cap}", MUTED,
                           mid[0], mid[1] - 20)

    def _draw_zone(self, surface: pygame.Surface, hub: "HubData",
                   center: tuple[int, int], radius: int, count: int) -> None:
        """Draw one zone with its rings, name and occupancy."""
        color = parse_color(hub.color)
        if hub.zone == "blocked":
            pygame.draw.circle(surface, BLOCKED_FILL, center, radius)
            pygame.draw.circle(surface, color, center, radius, 2)
            d = int(radius * 0.55)
            x, y = center
            pygame.draw.line(surface, RESTRICTED_RING,
                             (x - d, y - d), (x + d, y + d), 3)
            pygame.draw.line(surface, RESTRICTED_RING,
                             (x - d, y + d), (x + d, y - d), 3)
        else:
            pygame.draw.circle(surface, color, center, radius)
        if hub.zone == "restricted":
            pygame.draw.circle(surface, RESTRICTED_RING, center,
                               radius + 5, 3)
        elif hub.zone == "priority":
            pygame.draw.circle(surface, PRIORITY_RING, center,
                               radius + 5, 3)
        x, y = center
        if hub.type in ("start_hub", "end_hub"):
            tag = "START" if hub.type == "start_hub" else "END"
            self._text(surface, self.small, tag, TEXT, x,
                       y - radius - 22)
        self._text(surface, self.font, str(hub.name), TEXT, x,
                   y + radius + 8)
        if count > 0:
            if hub.type in ("start_hub", "end_hub"):
                label, tint = str(count), MUTED
            else:
                label = f"{count}/{hub.max_drones}"
                tint = FULL_COLOR if count >= hub.max_drones else MUTED
            self._text(surface, self.small, label, tint, x,
                       y + radius + 26)

    def _draw_zones(self, surface: pygame.Surface, camera: Camera,
                    counts: dict[str, int]) -> None:
        """Draw every zone."""
        radius = self._radius(camera)
        for hub in self.hubs.values():
            x, y = camera.to_screen((hub.pos_x, hub.pos_y))
            self._draw_zone(surface, hub, (int(x), int(y)), radius,
                            counts.get(hub.name, 0))

    def _frame_points(self, index: int, camera: Camera) -> dict[int, Point]:
        """Screen position of each drone, spread out when sharing a spot."""
        frame = self.timeline.frames[index]
        screen = {d: camera.to_screen(p)
                  for d, p in frame.positions.items()}
        groups: dict[tuple[int, int], list[int]] = {}
        for drone, (x, y) in screen.items():
            groups.setdefault((round(x), round(y)), []).append(drone)
        result: dict[int, Point] = {}
        for members in groups.values():
            for slot, drone in enumerate(sorted(members)):
                x, y = screen[drone]
                if len(members) == 1:
                    result[drone] = (x, y)
                    continue
                dist = DRONE_SPACING * math.sqrt(slot + 0.5)
                angle = slot * GOLDEN_ANGLE
                result[drone] = (x + dist * math.cos(angle),
                                 y + dist * math.sin(angle))
        return result

    def _draw_drones(self, surface: pygame.Surface, camera: Camera) -> None:
        """Draw drones, interpolated between two frames."""
        index, progress = self._split()
        now = self._frame_points(index, camera)
        if progress > 0:
            nxt = self._frame_points(index + 1, camera)
            eased = ease(progress)
        else:
            nxt, eased = now, 0.0
        end = self.timeline.end
        frame = self.timeline.frames[index]
        for drone, (x0, y0) in now.items():
            x1, y1 = nxt[drone]
            pos = (int(x0 + (x1 - x0) * eased), int(y0 + (y1 - y0) * eased))
            if frame.zones[drone] == end and progress == 0:
                continue  # delivered drones are no longer tracked
            pygame.draw.circle(surface, DRONE_FILL, pos, DRONE_RADIUS)
            pygame.draw.circle(surface, BACKGROUND, pos, DRONE_RADIUS, 1)
            image = self.small.render(str(drone), True, DRONE_TEXT)
            surface.blit(image, image.get_rect(center=pos))

    def _draw_hud(self, surface: pygame.Surface) -> None:
        """Draw the header (turn, delivered) and the footer (controls)."""
        width, height = surface.get_size()
        shown = self._shown()
        frame = self.timeline.frames[shown]
        delivered = sum(1 for z in frame.zones.values()
                        if z == self.timeline.end)
        total = self.timeline.turns
        title = (f"Turn {shown}/{total}    "
                 f"Delivered {delivered}/{self.nb_drones}")
        surface.blit(self.big.render(title, True, TEXT), (16, 10))
        state = "PLAYING" if self.playing else "PAUSED"
        info = f"{state}   speed x{self.speed:.2f}"
        surface.blit(self.font.render(info, True, MUTED), (16, 38))
        legend = "red ring: restricted   gold ring: priority   X: blocked"
        image = self.small.render(legend, True, MUTED)
        surface.blit(image, (width - image.get_width() - 16, 14))
        bar_w = width - 32
        pygame.draw.rect(surface, EDGE, (16, HUD_HEIGHT - 8, bar_w, 4))
        done = bar_w * (self.position / total) if total else bar_w
        pygame.draw.rect(surface, PRIORITY_RING,
                         (16, HUD_HEIGHT - 8, int(done), 4))
        keys = ("SPACE play/pause   LEFT/RIGHT step   "
                "UP/DOWN speed   R restart   ESC quit")
        self._text(surface, self.small, keys, MUTED, width / 2,
                   height - FOOTER_HEIGHT + 12)

    def draw(self, surface: pygame.Surface) -> None:
        """Render the whole scene on `surface`."""
        surface.fill(BACKGROUND)
        width, height = surface.get_size()
        camera = Camera(self.world_points, width, height)
        self._draw_edges(surface, camera)
        self._draw_zones(surface, camera, self._occupancy(self._shown()))
        self._draw_drones(surface, camera)
        self._draw_hud(surface)

    def run(self) -> None:
        """Open the window and run the interactive replay."""
        pygame.init()
        try:
            screen = pygame.display.set_mode(
                (self.width, self.height), pygame.RESIZABLE)
            pygame.display.set_caption("Fly-in")
            clock = pygame.time.Clock()
            running = True
            while running:
                dt = clock.tick(60)
                for event in pygame.event.get():
                    if not self._handle(event):
                        running = False
                self._advance(dt)
                self.draw(screen)
                pygame.display.flip()
        finally:
            pygame.quit()
