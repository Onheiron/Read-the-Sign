"""What the character perceives: line of sight, facts, and the perception roll.

The world knows everything. gather_facts lists what could be seen from a
spot; roll decides which of those facts make it into the description,
from distance, salience, Perception and Luck.
"""

from __future__ import annotations

import math
import random
from collections import Counter
from dataclasses import dataclass, field

from .character import Character
from .world import DIRS, TALL_COVER, WATER, World

RELIEF = {"hills": 1, "mountain": 2, "peak": 3}
RELIEF_SALIENCE = {"hills": 0.5, "mountain": 0.8, "peak": 0.95}
ROAD_SALIENCE = 0.5
LANDMARK_SALIENCE = {"ruin": 0.75, "stone": 0.55, "signpost": 0.35, "village": 0.9, "town": 0.95}
EYE_HEIGHT = 0.03
COVER_HEIGHT = 0.03
LOS_TOLERANCE = 0.01


@dataclass
class Fact:
    id: str
    kind: str  # here, river_here, landmark_here, relief, water, land, river, landmark
    subject: str  # biome, relief or landmark kind, river name
    direction: str | None = None
    distance: float = 0.0
    salience: float = 1.0
    pos: tuple[int, int] | None = None
    detailed: bool = False
    data: dict = field(default_factory=dict)


def sight_radius(world: World, pos: tuple[int, int], character: Character) -> int:
    x, y = pos
    radius = 4 + character.stats["Perception"] // 2 + character.sight_bonus
    biome = world.biome_at(x, y)
    radius += {"hills": 3, "mountain": 6, "peak": 9}.get(biome, 0)
    if biome in TALL_COVER:
        radius -= 2
    return max(2, radius)


def _height(world: World, x: int, y: int) -> float:
    h = max(world.alt[y][x], 0.42)
    if world.biome_at(x, y) in TALL_COVER:
        h += COVER_HEIGHT
    return h


def visible_tiles(world: World, pos: tuple[int, int], radius: int) -> set[tuple[int, int]]:
    x0, y0 = pos
    eye = max(world.alt[y0][x0], 0.42) + EYE_HEIGHT
    seen = {pos}
    for ty in range(y0 - radius, y0 + radius + 1):
        for tx in range(x0 - radius, x0 + radius + 1):
            if not world.inside(tx, ty) or (tx, ty) == pos:
                continue
            if math.dist(pos, (tx, ty)) > radius + 0.5:
                continue
            target = max(world.alt[ty][tx], 0.42)
            n = max(abs(tx - x0), abs(ty - y0))
            clear = True
            for i in range(1, n):
                t = i / n
                px = round(x0 + (tx - x0) * t)
                py = round(y0 + (ty - y0) * t)
                if _height(world, px, py) > eye + (target - eye) * t + LOS_TOLERANCE:
                    clear = False
                    break
            if clear:
                seen.add((tx, ty))
    return seen


def gather_facts(world: World, pos: tuple[int, int], radius: int) -> list[Fact]:
    x, y = pos
    facts = [Fact("here", "here", world.biome_at(x, y))]
    if pos in world.river_at:
        river = world.river_at[pos]
        facts.append(Fact("river_here", "river_here", river.name, data={"river": river.name}))
    if pos in world.landmarks:
        lm = world.landmarks[pos]
        facts.append(Fact("landmark_here", "landmark_here", lm.kind, pos=pos))
    if pos in world.roads:
        facts.append(Fact("road_here", "road_here", "road", pos=pos))

    seen = visible_tiles(world, pos, radius)
    sectors: dict[str, list[tuple[int, int]]] = {}
    for tile in seen:
        if math.dist(pos, tile) < 1.5:
            continue
        d = world.direction_to(pos, tile)
        if d:
            sectors.setdefault(d, []).append(tile)

    def nearest(ts: list[tuple[int, int]]) -> tuple[int, int]:
        return min(ts, key=lambda tile: math.dist(pos, tile))

    for d, tiles in sectors.items():
        relief = [t for t in tiles if world.biome_at(*t) in RELIEF]
        if relief:
            top = max(RELIEF[world.biome_at(*t)] for t in relief)
            kind = next(k for k, v in RELIEF.items() if v == top)
            tile = nearest([t for t in relief if world.biome_at(*t) == kind])
            facts.append(Fact(f"relief:{d}", "relief", kind, d, math.dist(pos, tile), RELIEF_SALIENCE[kind], tile))
        water = [t for t in tiles if world.biome_at(*t) in WATER]
        if water:
            tile = nearest(water)
            facts.append(Fact(f"water:{d}", "water", world.biome_at(*tile), d, math.dist(pos, tile), 0.8, tile))
        road = [t for t in tiles if t in world.roads]
        if road and pos not in world.roads:
            tile = nearest(road)
            facts.append(Fact(f"road:{d}", "road", "road", d, math.dist(pos, tile), 0.5, tile))
        land = [t for t in tiles if world.biome_at(*t) not in WATER and world.biome_at(*t) not in RELIEF]
        # every kind of land in sight is seen, not just the most of it (Carlo: a few forest tiles in sight are told)
        for i, (biome, _) in enumerate(Counter(world.biome_at(*t) for t in land).most_common()):
            tile = nearest([t for t in land if world.biome_at(*t) == biome])
            fid = f"land:{d}" if i == 0 else f"land:{d}:{biome}"
            facts.append(Fact(fid, "land", biome, d, math.dist(pos, tile), 0.6, tile))

    facts = _merge_neighbours(world, facts)

    rivers: dict[str, tuple[int, int]] = {}
    for tile in seen:
        if tile in world.river_at and tile != pos and world.biome_at(*tile) not in WATER:
            name = world.river_at[tile].name
            if name not in rivers or math.dist(pos, tile) < math.dist(pos, rivers[name]):
                rivers[name] = tile
    for name, tile in rivers.items():
        if pos in world.river_at and world.river_at[pos].name == name:
            continue
        d = world.direction_to(pos, tile)
        facts.append(Fact(f"river:{name!s}", "river", name, d, math.dist(pos, tile), 0.6, tile))

    for tile in seen:
        if tile != pos and tile in world.landmarks:
            lm = world.landmarks[tile]
            d = world.direction_to(pos, tile)
            fid = f"landmark:{tile[0]},{tile[1]}"
            facts.append(Fact(fid, "landmark", lm.kind, d, math.dist(pos, tile), LANDMARK_SALIENCE[lm.kind], tile))
    return facts


def _adjacent(a: str, b: str) -> bool:
    names = list(DIRS)
    return abs(names.index(a) - names.index(b)) in (0, 1, 7)


def _merge_neighbours(world: World, facts: list[Fact]) -> list[Fact]:
    """The same hills seen in two neighbouring directions are one sight, not two."""
    out: list[Fact] = []
    for f in sorted(facts, key=lambda f: f.distance):
        if f.direction and any(
            k.kind == f.kind and k.subject == f.subject and k.direction and _adjacent(k.direction, f.direction)
            for k in out
        ):
            continue
        out.append(f)
    return out


TERRAIN = ("relief", "water", "road", "land", "river", "landmark")  # what is in sight is always seen


def roll(facts: list[Fact], character: Character, radius: int, r: random.Random) -> list[str]:
    """Which facts make it into the description. Returns fact ids, '+' marking a detailed one.

    The land, the water, the roads and the places in sight are always seen (Carlo); the roll only decides what
    more you notice about them (the detail)."""
    bonus = 0.06 * character.mod("Perception") + 0.03 * character.mod("Luck")
    kept = []
    for f in sorted(facts, key=lambda f: f.id):
        score = r.random() + bonus
        if f.distance == 0:
            kept.append(f.id + ("+" if score > 0.6 else ""))
            continue
        difficulty = 0.05 + 0.55 * min(1.0, f.distance / max(radius, 1)) + 0.4 * (1 - f.salience)
        if f.kind in TERRAIN:
            kept.append(f.id + ("+" if score - difficulty > 0.3 else ""))
        elif score >= difficulty:
            kept.append(f.id + ("+" if score - difficulty > 0.45 else ""))
    return kept


def resolve(facts: list[Fact], ids: list[str]) -> list[Fact]:
    """The facts named by a roll, in the roll's order, with their detail flag."""
    by_id = {f.id: f for f in facts}
    out = []
    for key in ids:
        fid = key.rstrip("+")
        if fid in by_id:
            f = by_id[fid]
            out.append(Fact(**{**f.__dict__, "detailed": key.endswith("+")}))
    return out
