"""Procedural fauna: species of a planet and who is around right now."""

from __future__ import annotations

import math
import random
from dataclasses import dataclass
from functools import lru_cache

from . import rng
from .world import WATER, World

SIZES = {
    "small": {"hp": 6, "damage": (1, 3), "salience": 0.3, "reward": "small_creature"},
    "medium": {"hp": 12, "damage": (2, 4), "salience": 0.55, "reward": "medium_creature"},
    "large": {"hp": 20, "damage": (2, 6), "salience": 0.8, "reward": "large_creature"},
}
BODIES = ["six-legged", "long-necked", "armoured", "spiny", "many-eyed", "long-tailed", "hunched", "slender", "horned"]
COATS = ["grey fur", "striped hide", "copper scales", "pale feathers", "black plates", "mottled skin", "green fur"]
NOUNS = {"small": ["critter", "creature", "scuttler"], "medium": ["beast", "creature", "animal"], "large": ["beast", "brute", "giant"]}
# Alien body plans (flag "alien")
ALIEN_BODIES = ["eyeless", "translucent", "many-jointed", "ring-mouthed", "stilt-legged", "fan-crested", "glowing",
                "two-headed", "tube-bodied", "jelly-skinned", "spiral-shelled", "floating"]
ALIEN_COATS = ["glass scales", "shifting colours", "chitin plates", "a crown of feelers", "wet blue skin", "mirror-bright bristles",
               "pulsing lights along its sides", "a coat of living moss", "bone-white spines"]
ALIEN_NOUNS = {"small": ["skitterer", "crawler", "flitter"], "medium": ["strider", "grazer", "drifter"],
               "large": ["colossus", "titan", "lurcher"]}
TEMPERAMENTS = ["skittish", "skittish", "wary", "wary", "aggressive"]
DOING = {
    "skittish": ["grazing", "nibbling at the ground", "sniffing the air"],
    "wary": ["watching you", "standing still", "pacing slowly"],
    "aggressive": ["prowling", "watching you hungrily", "stalking something"],
}


@dataclass(frozen=True)
class Species:
    id: str
    name: str
    size: str
    temperament: str
    body: str
    coat: str
    noun: str
    biomes: tuple[str, ...]
    active: str  # day, night, any
    kin: str = ""  # the lineage it comes from (genesis.Lineage id), on a planet with a past
    machine: bool = False  # M19: a machine of the ones before that keeps making itself: no meat, it eats nothing

    def vague(self) -> str:
        return {"small": "something small", "medium": "an animal", "large": "something large"}[self.size]

    def look(self) -> str:
        return f"a {self.size} {self.body} {self.noun} with {self.coat}"

    def short(self) -> str:
        return f"{self.body} {self.noun}"


MACHINE = Species(
    id="machine", name="silver hunter", size="medium", temperament="aggressive", body="tall", coat="silver plates and glowing seams",
    noun="hunter", biomes=(), active="any",
)


def generate_species(world: World) -> list[Species]:
    """The animals of a world. On a site of the star system: those of its planet that live in the site's land, at most
    twelve (two sites alike share many)."""
    land = sorted({b for row in world.biome for b in row} - WATER - {"peak"})
    site = getattr(world, "site", None)
    if site is not None:
        every = ("grassland", "forest", "jungle", "taiga", "tundra", "swamp", "desert", "beach", "hills", "mountain",
                 "savanna", "badlands", "mangrove", "glacier")
        from .lang import Language

        past = site.body.genesis
        if not site.peoples and past.life < 4:  # a dead world (M19): machines, if anything moves at all
            pool = _machines(site.body.seed, every) if past.strange == "machine" else []
        elif not site.peoples:
            pool = _species(site.body.seed, every, True, site.language(), 24, past)
        else:
            pool = _species(site.body.seed, every, True, Language.generate(site.body.peoples[0].language_seed), 24, past)
        return [s for s in pool if set(s.biomes) & set(land)][:12]
    alien = getattr(world, "planet", None) is not None
    return list(_species(world.seed, tuple(land), alien, world.language, 10))


MACHINE_BODIES = [("six-legged", "crawler", "small", "wary"), ("many-jointed", "digger", "medium", "calm"),
                  ("long-legged", "strider", "large", "calm"), ("squat", "builder", "large", "calm"), ("armoured", "warden", "medium", "aggressive"),
                  ("many-jointed", "cutter", "medium", "aggressive"), ("six-legged", "scavenger", "small", "skittish"), ("long-legged", "watcher", "medium", "wary")]
MACHINE_COATS = ["rust-streaked plates", "plates and glowing seams", "a skin of fine wire", "glass panels gone milky", "black plates"]


@lru_cache(maxsize=8)
def _machines(seed: int, land: tuple[str, ...]) -> tuple[Species, ...]:
    """The machines of the ones before, still making themselves: diggers, builders, wardens that keep watch for nobody."""
    r = rng.stream(seed, "machines")
    out = []
    for i, (body, noun, size, temper) in enumerate(r.sample(MACHINE_BODIES, 6)):
        if temper not in TEMPERAMENTS:
            temper = "wary"
        out.append(Species(f"mc{i}", f"{body} {noun}", size, temper, body, r.choice(MACHINE_COATS), noun,
                           tuple(sorted(r.sample(list(land), k=r.randint(3, 6)))), r.choice(["day", "night", "any", "any"]), machine=True))
    return tuple(out)


def _species(seed: int, land: tuple[str, ...], alien: bool, language, count: int, past=None) -> list[Species]:
    if past is not None and past.lineages:
        return _evolved(seed, land, language, count, past)
    r = rng.stream(seed, "fauna")
    bodies, coats, nouns = (ALIEN_BODIES, ALIEN_COATS, ALIEN_NOUNS) if alien else (BODIES, COATS, NOUNS)
    land = list(land)
    out = []
    for i in range(count):
        size = r.choice(["small", "small", "medium", "medium", "large"])
        temperament = r.choice(TEMPERAMENTS)
        if size == "small" and temperament == "aggressive":
            temperament = "wary"
        biomes = tuple(sorted(r.sample(land, k=min(len(land), r.randint(2, 4)))))
        out.append(
            Species(
                id=f"s{i}",
                name=language.name(r, 2, 3),
                size=size,
                temperament=temperament,
                body=r.choice(bodies),
                coat=r.choice(coats),
                noun=r.choice(nouns[size]),
                biomes=biomes,
                active=r.choice(["day", "day", "night", "any"]),
            )
        )
    return out


def _evolved(seed: int, land: tuple[str, ...], language, count: int, past) -> list[Species]:
    """The animals of a planet with a past (genesis.py): every species belongs to a living kin, and its body, coat,
    size, temper and hours are what its world pressed on that kin."""
    from .genesis import HOME_LANDS

    r = rng.stream(seed, "fauna", "evolved")
    kins = [lin for lin in past.lineages if not lin.extinct] or list(past.lineages)
    p = set(past.pressures)
    sizes = {"small": 3 + 2 * ("heavy" in p) + ("thin" in p), "medium": 3, "large": 1 + 2 * ("light" in p) + ("dense" in p) - ("slow" in p)}
    tempers = {"skittish": 2, "wary": 2 + ("slow" in p), "aggressive": 1 + ("oxygen" in p)}
    nouns = {"air": {"small": ["flitter", "glider"], "medium": ["drifter", "glider"], "large": ["sky-whale", "drifter"]},
             "sea": {"small": ["crawler", "wader"], "medium": ["wader", "strider"], "large": ["lurcher", "colossus"]},
             "burrow": {"small": ["digger", "skitterer"], "medium": ["delver", "grazer"], "large": ["delver", "titan"]},
             "land": ALIEN_NOUNS}
    out = []
    for i in range(count):
        kin = kins[i % len(kins)] if i < len(kins) else r.choice(kins)
        size = r.choices(list(sizes), weights=[max(0.3, w) for w in sizes.values()])[0]
        temperament = r.choices(list(tempers), weights=list(tempers.values()))[0]
        if size == "small" and temperament == "aggressive":
            temperament = "wary"
        homes = [b for b in HOME_LANDS[kin.home] if b in land]
        options = homes + [b for b in land if b not in homes]
        biomes = tuple(sorted(set(homes[:2]) | set(r.sample(options, k=min(len(options), r.randint(1, 3))))))
        active = "night" if "hot" in p and r.random() < 0.5 else "any" if "dark" in p and r.random() < 0.5 else \
            "day" if "cold" in p else r.choice(["day", "day", "night", "any"])
        out.append(Species(
            id=f"s{i}", name=language.name(r, 2, 3), size=size, temperament=temperament, body=r.choice(kin.bodies),
            coat=r.choice(kin.coats), noun=r.choice(nouns[kin.home][size]), biomes=biomes, active=active, kin=kin.id))
    return out


def spawn(
    world: World,
    species: list[Species],
    pos: tuple[int, int],
    visible: set[tuple[int, int]],
    period: str,
    r: random.Random,
    calm: bool = False,
) -> list[dict]:
    """Creatures around the player on arrival at a spot. `calm` keeps hunters away (the first day)."""
    out: list[dict] = []
    tiles = [t for t in visible if world.walkable(*t)]
    is_night = period in ("night", "dusk")
    for _ in range(2):
        if r.random() > 0.45:
            continue
        r.shuffle(tiles)
        for tile in tiles[:12]:
            biome = world.biome_at(*tile)
            fits = [
                s for s in species
                if biome in s.biomes and (s.active == "any" or (s.active == "night") == is_night)
                and not (calm and s.temperament == "aggressive")
            ]
            if fits:
                s = r.choice(fits)
                out.append({"id": f"c{len(out)}", "species": s.id, "pos": list(tile), "hp": SIZES[s.size]["hp"]})
                break
    return out


def distance(a: tuple[int, int], b: list[int]) -> float:
    return math.dist(a, (b[0], b[1]))
