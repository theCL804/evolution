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
    lo = config.VORAK_MIN_SIZE if key == "size" else 0.0
    return max(lo, min(1.0, float(v)))


def _crossover(genome_a, genome_b):
    return {
        k: _clamp_trait(k,
            (genome_a[k] if random.random() < 0.5 else genome_b[k])
            + np.random.normal(0, config.MUTATION_RATE))
        for k in genome_a
    }


def _derive(genome):
    speed = genome["speed"] * 6.0 * (1.0 - genome["size"] * config.VORAK_SIZE_SPEED_PENALTY)
    vision_radius = genome["vision"] * config.VORAK_VISION_SCALE
    passive_drain = (
        config.VORAK_ENERGY_PASSIVE_DRAIN
        + genome["speed"]      ** 2 * config.VORAK_DRAIN_SPEED_COEFF
        + genome["size"]            * config.VORAK_DRAIN_SIZE_COEFF
        + genome["vision"]          * config.VORAK_DRAIN_VISION_COEFF
        + genome["aggression"]      * config.VORAK_DRAIN_AGGRESSION_COEFF
    )
    fight_power = genome["size"] ** config.FIGHT_SIZE_EXPONENT * (1.0 + genome["aggression"] * 0.5)
    return speed, vision_radius, passive_drain, fight_power


class Vorak:
    __slots__ = (
        "id", "pos", "genome", "energy", "born_gen",
        "kills", "alive", "cause_of_death",
        "wander_angle", "mate_cooldown", "immunity", "age",
        "speed", "vision_radius", "passive_drain", "fight_power",
    )

    def __init__(self, pos, genome=None, born_gen=0):
        self.id = _next_id()
        self.pos = [float(pos[0]), float(pos[1])]
        self.genome = genome or {
            "speed":      float(np.random.uniform(0.4, 0.8)),
            "size":       float(np.random.uniform(max(0.5, config.VORAK_MIN_SIZE), 0.9)),
            "aggression": float(np.random.uniform(0.5, 0.9)),
            "vision":     float(np.random.uniform(0.3, 0.7)),
        }
        self.energy = config.VORAK_INITIAL_ENERGY
        self.born_gen = born_gen
        self.kills = 0
        self.alive = True
        self.cause_of_death = None
        self.wander_angle = random.uniform(0, 6.283185307)
        self.mate_cooldown = 0
        self.immunity = config.VORAK_NEWBORN_IMMUNITY
        self.age = 0
        self.speed, self.vision_radius, self.passive_drain, self.fight_power = _derive(self.genome)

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
        self.wander_angle += random.uniform(-0.3, 0.3)
        self.pos[0] += math.cos(self.wander_angle) * self.speed
        self.pos[1] += math.sin(self.wander_angle) * self.speed
        self._wrap()

    def _wrap(self):
        self.pos[0] %= config.WORLD_WIDTH
        self.pos[1] %= config.WORLD_HEIGHT

    def drain_energy(self):
        drain = self.passive_drain
        if self.age > config.VORAK_SENESCENCE_START:
            drain += (self.age - config.VORAK_SENESCENCE_START) * config.VORAK_SENESCENCE_DRAIN
        self.energy -= drain
        if self.energy <= 0:
            self.alive = False
            self.cause_of_death = "senescence" if self.age > config.VORAK_SENESCENCE_START else "starvation"

    def kill(self, giblit):
        self.energy += config.VORAK_KILL_ENERGY_GAIN + giblit.energy * config.VORAK_KILL_ENERGY_ABSORB
        self.kills += 1
        giblit.alive = False
        giblit.cause_of_death = "predation"

    def can_mate(self):
        return (self.energy >= config.VORAK_MATE_ENERGY_THRESHOLD
                and self.mate_cooldown == 0
                and self.immunity == 0)

    def mate_with(self, other, current_gen):
        self.energy  -= config.VORAK_MATE_ENERGY_COST
        other.energy -= config.VORAK_MATE_ENERGY_COST
        self.mate_cooldown  = config.VORAK_MATE_COOLDOWN
        other.mate_cooldown = config.VORAK_MATE_COOLDOWN
        child_genome = _crossover(self.genome, other.genome)
        mx = (self.pos[0] + other.pos[0]) / 2
        my = (self.pos[1] + other.pos[1]) / 2
        angle = random.uniform(0, 6.283185307)
        dist  = random.uniform(20, 60)
        return Vorak(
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
