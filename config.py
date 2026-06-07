# ── World ────────────────────────────────────────────────────────────────────
WORLD_WIDTH = 2000         # pixel width of the simulation space (wraps at edges)
WORLD_HEIGHT = 1000         # pixel height of the simulation space (wraps at edges)

# ── Population ───────────────────────────────────────────────────────────────
INITIAL_POPULATION = 200    # number of creatures spawned at the start of a run
POPULATION_CAP = 5000        # hard ceiling on simultaneous creatures; births stop here

# ── Food ─────────────────────────────────────────────────────────────────────
FOOD_SPAWN_RATE = 20       # food dots added per tick (up to FOOD_MAX)
FOOD_MAX = 500              # maximum food dots on screen at once
FOOD_ENERGY = 20.0          # energy a creature gains from eating one food dot

# ── Creature energy ──────────────────────────────────────────────────────────
INITIAL_ENERGY = 60.0       # energy every newborn starts with
ENERGY_PASSIVE_DRAIN = 0.1  # base energy lost per tick just for existing

# per-trait drain coefficients — set to 0 to remove a trait's cost entirely
DRAIN_SPEED_COEFF      = 0.3   # multiplied by speed²      — fast creatures burn a lot
DRAIN_SIZE_COEFF       = 0.2   # multiplied by size        — big creatures cost more to run
DRAIN_VISION_COEFF     = 0.1   # multiplied by vision      — wide vision has a small upkeep
DRAIN_AGGRESSION_COEFF = 0.1   # multiplied by aggression  — seeking fights burns energy
DRAIN_FAT_COEFF        = 0.02  # multiplied by fat         — carrying reserves costs energy

# ── Aging ────────────────────────────────────────────────────────────────────
SENESCENCE_START = 600   # ticks before aging drain penalty begins (~10 real seconds at 60 FPS)
SENESCENCE_DRAIN = 0.0003  # extra drain added per tick of age past SENESCENCE_START

# ── Fat storage ───────────────────────────────────────────────────────────────
FAT_ENERGY_BONUS   = 80.0  # extra max-energy capacity at fat=1.0
FAT_SPEED_PENALTY  = 0.15  # max speed fraction lost at fat=1.0

# ── Vorak (carnivore species) ─────────────────────────────────────────────────
VORAK_INITIAL_POPULATION  = 30
VORAK_POPULATION_CAP      = 500
VORAK_INITIAL_ENERGY      = 120.0
VORAK_ENERGY_PASSIVE_DRAIN    = 0.1
VORAK_DRAIN_SPEED_COEFF       = 0.2
VORAK_DRAIN_SIZE_COEFF        = 0.25
VORAK_DRAIN_VISION_COEFF      = 0.05
VORAK_DRAIN_AGGRESSION_COEFF  = 0.03
VORAK_MIN_SIZE            = 0.4    # voraks are always large
VORAK_SIZE_SPEED_PENALTY  = 0.5
VORAK_VISION_SCALE        = 120.0  # wider detection range than giblits
VORAK_KILL_ENERGY_GAIN    = 50.0   # flat energy on a successful kill
VORAK_KILL_ENERGY_ABSORB  = 0.4    # fraction of giblit energy also absorbed
VORAK_KILL_RANGE          = 22.0   # px radius within which a kill lands
VORAK_STEALTH_RADIUS      = 55.0   # max px at which a giblit can detect an approaching vorak
VORAK_MATE_ENERGY_THRESHOLD = 80.0
VORAK_MATE_ENERGY_COST    = 35.0
VORAK_MATE_COOLDOWN       = 100    # slower breeding than giblits
VORAK_NEWBORN_IMMUNITY    = 50
VORAK_SENESCENCE_START    = 900
VORAK_SENESCENCE_DRAIN    = 0.0002

# ── Reproduction (sexual) ────────────────────────────────────────────────────
MATE_ENERGY_THRESHOLD = 75   # energy a creature needs before it will seek a mate
MATE_ENERGY_COST = 25.0      # energy each parent pays (child costs 30 total, split evenly)
MATE_COOLDOWN = 30           # ticks before a creature can mate again
NEWBORN_IMMUNITY = 30        # ticks a newborn cannot be targeted in fights

# ── Traits ───────────────────────────────────────────────────────────────────
MUTATION_RATE = 0.05        # std dev of gaussian noise applied to each trait on birth;
                            #   higher = faster evolution, more chaos
VISION_SCALE = 80.0         # vision trait (0–1) is multiplied by this for actual px radius
MIN_SIZE = 0.15             # genome size floor — creatures can't mutate below this; prevents invisible specks
SIZE_SPEED_PENALTY = 0.7    # max fraction of speed lost at size=1.0; creates small=fast vs big=slow tradeoff
FIGHT_SIZE_EXPONENT = 0.6   # exponent applied to size in fight_power (<1 = diminishing returns at high size)

# ── Fleeing ──────────────────────────────────────────────────────────────────
FLEE_POWER_RATIO = 1.3      # flee from any creature whose fight_power exceeds yours by this factor;
                            #   lower = more creatures flee, higher = only flee from much stronger ones

# ── Combat ───────────────────────────────────────────────────────────────────
PREDATION_ENABLED = False           # set True to re-enable fighting once speciation is in place
FIGHT_RANGE = 15.0              # unused directly; vision radius governs target detection
FIGHT_INITIATION_COST = 3.0     # energy the attacker burns just to pick a fight, win or lose;
                                #   makes aggression genuinely costly and not pure upside
FIGHT_WIN_ENERGY_GAIN = 6.0     # flat energy transferred winner→loser
FIGHT_WIN_ENERGY_ABSORB = 0.05  # fraction of the loser's remaining energy also stolen (reduced);
                                #   loser only dies if their energy hits zero

# ── Simulation timing ────────────────────────────────────────────────────────
TICKS_PER_GENERATION = 200      # ticks between generation counter increments and DB snapshots
GRAPH_SNAPSHOT_INTERVAL = 20    # ticks between in-memory data points used by the web UI graphs

# ── Database ─────────────────────────────────────────────────────────────────
DB_PATH = "data/evolution.db"
DB_FLUSH_INTERVAL = 1           # generations between SQLite writes in visual mode (1 = every gen)
DB_FLUSH_INTERVAL_HEADLESS = 50 # same for headless mode; higher = faster, less I/O
LOG_INDIVIDUAL_CREATURES = False # if True, logs every creature's full stats on death (big DB)

# ── Runtime (set by CLI args, not usually edited directly) ───────────────────
HEADLESS = False
SPEED_MULTIPLIER = 1
FPS = 60
