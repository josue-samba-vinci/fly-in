"""Temporary pygame view of a Map, for debugging only."""
import math
import os

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
import pygame  # noqa: E402

from config import Connection, Graph, Hub, Map, ZoneType  # noqa: E402


MARGIN = 70
TOP_BAR = 50
BOTTOM_BAR = 40
MAX_RADIUS = 26
MIN_RADIUS = 7
MIN_ZOOM = 0.5
MAX_ZOOM = 8.0
MIN_SPEED = 0.25
MAX_SPEED = 12.0
BACKGROUND = (24, 26, 33)
GRID = (38, 41, 52)
EDGE = (120, 125, 140)
EDGE_USED = (255, 200, 90)
OVERFLOW = (255, 70, 70)
TEXT = (230, 232, 240)
MUTED = (140, 145, 160)
DEFAULT_HUB = (110, 115, 130)

# where a drone is at a given turn:
# ("hub", hub_name, "") or ("link", first_hub, second_hub) when in flight
Loc = tuple[str, str, str]


class DebugView:
    """Draw a Map in a pygame window.

    Without a graph, it shows the map as parsed. With a graph, it replays
    the simulation from graph.occupancy_table, animating every drone.

    Controls: SPACE play/pause, RIGHT / ENTER next turn, LEFT previous
    turn, + / - speed, R restart, mouse wheel zoom, left drag to move,
    0 reset the view, click a drone to pin its path, ESC to quit.
    Hover a hub or a drone to see its details. The window can be resized.
    """

    def __init__(self, game_map: Map, graph: Graph | None = None) -> None:
        """Open the window and compute the hub screen positions.

        Args:
            game_map: the parsed map.
            graph: the graph after move_drones(), to replay the turns.
        """
        pygame.init()
        self.map = game_map
        self.graph = graph
        desktop_w, desktop_h = pygame.display.get_desktop_sizes()[0]
        self.width = int(desktop_w * 0.95)
        self.height = int(desktop_h * 0.88)
        self.screen = pygame.display.set_mode((self.width, self.height),
                                              pygame.RESIZABLE)
        pygame.display.set_caption("Fly-in debug view")
        self.font = pygame.font.SysFont("dejavusans", 14)
        self.small = pygame.font.SysFont("dejavusans", 12)
        self.tiny = pygame.font.SysFont("dejavusans", 10)
        self.big = pygame.font.SysFont("dejavusans", 18, bold=True)
        self.by_name: dict[str, Hub] = {h.name: h for h in game_map.hubs}
        self.links: dict[str, Connection] = {
            c.name: c for c in game_map.connections}
        # view
        self.zoom = 1.0
        self.pan = (0.0, 0.0)
        self.dragging = False
        self.drag_distance = 0
        self.base_pos: dict[str, tuple[float, float]] = {}
        self.spacing = 0.0
        self.pos: dict[str, tuple[int, int]] = {}
        self.layout()
        # replay
        self.turn = 0
        self.target = 0
        self.progress = 0.0
        self.playing = False
        self.speed = 1.5
        self.last_turn = self.compute_last_turn()
        self.timeline: dict[str, list[Loc]] = self.build_timeline()
        self.slots: dict[tuple[str, int], tuple[int, int]] = (
            self.build_slots())
        self.colors: dict[str, tuple[int, int, int]] = self.drone_colors()
        self.token_pos: dict[str, tuple[int, int]] = {}
        self.selected: str | None = None

    # ------------------------------------------------------------ data

    def compute_last_turn(self) -> int:
        """Return the last turn found in the occupancy table (0 if none)."""
        if self.graph is None:
            return 0
        return max((turn for _, turn in self.graph.occupancy_table),
                   default=0)

    def build_timeline(self) -> dict[str, list[Loc]]:
        """Return where each drone is at every turn, from the table.

        A drone in a hub at a turn is placed in that hub (even if the
        table also has it on the link it just crossed). A drone only on
        a link is in flight. A drone missing from the table at a turn
        stays where it was (after its arrival at the end).
        """
        if self.graph is None:
            return {}
        presence: dict[tuple[str, int], list[str]] = {}
        for (key, turn), drones in self.graph.occupancy_table.items():
            for drone in drones:
                presence.setdefault((drone.name, turn), []).append(key)
        timeline: dict[str, list[Loc]] = {}
        for drone in self.graph.drones:
            previous: Loc = ("hub", self.map.start.name, "")
            locs: list[Loc] = []
            for turn in range(self.last_turn + 1):
                keys = presence.get((drone.name, turn), [])
                hubs = [k for k in keys if k in self.by_name]
                flights = [k for k in keys if k in self.links]
                loc = previous
                if hubs:
                    loc = ("hub", hubs[0], "")
                elif flights:
                    link = self.links[flights[0]]
                    loc = ("link", link.first_hub, link.second_hub)
                locs.append(loc)
                previous = loc
            timeline[drone.name] = locs
        return timeline

    def build_slots(self) -> dict[tuple[str, int], tuple[int, int]]:
        """Give each drone a slot (index, count) among the drones sharing
        its place at a turn, so they are drawn side by side."""
        slots: dict[tuple[str, int], tuple[int, int]] = {}
        for turn in range(self.last_turn + 1):
            groups: dict[Loc, list[str]] = {}
            for name, locs in self.timeline.items():
                groups.setdefault(locs[turn], []).append(name)
            for names in groups.values():
                for index, name in enumerate(names):
                    slots[(name, turn)] = (index, len(names))
        return slots

    def drone_colors(self) -> dict[str, tuple[int, int, int]]:
        """Give each drone its own color, spread around the color wheel."""
        colors: dict[str, tuple[int, int, int]] = {}
        for index, name in enumerate(self.timeline):
            color = pygame.Color(0, 0, 0)
            color.hsva = ((index * 137.5) % 360, 60, 100, 100)
            colors[name] = (color.r, color.g, color.b)
        return colors

    def drones_at(self, key: str) -> list[str]:
        """Return the drone names on a hub or connection at self.turn.

        The end hub only records a drone on its arrival turn, so for it
        every arrival up to self.turn is counted (delivered drones).

        Args:
            key: a hub name or a connection name.
        """
        if self.graph is None:
            return []
        table = self.graph.occupancy_table
        if key == self.map.end.name:
            return [drone.name
                    for turn in range(self.turn + 1)
                    for drone in table.get((key, turn), [])]
        return [drone.name for drone in table.get((key, self.turn), [])]

    def hub_count(self, hub: Hub) -> int:
        """Return how many drones are in a hub at the current turn."""
        if self.graph is None:
            return hub.actual_nb_drones
        return len(self.drones_at(hub.name))

    def hub_label(self, hub: Hub) -> str:
        """Return the occupancy text drawn inside a hub."""
        count = self.hub_count(hub)
        if hub is self.map.start:
            return f"{count}"
        if hub is self.map.end:
            return f"{count}/{self.map.nb_drones}"
        return f"{count}/{hub.max_drones}"

    def hub_overflow(self, hub: Hub) -> bool:
        """Return True if a hub holds more drones than its capacity."""
        if hub is self.map.start or hub is self.map.end:
            return False
        return self.hub_count(hub) > hub.max_drones

    def path_of(self, name: str) -> list[Loc]:
        """Return the places a drone goes through, without repeats."""
        path: list[Loc] = []
        for loc in self.timeline[name]:
            if not path or path[-1] != loc:
                path.append(loc)
        return path

    def waits_of(self, name: str) -> list[tuple[str, int]]:
        """Return (hub, turns waited) for each hub where a drone waits."""
        waits: list[tuple[str, int]] = []
        locs = self.timeline[name]
        run_start = 0
        for turn in range(1, len(locs) + 1):
            if turn < len(locs) and locs[turn] == locs[run_start]:
                continue
            # locs[run_start:turn] is one stay in the same place
            loc = locs[run_start]
            length = turn - run_start
            if (loc[0] == "hub" and loc[1] != self.map.end.name
                    and length > 1):
                waits.append((loc[1], length - 1))
            run_start = turn
        return waits

    def arrival_of(self, name: str) -> int | None:
        """Return the turn a drone reaches the end hub, if it does."""
        for turn, loc in enumerate(self.timeline[name]):
            if loc == ("hub", self.map.end.name, ""):
                return turn
        return None

    # ------------------------------------------------------------ view

    def layout(self) -> None:
        """Map hub coordinates to pixels at zoom 1.

        x and y are scaled separately so long and flat maps use the whole
        window. Also stores the smallest distance between two hubs, used
        to size the hubs.
        """
        xs = [h.pos_x for h in self.map.hubs]
        ys = [h.pos_y for h in self.map.hubs]
        span_x = max(max(xs) - min(xs), 1)
        span_y = max(max(ys) - min(ys), 1)
        area_w = self.width - 2 * MARGIN
        area_h = self.height - 2 * MARGIN - TOP_BAR - BOTTOM_BAR
        scale_x = area_w / span_x
        # do not stretch y much more than x, it looks odd on tall maps
        scale_y = min(area_h / span_y, scale_x * 2)
        off_y = TOP_BAR + MARGIN + (area_h - span_y * scale_y) / 2
        self.base_pos = {}
        for hub in self.map.hubs:
            px = MARGIN + (hub.pos_x - min(xs)) * scale_x
            # y axis goes up like in a math graph
            py = off_y + (max(ys) - hub.pos_y) * scale_y
            self.base_pos[hub.name] = (px, py)
        points = list(self.base_pos.values())
        self.spacing = min(
            (math.dist(a, b) for i, a in enumerate(points)
             for b in points[i + 1:] if a != b),
            default=float(MAX_RADIUS * 4))
        self.apply_view()

    def apply_view(self) -> None:
        """Compute screen positions from base positions, zoom and pan."""
        cx, cy = self.width / 2, self.height / 2
        self.pos = {
            name: (int(cx + (x - cx) * self.zoom + self.pan[0]),
                   int(cy + (y - cy) * self.zoom + self.pan[1]))
            for name, (x, y) in self.base_pos.items()
        }

    def zoom_at(self, factor: float, mouse: tuple[int, int]) -> None:
        """Zoom by factor, keeping the point under the mouse in place."""
        new_zoom = min(max(self.zoom * factor, MIN_ZOOM), MAX_ZOOM)
        factor = new_zoom / self.zoom
        cx, cy = self.width / 2, self.height / 2
        mx, my = mouse
        self.pan = (
            (mx - cx) - ((mx - cx) - self.pan[0]) * factor,
            (my - cy) - ((my - cy) - self.pan[1]) * factor,
        )
        self.zoom = new_zoom
        self.apply_view()

    def handle_view_event(self, event: pygame.event.Event) -> None:
        """Handle resize, zoom, pan and drone selection events."""
        if event.type == pygame.VIDEORESIZE:
            self.width, self.height = event.w, event.h
            self.screen = pygame.display.set_mode(
                (self.width, self.height), pygame.RESIZABLE)
            self.layout()
        elif event.type == pygame.MOUSEWHEEL:
            self.zoom_at(1.15 ** event.y, pygame.mouse.get_pos())
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            self.dragging = True
            self.drag_distance = 0
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            self.dragging = False
            # a click that did not move the view selects a drone
            if self.drag_distance < 5:
                hovered = self.hovered_drone()
                self.selected = (None if hovered == self.selected
                                 else hovered)
        elif event.type == pygame.MOUSEMOTION and self.dragging:
            self.drag_distance += abs(event.rel[0]) + abs(event.rel[1])
            self.pan = (self.pan[0] + event.rel[0],
                        self.pan[1] + event.rel[1])
            self.apply_view()
        elif event.type == pygame.KEYDOWN and event.key in (pygame.K_0,
                                                            pygame.K_KP0):
            self.zoom = 1.0
            self.pan = (0.0, 0.0)
            self.apply_view()

    # ------------------------------------------------------------ replay

    def handle_replay_key(self, key: int) -> None:
        """Handle the play / pause / step / speed keys."""
        if key == pygame.K_SPACE:
            if self.turn == self.last_turn:
                self.turn = self.target = 0
            self.playing = not self.playing
        elif key in (pygame.K_RIGHT, pygame.K_RETURN):
            self.target = min(self.target + 1, self.last_turn)
        elif key == pygame.K_LEFT:
            self.playing = False
            if self.progress == 0 and self.turn == self.target:
                self.turn = max(self.turn - 1, 0)
            self.target = self.turn
            self.progress = 0.0
        elif key in (pygame.K_PLUS, pygame.K_EQUALS, pygame.K_KP_PLUS):
            self.speed = min(self.speed * 1.5, MAX_SPEED)
        elif key in (pygame.K_MINUS, pygame.K_KP_MINUS):
            self.speed = max(self.speed / 1.5, MIN_SPEED)
        elif key == pygame.K_r:
            self.turn = self.target = 0
            self.progress = 0.0
            self.playing = False

    def update_animation(self, dt: float) -> None:
        """Move the animation forward by dt seconds."""
        if self.playing and self.turn == self.target:
            if self.target < self.last_turn:
                self.target += 1
            else:
                self.playing = False
        if self.turn < self.target:
            self.progress += dt * self.speed
            if self.progress >= 1.0:
                self.turn += 1
                self.progress = 0.0

    # ------------------------------------------------------------ drawing

    @staticmethod
    def hub_color(hub: Hub) -> pygame.Color:
        """Return the hub color, or a default one if the name is unknown."""
        try:
            return pygame.Color(hub.color or "")
        except ValueError:
            return pygame.Color(DEFAULT_HUB)

    def base_radius(self) -> int:
        """Return the hub radius, adapted to the space between hubs."""
        return int(min(max(self.spacing * self.zoom * 0.32, MIN_RADIUS),
                       MAX_RADIUS))

    def radius(self, hub: Hub) -> int:
        """Return the drawing radius of a hub (start and end are bigger)."""
        if hub is self.map.start or hub is self.map.end:
            return self.base_radius() + 6
        return self.base_radius()

    def token_size(self) -> int:
        """Return the half size of a drone diamond."""
        return max(int(self.base_radius() * 0.45), 5)

    def draw_text(self, text: str, center: tuple[int, int],
                  font: pygame.font.Font,
                  color: tuple[int, int, int] = TEXT) -> None:
        """Draw text centered on a point."""
        surface = font.render(text, True, color)
        self.screen.blit(surface, surface.get_rect(center=center))

    def draw_edge(self, link: Connection) -> None:
        """Draw a connection with its current use: drones/capacity.

        The line is highlighted when drones are on it, and red if its
        capacity is exceeded.
        """
        a = self.pos[link.first_hub]
        b = self.pos[link.second_hub]
        width = 2 + 2 * (link.max_link_capacity - 1)
        blocked = any(self.by_name[n].zone is ZoneType.BLOCKED
                      for n in (link.first_hub, link.second_hub))
        count = len(self.drones_at(link.name))
        if blocked:
            color = GRID
        elif count > link.max_link_capacity:
            color = OVERFLOW
        elif count > 0:
            color = EDGE_USED
        else:
            color = EDGE
        pygame.draw.line(self.screen, color, a, b, min(width, 10))
        if self.graph is None and link.max_link_capacity == 1:
            return
        # hide idle link labels when hubs are too close, they overlap
        if color == EDGE and self.base_radius() < 12:
            return
        mid = ((a[0] + b[0]) // 2, (a[1] + b[1]) // 2 - 10)
        if self.graph is None:
            label = f"x{link.max_link_capacity}"
        else:
            label = f"{count}/{link.max_link_capacity}"
        self.draw_text(label, mid, self.tiny,
                       MUTED if color == EDGE else color)

    def draw_hub(self, hub: Hub) -> None:
        """Draw a hub: colored disc, zone marker, name and occupancy."""
        x, y = self.pos[hub.name]
        r = self.radius(hub)
        ring = max(r // 4, 3)
        color = self.hub_color(hub)
        pygame.draw.circle(self.screen, color, (x, y), r)
        if hub is self.map.start or hub is self.map.end:
            pygame.draw.circle(self.screen, TEXT, (x, y), r + 4, 2)
        if self.hub_overflow(hub):
            pygame.draw.circle(self.screen, OVERFLOW, (x, y),
                               r + 2 * ring, 3)
        if hub.zone is ZoneType.BLOCKED:
            d = int(r * 0.7)
            pygame.draw.line(self.screen, (0, 0, 0), (x - d, y - d),
                             (x + d, y + d), 4)
            pygame.draw.line(self.screen, (0, 0, 0), (x - d, y + d),
                             (x + d, y - d), 4)
        elif hub.zone is ZoneType.RESTRICTED:
            self.draw_dashed_ring((x, y), r + ring, (255, 80, 80))
        elif hub.zone is ZoneType.PRIORITY:
            pygame.draw.circle(self.screen, (90, 220, 255), (x, y),
                               r + ring, 3)
        if hub.zone is not ZoneType.BLOCKED:
            dark = color.r * 0.3 + color.g * 0.59 + color.b * 0.11 > 150
            self.draw_text(self.hub_label(hub), (x, y),
                           self.font if r >= 18 else self.tiny,
                           (0, 0, 0) if dark else TEXT)
        name_font = self.font if r >= 18 else self.tiny
        offset = r + ring + (14 if r >= 18 else 9)
        # names wider than the gap between hubs would overlap their
        # neighbours: put them above the hub on every other column
        too_wide = name_font.size(hub.name)[0] > self.spacing * self.zoom
        if too_wide and hub.pos_x % 2:
            offset = -offset
        self.draw_text(hub.name, (x, y + offset), name_font)

    def draw_dashed_ring(self, center: tuple[int, int], r: int,
                         color: tuple[int, int, int]) -> None:
        """Draw a dashed circle (used for restricted zones)."""
        for i in range(0, 360, 30):
            start = math.radians(i)
            end = math.radians(i + 18)
            rect = pygame.Rect(0, 0, 2 * r, 2 * r)
            rect.center = center
            pygame.draw.arc(self.screen, color, rect, start, end, 3)

    def loc_center(self, loc: Loc) -> tuple[float, float]:
        """Return the screen point of a hub, or the middle of a link."""
        if loc[0] == "hub":
            x, y = self.pos[loc[1]]
            return float(x), float(y)
        a = self.pos[loc[1]]
        b = self.pos[loc[2]]
        return (a[0] + b[0]) / 2, (a[1] + b[1]) / 2

    def slot_point(self, name: str, turn: int) -> tuple[float, float]:
        """Return where to draw a drone at a turn, next to the drones
        sharing its place: around the hub rim, or along the link."""
        loc = self.timeline[name][turn]
        index, count = self.slots[(name, turn)]
        x, y = self.loc_center(loc)
        if loc[0] == "hub":
            angle = -math.pi / 4 + 2 * math.pi * index / count
            rim = self.radius(self.by_name[loc[1]])
            return x + math.cos(angle) * rim, y + math.sin(angle) * rim
        a = self.pos[loc[1]]
        b = self.pos[loc[2]]
        length = max(math.dist(a, b), 1.0)
        step = (index - (count - 1) / 2) * self.token_size() * 2.2
        return (x + (b[0] - a[0]) / length * step,
                y + (b[1] - a[1]) / length * step)

    def drone_point(self, name: str) -> tuple[int, int]:
        """Return the animated position of a drone between two turns."""
        start = self.slot_point(name, self.turn)
        if self.progress == 0 or self.turn >= self.last_turn:
            return int(start[0]), int(start[1])
        end = self.slot_point(name, self.turn + 1)
        # smoothstep: slow start and slow stop
        p = self.progress * self.progress * (3 - 2 * self.progress)
        return (int(start[0] + (end[0] - start[0]) * p),
                int(start[1] + (end[1] - start[1]) * p))

    def is_parked(self, name: str) -> bool:
        """Return True if a drone sits still in the start or end hub.

        Those drones are already counted in the hub label, drawing them
        would only hide the hub.
        """
        locs = self.timeline[name]
        here = locs[self.turn]
        nxt = locs[min(self.turn + 1, self.last_turn)]
        still = self.progress == 0 or here == nxt
        parked = (("hub", self.map.start.name, ""),
                  ("hub", self.map.end.name, ""))
        return still and here in parked and name != self.selected

    def draw_drones(self) -> None:
        """Draw every moving or waiting drone as a colored diamond."""
        self.token_pos = {}
        s = self.token_size()
        names = [n for n in self.timeline if not self.is_parked(n)]
        # selected drone last, so it is drawn on top
        names.sort(key=lambda n: n == self.selected)
        for name in names:
            x, y = self.drone_point(name)
            self.token_pos[name] = (x, y)
            diamond = [(x, y - s), (x + s, y), (x, y + s), (x - s, y)]
            pygame.draw.polygon(self.screen, self.colors[name], diamond)
            outline = TEXT if name == self.selected else BACKGROUND
            pygame.draw.polygon(self.screen, outline, diamond, 2)
            if s >= 8:
                self.draw_text(name, (x, y - s - 7), self.tiny,
                               self.colors[name])

    def hovered_drone(self) -> str | None:
        """Return the drone under the mouse, if any."""
        mx, my = pygame.mouse.get_pos()
        best: str | None = None
        best_dist = float(self.token_size() + 4)
        for name, (x, y) in self.token_pos.items():
            dist = math.hypot(mx - x, my - y)
            if dist <= best_dist:
                best, best_dist = name, dist
        return best

    def draw_path(self, name: str) -> None:
        """Highlight the whole path of a drone and where it waits."""
        color = self.colors[name]
        points = [self.loc_center(loc) for loc in self.path_of(name)]
        if len(points) > 1:
            pygame.draw.lines(self.screen, color, False, points, 5)
        for px, py in points:
            pygame.draw.circle(self.screen, color, (int(px), int(py)), 5)
        r = self.base_radius()
        for hub_name, turns in self.waits_of(name):
            x, y = self.pos[hub_name]
            label = self.small.render(f"wait {turns}", True, (0, 0, 0))
            box = label.get_rect(midbottom=(x, y - r - 10))
            pygame.draw.rect(self.screen, color, box.inflate(8, 4),
                             border_radius=4)
            self.screen.blit(label, box)

    def draw_box(self, lines: list[str]) -> None:
        """Draw a tooltip box with some lines next to the mouse."""
        mx, my = pygame.mouse.get_pos()
        width = max(self.small.size(line)[0] for line in lines) + 16
        box = pygame.Rect(mx + 14, my + 14, width, 18 * len(lines) + 10)
        box.clamp_ip(self.screen.get_rect())
        pygame.draw.rect(self.screen, (10, 10, 14), box)
        pygame.draw.rect(self.screen, EDGE, box, 1)
        for i, line in enumerate(lines):
            surface = self.small.render(line, True, TEXT)
            self.screen.blit(surface, (box.x + 8, box.y + 6 + 18 * i))

    def drone_lines(self, name: str) -> list[str]:
        """Return the tooltip lines of a drone."""
        loc = self.timeline[name][self.turn]
        where = (loc[1] if loc[0] == "hub"
                 else f"flying {loc[1]} -> {loc[2]}")
        arrival = self.arrival_of(name)
        waits = sum(turns for _, turns in self.waits_of(name))
        hubs = [loc[1] for loc in self.path_of(name) if loc[0] == "hub"]
        lines = [
            name,
            f"now: {where}",
            f"arrives: turn {arrival}" if arrival is not None
            else "arrives: never",
            f"waits: {waits} turn(s)",
            "path:",
        ]
        for i in range(0, len(hubs), 4):
            lines.append("  " + " > ".join(hubs[i:i + 4]))
        return lines

    def draw_tooltip(self) -> None:
        """Show details of the drone or hub under the mouse."""
        drone = self.hovered_drone()
        if drone is not None:
            self.draw_box(self.drone_lines(drone))
            return
        mx, my = pygame.mouse.get_pos()
        for hub in self.map.hubs:
            x, y = self.pos[hub.name]
            if math.hypot(mx - x, my - y) > max(self.radius(hub), 10):
                continue
            lines = [
                hub.name,
                f"coords: ({hub.pos_x}, {hub.pos_y})",
                f"zone: {hub.zone.value}",
                f"color: {hub.color}",
                f"drones: {self.hub_label(hub)}",
            ]
            if self.graph is not None:
                lines.append(" ".join(self.drones_at(hub.name)) or "-")
            self.draw_box(lines)
            return

    def draw_legend(self, title: str) -> None:
        """Draw the title bar and the zone legend."""
        pygame.draw.rect(self.screen, BACKGROUND,
                         (0, 0, self.width, TOP_BAR))
        pygame.draw.rect(self.screen, BACKGROUND,
                         (0, self.height - BOTTOM_BAR,
                          self.width, BOTTOM_BAR))
        self.draw_text(f"{title}  -  {self.map.nb_drones} drones",
                       (self.width // 2, 24), self.big)
        y = self.height - 28
        x = 20
        if self.graph is None:
            items = ["dashed red ring = restricted (cost 2)",
                     "blue ring = priority", "X = blocked",
                     "xN = link capacity",
                     "wheel: zoom  drag: move  0: reset",
                     "SPACE: next  ESC: quit"]
        else:
            items = ["dashed red = restricted", "blue ring = priority",
                     "n/m = drones/capacity",
                     "red = over capacity",
                     "SPACE: play/pause  LEFT/RIGHT: step  +/-: speed  "
                     "R: restart",
                     "click drone: pin path",
                     "wheel: zoom  drag: move  0: reset  ESC: quit"]
        for label in items:
            surface = self.small.render(label, True, MUTED)
            self.screen.blit(surface, (x, y))
            x += surface.get_width() + 20

    def render(self, title: str = "MAP") -> None:
        """Draw one full frame."""
        self.screen.fill(BACKGROUND)
        for link in self.map.connections:
            self.draw_edge(link)
        focus = self.selected or self.hovered_drone()
        if focus is not None:
            self.draw_path(focus)
        for hub in self.map.hubs:
            self.draw_hub(hub)
        self.draw_drones()
        self.draw_legend(title)
        self.draw_tooltip()
        pygame.display.flip()

    def turn_title(self) -> str:
        """Return the title: turn, play state and speed, total at the end."""
        if self.turn == self.last_turn:
            return f"END - {self.last_turn} turns total"
        state = "PLAYING" if self.playing else "PAUSED"
        return (f"TURN {self.turn}/{self.last_turn}  "
                f"[{state} x{self.speed:.2g}]")

    # ------------------------------------------------------------ loops

    def show(self, title: str = "MAP") -> bool:
        """Display the map until the user continues or quits.

        Args:
            title: text shown at the top (e.g. "TURN 3").

        Returns:
            True if the user pressed SPACE/ENTER (continue),
            False if they closed the window or pressed ESC.
        """
        clock = pygame.time.Clock()
        while True:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    return False
                if event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_ESCAPE:
                        return False
                    if event.key in (pygame.K_SPACE, pygame.K_RETURN):
                        return True
                self.handle_view_event(event)
            self.render(title)
            clock.tick(30)

    def play(self) -> None:
        """Replay the simulation, animated, until the user quits."""
        clock = pygame.time.Clock()
        while True:
            dt = clock.tick(60) / 1000
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    return
                self.handle_view_event(event)
                if event.type != pygame.KEYDOWN:
                    continue
                if event.key == pygame.K_ESCAPE:
                    return
                self.handle_replay_key(event.key)
            self.update_animation(dt)
            self.render(self.turn_title())

    def close(self) -> None:
        """Close the window."""
        pygame.quit()
