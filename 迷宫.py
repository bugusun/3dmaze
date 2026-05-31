import heapq
import os
import random
import sys
from collections import deque
from dataclasses import dataclass

import pygame


os.environ.setdefault("SDL_VIDEO_WINDOW_POS", "20,0")
pygame.init()


@dataclass(frozen=True)
class MazeConfig:
    maze_width: int = 750
    maze_height: int = 350
    cell_size: int = 1
    wall_size: int = 1
    fps: int = 60000
    generation_steps_per_frame: int = 1
    solution_steps_per_frame: int = 1
    window_padding_x: int = 100
    window_padding_y: int = 0
    maze_margin_left: int = 4
    maze_margin_top: int = 4
    maze_margin_right: int = 4
    maze_margin_bottom: int = 28
    solution_gradient_colors: tuple[tuple[int, int, int], ...] = (
        (255, 255, 80),
        (255, 165, 40),
        (255, 45, 45),
        (255, 0, 180),
        (125, 45, 255),
        (0, 145, 255),
        (0, 230, 210),
        (90, 255, 95),
    )


CONFIG = MazeConfig()

MAZE_WIDTH, MAZE_HEIGHT = CONFIG.maze_width, CONFIG.maze_height
CELL_SIZE = CONFIG.cell_size
WALL = CONFIG.wall_size
CELL_STEP = CELL_SIZE + WALL
MAZE_PIXEL_WIDTH = (MAZE_WIDTH - 1) * CELL_STEP + CELL_SIZE
MAZE_PIXEL_HEIGHT = (MAZE_HEIGHT - 1) * CELL_STEP + CELL_SIZE
MAZE_LEFT = CONFIG.maze_margin_left
MAZE_TOP = CONFIG.maze_margin_top
MAZE_RIGHT = MAZE_LEFT + MAZE_PIXEL_WIDTH
MAZE_BOTTOM = MAZE_TOP + MAZE_PIXEL_HEIGHT
WIDTH = MAZE_PIXEL_WIDTH + CONFIG.maze_margin_left + CONFIG.maze_margin_right + CONFIG.window_padding_x
HEIGHT = MAZE_PIXEL_HEIGHT + CONFIG.maze_margin_top + CONFIG.maze_margin_bottom + CONFIG.window_padding_y

WHITE = (255, 255, 255)
BLACK = (0, 0, 0)
GRAY = (128, 128, 128)

DIRECTIONS = {
    1: (0, -1),
    2: (-1, 0),
    3: (0, 1),
    4: (1, 0),
}
DIRECTIONS_ITEMS = tuple(DIRECTIONS.items())
DIRECTION_BY_DELTA = {delta: direction for direction, delta in DIRECTIONS_ITEMS}

START = (1, 1)
END = (MAZE_WIDTH, MAZE_HEIGHT)

SOLVER_NAMES = {
    "bfs": "BFS ????",
    "dfs": "DFS ????",
    "astar": "A* ???",
    "dijkstra": "Dijkstra ???",
    "bidirectional": "?? BFS",
}

SEARCH_GRADIENTS = {
    "bfs": (
        (60, 220, 255),
        (0, 120, 255),
        (80, 70, 255),
    ),
    "dfs": (
        (70, 255, 150),
        (0, 190, 120),
        (0, 95, 160),
    ),
    "astar": (
        (255, 245, 70),
        (255, 120, 20),
        (255, 0, 120),
    ),
    "dijkstra": (
        (255, 215, 70),
        (255, 110, 40),
        (180, 65, 255),
    ),
    "bidirectional_start": (
        (0, 255, 210),
        (0, 135, 255),
        (70, 55, 255),
    ),
    "bidirectional_end": (
        (255, 245, 80),
        (255, 90, 55),
        (255, 0, 180),
    ),
}

BACKTRACK_COLOR = (65, 65, 95)
SEARCH_COLOR_PERIOD = 140


def passage_rect(x, y, direction):
    pos_x = MAZE_LEFT + (x - 1) * CELL_STEP
    pos_y = MAZE_TOP + (y - 1) * CELL_STEP

    if direction == 1:
        return pygame.Rect(pos_x, pos_y, CELL_SIZE, CELL_SIZE + WALL)
    if direction == 2:
        return pygame.Rect(pos_x, pos_y, CELL_SIZE + WALL, CELL_SIZE)
    if direction == 3:
        return pygame.Rect(pos_x, pos_y - WALL, CELL_SIZE, CELL_SIZE + WALL)
    if direction == 4:
        return pygame.Rect(pos_x - WALL, pos_y, CELL_SIZE + WALL, CELL_SIZE)
    raise ValueError(f"????: {direction}")


def cell_rect(x, y):
    return pygame.Rect(
        MAZE_LEFT + (x - 1) * CELL_STEP,
        MAZE_TOP + (y - 1) * CELL_STEP,
        CELL_SIZE,
        CELL_SIZE,
    )


CELL_RECTS = tuple(
    tuple(cell_rect(x, y) for x in range(1, MAZE_WIDTH + 1))
    for y in range(1, MAZE_HEIGHT + 1)
)
PASSAGE_RECTS = {
    direction: tuple(
        tuple(passage_rect(x, y, direction) for x in range(1, MAZE_WIDTH + 1))
        for y in range(1, MAZE_HEIGHT + 1)
    )
    for direction in DIRECTIONS
}


def blend_color(start_color, end_color, progress):
    clamped_progress = max(0, min(1, progress))
    return tuple(
        round(start_color[channel] + (end_color[channel] - start_color[channel]) * clamped_progress)
        for channel in range(3)
    )


def gradient_color(colors, progress):
    if len(colors) == 1:
        return colors[0]

    clamped_progress = max(0, min(1, progress))
    scaled_progress = clamped_progress * (len(colors) - 1)
    color_index = min(int(scaled_progress), len(colors) - 2)
    local_progress = scaled_progress - color_index
    return blend_color(colors[color_index], colors[color_index + 1], local_progress)


SEARCH_COLOR_TABLES = {
    name: tuple(
        gradient_color(colors, depth / (SEARCH_COLOR_PERIOD - 1))
        for depth in range(SEARCH_COLOR_PERIOD)
    )
    for name, colors in SEARCH_GRADIENTS.items()
}


def edge_key(first, second):
    return (first, second) if first < second else (second, first)


def reconstruct_path(parents, end):
    if end not in parents:
        return []

    path = []
    cell = end
    while cell is not None:
        path.append(cell)
        cell = parents[cell]
    path.reverse()
    return path


def reconstruct_bidirectional_path(parents_from_start, parents_from_end, meeting):
    path_from_start = []
    cell = meeting
    while cell is not None:
        path_from_start.append(cell)
        cell = parents_from_start[cell]
    path_from_start.reverse()

    path_to_end = []
    cell = parents_from_end[meeting]
    while cell is not None:
        path_to_end.append(cell)
        cell = parents_from_end[cell]

    return path_from_start + path_to_end


class MazeApp:
    def __init__(self):
        self.screen = pygame.display.set_mode((WIDTH, HEIGHT))
        self.clock = pygame.time.Clock()
        self.running = True
        self.reset()

    def reset(self):
        pygame.display.set_caption(self.ready_caption("?????"))
        self.screen.fill(WHITE)
        pygame.display.flip()

        self.grid = [[0 for _ in range(MAZE_WIDTH)] for _ in range(MAZE_HEIGHT)]
        self.grid[0][0] = 1
        self.current = START
        self.trace = []
        self.connections = {START: set()}
        self.ordered_connections = None
        self.dirty_rects = []

        self.generating = True
        self.generated = False
        self.solve_after_generation = False
        self.pending_solver = "bfs"
        self.solving = False
        self.solved = False
        self.solver_method = "bfs"
        self.search_iterator = None
        self.solve_phase = "idle"
        self.solution_path = []
        self.solution_index = 0
        self.cleanup_queue = []
        self.cleanup_index = 0
        self.cleanup_steps_per_path_step = 1
        self.search_step_count = 0

    def run(self):
        while self.running:
            self.handle_events()
            if not self.running:
                break

            if self.generating:
                for _ in range(CONFIG.generation_steps_per_frame):
                    if not self.step_generation():
                        break
            elif self.solving:
                for _ in range(CONFIG.solution_steps_per_frame):
                    if not self.step_solver_animation():
                        break

            self.flush_display()
            self.clock.tick(CONFIG.fps)

    def handle_events(self):
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.running = False
            elif event.type == pygame.KEYDOWN:
                if event.key in (pygame.K_ESCAPE, pygame.K_q):
                    self.running = False
                elif event.key == pygame.K_r:
                    self.reset()
                elif event.key in (pygame.K_s, pygame.K_b, pygame.K_1):
                    self.request_solver("bfs")
                elif event.key in (pygame.K_d, pygame.K_2):
                    self.request_solver("dfs")
                elif event.key in (pygame.K_a, pygame.K_3):
                    self.request_solver("astar")
                elif event.key in (pygame.K_4, pygame.K_i):
                    self.request_solver("dijkstra")
                elif event.key in (pygame.K_5, pygame.K_w):
                    self.request_solver("bidirectional")

    def request_solver(self, method):
        if self.generated:
            self.start_solver(method)
            return

        self.pending_solver = method
        self.solve_after_generation = True
        pygame.display.set_caption(self.ready_caption(f"????? - ??????? {SOLVER_NAMES[method]}"))

    def step_generation(self):
        neighbors = self.unvisited_neighbors()
        if neighbors:
            direction, next_cell = random.choice(neighbors)
            self.connect(self.current, next_cell)
            self.current = next_cell
            self.grid[next_cell[1] - 1][next_cell[0] - 1] = 1
            self.trace.append(direction)
            self.draw_passage(next_cell, GRAY, direction)
            return True

        self.grid[self.current[1] - 1][self.current[0] - 1] = 2
        if self.trace:
            direction = self.trace.pop()
            self.draw_passage(self.current, BLACK, direction)
            dx, dy = DIRECTIONS[direction]
            self.current = (self.current[0] - dx, self.current[1] - dy)
            return True

        self.draw_cell(self.current, BLACK)
        self.generating = False
        self.generated = True
        pygame.display.set_caption(self.ready_caption("??????"))
        if self.solve_after_generation:
            self.start_solver(self.pending_solver)
        return False

    def start_solver(self, method="bfs"):
        if not self.generated:
            return

        self.redraw_maze()
        self.ordered_connections = {
            cell: tuple(sorted(neighbors, key=lambda item: (item[1], item[0])))
            for cell, neighbors in self.connections.items()
        }
        self.solver_method = method
        self.search_iterator = self.create_search_iterator(method)
        self.solve_phase = "search"
        self.solution_path = []
        self.solution_index = 0
        self.cleanup_queue = []
        self.cleanup_index = 0
        self.cleanup_steps_per_path_step = 1
        self.search_step_count = 0
        self.solving = True
        self.solved = False
        pygame.display.set_caption(
            f"{SOLVER_NAMES[method]} ??? - 1/B BFS  2/D DFS  3/A A*  4/I Dijkstra  5/W ??  R ??"
        )

    def step_solver_animation(self):
        if self.solve_phase == "search":
            return self.step_search_animation()
        if self.solve_phase == "path":
            return self.step_path_animation()
        return False

    def step_search_animation(self):
        try:
            event = next(self.search_iterator)
        except StopIteration as finished:
            self.solution_path = finished.value or []
            if not self.solution_path:
                self.solving = False
                self.solve_phase = "idle"
                pygame.display.set_caption("?????? - ? R ????")
                return False

            self.prepare_path_cleanup()
            self.solution_index = 0
            self.solve_phase = "path"
            pygame.display.set_caption(f"{SOLVER_NAMES[self.solver_method]} ????? - ????????????????")
            return True

        self.draw_search_event(event)
        self.search_step_count += 1
        return True

    def step_path_animation(self):
        self.clear_search_colors_step()

        if self.solution_index >= len(self.solution_path):
            if self.cleanup_index < len(self.cleanup_queue):
                return True

            self.solving = False
            self.solved = True
            self.solve_phase = "idle"
            pygame.display.set_caption(
                f"{SOLVER_NAMES[self.solver_method]} ???? - ?? 1/2/3/4/5 ????R ????"
            )
            return False

        cell = self.solution_path[self.solution_index]
        color = self.solution_color(self.solution_index)
        if self.solution_index == 0:
            self.draw_cell(cell, color)
        else:
            previous = self.solution_path[self.solution_index - 1]
            direction = self.direction_between(previous, cell)
            self.draw_passage(cell, color, direction)

        self.solution_index += 1
        return True

    def create_search_iterator(self, method):
        if method == "dfs":
            return self.dfs_search_events(START, END)
        if method == "astar":
            return self.astar_search_events(START, END)
        if method == "dijkstra":
            return self.dijkstra_search_events(START, END)
        if method == "bidirectional":
            return self.bidirectional_search_events(START, END)
        return self.bfs_search_events(START, END)

    def bfs_search_events(self, start, end):
        parents = {start: None}
        depths = {start: 0}
        queue = deque([start])
        yield ("visit", start, None, 0)

        while queue:
            cell = queue.popleft()
            if cell == end:
                return reconstruct_path(parents, end)
            for neighbor in self.ordered_neighbors(cell):
                if neighbor not in parents:
                    parents[neighbor] = cell
                    depths[neighbor] = depths[cell] + 1
                    queue.append(neighbor)
                    yield ("visit", neighbor, cell, depths[neighbor])

        return []

    def dfs_search_events(self, start, end):
        parents = {start: None}
        depths = {start: 0}
        stack = [(start, iter(self.ordered_neighbors(start)))]
        yield ("visit", start, None, 0)

        while stack:
            cell, neighbors = stack[-1]
            if cell == end:
                return reconstruct_path(parents, end)

            for neighbor in neighbors:
                if neighbor not in parents:
                    parents[neighbor] = cell
                    depths[neighbor] = depths[cell] + 1
                    stack.append((neighbor, iter(self.ordered_neighbors(neighbor))))
                    yield ("visit", neighbor, cell, depths[neighbor])
                    break
            else:
                stack.pop()
                if stack:
                    parent = stack[-1][0]
                    yield ("backtrack", cell, parent, depths[cell])

        return []

    def astar_search_events(self, start, end):
        parents = {start: None}
        distances = {start: 0}
        heap = [(self.manhattan(start, end), 0, start)]
        queued = 1
        visited = set()
        yield ("visit", start, None, 0)

        while heap:
            _, _, cell = heapq.heappop(heap)
            if cell in visited:
                continue
            visited.add(cell)
            if cell == end:
                return reconstruct_path(parents, end)

            for neighbor in self.ordered_neighbors(cell):
                new_distance = distances[cell] + 1
                if new_distance < distances.get(neighbor, sys.maxsize):
                    parents[neighbor] = cell
                    distances[neighbor] = new_distance
                    priority = new_distance + self.manhattan(neighbor, end)
                    heapq.heappush(heap, (priority, queued, neighbor))
                    queued += 1
                    yield ("visit", neighbor, cell, new_distance)

        return []

    def dijkstra_search_events(self, start, end):
        parents = {start: None}
        distances = {start: 0}
        heap = [(0, 0, start)]
        queued = 1
        visited = set()
        yield ("visit", start, None, 0)

        while heap:
            distance, _, cell = heapq.heappop(heap)
            if cell in visited:
                continue
            visited.add(cell)
            if cell == end:
                return reconstruct_path(parents, end)

            for neighbor in self.ordered_neighbors(cell):
                new_distance = distance + 1
                if new_distance < distances.get(neighbor, sys.maxsize):
                    parents[neighbor] = cell
                    distances[neighbor] = new_distance
                    heapq.heappush(heap, (new_distance, queued, neighbor))
                    queued += 1
                    yield ("visit", neighbor, cell, new_distance)

        return []

    def bidirectional_search_events(self, start, end):
        parents_from_start = {start: None}
        parents_from_end = {end: None}
        depths_from_start = {start: 0}
        depths_from_end = {end: 0}
        queue_from_start = deque([start])
        queue_from_end = deque([end])
        yield ("visit_start", start, None, 0)
        yield ("visit_end", end, None, 0)

        while queue_from_start and queue_from_end:
            for _ in range(len(queue_from_start)):
                cell = queue_from_start.popleft()
                for neighbor in self.ordered_neighbors(cell):
                    if neighbor in parents_from_start:
                        continue

                    parents_from_start[neighbor] = cell
                    depths_from_start[neighbor] = depths_from_start[cell] + 1
                    queue_from_start.append(neighbor)
                    yield ("visit_start", neighbor, cell, depths_from_start[neighbor])
                    if neighbor in parents_from_end:
                        return reconstruct_bidirectional_path(parents_from_start, parents_from_end, neighbor)

            for _ in range(len(queue_from_end)):
                cell = queue_from_end.popleft()
                for neighbor in self.ordered_neighbors(cell):
                    if neighbor in parents_from_end:
                        continue

                    parents_from_end[neighbor] = cell
                    depths_from_end[neighbor] = depths_from_end[cell] + 1
                    queue_from_end.append(neighbor)
                    yield ("visit_end", neighbor, cell, depths_from_end[neighbor])
                    if neighbor in parents_from_start:
                        return reconstruct_bidirectional_path(parents_from_start, parents_from_end, neighbor)

        return []

    def draw_search_event(self, event):
        event_type, cell, previous, depth = event
        if event_type == "backtrack":
            color = BACKTRACK_COLOR
        else:
            color = self.search_color(depth, event_type)

        if previous is None:
            self.draw_cell(cell, color)
            return

        direction = self.direction_between(previous, cell)
        self.draw_passage(cell, color, direction)

    def search_color(self, depth, event_type="visit"):
        if self.solver_method == "bidirectional" and event_type == "visit_start":
            return SEARCH_COLOR_TABLES["bidirectional_start"][depth % SEARCH_COLOR_PERIOD]
        if self.solver_method == "bidirectional" and event_type == "visit_end":
            return SEARCH_COLOR_TABLES["bidirectional_end"][depth % SEARCH_COLOR_PERIOD]
        return SEARCH_COLOR_TABLES[self.solver_method][depth % SEARCH_COLOR_PERIOD]

    def solution_color(self, path_index):
        if len(self.solution_path) <= 1:
            return CONFIG.solution_gradient_colors[-1]

        progress = path_index / (len(self.solution_path) - 1)
        return gradient_color(CONFIG.solution_gradient_colors, progress)

    def prepare_path_cleanup(self):
        path_cells = set(self.solution_path)
        path_edges = {
            edge_key(first, second)
            for first, second in zip(self.solution_path, self.solution_path[1:])
        }

        self.cleanup_queue = []
        for y in range(1, MAZE_HEIGHT + 1):
            for x in range(1, MAZE_WIDTH + 1):
                cell = (x, y)
                if cell not in path_cells:
                    self.cleanup_queue.append(("cell", cell, None))

        drawn_edges = set()
        for cell, neighbors in self.connections.items():
            for neighbor in neighbors:
                edge = edge_key(cell, neighbor)
                if edge in drawn_edges or edge in path_edges:
                    continue
                drawn_edges.add(edge)
                if cell in path_cells:
                    direction = self.direction_between(cell, neighbor)
                    self.cleanup_queue.append(("passage", neighbor, direction))
                elif neighbor in path_cells:
                    direction = self.direction_between(neighbor, cell)
                    self.cleanup_queue.append(("passage", cell, direction))
                else:
                    direction = self.direction_between(cell, neighbor)
                    self.cleanup_queue.append(("passage", neighbor, direction))

        self.cleanup_index = 0
        path_length = max(1, len(self.solution_path))
        self.cleanup_steps_per_path_step = max(1, (len(self.cleanup_queue) + path_length - 1) // path_length)

    def clear_search_colors_step(self):
        for _ in range(self.cleanup_steps_per_path_step):
            if self.cleanup_index >= len(self.cleanup_queue):
                return

            item_type, cell, direction = self.cleanup_queue[self.cleanup_index]
            self.cleanup_index += 1
            if item_type == "cell":
                self.draw_cell(cell, BLACK)
            else:
                self.draw_passage(cell, BLACK, direction)

    def unvisited_neighbors(self):
        x, y = self.current
        neighbors = []
        grid = self.grid
        for direction, (dx, dy) in DIRECTIONS_ITEMS:
            next_x = x + dx
            next_y = y + dy
            if 1 <= next_x <= MAZE_WIDTH and 1 <= next_y <= MAZE_HEIGHT and grid[next_y - 1][next_x - 1] == 0:
                neighbors.append((direction, (next_x, next_y)))
        return neighbors

    def ordered_neighbors(self, cell):
        if self.ordered_connections is not None:
            return self.ordered_connections.get(cell, ())
        return sorted(self.connections.get(cell, ()), key=lambda item: (item[1], item[0]))

    def find_path(self, start, end):
        parents = {start: None}
        queue = deque([start])

        while queue:
            cell = queue.popleft()
            if cell == end:
                break
            for neighbor in self.ordered_neighbors(cell):
                if neighbor not in parents:
                    parents[neighbor] = cell
                    queue.append(neighbor)

        return reconstruct_path(parents, end)

    def connect(self, first, second):
        self.connections.setdefault(first, set()).add(second)
        self.connections.setdefault(second, set()).add(first)
        self.ordered_connections = None

    def redraw_maze(self):
        self.screen.fill(WHITE)
        fill = self.screen.fill
        for y in range(1, MAZE_HEIGHT + 1):
            cell_row = CELL_RECTS[y - 1]
            for x in range(1, MAZE_WIDTH + 1):
                fill(BLACK, cell_row[x - 1])

        drawn_edges = set()
        for cell, neighbors in self.connections.items():
            for neighbor in neighbors:
                edge = edge_key(cell, neighbor)
                if edge in drawn_edges:
                    continue
                drawn_edges.add(edge)
                direction = self.direction_between(cell, neighbor)
                fill(BLACK, PASSAGE_RECTS[direction][neighbor[1] - 1][neighbor[0] - 1])
        self.dirty_rects.clear()
        pygame.display.flip()

    def draw_passage(self, cell, color, direction):
        rect = PASSAGE_RECTS[direction][cell[1] - 1][cell[0] - 1]
        self.screen.fill(color, rect)
        self.dirty_rects.append(rect)

    def draw_cell(self, cell, color):
        rect = CELL_RECTS[cell[1] - 1][cell[0] - 1]
        self.screen.fill(color, rect)
        self.dirty_rects.append(rect)

    def flush_display(self):
        if self.dirty_rects:
            pygame.display.update(self.dirty_rects)
            self.dirty_rects.clear()

    @staticmethod
    def ready_caption(prefix):
        return f"{prefix} - 1/B BFS  2/D DFS  3/A A*  4/I Dijkstra  5/W ??  R ??  Esc ??"

    @staticmethod
    def inside(x, y):
        return 1 <= x <= MAZE_WIDTH and 1 <= y <= MAZE_HEIGHT

    @staticmethod
    def manhattan(first, second):
        return abs(first[0] - second[0]) + abs(first[1] - second[1])

    @staticmethod
    def direction_between(first, second):
        delta = (second[0] - first[0], second[1] - first[1])
        try:
            return DIRECTION_BY_DELTA[delta]
        except KeyError as error:
            raise ValueError(f"??????: {first} -> {second}") from error


def main():
    app = MazeApp()
    try:
        app.run()
    finally:
        pygame.quit()
    sys.exit()


if __name__ == "__main__":
    main()
