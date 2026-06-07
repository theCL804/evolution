import math
import numpy as np
from scipy.spatial import cKDTree
import config

# Grid cell size for food spatial hash — set ~= max vision radius for best density
_CELL = 100

# Precomputed cell offsets — rebuilt when _CELL or VISION_SCALE changes
def _make_offsets(vision_scale, cell):
    r = math.ceil(vision_scale / cell)
    return tuple((dx, dy) for dx in range(-r, r + 1) for dy in range(-r, r + 1))

_OFFSETS = _make_offsets(config.VISION_SCALE, _CELL)


class World:
    def __init__(self):
        self._food = {}          # food_id -> [x, y]
        self._next_id = 0
        self._eaten_ids = set()
        # spatial hash: (cell_x, cell_y) -> set of food_ids in that cell
        self._grid: dict[tuple, set] = {}

    # ---- public accessors ----

    @property
    def food(self):
        return self._food.values()   # dict view — safe for iteration between steps

    @property
    def food_count(self):
        return len(self._food)

    # ---- food management ----

    def _cell_of(self, x, y):
        return (int(x / _CELL), int(y / _CELL))

    def spawn_food(self):
        n = min(config.FOOD_SPAWN_RATE, config.FOOD_MAX - len(self._food))
        if n <= 0:
            return
        xs = np.random.uniform(0, config.WORLD_WIDTH, n)
        ys = np.random.uniform(0, config.WORLD_HEIGHT, n)
        start_id = self._next_id
        grid = self._grid
        for i, (x, y) in enumerate(zip(xs, ys)):
            fid = start_id + i
            pos = [x, y]
            self._food[fid] = pos
            cell = self._cell_of(x, y)
            s = grid.get(cell)
            if s is None:
                grid[cell] = {fid}
            else:
                s.add(fid)
        self._next_id += n

    def nearest_food(self, pos, radius):
        """Return (food_id, [x,y]) for nearest food within radius, or (None, None)."""
        px, py = pos[0], pos[1]
        cx = int(px / _CELL)
        cy = int(py / _CELL)
        r2 = radius * radius
        eaten = self._eaten_ids
        food = self._food
        grid = self._grid
        best_fid = None
        best_d2 = r2 + 1.0

        for dx, dy in _OFFSETS:
            cell_set = grid.get((cx + dx, cy + dy))
            if cell_set is None:
                continue
            for fid in cell_set:
                if fid in eaten:
                    continue
                fp = food[fid]
                ddx = fp[0] - px; ddy = fp[1] - py
                d2 = ddx * ddx + ddy * ddy
                if d2 < best_d2:
                    best_d2 = d2
                    best_fid = fid

        if best_fid is None:
            return None, None
        return best_fid, food[best_fid]

    def is_food_valid(self, food_id):
        return food_id in self._food and food_id not in self._eaten_ids

    def mark_eaten(self, food_id):
        self._eaten_ids.add(food_id)

    def flush_eaten(self):
        """Remove all eaten food from grid + dict."""
        grid = self._grid
        food = self._food
        for fid in self._eaten_ids:
            pos = food.pop(fid, None)
            if pos is not None:
                cell = self._cell_of(pos[0], pos[1])
                s = grid.get(cell)
                if s:
                    s.discard(fid)
        self._eaten_ids.clear()

    # ---- creature tree (rebuilt each tick in simulation) ----

    def build_creature_tree(self, creatures):
        if not creatures:
            return None
        return cKDTree([[c.pos[0], c.pos[1]] for c in creatures])
