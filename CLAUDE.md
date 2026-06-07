# CLAUDE.md — Evolutionary Simulation Project

## What this project is

An agent-based evolutionary simulation in Python. Creatures with simple heritable traits (speed, size, aggression, vision range) wander a continuous 2D space, compete for food, fight, reproduce, and die. Natural selection emerges from the tradeoffs baked into the trait system. Stats are logged to SQLite and visualized with matplotlib charts alongside a live pygame render.

## Project structure

```
evo-sim/
├── CLAUDE.md
├── main.py               # entry point, arg parsing, mode selection
├── simulation.py         # main tick loop, generation tracking
├── creature.py           # Creature class, genome, energy, reproduction logic
├── world.py              # food spawning, spatial grid, world bounds
├── renderer.py           # pygame 2D visual window
├── grapher.py            # matplotlib live charts
├── database.py           # SQLite read/write, schema, buffered writes
├── config.py             # all tunable parameters in one place
└── data/                 # SQLite DB files live here
    └── .gitkeep
```

## Running the sim

```bash
# Visual mode (pygame + charts)
python main.py

# Headless mode (fast, no rendering, logs to DB)
python main.py --headless

# Speed multiplier in visual mode (e.g. 5x)
python main.py --speed 5

# Start from a specific DB run
python main.py --resume <run_id>
```

## Config (config.py)

All tunable knobs live in `config.py`. Never hardcode magic numbers elsewhere — always reference config. Key params:

```python
WORLD_WIDTH = 1200
WORLD_HEIGHT = 800
INITIAL_POPULATION = 200
FOOD_SPAWN_RATE = 5          # food dots per tick
FOOD_MAX = 300               # cap on simultaneous food dots
MUTATION_RATE = 0.05         # std dev of gaussian mutation per trait
ENERGY_PASSIVE_DRAIN = 0.1   # energy lost per tick just existing
REPRODUCE_ENERGY_THRESHOLD = 100
FIGHT_RANGE = 15.0
VISION_SCALE = 50.0          # vision trait multiplied by this for actual px radius
DB_FLUSH_INTERVAL = 10       # generations between DB writes (visual mode)
DB_FLUSH_INTERVAL_HEADLESS = 50
```

## Creature genome

Each creature has a genome dict of floats, all normalized to [0, 1] at birth and mutated with gaussian noise (clamped). Traits have explicit tradeoffs — this is intentional and important:

| Trait | Effect | Cost |
|---|---|---|
| `speed` | Move distance per tick | Energy per tick scales with speed² |
| `size` | Win probability in fights | Passive energy drain scales with size |
| `aggression` | Probability of seeking combat vs food | High aggression + low size = bad EV |
| `vision` | Radius to detect food/enemies | Small energy cost per tick |

## Spatial indexing

Use `scipy.spatial.cKDTree` for neighbor queries. Rebuild the tree each tick from current creature positions. Never do O(n²) brute-force checks. Query pattern:

```python
tree = cKDTree(positions)
neighbors = tree.query_ball_point(creature.pos, radius=creature.vision_radius)
```

## Database schema

Three tables. Always write via the buffered interface in `database.py`, never raw SQL from simulation code.

- `runs` — one row per sim run, stores `run_id`, `started_at`, `config` (JSON blob of full config dict)
- `generation_snapshots` — per-generation population stats (mean traits, population count, food count)
- `creatures` — individual creature records (born/died generation, trait values, kills, food eaten)

Creature-level logging is optional and off by default (can blow up DB size fast). Toggle with `LOG_INDIVIDUAL_CREATURES = False` in config.

## Rendering

`renderer.py` owns pygame. `grapher.py` owns matplotlib. They are separate modules and do not import each other. `simulation.py` calls both.

In headless mode, neither is imported. Gate with:

```python
if not config.HEADLESS:
    from renderer import Renderer
    from grapher import Grapher
```

Charts to display:
- Mean trait values over generations (4 lines, one per trait)
- Population size over time
- Trait distribution histograms (current generation snapshot)
- Size vs aggression scatter, colored by age

## Key design principles

- **Tradeoffs over maximums** — if a trait can just be maxed with no downside, selection pressure collapses. Every trait costs something.
- **Scarcity drives selection** — food competition is the primary selection mechanism. Don't remove it.
- **Config is king** — interesting behavior comes from tweaking params, not rewriting logic. Keep everything tunable.
- **Headless first** — if a feature breaks headless mode, it's a bug.
- **Buffer DB writes** — never write to SQLite every tick. Flush on interval or on sim stop.

## Dependencies

```
pygame
matplotlib
scipy
numpy
sqlite3   # stdlib, no install needed
```

Install:
```bash
pip install pygame matplotlib scipy numpy
```

## What we're NOT doing (scope boundaries)

- No neural net / learned behaviors — traits are fixed scalars, not weights
- No sexual reproduction / crossover — asexual with mutation only (for now)
- No GPU compute — single-threaded Python is fine at target population sizes
- No web frontend — pygame + matplotlib is the UI

## Future ideas (parking lot)

- Speciation tracking (cluster trait space, label distinct species)
- Predator/prey role emergence
- Environmental pressure zones (food deserts, temperature bands)
- Sexual reproduction + crossover genetics
- Export generation snapshots to animated GIF
