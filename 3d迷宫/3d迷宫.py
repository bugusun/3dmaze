from __future__ import annotations

import heapq
import math
import os
import random
import sys
from collections import deque
from dataclasses import dataclass, field
import pygame


os.environ.setdefault("SDL_VIDEO_WINDOW_POS", "60,60")


Color = tuple[int, int, int]
Cell = tuple[int, int, int]
Voxel = tuple[int, int, int]
Edge = tuple[Cell, Cell]
RenderItem = tuple[float, str, object]


@dataclass(frozen=True)
class GameConfig:
    screen_width: int = 1280
    screen_height: int = 820
    max_screen_width: int = 1900
    max_screen_height: int = 1080
    scene_margin: int = 28
    window_margin_x: int = 100
    window_margin_y: int = 150
    auto_fit_padding: float = 0.94
    fps: int = 120
    maze_width = int(input("长"))
    maze_height = int(input("宽"))
    maze_depth = int(input("高"))
    seed: int | None = None
    cube_size: float = 1.0
    xray_cube_size: float = 0.38
    grid_spacing: float = 1.0
    camera_zoom: float = 44.0
    min_zoom: float = 24.0
    max_zoom: float = 78.0
    start_yaw: float = math.radians(-38)
    start_pitch: float = math.radians(28)
    orbit_speed: float = math.radians(92)
    mouse_orbit_speed: float = 0.008
    search_steps_per_frame: int = 5
    path_steps_per_frame: int = 2
    background_top: Color = (13, 16, 28)
    background_bottom: Color = (2, 4, 10)
    wall_color: Color = (12, 15, 25)
    wall_edge_color: Color = (46, 55, 78)
    path_color: Color = (46, 54, 76)
    path_edge_color: Color = (105, 128, 180)
    road_alpha: int = 255
    xray_line_alpha: int = 155
    xray_line_width: int = 2
    search_line_width: int = 4
    solution_line_width: int = 7
    local_line_width: int = 6
    line_outline_extra: int = 4
    line_outline_alpha: int = 220
    line_depth_segments: int = 6
    map_tile_size: int = 15
    min_map_tile_size: int = 6
    map_panel_margin: int = 18
    local_line_color: Color = (245, 250, 255)
    channel_outline_color: Color = (96, 118, 165)
    channel_outline_alpha: int = 135
    channel_outline_width: int = 1
    start_color: Color = (70, 255, 150)
    exit_color: Color = (255, 202, 65)
    player_color: Color = (255, 255, 255)
    blocked_color: Color = (255, 70, 92)
    boundary_color: Color = (96, 125, 190)
    solution_gradient_colors: tuple[Color, ...] = (
        (255, 255, 80),
        (255, 165, 40),
        (255, 45, 45),
        (255, 0, 180),
        (125, 45, 255),
        (0, 145, 255),
        (0, 230, 210),
        (90, 255, 95),
    )


CONFIG = GameConfig()


DIRECTIONS: dict[str, Cell] = {
    "right": (1, 0, 0),
    "left": (-1, 0, 0),
    "forward": (0, 1, 0),
    "back": (0, -1, 0),
    "up": (0, 0, 1),
    "down": (0, 0, -1),
}

SEARCH_GRADIENTS: dict[str, tuple[Color, ...]] = {
    "bfs": ((60, 220, 255), (0, 120, 255), (80, 70, 255)),
    "dfs": ((70, 255, 150), (0, 190, 120), (0, 95, 160)),
    "astar": ((255, 245, 70), (255, 120, 20), (255, 0, 120)),
    "dijkstra": ((255, 215, 70), (255, 110, 40), (180, 65, 255)),
}

SOLVER_NAMES = {
    "bfs": "BFS 广度优先",
    "dfs": "DFS 深度优先",
    "astar": "A* 启发式",
    "dijkstra": "Dijkstra 最短路",
}

SOLVER_KEYS = {
    pygame.K_1: "bfs",
    pygame.K_KP1: "bfs",
    pygame.K_2: "dfs",
    pygame.K_KP2: "dfs",
    pygame.K_3: "astar",
    pygame.K_KP3: "astar",
    pygame.K_4: "dijkstra",
    pygame.K_KP4: "dijkstra",
}

FACE_DEFINITIONS = (
    ((0, 1, 3, 2), (-1, 0, 0), 0.60),
    ((4, 6, 7, 5), (1, 0, 0), 0.86),
    ((0, 4, 5, 1), (0, -1, 0), 0.68),
    ((2, 3, 7, 6), (0, 1, 0), 0.96),
    ((0, 2, 6, 4), (0, 0, -1), 0.52),
    ((1, 5, 7, 3), (0, 0, 1), 1.10),
)

CUBE_EDGE_DEFINITIONS = (
    (0, 4, (0, -1, 0), (0, 0, -1)),
    (1, 5, (0, -1, 0), (0, 0, 1)),
    (2, 6, (0, 1, 0), (0, 0, -1)),
    (3, 7, (0, 1, 0), (0, 0, 1)),
    (0, 2, (-1, 0, 0), (0, 0, -1)),
    (1, 3, (-1, 0, 0), (0, 0, 1)),
    (4, 6, (1, 0, 0), (0, 0, -1)),
    (5, 7, (1, 0, 0), (0, 0, 1)),
    (0, 1, (-1, 0, 0), (0, -1, 0)),
    (2, 3, (-1, 0, 0), (0, 1, 0)),
    (4, 5, (1, 0, 0), (0, -1, 0)),
    (6, 7, (1, 0, 0), (0, 1, 0)),
)

LIGHT_DIRECTION = (0.42, 0.56, 0.72)


def add_cell(first: Cell, second: Cell) -> Cell:
    return first[0] + second[0], first[1] + second[1], first[2] + second[2]


def cell_to_voxel(cell: Cell) -> Voxel:
    return cell[0] * 2, cell[1] * 2, cell[2] * 2


def connector_voxel(first: Cell, second: Cell) -> Voxel:
    return first[0] + second[0], first[1] + second[1], first[2] + second[2]


def canonical_edge(first: Cell, second: Cell) -> Edge:
    return (first, second) if first <= second else (second, first)


def edge_voxels(path: list[Cell]) -> list[Voxel]:
    voxels: list[Voxel] = []
    for index, cell in enumerate(path):
        if index:
            voxels.append(connector_voxel(path[index - 1], cell))
        voxels.append(cell_to_voxel(cell))
    return voxels


def blend_color(start_color: Color, end_color: Color, progress: float) -> Color:
    return tuple(
        int(start_color[channel] + (end_color[channel] - start_color[channel]) * progress)
        for channel in range(3)
    )


def gradient_color(colors: tuple[Color, ...], progress: float) -> Color:
    if progress <= 0:
        return colors[0]
    if progress >= 1:
        return colors[-1]
    scaled = progress * (len(colors) - 1)
    index = int(scaled)
    local_progress = scaled - index
    return blend_color(colors[index], colors[index + 1], local_progress)


def shade_color(color: Color, factor: float) -> Color:
    return tuple(max(0, min(255, int(channel * factor))) for channel in color)


def voxel_add(voxel: Voxel, delta: Cell) -> Voxel:
    return voxel[0] + delta[0], voxel[1] + delta[1], voxel[2] + delta[2]


def cell_distance(first: Cell, second: Cell) -> int:
    return abs(first[0] - second[0]) + abs(first[1] - second[1]) + abs(first[2] - second[2])


def in_bounds(cell: Cell) -> bool:
    return (
        0 <= cell[0] < CONFIG.maze_width
        and 0 <= cell[1] < CONFIG.maze_height
        and 0 <= cell[2] < CONFIG.maze_depth
    )


def generate_maze(seed: int | None) -> dict[Cell, set[Cell]]:
    rng = random.Random(seed)
    cells = [
        (x, y, z)
        for z in range(CONFIG.maze_depth)
        for y in range(CONFIG.maze_height)
        for x in range(CONFIG.maze_width)
    ]
    graph: dict[Cell, set[Cell]] = {cell: set() for cell in cells}
    visited = {(0, 0, 0)}

    frontier: list[tuple[Cell, Cell]] = []

    def add_frontier_edges(cell: Cell):
        neighbors = [add_cell(cell, delta) for delta in DIRECTIONS.values()]
        rng.shuffle(neighbors)
        for neighbor in neighbors:
            if in_bounds(neighbor) and neighbor not in visited:
                frontier.append((cell, neighbor))

    add_frontier_edges((0, 0, 0))
    while frontier:
        edge_index = rng.randrange(len(frontier))
        current, next_cell = frontier.pop(edge_index)
        if next_cell in visited:
            continue
        graph[current].add(next_cell)
        graph[next_cell].add(current)
        visited.add(next_cell)
        add_frontier_edges(next_cell)

    return graph


@dataclass
class SearchEvent:
    cell: Cell
    parent: Cell | None
    depth: int


@dataclass
class SearchState:
    method: str = "bfs"
    events: list[SearchEvent] = field(default_factory=list)
    path: list[Cell] = field(default_factory=list)
    event_index: int = 0
    path_index: int = 0
    active: bool = False
    showing_path: bool = False
    finished: bool = False
    visited_cells: dict[Cell, Color] = field(default_factory=dict)
    visited_edges: dict[Edge, Color] = field(default_factory=dict)
    path_cells: dict[Cell, Color] = field(default_factory=dict)
    path_edges: dict[Edge, Color] = field(default_factory=dict)


@dataclass
class Camera:
    yaw: float = CONFIG.start_yaw
    pitch: float = CONFIG.start_pitch
    zoom: float = CONFIG.camera_zoom


class Maze3DApp:
    def __init__(self):
        pygame.init()
        pygame.display.set_caption("真 3D 立方体迷宫")
        self.screen_width, self.screen_height = self.calculate_screen_size()
        self.screen = pygame.display.set_mode((self.screen_width, self.screen_height))
        self.clock = pygame.time.Clock()
        self.font = pygame.font.SysFont(("Microsoft YaHei", "SimHei", "Arial"), 16)
        self.big_font = pygame.font.SysFont(("Microsoft YaHei", "SimHei", "Arial"), 28, bold=True)
        self.background = self.create_background()
        self.camera = Camera()
        self.scene_center_x = self.screen_width / 2
        self.scene_center_y = self.screen_height / 2
        self.running = True
        self.xray_enabled = False
        self.show_help = True
        self.dragging = False
        self.held_move_keys: set[int] = set()
        self.player_cell: Cell = (0, 0, 0)
        self.exit_cell: Cell = (CONFIG.maze_width - 1, CONFIG.maze_height - 1, CONFIG.maze_depth - 1)
        self.graph: dict[Cell, set[Cell]] = {}
        self.all_voxels: set[Voxel] = set()
        self.shell_voxels: set[Voxel] = set()
        self.open_voxels: set[Voxel] = set()
        self.search = SearchState()
        self.last_blocked_timer = 0.0
        self.auto_fit_pending = True
        self.regenerate()

    def calculate_screen_size(self) -> tuple[int, int]:
        footprint = max(CONFIG.maze_width, CONFIG.maze_height, CONFIG.maze_depth)
        desired_width = max(CONFIG.screen_width, 760 + footprint * 84)
        desired_height = max(CONFIG.screen_height, 560 + footprint * 54)
        max_width = CONFIG.max_screen_width
        max_height = CONFIG.max_screen_height
        try:
            display_info = pygame.display.Info()
            if display_info.current_w > 0:
                max_width = min(max_width, max(640, display_info.current_w - CONFIG.window_margin_x))
            if display_info.current_h > 0:
                max_height = min(max_height, max(520, display_info.current_h - CONFIG.window_margin_y))
        except pygame.error:
            pass
        width = max(640, min(max_width, desired_width))
        height = max(520, min(max_height, desired_height))
        return int(width), int(height)

    def create_background(self) -> pygame.Surface:
        background = pygame.Surface((self.screen_width, self.screen_height))
        for y in range(self.screen_height):
            progress = y / max(1, self.screen_height - 1)
            color = blend_color(CONFIG.background_top, CONFIG.background_bottom, progress)
            pygame.draw.line(background, color, (0, y), (self.screen_width, y))
        return background

    def regenerate(self):
        self.graph = generate_maze(CONFIG.seed)
        self.player_cell = (0, 0, 0)
        self.exit_cell = (CONFIG.maze_width - 1, CONFIG.maze_height - 1, CONFIG.maze_depth - 1)
        self.all_voxels = self.build_all_voxels()
        self.shell_voxels = self.build_shell_voxels()
        self.open_voxels = self.build_open_voxels()
        self.search = SearchState()
        self.last_blocked_timer = 0.0
        self.auto_fit_pending = True

    def build_all_voxels(self) -> set[Voxel]:
        return {
            (x, y, z)
            for z in range(CONFIG.maze_depth * 2 - 1)
            for y in range(CONFIG.maze_height * 2 - 1)
            for x in range(CONFIG.maze_width * 2 - 1)
        }

    def build_shell_voxels(self) -> set[Voxel]:
        max_x = CONFIG.maze_width * 2 - 2
        max_y = CONFIG.maze_height * 2 - 2
        max_z = CONFIG.maze_depth * 2 - 2
        return {
            voxel
            for voxel in self.all_voxels
            if voxel[0] in (0, max_x) or voxel[1] in (0, max_y) or voxel[2] in (0, max_z)
        }

    def build_open_voxels(self) -> set[Voxel]:
        voxels: set[Voxel] = set()
        for cell, neighbors in self.graph.items():
            voxels.add(cell_to_voxel(cell))
            for neighbor in neighbors:
                voxels.add(connector_voxel(cell, neighbor))
        return voxels

    def run(self):
        while self.running:
            delta_time = self.clock.tick(CONFIG.fps) / 1000
            self.handle_events()
            self.update(delta_time)
            self.draw()
        pygame.quit()

    def handle_events(self):
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.running = False
            elif event.type == pygame.KEYDOWN:
                if self.is_move_key(event.key):
                    if event.key in self.held_move_keys:
                        continue
                    self.held_move_keys.add(event.key)
                    self.handle_move_key(event.key)
                else:
                    self.handle_keydown(event.key)
            elif event.type == pygame.KEYUP:
                self.held_move_keys.discard(event.key)
            elif event.type == pygame.WINDOWFOCUSLOST:
                self.held_move_keys.clear()
            elif event.type == pygame.MOUSEBUTTONDOWN:
                if event.button == 1:
                    self.dragging = True
                elif event.button == 4:
                    self.camera.zoom = min(CONFIG.max_zoom, self.camera.zoom + 3)
                elif event.button == 5:
                    self.camera.zoom = max(CONFIG.min_zoom, self.camera.zoom - 3)
            elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
                self.dragging = False
            elif event.type == pygame.MOUSEMOTION and self.dragging:
                self.camera.yaw -= event.rel[0] * CONFIG.mouse_orbit_speed
                self.camera.pitch += event.rel[1] * CONFIG.mouse_orbit_speed
                self.camera.pitch = max(math.radians(-82), min(math.radians(82), self.camera.pitch))

    def handle_keydown(self, key: int):
        if key == pygame.K_ESCAPE:
            self.running = False
        elif key == pygame.K_r:
            self.regenerate()
        elif key == pygame.K_h:
            self.xray_enabled = not self.xray_enabled
        elif key == pygame.K_F1:
            self.show_help = not self.show_help
        elif key in SOLVER_KEYS:
            self.start_solver(SOLVER_KEYS[key])

    def update(self, delta_time: float):
        keys = pygame.key.get_pressed()
        self.update_camera(keys, delta_time)
        self.update_search_animation()
        self.last_blocked_timer = max(0.0, self.last_blocked_timer - delta_time)

    def update_camera(self, keys: pygame.key.ScancodeWrapper, delta_time: float):
        if keys[pygame.K_LEFT]:
            self.camera.yaw -= CONFIG.orbit_speed * delta_time
        if keys[pygame.K_RIGHT]:
            self.camera.yaw += CONFIG.orbit_speed * delta_time
        if keys[pygame.K_UP]:
            self.camera.pitch -= CONFIG.orbit_speed * delta_time
        if keys[pygame.K_DOWN]:
            self.camera.pitch += CONFIG.orbit_speed * delta_time
        self.camera.pitch = max(math.radians(-82), min(math.radians(82), self.camera.pitch))

    def is_move_key(self, key: int) -> bool:
        return key in (pygame.K_w, pygame.K_s, pygame.K_a, pygame.K_d, pygame.K_SPACE, pygame.K_LSHIFT, pygame.K_RSHIFT)

    def handle_move_key(self, key: int):
        move = self.requested_move_from_key(key)
        if move is None:
            return
        target = add_cell(self.player_cell, move)
        if target in self.graph[self.player_cell]:
            self.player_cell = target
        else:
            self.last_blocked_timer = 0.18

    def requested_move_from_key(self, key: int) -> Cell | None:
        if key == pygame.K_SPACE:
            return DIRECTIONS["up"]
        if key in (pygame.K_LSHIFT, pygame.K_RSHIFT):
            return DIRECTIONS["down"]
        forward, right = self.screen_axes()
        if key == pygame.K_w:
            return forward
        if key == pygame.K_s:
            return -forward[0], -forward[1], 0
        if key == pygame.K_d:
            return right
        if key == pygame.K_a:
            return -right[0], -right[1], 0
        return None

    def screen_axes(self) -> tuple[Cell, Cell]:
        candidates = ((1, 0, 0), (0, 1, 0), (-1, 0, 0), (0, -1, 0))
        player_point = self.project_cell(self.player_cell)
        def projected_delta(delta: Cell) -> tuple[float, float]:
            target = add_cell(self.player_cell, delta)
            target_point = self.project_cell(target)
            return target_point[0] - player_point[0], target_point[1] - player_point[1]

        forward = max(candidates, key=lambda delta: -projected_delta(delta)[1])
        right = max(candidates, key=lambda delta: projected_delta(delta)[0])
        if right == forward or right == (-forward[0], -forward[1], 0):
            right = forward[1], -forward[0], 0
        return forward, right

    def start_solver(self, method: str):
        events, path = self.solve(method)
        self.search = SearchState(method=method, events=events, path=path, active=True)
        pygame.display.set_caption(f"真 3D 立方体迷宫 - {SOLVER_NAMES[method]} 演示中")

    def solve(self, method: str) -> tuple[list[SearchEvent], list[Cell]]:
        if method == "dfs":
            return self.solve_dfs()
        if method == "astar":
            return self.solve_priority(use_heuristic=True)
        if method == "dijkstra":
            return self.solve_priority(use_heuristic=False)
        return self.solve_bfs()

    def solve_bfs(self) -> tuple[list[SearchEvent], list[Cell]]:
        queue: deque[Cell] = deque([self.player_cell])
        parents: dict[Cell, Cell | None] = {self.player_cell: None}
        depth = {self.player_cell: 0}
        events = [SearchEvent(self.player_cell, None, 0)]
        while queue:
            current = queue.popleft()
            if current == self.exit_cell:
                break
            for neighbor in sorted(self.graph[current]):
                if neighbor in parents:
                    continue
                parents[neighbor] = current
                depth[neighbor] = depth[current] + 1
                events.append(SearchEvent(neighbor, current, depth[neighbor]))
                queue.append(neighbor)
        return events, self.reconstruct_path(parents)

    def solve_dfs(self) -> tuple[list[SearchEvent], list[Cell]]:
        stack = [self.player_cell]
        parents: dict[Cell, Cell | None] = {self.player_cell: None}
        depth = {self.player_cell: 0}
        events = [SearchEvent(self.player_cell, None, 0)]
        while stack:
            current = stack.pop()
            if current == self.exit_cell:
                break
            neighbors = sorted(self.graph[current], reverse=True)
            for neighbor in neighbors:
                if neighbor in parents:
                    continue
                parents[neighbor] = current
                depth[neighbor] = depth[current] + 1
                events.append(SearchEvent(neighbor, current, depth[neighbor]))
                stack.append(neighbor)
        return events, self.reconstruct_path(parents)

    def solve_priority(self, use_heuristic: bool) -> tuple[list[SearchEvent], list[Cell]]:
        heap: list[tuple[int, int, Cell]] = [(0, 0, self.player_cell)]
        parents: dict[Cell, Cell | None] = {self.player_cell: None}
        costs = {self.player_cell: 0}
        events = [SearchEvent(self.player_cell, None, 0)]
        counter = 1
        closed: set[Cell] = set()
        while heap:
            _, _, current = heapq.heappop(heap)
            if current in closed:
                continue
            closed.add(current)
            if current == self.exit_cell:
                break
            for neighbor in sorted(self.graph[current]):
                new_cost = costs[current] + 1
                if new_cost >= costs.get(neighbor, 1_000_000):
                    continue
                parents[neighbor] = current
                costs[neighbor] = new_cost
                priority = new_cost + (cell_distance(neighbor, self.exit_cell) if use_heuristic else 0)
                heapq.heappush(heap, (priority, counter, neighbor))
                counter += 1
                events.append(SearchEvent(neighbor, current, new_cost))
        return events, self.reconstruct_path(parents)

    def reconstruct_path(self, parents: dict[Cell, Cell | None]) -> list[Cell]:
        if self.exit_cell not in parents:
            return []
        path: list[Cell] = []
        current: Cell | None = self.exit_cell
        while current is not None:
            path.append(current)
            current = parents[current]
        path.reverse()
        return path

    def update_search_animation(self):
        if not self.search.active:
            return
        if not self.search.showing_path:
            for _ in range(CONFIG.search_steps_per_frame):
                if self.search.event_index >= len(self.search.events):
                    self.search.showing_path = True
                    break
                event = self.search.events[self.search.event_index]
                color = self.search_color(event.depth)
                self.search.visited_cells[event.cell] = color
                if event.parent is not None:
                    self.search.visited_edges[canonical_edge(event.parent, event.cell)] = color
                self.search.event_index += 1
        else:
            path_edges = [canonical_edge(first, second) for first, second in zip(self.search.path, self.search.path[1:])]
            for _ in range(CONFIG.path_steps_per_frame):
                if self.search.path_index >= len(self.search.path):
                    self.search.active = False
                    self.search.finished = True
                    pygame.display.set_caption("真 3D 立方体迷宫 - 求解完成")
                    break
                progress = self.search.path_index / max(1, len(self.search.path) - 1)
                color = gradient_color(
                    CONFIG.solution_gradient_colors,
                    progress,
                )
                self.search.path_cells[self.search.path[self.search.path_index]] = color
                if self.search.path_index > 0:
                    self.search.path_edges[path_edges[self.search.path_index - 1]] = color
                self.search.path_index += 1

    def search_color(self, depth: int) -> Color:
        colors = SEARCH_GRADIENTS[self.search.method]
        return gradient_color(colors, (depth % 48) / 47)

    def draw(self):
        self.draw_background()
        self.update_scene_center()
        self.draw_scene()
        self.draw_slice_maps()
        pygame.display.flip()

    def draw_background(self):
        self.screen.blit(self.background, (0, 0))

    def update_scene_center(self):
        bounds = self.projected_scene_bounds()
        if bounds is None:
            self.scene_center_x = self.screen_width / 2
            self.scene_center_y = self.screen_height / 2
            return
        available_left, available_right, available_top, available_bottom = self.scene_viewport()
        available_width = max(1, available_right - available_left)
        available_height = max(1, available_bottom - available_top)
        scene_width = max(1, bounds[1] - bounds[0])
        scene_height = max(1, bounds[3] - bounds[2])
        fit_scale = min(1.0, available_width / scene_width, available_height / scene_height) * CONFIG.auto_fit_padding
        if self.auto_fit_pending and fit_scale < 0.999 and self.camera.zoom > CONFIG.min_zoom:
            self.camera.zoom = max(CONFIG.min_zoom, self.camera.zoom * fit_scale)
            bounds = self.projected_scene_bounds()
            if bounds is None:
                return
        min_x, max_x, min_y, max_y = bounds
        scene_center_x = (min_x + max_x) / 2
        scene_center_y = (min_y + max_y) / 2
        available_left, available_right, available_top, available_bottom = self.scene_viewport()
        target_center_x = (available_left + available_right) / 2
        target_center_y = (available_top + available_bottom) / 2
        self.scene_center_x += target_center_x - scene_center_x
        self.scene_center_y += target_center_y - scene_center_y
        self.auto_fit_pending = False

    def scene_viewport(self) -> tuple[float, float, float, float]:
        available_left = CONFIG.scene_margin
        available_right = self.screen_width - CONFIG.scene_margin
        available_top = CONFIG.scene_margin
        available_bottom = self.screen_height - CONFIG.scene_margin
        return available_left, available_right, available_top, available_bottom

    def projected_scene_bounds(self) -> tuple[float, float, float, float] | None:
        if not self.open_voxels:
            return None
        half = CONFIG.cube_size / 2
        min_x = float("inf")
        max_x = float("-inf")
        min_y = float("inf")
        max_y = float("-inf")
        for voxel in self.open_voxels:
            center = self.voxel_world(voxel)
            for dx in (-half, half):
                for dy in (-half, half):
                    for dz in (-half, half):
                        screen_x, screen_y, _depth = self.project((center[0] + dx, center[1] + dy, center[2] + dz))
                        min_x = min(min_x, screen_x)
                        max_x = max(max_x, screen_x)
                        min_y = min(min_y, screen_y)
                        max_y = max(max_y, screen_y)
        return min_x, max_x, min_y, max_y

    def draw_scene(self):
        items = []
        if not self.xray_enabled:
            items.extend(self.road_items())
            items.extend(self.channel_outline_items())
        else:
            items.extend(self.maze_line_items(CONFIG.path_edge_color, CONFIG.xray_line_width, CONFIG.xray_line_alpha))
        items.extend(self.search_line_items())
        items.extend(self.player_items())
        items.extend(self.marker_items())
        if self.xray_enabled:
            items.extend(self.boundary_line_items())
        self.draw_render_items(items)

    def road_items(self) -> list[RenderItem]:
        items: list[RenderItem] = []
        for voxel in self.open_voxels:
            items.extend(
                (depth, "face", (points, color))
                for depth, points, color in self.cube_faces(
                    voxel,
                    CONFIG.cube_size,
                    self.voxel_color(voxel),
                    CONFIG.road_alpha,
                    visible_neighbors=self.open_voxels,
                )
            )
        return items

    def channel_outline_items(self) -> list[RenderItem]:
        items: list[RenderItem] = []
        for voxel in self.open_voxels:
            items.extend(self.voxel_outline_items(voxel, CONFIG.cube_size))
        return items

    def voxel_outline_items(self, voxel: Voxel, size: float) -> list[RenderItem]:
        center = self.voxel_world(voxel)
        half = size / 2
        offsets = (
            (-half, -half, -half),
            (-half, -half, half),
            (-half, half, -half),
            (-half, half, half),
            (half, -half, -half),
            (half, -half, half),
            (half, half, -half),
            (half, half, half),
        )
        corners = [self.project((center[0] + dx, center[1] + dy, center[2] + dz)) for dx, dy, dz in offsets]
        items: list[RenderItem] = []
        for start, end, first_normal, second_normal in CUBE_EDGE_DEFINITIONS:
            if voxel_add(voxel, first_normal) in self.open_voxels or voxel_add(voxel, second_normal) in self.open_voxels:
                continue
            first_point = corners[start]
            second_point = corners[end]
            depth = (first_point[2] + second_point[2]) / 2
            payload = (first_point, second_point, CONFIG.channel_outline_color, CONFIG.channel_outline_width, CONFIG.channel_outline_alpha, False, False, False)
            items.append((depth, "line", payload))
        return items

    def player_items(self) -> list[RenderItem]:
        return [
            (depth, "face", (points, color))
            for depth, points, color in self.cube_faces(cell_to_voxel(self.player_cell), CONFIG.cube_size * 1.18, CONFIG.player_color, 255)
        ]

    def face_items(self, voxels: set[Voxel], size: float, color: Color, alpha: int) -> list[RenderItem]:
        items: list[RenderItem] = []
        for voxel in voxels:
            items.extend((depth, "face", (points, face_color)) for depth, points, face_color in self.cube_faces(voxel, size, color, alpha))
        return items

    def draw_render_items(self, items: list[RenderItem]):
        items.sort(key=lambda item: item[0])
        target = pygame.Surface((self.screen_width, self.screen_height), pygame.SRCALPHA)
        for _depth, kind, payload in items:
            if kind == "face":
                points, color = payload
                pygame.draw.polygon(target, color, points)
            elif kind == "line":
                first_point, second_point, color, width, alpha, draw_start, draw_end, use_outline = payload
                start = (int(first_point[0]), int(first_point[1]))
                end = (int(second_point[0]), int(second_point[1]))
                outline_width = width + CONFIG.line_outline_extra
                if use_outline:
                    pygame.draw.line(target, (255, 255, 255, min(CONFIG.line_outline_alpha, alpha)), start, end, outline_width)
                    if draw_start:
                        pygame.draw.circle(target, (255, 255, 255, min(CONFIG.line_outline_alpha, alpha)), start, max(3, outline_width // 2))
                    if draw_end:
                        pygame.draw.circle(target, (255, 255, 255, min(CONFIG.line_outline_alpha, alpha)), end, max(3, outline_width // 2))
                pygame.draw.line(target, (*color, alpha), start, end, width)
                if draw_start:
                    pygame.draw.circle(target, (*color, alpha), start, max(2, width // 2))
                if draw_end:
                    pygame.draw.circle(target, (*color, alpha), end, max(2, width // 2))
            elif kind == "marker":
                point, color, radius, alpha = payload
                center = (int(point[0]), int(point[1]))
                pygame.draw.circle(target, (*color, alpha), center, radius)
                pygame.draw.circle(target, (255, 255, 255, min(230, alpha)), center, radius, 1)
        self.screen.blit(target, (0, 0))

    def maze_line_items(self, color: Color, width: int, alpha: int) -> list[RenderItem]:
        segments = []
        for first, neighbors in self.graph.items():
            for second in neighbors:
                if first > second:
                    continue
                segments.append((first, second, color, width, alpha))
        return self.line_items(segments)

    def search_line_items(self) -> list[RenderItem]:
        segments = []
        for (first, second), color in self.search.visited_edges.items():
            segments.append((first, second, color, CONFIG.search_line_width, 205))
        for (first, second), color in self.search.path_edges.items():
            segments.append((first, second, color, CONFIG.solution_line_width, 255))
        return self.line_items(segments)

    def local_line_items(self) -> list[RenderItem]:
        segments = []
        nearby_cells = {
            cell
            for cell in self.graph
            if cell_distance(cell, self.player_cell) <= 2
        }
        for first in nearby_cells:
            for second in self.graph[first]:
                if first > second or second not in nearby_cells:
                    continue
                color = CONFIG.local_line_color if self.player_cell in (first, second) else CONFIG.path_edge_color
                alpha = 255 if self.player_cell in (first, second) else 175
                width = CONFIG.local_line_width if self.player_cell in (first, second) else max(3, CONFIG.local_line_width - 2)
                segments.append((first, second, color, width, alpha))
        return self.line_items(segments)

    def line_items(self, segments: list[tuple[Cell, Cell, Color, int, int]]) -> list[RenderItem]:
        items: list[RenderItem] = []
        for first, second, color, width, alpha in segments:
            first_world = self.voxel_world(cell_to_voxel(first))
            second_world = self.voxel_world(cell_to_voxel(second))
            first_is_corner = self.is_corner_node(first)
            second_is_corner = self.is_corner_node(second)
            for index in range(CONFIG.line_depth_segments):
                start_t = index / CONFIG.line_depth_segments
                end_t = (index + 1) / CONFIG.line_depth_segments
                first_point = self.project(self.interpolate_world(first_world, second_world, start_t))
                second_point = self.project(self.interpolate_world(first_world, second_world, end_t))
                depth = (first_point[2] + second_point[2]) / 2
                draw_start = index == 0 and first_is_corner
                draw_end = index == CONFIG.line_depth_segments - 1 and second_is_corner
                items.append((depth, "line", (first_point, second_point, color, width, alpha, draw_start, draw_end, True)))
        return items

    def is_corner_node(self, cell: Cell) -> bool:
        neighbors = self.graph.get(cell, set())
        if len(neighbors) != 2:
            return True
        first, second = tuple(neighbors)
        first_delta = (first[0] - cell[0], first[1] - cell[1], first[2] - cell[2])
        second_delta = (second[0] - cell[0], second[1] - cell[1], second[2] - cell[2])
        return first_delta != (-second_delta[0], -second_delta[1], -second_delta[2])

    def interpolate_world(self, first: tuple[float, float, float], second: tuple[float, float, float], progress: float) -> tuple[float, float, float]:
        return (
            first[0] + (second[0] - first[0]) * progress,
            first[1] + (second[1] - first[1]) * progress,
            first[2] + (second[2] - first[2]) * progress,
        )

    def marker_items(self) -> list[RenderItem]:
        markers: list[tuple[Cell, Color, int, int]] = []
        markers.extend((cell, color, 4, 185) for cell, color in self.search.visited_cells.items())
        markers.extend((cell, color, 6, 255) for cell, color in self.search.path_cells.items())
        markers.extend(
            (
                ((0, 0, 0), CONFIG.start_color, 7, 245),
                (self.exit_cell, CONFIG.exit_color, 7, 245),
            )
        )
        items: list[RenderItem] = []
        for cell, color, radius, alpha in markers:
            point = self.project_cell(cell)
            items.append((point[2], "marker", (point, color, radius, alpha)))
        return items

    def voxel_color(self, voxel: Voxel) -> Color:
        if voxel not in self.open_voxels:
            return CONFIG.wall_color
        if voxel == cell_to_voxel((0, 0, 0)):
            return CONFIG.start_color
        if voxel == cell_to_voxel(self.exit_cell):
            return CONFIG.exit_color
        if self.last_blocked_timer > 0 and voxel == cell_to_voxel(self.player_cell):
            return CONFIG.blocked_color
        return CONFIG.path_color

    def cube_faces(
        self,
        voxel: Voxel,
        size: float,
        color: Color,
        alpha: int,
        visible_neighbors: set[Voxel] | None = None,
    ) -> list[tuple[float, list[tuple[int, int]], tuple[int, int, int, int]]]:
        center = self.voxel_world(voxel)
        half = size / 2
        offsets = (
            (-half, -half, -half),
            (-half, -half, half),
            (-half, half, -half),
            (-half, half, half),
            (half, -half, -half),
            (half, -half, half),
            (half, half, -half),
            (half, half, half),
        )
        corners = [self.project((center[0] + dx, center[1] + dy, center[2] + dz)) for dx, dy, dz in offsets]
        faces = []
        for indices, normal, factor in FACE_DEFINITIONS:
            if visible_neighbors is not None and voxel_add(voxel, normal) in visible_neighbors:
                continue
            projected = [corners[index] for index in indices]
            depth = sum(point[2] for point in projected) / 4
            points = [(int(point[0]), int(point[1])) for point in projected]
            light = max(0.0, normal[0] * LIGHT_DIRECTION[0] + normal[1] * LIGHT_DIRECTION[1] + normal[2] * LIGHT_DIRECTION[2])
            shaded = shade_color(color, 0.58 + 0.44 * light + 0.20 * factor)
            faces.append((depth, points, (*shaded, alpha)))
        return faces

    def voxel_world(self, voxel: Voxel) -> tuple[float, float, float]:
        max_x = (CONFIG.maze_width - 1) * 2
        max_y = (CONFIG.maze_height - 1) * 2
        max_z = (CONFIG.maze_depth - 1) * 2
        return (
            (voxel[0] - max_x / 2) * CONFIG.grid_spacing,
            (voxel[1] - max_y / 2) * CONFIG.grid_spacing,
            (voxel[2] - max_z / 2) * CONFIG.grid_spacing,
        )

    def project_cell(self, cell: Cell) -> tuple[float, float, float]:
        return self.project(self.voxel_world(cell_to_voxel(cell)))

    def project(self, point: tuple[float, float, float]) -> tuple[float, float, float]:
        x, y, z = point
        yaw_cos = math.cos(self.camera.yaw)
        yaw_sin = math.sin(self.camera.yaw)
        rotated_x = yaw_cos * x - yaw_sin * y
        depth = yaw_sin * x + yaw_cos * y
        pitch_cos = math.cos(self.camera.pitch)
        pitch_sin = math.sin(self.camera.pitch)
        rotated_y = pitch_cos * z - pitch_sin * depth
        rotated_depth = pitch_sin * z + pitch_cos * depth
        return (
            self.scene_center_x + rotated_x * self.camera.zoom,
            self.scene_center_y - rotated_y * self.camera.zoom,
            rotated_depth,
        )

    def draw_boundary_box(self):
        self.draw_render_items(self.boundary_line_items())

    def boundary_line_items(self) -> list[RenderItem]:
        min_voxel = (0, 0, 0)
        max_voxel = (
            (CONFIG.maze_width - 1) * 2,
            (CONFIG.maze_height - 1) * 2,
            (CONFIG.maze_depth - 1) * 2,
        )
        min_world = self.voxel_world(min_voxel)
        max_world = self.voxel_world(max_voxel)
        pad = 0.72
        corners = []
        for x in (min_world[0] - pad, max_world[0] + pad):
            for y in (min_world[1] - pad, max_world[1] + pad):
                for z in (min_world[2] - pad, max_world[2] + pad):
                    projected = self.project((x, y, z))
                    corners.append(projected)
        edges = ((0, 1), (0, 2), (0, 4), (3, 1), (3, 2), (3, 7), (5, 1), (5, 4), (5, 7), (6, 2), (6, 4), (6, 7))
        color = CONFIG.boundary_color if self.xray_enabled else shade_color(CONFIG.boundary_color, 0.62)
        items: list[RenderItem] = []
        for start, end in edges:
            first_point = corners[start]
            second_point = corners[end]
            depth = (first_point[2] + second_point[2]) / 2
            items.append((depth, "line", (first_point, second_point, color, 1 if self.xray_enabled else 2, 180, True, True, False)))
        return items

    def current_map_tile_size(self) -> int:
        map_rows = CONFIG.maze_height + CONFIG.maze_depth * 2
        map_columns = max(CONFIG.maze_width, CONFIG.maze_height)
        title_pad = 22
        bottom_pad = 24
        panel_pad = 12
        gap = self.map_stack_gap()
        available_height = self.screen_height - CONFIG.map_panel_margin * 2 - title_pad - bottom_pad - panel_pad * 2 - gap * 2
        available_width = self.screen_width - CONFIG.map_panel_margin * 2 - 28
        tile_by_height = available_height // max(1, map_rows)
        tile_by_width = available_width // max(1, map_columns)
        tile = min(CONFIG.map_tile_size, tile_by_height, tile_by_width)
        if tile >= CONFIG.min_map_tile_size:
            return int(tile)
        return int(max(1, tile))

    def map_stack_gap(self) -> int:
        return max(34, min(46, self.screen_height // 20))

    def draw_slice_maps(self):
        tile = self.current_map_tile_size()
        gap = self.map_stack_gap()
        title_pad = 22
        bottom_pad = 24
        panel_pad = 12
        map_width = max(CONFIG.maze_width, CONFIG.maze_height) * tile
        xy_height = CONFIG.maze_height * tile
        xz_height = CONFIG.maze_depth * tile
        yz_height = CONFIG.maze_depth * tile
        content_height = title_pad + xy_height + gap + xz_height + gap + yz_height + bottom_pad
        panel_width = map_width + panel_pad * 2
        panel_height = content_height + panel_pad * 2
        panel_x = min(self.screen_width - panel_width - CONFIG.map_panel_margin, self.screen_width - panel_width)
        panel_x = max(CONFIG.map_panel_margin, panel_x)
        panel_y = self.screen_height // 2 - panel_height // 2
        panel_y = max(CONFIG.map_panel_margin, min(panel_y, self.screen_height - panel_height - CONFIG.map_panel_margin))
        if panel_height > self.screen_height - CONFIG.map_panel_margin * 2:
            panel_y = CONFIG.map_panel_margin
        x = panel_x + panel_pad
        y = panel_y + panel_pad + title_pad
        panel = pygame.Surface((panel_width, min(panel_height, self.screen_height - panel_y)), pygame.SRCALPHA)
        panel.fill((2, 5, 14, 150))
        self.screen.blit(panel, (panel_x, panel_y))
        self.draw_xy_map((x, y), tile)
        self.draw_xz_map((x, y + xy_height + gap), tile)
        self.draw_yz_map((x, y + xy_height + gap + xz_height + gap), tile)
        legend = self.font.render("蓝点上跳 / 橙圈下跳", True, (176, 190, 220))
        self.screen.blit(legend, (x, min(self.screen_height - 22, y + xy_height + gap + xz_height + gap + yz_height + 4)))

    def draw_xy_map(self, origin: tuple[int, int], tile: int):
        x0, y0 = origin
        z = self.player_cell[2]
        self.draw_map_title("XY 当前层", x0, y0 - 18, f"Z={z}")
        for y in range(CONFIG.maze_height):
            for x in range(CONFIG.maze_width):
                cell = (x, y, z)
                rect = pygame.Rect(x0 + x * tile, y0 + y * tile, max(1, tile - 1), max(1, tile - 1))
                pygame.draw.rect(self.screen, self.map_cell_color(cell), rect)
        self.draw_map_edges_xy(x0, y0, tile, z)
        for y in range(CONFIG.maze_height):
            for x in range(CONFIG.maze_width):
                cell = (x, y, z)
                rect = pygame.Rect(x0 + x * tile, y0 + y * tile, max(1, tile - 1), max(1, tile - 1))
                if add_cell(cell, DIRECTIONS["up"]) in self.graph[cell]:
                    pygame.draw.circle(self.screen, (120, 210, 255), rect.center, max(1, tile // 5))
                if add_cell(cell, DIRECTIONS["down"]) in self.graph[cell]:
                    pygame.draw.circle(self.screen, (255, 150, 110), rect.center, max(1, tile // 3), 1)
        self.draw_map_frame(x0, y0, CONFIG.maze_width * tile, CONFIG.maze_height * tile)

    def draw_xz_map(self, origin: tuple[int, int], tile: int):
        x0, y0 = origin
        y_layer = self.player_cell[1]
        self.draw_map_title("XZ 纵切面", x0, y0 - 18, f"Y={y_layer}")
        for z in range(CONFIG.maze_depth):
            for x in range(CONFIG.maze_width):
                cell = (x, y_layer, CONFIG.maze_depth - 1 - z)
                rect = pygame.Rect(x0 + x * tile, y0 + z * tile, max(1, tile - 1), max(1, tile - 1))
                pygame.draw.rect(self.screen, self.map_cell_color(cell), rect)
        self.draw_map_edges_xz(x0, y0, tile, y_layer)
        self.draw_map_frame(x0, y0, CONFIG.maze_width * tile, CONFIG.maze_depth * tile)

    def draw_yz_map(self, origin: tuple[int, int], tile: int):
        x0, y0 = origin
        x_layer = self.player_cell[0]
        self.draw_map_title("YZ 侧切面", x0, y0 - 18, f"X={x_layer}")
        for z in range(CONFIG.maze_depth):
            for y in range(CONFIG.maze_height):
                cell = (x_layer, y, CONFIG.maze_depth - 1 - z)
                rect = pygame.Rect(x0 + y * tile, y0 + z * tile, max(1, tile - 1), max(1, tile - 1))
                pygame.draw.rect(self.screen, self.map_cell_color(cell), rect)
        self.draw_map_edges_yz(x0, y0, tile, x_layer)
        self.draw_map_frame(x0, y0, CONFIG.maze_height * tile, CONFIG.maze_depth * tile)

    def draw_map_edges_xy(self, x0: int, y0: int, tile: int, z: int):
        for cell, neighbors in self.graph.items():
            if cell[2] != z:
                continue
            for neighbor in neighbors:
                if neighbor[2] == z and cell < neighbor:
                    self.draw_map_edge((x0 + cell[0] * tile + tile // 2, y0 + cell[1] * tile + tile // 2), (x0 + neighbor[0] * tile + tile // 2, y0 + neighbor[1] * tile + tile // 2))

    def draw_map_edges_xz(self, x0: int, y0: int, tile: int, y_layer: int):
        for cell, neighbors in self.graph.items():
            if cell[1] != y_layer:
                continue
            for neighbor in neighbors:
                if neighbor[1] == y_layer and cell < neighbor:
                    start = (x0 + cell[0] * tile + tile // 2, y0 + (CONFIG.maze_depth - 1 - cell[2]) * tile + tile // 2)
                    end = (x0 + neighbor[0] * tile + tile // 2, y0 + (CONFIG.maze_depth - 1 - neighbor[2]) * tile + tile // 2)
                    self.draw_map_edge(start, end)

    def draw_map_edges_yz(self, x0: int, y0: int, tile: int, x_layer: int):
        for cell, neighbors in self.graph.items():
            if cell[0] != x_layer:
                continue
            for neighbor in neighbors:
                if neighbor[0] == x_layer and cell < neighbor:
                    start = (x0 + cell[1] * tile + tile // 2, y0 + (CONFIG.maze_depth - 1 - cell[2]) * tile + tile // 2)
                    end = (x0 + neighbor[1] * tile + tile // 2, y0 + (CONFIG.maze_depth - 1 - neighbor[2]) * tile + tile // 2)
                    self.draw_map_edge(start, end)

    def draw_map_edge(self, start: tuple[int, int], end: tuple[int, int]):
        pygame.draw.line(self.screen, (105, 130, 185), start, end, 3)
        pygame.draw.line(self.screen, (30, 38, 58), start, end, 1)

    def map_cell_color(self, cell: Cell) -> Color:
        if cell == self.player_cell:
            return CONFIG.player_color
        if cell == (0, 0, 0):
            return CONFIG.start_color
        if cell == self.exit_cell:
            return CONFIG.exit_color
        if cell in self.search.path_cells:
            return self.search.path_cells[cell]
        if cell in self.search.visited_cells:
            return shade_color(self.search.visited_cells[cell], 0.78)
        return (25, 30, 44)

    def draw_map_title(self, title: str, x: int, y: int, suffix: str):
        text = self.font.render(f"{title}  {suffix}", True, (218, 228, 248))
        self.screen.blit(text, (x, y))

    def draw_map_frame(self, x: int, y: int, width: int, height: int):
        pygame.draw.rect(self.screen, (126, 150, 205), (x - 1, y - 1, width + 2, height + 2), 1)

    def draw_hud(self):
        panel = pygame.Surface((430, 184 if self.show_help else 96), pygame.SRCALPHA)
        panel.fill((2, 5, 14, 178))
        self.screen.blit(panel, (18, 18))
        title = "真 3D 立方体迷宫"
        self.screen.blit(self.big_font.render(title, True, (240, 245, 255)), (34, 28))
        status = f"位置 {self.player_cell} / 出口 {self.exit_cell}   H透视: {'开' if self.xray_enabled else '关'}"
        self.screen.blit(self.font.render(status, True, (196, 210, 235)), (34, 68))
        solver_text = self.solver_status_text()
        self.screen.blit(self.font.render(solver_text, True, (255, 225, 120)), (34, 92))
        if self.player_cell == self.exit_cell:
            win_text = self.big_font.render("已到达出口，按 R 重新生成", True, (90, 255, 145))
            self.screen.blit(win_text, (self.screen_width // 2 - win_text.get_width() // 2, 26))
        if self.show_help:
            lines = (
                "W/S/A/D 单步移动，Space 上移，Shift 下移",
                "方向键或鼠标拖动旋转视角，滚轮缩放",
                "H 透视：隐藏体块，只显示三维连线通道",
                "右侧小地图显示 XY / XZ / YZ 当前切片和上下跳点",
                "数字键：1 BFS  2 DFS  3 A*  4 Dijkstra，R 重开，F1 隐藏说明",
            )
            for index, line in enumerate(lines):
                self.screen.blit(self.font.render(line, True, (212, 224, 245)), (34, 122 + index * 21))

    def solver_status_text(self) -> str:
        if self.search.active and not self.search.showing_path:
            return f"{SOLVER_NAMES[self.search.method]} 搜索中：{self.search.event_index}/{len(self.search.events)}"
        if self.search.active and self.search.showing_path:
            return f"{SOLVER_NAMES[self.search.method]} 回放路径：{self.search.path_index}/{max(1, len(self.search.path))}"
        if self.search.finished:
            return f"{SOLVER_NAMES[self.search.method]} 已完成，彩色路径为求解结果"
        return "按 1/2/3/4 开始求解演示"


def validate_path(graph: dict[Cell, set[Cell]], path: list[Cell], start: Cell, end: Cell) -> bool:
    if not path or path[0] != start or path[-1] != end:
        return False
    return all(second in graph[first] for first, second in zip(path, path[1:]))


def self_test() -> int:
    graph = generate_maze(CONFIG.seed)
    start = (0, 0, 0)
    end = (CONFIG.maze_width - 1, CONFIG.maze_height - 1, CONFIG.maze_depth - 1)
    expected_cells = CONFIG.maze_width * CONFIG.maze_height * CONFIG.maze_depth
    visited = {start}
    queue: deque[Cell] = deque([start])
    while queue:
        current = queue.popleft()
        for neighbor in graph[current]:
            if neighbor not in visited:
                visited.add(neighbor)
                queue.append(neighbor)
    if len(graph) != expected_cells or len(visited) != expected_cells:
        print("self-test failed: generated maze is not fully connected")
        return 1

    app_like = object.__new__(Maze3DApp)
    app_like.graph = graph
    app_like.player_cell = start
    app_like.exit_cell = end
    for method in SOLVER_NAMES:
        _events, path = Maze3DApp.solve(app_like, method)
        if not validate_path(graph, path, start, end):
            print(f"self-test failed: invalid {method} path")
            return 1
    print(f"self-test passed: {expected_cells} cells, {len(edge_voxels(path))} path voxels")
    return 0


def main():
    if "--self-test" in sys.argv:
        raise SystemExit(self_test())
    Maze3DApp().run()


if __name__ == "__main__":
    main()
