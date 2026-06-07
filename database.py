import sqlite3
import json
import time
import config

_SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (
    run_id INTEGER PRIMARY KEY AUTOINCREMENT,
    started_at REAL,
    config TEXT
);

CREATE TABLE IF NOT EXISTS generation_snapshots (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id INTEGER,
    generation INTEGER,
    population INTEGER,
    food_count INTEGER,
    mean_speed REAL,
    mean_size REAL,
    mean_aggression REAL,
    mean_vision REAL,
    mean_fat REAL,
    mean_age_at_death REAL,
    deaths_starvation INTEGER,
    deaths_combat INTEGER,
    deaths_senescence INTEGER,
    deaths_predation INTEGER
);

CREATE TABLE IF NOT EXISTS vorak_snapshots (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id INTEGER,
    generation INTEGER,
    population INTEGER,
    mean_speed REAL,
    mean_size REAL,
    mean_aggression REAL,
    mean_vision REAL,
    mean_age_at_death REAL,
    deaths_starvation INTEGER,
    deaths_senescence INTEGER
);

CREATE TABLE IF NOT EXISTS creatures (
    id INTEGER PRIMARY KEY,
    run_id INTEGER,
    born_gen INTEGER,
    died_gen INTEGER,
    speed REAL,
    size REAL,
    aggression REAL,
    vision REAL,
    kills INTEGER,
    food_eaten INTEGER
);
"""

_GIBLIT_MIGRATIONS = [
    ("mean_fat",          "REAL DEFAULT 0"),
    ("mean_age_at_death", "REAL DEFAULT 0"),
    ("deaths_starvation", "INTEGER DEFAULT 0"),
    ("deaths_combat",     "INTEGER DEFAULT 0"),
    ("deaths_senescence", "INTEGER DEFAULT 0"),
    ("deaths_predation",  "INTEGER DEFAULT 0"),
]


class Database:
    def __init__(self, path=None):
        self.path = path or config.DB_PATH
        self.conn = sqlite3.connect(self.path)
        self.conn.execute("PRAGMA journal_mode=WAL")
        self.conn.executescript(_SCHEMA)
        for col, defn in _GIBLIT_MIGRATIONS:
            try:
                self.conn.execute(f"ALTER TABLE generation_snapshots ADD COLUMN {col} {defn}")
            except sqlite3.OperationalError:
                pass
        self.conn.commit()
        self._run_id = None
        self._snapshot_buffer       = []
        self._vorak_snapshot_buffer = []
        self._creature_buffer       = []

    def start_run(self, cfg_dict):
        cur = self.conn.execute(
            "INSERT INTO runs (started_at, config) VALUES (?, ?)",
            (time.time(), json.dumps(cfg_dict)),
        )
        self.conn.commit()
        self._run_id = cur.lastrowid
        return self._run_id

    def resume_run(self, run_id):
        self._run_id = run_id

    def buffer_snapshot(self, generation, population, food_count, mean_traits,
                        mean_age_at_death=0, deaths_starvation=0, deaths_combat=0,
                        deaths_senescence=0, deaths_predation=0):
        self._snapshot_buffer.append((
            self._run_id, generation, population, food_count,
            mean_traits.get("speed", 0),
            mean_traits.get("size", 0),
            mean_traits.get("aggression", 0),
            mean_traits.get("vision", 0),
            mean_traits.get("fat", 0),
            mean_age_at_death,
            deaths_starvation, deaths_combat, deaths_senescence, deaths_predation,
        ))

    def buffer_vorak_snapshot(self, generation, population, mean_traits,
                              mean_age_at_death=0, deaths_starvation=0, deaths_senescence=0):
        self._vorak_snapshot_buffer.append((
            self._run_id, generation, population,
            mean_traits.get("speed", 0),
            mean_traits.get("size", 0),
            mean_traits.get("aggression", 0),
            mean_traits.get("vision", 0),
            mean_age_at_death,
            deaths_starvation, deaths_senescence,
        ))

    def buffer_creature(self, creature, current_gen):
        if not config.LOG_INDIVIDUAL_CREATURES:
            return
        self._creature_buffer.append((
            creature.id, self._run_id, creature.born_gen, current_gen,
            creature.genome["speed"], creature.genome["size"],
            creature.genome["aggression"], creature.genome["vision"],
            creature.kills, creature.food_eaten,
        ))

    def flush(self):
        if self._snapshot_buffer:
            self.conn.executemany(
                "INSERT INTO generation_snapshots "
                "(run_id, generation, population, food_count, mean_speed, mean_size, mean_aggression, mean_vision, "
                "mean_fat, mean_age_at_death, deaths_starvation, deaths_combat, deaths_senescence, deaths_predation) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                self._snapshot_buffer,
            )
            self._snapshot_buffer.clear()
        if self._vorak_snapshot_buffer:
            self.conn.executemany(
                "INSERT INTO vorak_snapshots "
                "(run_id, generation, population, mean_speed, mean_size, mean_aggression, mean_vision, "
                "mean_age_at_death, deaths_starvation, deaths_senescence) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                self._vorak_snapshot_buffer,
            )
            self._vorak_snapshot_buffer.clear()
        if self._creature_buffer:
            self.conn.executemany(
                "INSERT OR REPLACE INTO creatures "
                "(id, run_id, born_gen, died_gen, speed, size, aggression, vision, kills, food_eaten) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                self._creature_buffer,
            )
            self._creature_buffer.clear()
        self.conn.commit()

    def close(self):
        self.flush()
        self.conn.close()

    def load_snapshots(self, run_id):
        cur = self.conn.execute(
            "SELECT generation, population, food_count, mean_speed, mean_size, mean_aggression, mean_vision, "
            "mean_fat, mean_age_at_death, deaths_starvation, deaths_combat, deaths_senescence, deaths_predation "
            "FROM generation_snapshots WHERE run_id=? ORDER BY generation",
            (run_id,),
        )
        return cur.fetchall()

    def load_vorak_snapshots(self, run_id):
        cur = self.conn.execute(
            "SELECT generation, population, mean_speed, mean_size, mean_aggression, mean_vision, "
            "mean_age_at_death, deaths_starvation, deaths_senescence "
            "FROM vorak_snapshots WHERE run_id=? ORDER BY generation",
            (run_id,),
        )
        return cur.fetchall()
