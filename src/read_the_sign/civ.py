"""Civilisations: peoples, their settlements, a simulated history, and roads.

Each people of the planet has its own language. History runs for a few
centuries in coarse steps: peoples found settlements on good land, grow,
and go to war with close neighbours; a settlement that falls becomes a
ruin with a story. The survivors are joined by roads, and signposts stand
where roads meet.
"""

from __future__ import annotations

import heapq
import math
from dataclasses import dataclass

from . import rng
from .lang import Language
from .races import Race, generate_races

YEARS = 300
EPOCH = 25
ROAD_COST = {
    "grassland": 1.0, "beach": 1.2, "forest": 2.0, "taiga": 2.2, "tundra": 1.8, "desert": 2.0,
    "jungle": 3.0, "swamp": 4.0, "hills": 3.0, "mountain": 9.0,
}
GOOD_LAND = ("grassland", "forest", "beach", "taiga", "jungle")


@dataclass
class Culture:
    index: int
    language: Language
    race: Race

    @property
    def name(self) -> str:
        return self.race.name


@dataclass
class Settlement:
    name: str
    pos: tuple[int, int]
    culture: int
    founded: int
    size: int = 1  # grows with time
    fallen: int | None = None  # year it fell
    fallen_to: int | None = None

    @property
    def kind(self) -> str:
        return "town" if self.size >= 4 else "village"


def make_cultures(world, seed: int) -> list[Culture]:
    languages = [world.language] + [Language.generate(rng.derive_seed(seed, "language", str(i))) for i in (1, 2)]
    races = generate_races(rng.derive_seed(seed, "races"), world.language, languages=languages)
    return [Culture(i, languages[i], races[i]) for i in range(3)]


def _site_score(world, pos) -> float:
    x, y = pos
    if world.biome_at(x, y) not in GOOD_LAND:
        return -1
    water = any(n in world.river_at or world.biome_at(*n) in ("ocean", "lake") for n in world.neighbours(x, y))
    return (2.0 if water else 0.5) + (1.0 if world.biome_at(x, y) == "grassland" else 0.0)


def simulate(world, cultures: list[Culture], taken: list[tuple[int, int]]) -> tuple[list[Settlement], list[str]]:
    """Run the history. Returns every settlement ever founded and the chronicle."""
    r = rng.stream(world.seed, "history")
    land = [(x, y) for y in range(world.height) for x in range(world.width) if _site_score(world, (x, y)) > 0]
    r.shuffle(land)
    settlements: list[Settlement] = []
    chronicle: list[str] = []

    def free(pos, spacing=7) -> bool:
        return all(math.dist(pos, p) >= spacing for p in taken + [s.pos for s in settlements])

    # every people starts with a homeland, far from the others
    for c in cultures:
        options = [p for p in land if free(p, 14)]
        if not options:
            options = [p for p in land if free(p)]
        if not options:
            continue
        pos = max(options[:60], key=lambda p: _site_score(world, p))
        s = Settlement(c.language.name(r, 2, 3), pos, c.index, 0, size=2)
        settlements.append(s)
        chronicle.append(f"Year 0: the {c.name} built {s.name}, their first home.")

    for year in range(EPOCH, YEARS + 1, EPOCH):
        alive = [s for s in settlements if s.fallen is None]
        for c in cultures:
            mine = [s for s in alive if s.culture == c.index]
            if not mine:
                continue
            for s in mine:
                if r.random() < 0.35:
                    s.size += 1
            if r.random() < 0.45 and len([s for s in settlements if s.fallen is None]) < 9:
                home = r.choice(mine)
                near = [p for p in land if 5 <= math.dist(p, home.pos) <= 14 and free(p)]
                if near:
                    pos = max(near[:30], key=lambda p: _site_score(world, p))
                    new = Settlement(c.language.name(r, 2, 3), pos, c.index, year)
                    settlements.append(new)
                    chronicle.append(f"Year {year}: settlers from {home.name} founded {new.name}.")
        # wars between close neighbours of different peoples
        alive = [s for s in settlements if s.fallen is None]
        for a in alive:
            for b in alive:
                if a.culture >= b.culture or a.fallen or b.fallen:
                    continue
                if math.dist(a.pos, b.pos) > 16 or r.random() > 0.12:
                    continue
                strong_a = a.size + r.random() * 3
                strong_b = b.size + r.random() * 3
                win, lose = (a, b) if strong_a >= strong_b else (b, a)
                lose.fallen, lose.fallen_to = year, win.culture
                chronicle.append(
                    f"Year {year}: the {cultures[win.culture].name} of {win.name} burned {lose.name} "
                    f"of the {cultures[lose.culture].name}."
                )
        # keep at least one settlement per people
    survivors = [s for s in settlements if s.fallen is None]
    for c in cultures:
        if not any(s.culture == c.index for s in survivors):
            last = max((s for s in settlements if s.culture == c.index), key=lambda s: s.fallen or 0, default=None)
            if last:
                chronicle.append(f"Year {YEARS}: the last {c.name} came back to rebuild {last.name}.")
                last.fallen = None
    chronicle.append(f"Year {YEARS}: the present day.")
    return settlements, chronicle


def road_path(world, a: tuple[int, int], b: tuple[int, int]) -> list[tuple[int, int]]:
    """A cheap path for a road between two places (A*), avoiding water and peaks."""
    frontier = [(0.0, a)]
    came: dict[tuple[int, int], tuple[int, int] | None] = {a: None}
    cost = {a: 0.0}
    while frontier:
        _, cur = heapq.heappop(frontier)
        if cur == b:
            break
        for n in world.neighbours(*cur):
            biome = world.biome_at(*n)
            if biome not in ROAD_COST:
                continue
            step = ROAD_COST[biome] * (1.4 if n[0] != cur[0] and n[1] != cur[1] else 1.0)
            if n in world.river_at:
                step += 2.0  # a ford or a bridge
            new = cost[cur] + step
            if new < cost.get(n, 1e9):
                cost[n] = new
                came[n] = cur
                heapq.heappush(frontier, (new + math.dist(n, b), n))
    if b not in came:
        return []
    path = [b]
    while came[path[-1]] is not None:
        path.append(came[path[-1]])  # type: ignore[arg-type]
    return path[::-1]


def build_roads(world, places: list[tuple[int, int]]) -> set[tuple[int, int]]:
    """Join the settlements with a spanning tree of roads (closest pairs first)."""
    roads: set[tuple[int, int]] = set()
    if len(places) < 2:
        return roads
    joined = {places[0]}
    rest = set(places[1:])
    while rest:
        a, b = min(((a, b) for a in joined for b in rest), key=lambda ab: math.dist(*ab))
        path = road_path(world, a, b)
        roads.update(path)
        joined.add(b)
        rest.discard(b)
    return roads
