"""Procedural fauna: species of a planet and who is around right now."""

from __future__ import annotations

import math
import random
from dataclasses import dataclass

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

        pool = _species(site.body.seed, every, True, Language.generate(site.body.peoples[0].language_seed), 24)
        return [s for s in pool if set(s.biomes) & set(land)][:12]
    alien = getattr(world, "planet", None) is not None
    return list(_species(world.seed, tuple(land), alien, world.language, 10))


def _species(seed: int, land: tuple[str, ...], alien: bool, language, count: int) -> list[Species]:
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
