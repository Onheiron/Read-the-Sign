"""Procedural flora: what grows on a planet, and what of it you can eat.

Each plant has a local name, a look built from alien forms, the biomes it
grows in, and whether it feeds you or makes you sick. You only know which
is which by eating it, or by being told.
"""

from __future__ import annotations

from dataclasses import dataclass

from . import rng
from .world import WATER, World

FORMS = ["bulb", "frond", "spire", "cap", "pod", "tendril", "bladder", "fan", "coil", "husk"]
TEXTURES = ["glassy", "waxy", "velvety", "brittle", "rubbery", "spongy", "scaled", "hairy"]
COLOURS = ["violet", "rust-red", "bone-white", "teal", "amber", "black", "silver", "indigo", "ochre", "pale green"]
TRAITS = ["that hum faintly", "that turn to follow you", "that glow at the edges", "that smell of metal",
          "that curl shut when touched", "that ooze a bright sap", "that rattle in the wind", "that drip cold water"]
PARTS = {"bulb": "bulbs", "frond": "fronds", "spire": "spires", "cap": "caps", "pod": "pods", "tendril": "tendrils",
         "bladder": "bladders", "fan": "fans", "coil": "coils", "husk": "husks"}


@dataclass(frozen=True)
class Plant:
    id: str
    name: str
    form: str
    texture: str
    colour: str
    trait: str
    biomes: tuple[str, ...]
    edible: bool
    food: int  # food points when eaten
    harm: int  # health lost if it is poison

    def look(self) -> str:
        return f"{self.texture} {self.colour} {PARTS[self.form]} {self.trait}"

    def short(self) -> str:
        return f"{self.colour} {PARTS[self.form]}"


def generate_flora(world: World, count: int = 9) -> list[Plant]:
    r = rng.stream(world.seed, "flora")
    land = sorted({b for row in world.biome for b in row} - WATER - {"peak"})
    out = []
    forms = r.sample(FORMS, k=min(count, len(FORMS)))
    for i in range(count):
        edible = i % 3 != 2  # two in three are food, but you cannot tell which by looking
        out.append(Plant(
            id=f"plant{i}",
            name=world.language.name(r, 2, 3),
            form=forms[i % len(forms)],
            texture=r.choice(TEXTURES),
            colour=r.choice(COLOURS),
            trait=r.choice(TRAITS),
            biomes=tuple(r.sample(land, k=min(len(land), r.randint(2, 4)))),
            edible=edible,
            food=r.randint(2, 4) if edible else 0,
            harm=0 if edible else r.randint(2, 5),
        ))
    return out


def growing(flora: list[Plant], biome: str) -> list[Plant]:
    return [p for p in flora if biome in p.biomes]
