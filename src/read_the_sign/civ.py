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
from dataclasses import dataclass, replace

from . import features, marks, rng
from .lang import Language
from .races import Race, generate_races

YEARS = 300
EPOCH = 25
ROAD_COST = {
    "grassland": 1.0, "beach": 1.2, "forest": 2.0, "taiga": 2.2, "tundra": 1.8, "desert": 2.0,
    "jungle": 3.0, "swamp": 4.0, "hills": 3.0, "mountain": 9.0,
    "savanna": 1.2, "badlands": 3.0, "mangrove": 4.5, "glacier": 6.0,
}
GOOD_LAND = ("grassland", "forest", "beach", "taiga", "jungle", "savanna")


HOMES = ["domes of fused glass", "houses on tall stilts", "towers of stacked stone", "burrows with round doors",
         "tents of stretched hide", "halls walled with giant shells", "houses woven from living plants", "terraces cut into the rock"]
DRESS = ["long hooded robes", "paint and little else", "layered, many-coloured scarves", "harnesses hung with beads",
         "masks of carved shell", "coats of overlapping scales", "loose white wraps", "rings of beaten copper"]
CUSTOMS = ["greet strangers by touching foreheads", "never speak while eating", "sing to their dead every evening",
           "trade only by barter, never by coin", "keep bright, chattering birds in every house", "wear a token of each ancestor",
           "settle quarrels with riddles", "leave food out for the Ancients", "count the days by the moons, not the suns",
           "paint the doors of the newly married"]
CRAFTS = ["glass beads", "dyed cloth", "carved bone", "bitter tea", "copper tools", "fermented roots", "woven mats", "smoked meat"]


@dataclass
class Culture:
    index: int
    language: Language
    race: Race
    homes: str = ""
    dress: str = ""
    customs: tuple[str, ...] = ()
    craft: str = ""
    pid: int = -1  # which people of the planet it is (star system), -1 on a lone island world
    tech: int = 1  # M18: how far they have come (tech.LEVELS), how far they once were, by fire or by growth
    peak: int = 1
    path: str = "fire"

    @property
    def name(self) -> marks.Name:
        return marks.Name(self.race.name, "people", str(self.index))

    def look(self) -> str:
        """How one of them looks at a glance."""
        body = self.race.body.split(",")[0]
        return f"{body}, in {self.dress}"


@dataclass
class Settlement:
    name: str
    pos: tuple[int, int]
    culture: int
    founded: int
    size: int = 1  # grows with time
    fallen: int | None = None  # year it fell
    fallen_to: int | None = None
    peoples: list[int] | None = None  # who lives there, the biggest group first (flag "peoples")

    def __post_init__(self) -> None:
        self.name = marks.Name(self.name, "place", f"{self.pos[0]},{self.pos[1]}")

    @property
    def kind(self) -> str:
        return "town" if self.size >= 4 else "village"


def make_cultures(world, seed: int) -> list[Culture]:
    languages = [world.language] + [Language.generate(rng.derive_seed(seed, "language", str(i))) for i in (1, 2)]
    races = generate_races(rng.derive_seed(seed, "races"), world.language, languages=languages)
    cultures = [Culture(i, languages[i], races[i]) for i in range(3)]
    r = rng.stream(seed, "ways")  # a stream of its own, so the rest of the planet does not change
    homes, dress, crafts = r.sample(HOMES, 3), r.sample(DRESS, 3), r.sample(CRAFTS, 3)
    customs = r.sample(CUSTOMS, 6)
    for c in cultures:
        c.homes, c.dress, c.craft = homes[c.index], dress[c.index], crafts[c.index]
        c.customs = tuple(customs[2 * c.index: 2 * c.index + 2])
    return cultures


def peoples_of(seed: int, languages: list[Language], past=None) -> list[Culture]:
    """The peoples of a planet of the star system (one per language), the same at every site where you meet them. How
    they live follows how far they have come (tech.py, from the planet's past: `past` is its genesis.Genesis)."""
    from . import tech

    races = generate_races(rng.derive_seed(seed, "races"), languages[0], count=len(languages), languages=languages)
    r = rng.stream(seed, "ways")
    n = len(languages)
    customs = r.sample(CUSTOMS, 2 * n)
    path = (past.path if past is not None else "") or "fire"
    lv = tech.levels(rng.stream(seed, "tech"), past.tech, past.peak, n) if past is not None and past.path else [(1, 1)] * n
    out, taken = [], {}
    for i in range(n):
        h, d, c = tech.ways(rng.stream(seed, "ways", str(i)), path, lv[i][0], lv[i][1], taken)
        out.append(Culture(i, languages[i], races[i], h, d, tuple(customs[2 * i: 2 * i + 2]), c,
                           tech=lv[i][0], peak=lv[i][1], path=path))
    return out


def site_cultures(site) -> list[Culture]:
    """The peoples living at a site, numbered for its world (0 = the most at home), each still the planet's people."""
    from .system import planet_cultures

    every = planet_cultures(site.body)
    out = []
    for i, p in enumerate(site.peoples):
        c = every[p]
        out.append(replace(c, index=i, pid=p))
    return out


def _site_score(world, pos) -> float:
    x, y = pos
    if world.biome_at(x, y) not in GOOD_LAND:
        return -1
    water = any(n in world.river_at or world.biome_at(*n) in ("ocean", "lake") for n in world.neighbours(x, y))
    return (2.0 if water else 0.5) + (1.0 if world.biome_at(x, y) in ("grassland", "savanna") else 0.0)


def simulate(world, cultures: list[Culture], taken: list[tuple[int, int]]) -> tuple[list[Settlement], list[str]]:
    """Run the history. Returns every settlement ever founded and the chronicle."""
    r = rng.stream(world.seed, "history")
    land = [(x, y) for y in range(world.height) for x in range(world.width) if _site_score(world, (x, y)) > 0]
    r.shuffle(land)
    settlements: list[Settlement] = []
    chronicle: list[str] = []
    history: list[dict] = []  # M34: every event as data, `i` = its line in the chronicle (tales.py tells it)

    def event(kind: str, year: int, a, b, place, home="") -> None:
        history.append({"i": len(chronicle), "kind": kind, "year": year, "a": a, "b": b, "place": place, "home": home})
    mixing = features.enabled("peoples")
    mr = rng.stream(world.seed, "migrations")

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
        s = Settlement(c.language.name(r, 2, 3), pos, c.index, 0, size=2, peoples=[c.index])
        settlements.append(s)
        event("first", 0, c.index, None, s.name)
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
                    new = Settlement(c.language.name(r, 2, 3), pos, c.index, year, peoples=[c.index])
                    settlements.append(new)
                    event("founded", year, c.index, None, new.name, home.name)
                    chronicle.append(f"Year {year}: settlers from {home.name} founded {new.name}.")
        # peaceful migrations: families of one people move to a growing town of another
        if mixing:
            for s in [s for s in settlements if s.fallen is None and s.size >= 3]:
                if mr.random() < 0.1:
                    other = mr.choice([c.index for c in cultures if c.index not in s.peoples] or [s.culture])
                    if other not in s.peoples:
                        s.peoples.append(other)
                        event("families", year, s.culture, other, s.name)
                        chronicle.append(f"Year {year}: families of the {cultures[other].name} came to live in {s.name}.")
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
                if mixing and lose.size >= 2 and r.random() < 0.4:
                    # conquered, not burned: the winners move in and the town is shared from now on
                    if win.culture not in lose.peoples:
                        lose.peoples.insert(0, win.culture)
                    lose.size = max(1, lose.size - 1)
                    event("took", year, win.culture, lose.culture, lose.name, win.name)
                    chronicle.append(f"Year {year}: the {cultures[win.culture].name} of {win.name} took {lose.name} "
                                     f"from the {cultures[lose.culture].name}, and settled among them.")
                    continue
                lose.fallen, lose.fallen_to = year, win.culture
                event("burned", year, win.culture, lose.culture, lose.name, win.name)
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
                event("rebuilt", YEARS, c.index, None, last.name)
                chronicle.append(f"Year {YEARS}: the last {c.name} came back to rebuild {last.name}.")
                last.fallen = None
    chronicle.append(f"Year {YEARS}: the present day.")
    world.history = history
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


def build_roads(world, places: list[tuple[int, int]], ways: list | None = None) -> set[tuple[int, int]]:
    """Join the settlements with a spanning tree of roads (closest pairs first). `ways` gets each road as it runs, from
    one settlement to the other (to follow a road you stand on: `World.road_ahead`)."""
    roads: set[tuple[int, int]] = set()
    if len(places) < 2:
        return roads
    joined = {places[0]}
    rest = set(places[1:])
    while rest:
        a, b = min(((a, b) for a in joined for b in rest), key=lambda ab: math.dist(*ab))
        path = road_path(world, a, b)
        roads.update(path)
        if ways is not None:
            ways.append([a, *[t for t in path if t != a]])
        joined.add(b)
        rest.discard(b)
    return roads
