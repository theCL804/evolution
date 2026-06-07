import random
import numpy as np
from scipy.spatial import cKDTree
import config
from creature import Creature
from vorak import Vorak
from world import World
from database import Database


def _dist2(ax, ay, bx, by):
    dx = ax - bx; dy = ay - by
    return dx * dx + dy * dy


class Simulation:
    def __init__(self, db: Database, run_id: int, resume_snapshots=None, resume_vorak_snapshots=None):
        self.db = db
        self.run_id = run_id
        self.generation = 0
        self.tick = 0
        self.world = World()
        self.creatures: list[Creature] = []
        self.voraks:   list[Vorak]    = []
        self.history       = resume_snapshots       or []
        self.vorak_history = resume_vorak_snapshots or []
        self._death_log       = []
        self._vorak_death_log = []
        self._spawn_initial_population()
        self._spawn_initial_voraks()
        while self.world.food_count < config.FOOD_MAX:
            self.world.spawn_food()

    def _spawn_initial_population(self):
        for _ in range(config.INITIAL_POPULATION):
            self.creatures.append(Creature(
                [np.random.uniform(0, config.WORLD_WIDTH),
                 np.random.uniform(0, config.WORLD_HEIGHT)],
                born_gen=0,
            ))

    def _spawn_initial_voraks(self):
        for _ in range(config.VORAK_INITIAL_POPULATION):
            self.voraks.append(Vorak(
                [np.random.uniform(0, config.WORLD_WIDTH),
                 np.random.uniform(0, config.WORLD_HEIGHT)],
                born_gen=0,
            ))

    # ------------------------------------------------------------------ #

    def step(self):
        self.world.spawn_food()

        # build vorak position tree so giblits can detect and flee them
        alive_vorak_pos = [[v.pos[0], v.pos[1]] for v in self.voraks if v.alive]
        vorak_tree = cKDTree(alive_vorak_pos) if alive_vorak_pos else None

        self._tick_creatures(vorak_tree, alive_vorak_pos)
        self._tick_voraks()
        self.world.flush_eaten()
        self._remove_dead()
        self.tick += 1
        if self.tick % config.GRAPH_SNAPSHOT_INTERVAL == 0:
            self._record_graph_snapshot()
        if self.tick % config.TICKS_PER_GENERATION == 0:
            self._advance_generation()

    def _tick_creatures(self, vorak_tree=None, vorak_positions=None):
        creatures = self.creatures
        if not creatures:
            return

        positions = [[c.pos[0], c.pos[1]] for c in creatures]
        tree = cKDTree(positions)

        max_vision = max(c.vision_radius for c in creatures)
        any_aggressors = any(c.fight_power * config.FLEE_POWER_RATIO > 0.1 for c in creatures)
        all_neighbors = tree.query_ball_tree(tree, max_vision) if max_vision > 0 else [[] for _ in creatures]

        fought = set()
        mated  = set()
        new_children = []

        for i, c in enumerate(creatures):
            if not c.alive:
                continue

            vision_r2 = c.vision_radius * c.vision_radius
            cx, cy = c.pos[0], c.pos[1]

            nearby = [j for j in all_neighbors[i]
                      if j != i and _dist2(creatures[j].pos[0], creatures[j].pos[1], cx, cy) <= vision_r2]

            # 0. flee from voraks (highest priority — detection capped by stealth radius)
            if vorak_tree is not None and c.vision_radius > 0:
                detect_r = min(c.vision_radius, config.VORAK_STEALTH_RADIUS)
                nearby_v = vorak_tree.query_ball_point(c.pos, detect_r)
                if nearby_v:
                    nearest_vi = min(nearby_v,
                                     key=lambda j: _dist2(vorak_positions[j][0], vorak_positions[j][1], cx, cy))
                    threat = vorak_positions[nearest_vi]
                    away = [cx * 2 - threat[0], cy * 2 - threat[1]]
                    c.move_toward(away)
                    c.drain_energy()
                    c.tick_cooldowns()
                    continue

            # 1. flee from aggressive giblits
            if config.PREDATION_ENABLED and any_aggressors and nearby:
                threshold  = c.fight_power * config.FLEE_POWER_RATIO
                best_d2    = float('inf')
                threat_pos = None
                for j in nearby:
                    t = creatures[j]
                    if not t.alive:
                        continue
                    if t.fight_power > threshold:
                        d2 = _dist2(t.pos[0], t.pos[1], cx, cy)
                        if d2 < best_d2:
                            best_d2    = d2
                            threat_pos = t.pos
                if threat_pos is not None:
                    away = [cx * 2 - threat_pos[0], cy * 2 - threat_pos[1]]
                    c.move_toward(away)
                    c.drain_energy()
                    c.tick_cooldowns()
                    continue

            # 2. mate
            if i not in mated and c.can_mate() and len(creatures) + len(new_children) < config.POPULATION_CAP:
                partners = [j for j in nearby
                            if j not in mated
                            and creatures[j].alive
                            and creatures[j].can_mate()]
                if partners:
                    j = min(partners, key=lambda j: _dist2(creatures[j].pos[0], creatures[j].pos[1], cx, cy))
                    mated.add(i); mated.add(j)
                    child = c.mate_with(creatures[j], self.generation)
                    new_children.append(child)
                    c.move_toward(creatures[j].pos)
                    c.drain_energy()
                    c.tick_cooldowns()
                    continue
                elif nearby:
                    nearest_any = min(nearby, key=lambda j: _dist2(creatures[j].pos[0], creatures[j].pos[1], cx, cy))
                    c.move_toward(creatures[nearest_any].pos)
                    c.drain_energy()
                    c.tick_cooldowns()
                    continue

            # 3. aggress (giblit-on-giblit, gated)
            if config.PREDATION_ENABLED and nearby and random.random() < c.genome["aggression"]:
                targets = [j for j in nearby
                           if creatures[j].alive
                           and creatures[j].immunity == 0
                           and creatures[j].fight_power < c.fight_power
                           and j not in fought]
                if targets:
                    nearest = min(targets, key=lambda j: _dist2(creatures[j].pos[0], creatures[j].pos[1], cx, cy))
                    pair = tuple(sorted([i, nearest]))
                    if pair not in fought:
                        fought.add(pair[0]); fought.add(pair[1])
                        other = creatures[pair[1] if pair[0] == i else pair[0]]
                        c.energy -= config.FIGHT_INITIATION_COST
                        if c.energy > 0:
                            c.fight(other)
                    c.move_random()
                    c.drain_energy()
                    c.tick_cooldowns()
                    continue

            # 4. forage
            self._forage(c)
            c.drain_energy()
            c.tick_cooldowns()

        creatures.extend(new_children)

    def _tick_voraks(self):
        if not self.voraks:
            return

        # build giblit tree from currently-alive giblits
        alive_giblits = [c for c in self.creatures if c.alive]
        if alive_giblits:
            giblit_pos  = [[c.pos[0], c.pos[1]] for c in alive_giblits]
            giblit_tree = cKDTree(giblit_pos)
        else:
            giblit_tree = None

        kill_r2      = config.VORAK_KILL_RANGE ** 2
        mated        = set()
        new_children = []

        for i, v in enumerate(self.voraks):
            if not v.alive:
                continue

            cx, cy    = v.pos[0], v.pos[1]
            vis_r2    = v.vision_radius ** 2

            # 1. mate
            if i not in mated and v.can_mate() and len(self.voraks) + len(new_children) < config.VORAK_POPULATION_CAP:
                partners = [j for j in range(len(self.voraks))
                            if j != i
                            and j not in mated
                            and self.voraks[j].alive
                            and self.voraks[j].can_mate()
                            and _dist2(self.voraks[j].pos[0], self.voraks[j].pos[1], cx, cy) <= vis_r2]
                if partners:
                    j = min(partners, key=lambda j: _dist2(self.voraks[j].pos[0], self.voraks[j].pos[1], cx, cy))
                    mated.add(i); mated.add(j)
                    child = v.mate_with(self.voraks[j], self.generation)
                    new_children.append(child)
                    v.move_toward(self.voraks[j].pos)
                    v.drain_energy()
                    v.tick_cooldowns()
                    continue

            # 2. hunt
            if giblit_tree is not None and random.random() < v.genome["aggression"]:
                nearby_idxs = [j for j in giblit_tree.query_ball_point(v.pos, v.vision_radius)
                               if alive_giblits[j].alive]
                if nearby_idxs:
                    ti = min(nearby_idxs, key=lambda j: _dist2(alive_giblits[j].pos[0], alive_giblits[j].pos[1], cx, cy))
                    target = alive_giblits[ti]
                    v.move_toward(target.pos)
                    if _dist2(cx, cy, target.pos[0], target.pos[1]) <= kill_r2:
                        v.kill(target)
                    v.drain_energy()
                    v.tick_cooldowns()
                    continue

            # 3. wander
            v.move_random()
            v.drain_energy()
            v.tick_cooldowns()

        self.voraks.extend(new_children)

    def _forage(self, c):
        eat_r2 = 36.0
        cx, cy = c.pos[0], c.pos[1]
        world  = self.world

        if c.target_food_id is not None:
            if world.is_food_valid(c.target_food_id):
                food_pos = c.target_food_pos
                c.move_toward(food_pos)
                if _dist2(cx, cy, food_pos[0], food_pos[1]) <= eat_r2:
                    c.eat()
                    world.mark_eaten(c.target_food_id)
                    c.target_food_id  = None
                    c.target_food_pos = None
                return
            else:
                c.target_food_id  = None
                c.target_food_pos = None

        fid, food_pos = world.nearest_food(c.pos, c.vision_radius)
        if food_pos is not None:
            c.target_food_id  = fid
            c.target_food_pos = food_pos
            c.move_toward(food_pos)
            if _dist2(cx, cy, food_pos[0], food_pos[1]) <= eat_r2:
                c.eat()
                world.mark_eaten(fid)
                c.target_food_id  = None
                c.target_food_pos = None
        else:
            c.move_random()

    def _remove_dead(self):
        for c in self.creatures:
            if not c.alive:
                self._death_log.append((c.age, c.cause_of_death or "starvation"))
        self.creatures = [c for c in self.creatures if c.alive]

        for v in self.voraks:
            if not v.alive:
                self._vorak_death_log.append((v.age, v.cause_of_death or "starvation"))
        self.voraks = [v for v in self.voraks if v.alive]

    # ------------------------------------------------------------------ #

    def _death_stats(self, log):
        if not log:
            return 0.0, 0, 0, 0, 0
        mean_age          = float(np.mean([d[0] for d in log]))
        deaths_starvation = sum(1 for d in log if d[1] == "starvation")
        deaths_combat     = sum(1 for d in log if d[1] == "combat")
        deaths_senescence = sum(1 for d in log if d[1] == "senescence")
        deaths_predation  = sum(1 for d in log if d[1] == "predation")
        return mean_age, deaths_starvation, deaths_combat, deaths_senescence, deaths_predation

    def _record_graph_snapshot(self):
        mean_traits = self._mean_traits()
        ma, ds, dc, dse, dp = self._death_stats(self._death_log)
        self.history.append((
            self.generation, len(self.creatures), self.world.food_count,
            mean_traits["speed"], mean_traits["size"],
            mean_traits["aggression"], mean_traits["vision"], mean_traits["fat"],
            ma, ds, dc, dse, dp,
        ))

        vmt = self._vorak_mean_traits()
        vma, vds, _, vdse, _ = self._death_stats(self._vorak_death_log)
        self.vorak_history.append((
            self.generation, len(self.voraks),
            vmt["speed"], vmt["size"], vmt["aggression"], vmt["vision"],
            vma, vds, vdse,
        ))

    def _advance_generation(self):
        self.generation += 1
        mean_traits = self._mean_traits()
        ma, ds, dc, dse, dp = self._death_stats(self._death_log)
        self._death_log.clear()
        self.db.buffer_snapshot(
            self.generation, len(self.creatures), self.world.food_count, mean_traits,
            mean_age_at_death=ma, deaths_starvation=ds, deaths_combat=dc,
            deaths_senescence=dse, deaths_predation=dp,
        )

        vmt = self._vorak_mean_traits()
        vma, vds, _, vdse, _ = self._death_stats(self._vorak_death_log)
        self._vorak_death_log.clear()
        self.db.buffer_vorak_snapshot(
            self.generation, len(self.voraks), vmt, vma, vds, vdse,
        )

        flush_interval = config.DB_FLUSH_INTERVAL_HEADLESS if config.HEADLESS else config.DB_FLUSH_INTERVAL
        if self.generation % flush_interval == 0:
            self.db.flush()

    def _mean_traits(self):
        if not self.creatures:
            return {k: 0.0 for k in ["speed", "size", "aggression", "vision", "fat"]}
        return {
            trait: float(np.mean([c.genome[trait] for c in self.creatures]))
            for trait in ["speed", "size", "aggression", "vision", "fat"]
        }

    def _vorak_mean_traits(self):
        if not self.voraks:
            return {k: 0.0 for k in ["speed", "size", "aggression", "vision"]}
        return {
            trait: float(np.mean([v.genome[trait] for v in self.voraks]))
            for trait in ["speed", "size", "aggression", "vision"]
        }

    def stop(self):
        self.db.flush()
