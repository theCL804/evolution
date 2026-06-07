import math
import random
import numpy as np
import config

_id_counter = 0

def _next_id():
    global _id_counter
    _id_counter += 1
    return _id_counter


def _clamp_trait(key, v):
    lo = config.MIN_SIZE if key == "size" else 0.0
    return max(lo, min(1.0, float(v)))


def _crossover(genome_a, genome_b):
    """Each gene randomly drawn from one parent, then mutated."""
    return {
        k: _clamp_trait(k,
            (genome_a[k] if random.random() < 0.5 else genome_b[k])
            + np.random.normal(0, config.MUTATION_RATE))
        for k in genome_a
    }


def _derive(genome):
    speed = (genome["speed"] * 4.0
             * (1.0 - genome["size"] * config.SIZE_SPEED_PENALTY)
             * (1.0 - genome["fat"]  * config.FAT_SPEED_PENALTY))
    vision_radius = genome["vision"] * config.VISION_SCALE
    passive_drain = (
        config.ENERGY_PASSIVE_DRAIN
        + genome["speed"]      ** 2 * config.DRAIN_SPEED_COEFF
        + genome["size"]            * config.DRAIN_SIZE_COEFF
        + genome["vision"]          * config.DRAIN_VISION_COEFF
        + genome["aggression"]      * config.DRAIN_AGGRESSION_COEFF
        + genome["fat"]             * config.DRAIN_FAT_COEFF
    )
    fight_power = genome["size"] ** config.FIGHT_SIZE_EXPONENT * (1.0 + genome["aggression"] * 0.3)
    max_energy = config.INITIAL_ENERGY + genome["fat"] * config.FAT_ENERGY_BONUS
    return speed, vision_radius, passive_drain, fight_power, max_energy


class Creature:
    __slots__ = (
        "id", "pos", "genome", "energy", "born_gen", "died_gen",
        "kills", "food_eaten", "alive", "cause_of_death",
        "target_food_id", "target_food_pos", "wander_angle",
        "mate_cooldown", "immunity", "age",
        "speed", "vision_radius", "passive_drain", "fight_power", "max_energy",
    )

    def __init__(self, pos, genome=None, born_gen=0):
        self.id = _next_id()
        self.pos = [float(pos[0]), float(pos[1])]
        self.genome = genome or {
            "speed":      float(np.random.uniform(0.2, 0.8)),
            "size":       float(np.random.uniform(max(0.2, config.MIN_SIZE), 0.8)),
            "aggression": float(np.random.uniform(0.2, 0.8)),
            "vision":     float(np.random.uniform(0.2, 0.8)),
            "fat":        float(np.random.uniform(0.2, 0.8)),
        }
        self.energy = config.INITIAL_ENERGY
        self.born_gen = born_gen
        self.died_gen = None
        self.kills = 0
        self.food_eaten = 0
        self.alive = True
        self.cause_of_death = None
        self.target_food_id = None
        self.target_food_pos = None
        self.wander_angle = random.uniform(0, 6.283185307)
        self.mate_cooldown = 0
        self.immunity = config.NEWBORN_IMMUNITY
        self.age = 0
        self.speed, self.vision_radius, self.passive_drain, self.fight_power, self.max_energy = _derive(self.genome)

    # ---- actions ----

    def move_toward(self, target):
        dx = target[0] - self.pos[0]
        dy = target[1] - self.pos[1]
        d = (dx * dx + dy * dy) ** 0.5
        if d > 0:
            f = self.speed / d
            self.pos[0] += dx * f
            self.pos[1] += dy * f
        self._wrap()

    def move_random(self):
        self.wander_angle += random.uniform(-0.4, 0.4)
        self.pos[0] += math.cos(self.wander_angle) * self.speed
        self.pos[1] += math.sin(self.wander_angle) * self.speed
        self._wrap()

    def _wrap(self):
        self.pos[0] %= config.WORLD_WIDTH
        self.pos[1] %= config.WORLD_HEIGHT

    def drain_energy(self):
        drain = self.passive_drain
        if self.age > config.SENESCENCE_START:
            drain += (self.age - config.SENESCENCE_START) * config.SENESCENCE_DRAIN
        self.energy -= drain
        if self.energy <= 0:
            self.alive = False
            self.cause_of_death = "senescence" if self.age > config.SENESCENCE_START else "starvation"

    def eat(self, food_energy=None):
        self.energy = min(self.max_energy, self.energy + (food_energy or config.FOOD_ENERGY))
        self.food_eaten += 1

    def can_mate(self):
        return (self.energy >= config.MATE_ENERGY_THRESHOLD
                and self.mate_cooldown == 0
                and self.immunity == 0)

    def mate_with(self, other, current_gen):
        """Produce one child via crossover. Both parents pay the energy cost."""
        self.energy  -= config.MATE_ENERGY_COST
        other.energy -= config.MATE_ENERGY_COST
        self.mate_cooldown  = config.MATE_COOLDOWN
        other.mate_cooldown = config.MATE_COOLDOWN
        child_genome = _crossover(self.genome, other.genome)
        mx = (self.pos[0] + other.pos[0]) / 2
        my = (self.pos[1] + other.pos[1]) / 2
        angle = random.uniform(0, 6.283185307)
        dist = random.uniform(20, 50)
        return Creature(
            [mx + math.cos(angle) * dist, my + math.sin(angle) * dist],
            genome=child_genome,
            born_gen=current_gen,
        )

    def tick_cooldowns(self):
        self.age += 1
        if self.mate_cooldown > 0:
            self.mate_cooldown -= 1
        if self.immunity > 0:
            self.immunity -= 1

    def fight(self, other):
        my_power    = self.fight_power  + random.uniform(0, 0.2)
        their_power = other.fight_power + random.uniform(0, 0.2)
        if my_power >= their_power:
            stolen = config.FIGHT_WIN_ENERGY_GAIN + other.energy * config.FIGHT_WIN_ENERGY_ABSORB
            self.energy  += stolen
            other.energy -= stolen
            self.kills += 1
            if other.energy <= 0:
                other.alive = False
                other.cause_of_death = "combat"
        else:
            stolen = config.FIGHT_WIN_ENERGY_GAIN + self.energy * config.FIGHT_WIN_ENERGY_ABSORB
            other.energy += stolen
            self.energy  -= stolen
            other.kills += 1
            if self.energy <= 0:
                self.alive = False
                self.cause_of_death = "combat"
