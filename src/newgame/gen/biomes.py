"""The kinds of land, and what each costs to cross."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Biome:
    code: int
    name: str
    hours: float | None   # to cross a 4 km tile on flat ground; None = water
    canopy: float         # metres of growth that hide what lies behind
    wooded: bool = False
    open: bool = False


_TABLE = (
    ("sea", None, 0, False, True),
    ("lake", None, 0, False, True),
    ("shore", 1.2, 0, False, True),
    ("marsh", 2.6, 2, False, True),
    ("grassland", 1.0, 1, False, True),
    ("forest", 1.6, 22, True, False),
    ("rainforest", 2.4, 35, True, False),
    ("savanna", 1.0, 2, False, True),
    ("scrub", 1.3, 2, False, True),
    ("desert", 1.4, 0, False, True),
    ("steppe", 1.0, 0.5, False, True),
    ("boreal", 1.7, 18, True, False),
    ("tundra", 1.4, 0.3, False, True),
    ("alpine", 1.5, 0.3, False, True),
    ("rock", 2.2, 0, False, True),
    ("ice", 3.0, 0, False, True),
)

BIOMES = tuple(Biome(i, n, h, c, w, o) for i, (n, h, c, w, o) in enumerate(_TABLE))
CODE = {b.name: b.code for b in BIOMES}
SEA, LAKE, SHORE, MARSH, GRASS, FOREST, RAINFOREST, SAVANNA, SCRUB, DESERT, STEPPE, BOREAL, TUNDRA, ALPINE, ROCK, ICE = range(16)

DRY, SEA_WATER, LAKE_WATER = 0, 1, 2   # what Land.water holds

# Relief of the land round a tile, from the rise and fall within 2 tiles.
RELIEF = ("flat", "rolling", "hills", "mountains", "high mountains")
RELIEF_RANGE = (80, 260, 650, 1300)
