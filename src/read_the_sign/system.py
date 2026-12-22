"""The star system your ship sails (M11, flag `system`; Carlo: "generate the whole system at the first start, seven planets
with their moons; from the system you choose a planet; the ship scans it for the adventures and the civilised peoples").

Everything comes from the system's seed, made once and kept in the profile:
- the star (maybe a close twin, maybe a far companion: `alien.make_stars`) and seven planets on their orbits. How much light
  a planet gets from its star sets its kind (scorched, desert, jungle, temperate, ocean, tundra, frozen), which sets its
  warmth from equator to pole, how wet it is and how much of it is sea; its size sets gravity, air and moons; its orbit
  the length of its year;
- each planet's surface, a coarse map of the whole globe (`Surface`: height, warmth by latitude, wetness, what covers it);
- each planet's peoples (2 to 4: language, race, homes, dress, craft, customs; `Body.peoples`), each at home in a
  climate of its own;
- the sites where your help is needed (`Body.sites`, 3 to 5): places on the surface far apart and of unlike climates,
  each with its latitude, warmth, wetness and the lie of its land (island, archipelago, coast, inland, highland), and
  the peoples that live there (one to three, those whose home climate is nearest). A landing builds the site's region
  from all that (world.World with `site`), and its plants and animals are those of the planet that fit its land.
A run keeps where it is as `RunState.site` = [system seed, planet, site]; `world_for(state)` builds its world.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from functools import lru_cache

from . import alien, genesis, rng
from .lang import Language
from .noise import fractal
from .world import World, lowland

PLANETS = 7
KINDS = genesis.KINDS  # what the bridge calls a world (genesis.py): its colour on the system map, and a line about it
SHAPES = {
    "island": "an island in the open sea",
    "archipelago": "a scatter of islands",
    "coast": "a stretch of coast, the land running inland",
    "inland": "a land far from the sea, lakes and rivers its only water",
    "highland": "a high country of hills and peaks",
    "sea": "islets in a sea that covers nearly everything, its towns on the liquid or under it",  # M29 (fluids.py)
}
# a lifeless world's land: what would be green is bare
BARE = {"grassland": "badlands", "forest": "badlands", "jungle": "badlands", "taiga": "tundra", "swamp": "beach",
        "savanna": "desert", "mangrove": "beach"}
MAP_W, MAP_H = 64, 22  # the surface map: longitude across, latitude down


@dataclass(frozen=True)
class People:
    """A people of a planet, the same wherever you meet them."""

    index: int
    language_seed: int
    home: tuple[float, float]  # the warmth and wetness they are at home in


@dataclass(frozen=True)
class Site:
    """A place on a planet where your help is needed: a landing builds its region (world.World)."""

    system_seed: int
    planet: int
    index: int
    name: str
    cell: tuple[int, int]  # where on the surface map
    lat: float  # -1 north pole .. 1 south pole
    heat: float  # warmth at its middle (0..1)
    wet: float  # wetness shift (-0.5..0.5)
    shape: str
    peoples: tuple[int, ...]  # planet peoples living here, the most at home first

    @property
    def seed(self) -> int:
        return rng.derive_seed(self.system_seed, "site", str(self.planet), str(self.index))

    @property
    def body(self) -> Body:
        return system(self.system_seed).bodies[self.planet]

    @property
    def ref(self) -> list[int]:
        return [self.system_seed, self.planet, self.index]

    def language(self) -> Language:
        if not self.peoples:  # a dead world (M19)
            return dead_language(self.body)
        return Language.generate(self.body.peoples[self.peoples[0]].language_seed)

    def climate(self) -> str:
        t = "scorching" if self.heat > 0.85 else "hot" if self.heat > 0.65 else "mild" if self.heat > 0.4 else \
            "cold" if self.heat > 0.2 else "freezing"
        w = "wet" if self.wet > 0.12 else "dry" if self.wet < -0.12 else ""
        return f"{t} and {w}" if w else t

    def event_seed(self, visits: int) -> int:
        """The adventure waiting at the next landing here (the scan shows it; a new one after every landing)."""
        return rng.derive_seed(self.seed, "visit", str(visits))


@dataclass(frozen=True)
class Surface:
    alt: tuple[tuple[float, ...], ...]  # 0 = sea level, 1 = the highest peak
    temp: tuple[tuple[float, ...], ...]
    wet: tuple[tuple[float, ...], ...]
    biome: tuple[tuple[str, ...], ...]


@dataclass(frozen=True)
class Body:
    """A planet of the system."""

    system_seed: int
    index: int
    name: str
    kind: str
    orbit: float  # in units of the orbit where light is as at home
    size: str  # small, medium, large
    angle: float  # where on its orbit, at the first start
    planet: alien.Planet
    attempt: int = 0  # which of the systems the ship looked at (system())

    @property
    def seed(self) -> int:
        if self.attempt:
            return rng.derive_seed(self.system_seed, "planet", str(self.index), str(self.attempt))
        return rng.derive_seed(self.system_seed, "planet", str(self.index))

    @property
    def genesis(self) -> genesis.Genesis:
        return self.planet.genesis

    @property
    def ref(self) -> str:
        """The planet as a key (reputation, records)."""
        return f"{self.system_seed}:{self.index}"

    def blurb(self) -> str:
        return KINDS[self.kind][1]

    @property
    def peoples(self) -> tuple[People, ...]:
        return _peoples(self.system_seed, self.index)

    @property
    def surface(self) -> Surface:
        return _surface(self.system_seed, self.index)

    @property
    def sites(self) -> tuple[Site, ...]:
        return _sites(self.system_seed, self.index)


@dataclass(frozen=True)
class System:
    seed: int
    name: str
    stars: tuple[alien.Star, ...]
    bodies: tuple[Body, ...]
    language_seed: int
    hole: alien.Star | None = None  # a black hole far out (alien.make_hole), rarely


TRIES = 60  # systems the ship looks at before it picks one with peoples on at least `PEOPLED` of its worlds
PEOPLED = 2


@lru_cache(maxsize=4)
def system(seed: int) -> System:
    """The system your ship chose: the first of the systems it looked at whose worlds carry minds on at least two of them
    (Carlo: you go where there is someone to help); the others stay as their past made them."""
    best = None
    for attempt in range(TRIES):
        made = _system(seed, attempt)
        n = sum(b.genesis.life >= 5 for b in made.bodies)
        if best is None or n > best[0]:
            best = (n, made)
        if n >= PEOPLED:
            break
    return best[1]


def _system(seed: int, attempt: int) -> System:
    language_seed = rng.derive_seed(seed, "system", "language")
    language = Language.generate(language_seed)
    r = rng.stream(seed, "system") if attempt == 0 else rng.stream(seed, "system", str(attempt))
    fresh = alien.namer(r, language, (2, 3), 5)
    stars = alien.make_stars(r, fresh)
    light = sum(s.brightness for s in stars if s.kind != "wide")
    hole = alien.make_hole(rng.stream(seed, "hole", str(attempt)), language)
    age = genesis.star_age(rng.stream(seed, "star-age", str(attempt)), stars[0].colour)
    # the orbits, inside out, each about a third further than the one before; light as at home falls on the third,
    # fourth or fifth, so a system has its mild worlds between the scorched and the frozen ones
    home = math.sqrt(light)
    at = r.choice([2, 3, 3, 4])
    orbits = [home * r.uniform(0.95, 1.05) * (1.33 + r.uniform(-0.05, 0.05)) ** (i - at) for i in range(PLANETS)]
    bodies = []
    for i, a in enumerate(orbits):
        warmth = (light / a**2) ** 0.25  # 1 = as at home
        size = r.choices(["small", "medium", "large"], weights=[3, 4, 2])[0]
        gravity = round({"small": r.uniform(0.45, 0.8), "medium": r.uniform(0.8, 1.2), "large": r.uniform(1.2, 1.7)}[size], 1)
        moons = r.choices([0, 1, 2], weights=[3, 3, 1])[0] if size == "small" else \
            r.choices([0, 1, 2, 3], weights=[1, 4, 3, 1])[0] if size == "medium" else r.choices([1, 2, 3, 4], weights=[2, 3, 3, 2])[0]
        year = max(8, min(90, round(22 * (a / home) ** 1.5)))
        index_seed = rng.derive_seed(seed, "planet", str(i)) if attempt == 0 else rng.derive_seed(seed, "planet", str(i), str(attempt))
        tilt = rng.stream(index_seed, "tilt").random()
        past = genesis.make(index_seed, stars[0].colour, age, round(warmth, 3), size, gravity, moons, round(tilt, 3))
        air = "thin" if past.pressure < 0.5 else "thick" if past.pressure > 2.5 else "normal"
        planet = alien.make_planet(rng.stream(index_seed, "planet"), stars, fresh, moons=moons, year_days=year,
                                   gravity=gravity, air=air, past=past, tilt=tilt, hole=hole)
        bodies.append(Body(seed, i, fresh(), past.kind, round(a / home, 2), size, r.uniform(0, 2 * math.pi), planet, attempt))
    return System(seed, fresh(), stars, tuple(bodies), language_seed, hole)


@lru_cache(maxsize=16)
def _peoples(system_seed: int, index: int) -> tuple[People, ...]:
    body = system(system_seed).bodies[index]
    seed = body.seed
    r = rng.stream(seed, "peoples")
    past = body.genesis
    if past.life < 5:
        return ()  # no minds came out of its past (genesis.py)
    n = r.choices([2, 3, 4], weights=[3, 3, 2])[0]
    eq, pole, shift, _sea = genesis.climate(past)
    out = []
    for i in range(n):
        home = (max(0.05, min(1.0, r.uniform(min(eq, pole), max(eq, pole)))), max(-0.4, min(0.4, shift + r.uniform(-0.3, 0.3))))
        out.append(People(i, rng.derive_seed(seed, "people", str(i)), home))
    return tuple(out)


def dead_language(body: Body) -> Language:
    """The tongue of the ones before (M19): what is carved in their ruins, and what the sites of a dead world are called."""
    return Language.generate(rng.derive_seed(body.seed, "gone", "language"))


@lru_cache(maxsize=16)
def gone_culture(system_seed: int, index: int):
    """The ones before of a dead world as a civ.Culture (pid -2: nobody of theirs is alive), or None."""
    from . import civ
    from .races import generate_races

    body = system(system_seed).bodies[index]
    g = body.genesis
    if not g.gone:
        return None
    lang = dead_language(body)
    race = generate_races(rng.derive_seed(body.seed, "gone", "race"), lang, count=1, languages=[lang])[0]
    from . import tech

    homes, dress, craft = tech.ways(rng.stream(body.seed, "gone", "ways"), g.gone_path or "fire", g.gone_peak, g.gone_peak, {})
    return civ.Culture(0, lang, race, homes, dress, (), craft, pid=-2, tech=g.gone_peak, peak=g.gone_peak, path=g.gone_path or "fire")


def planet_cultures(body: Body) -> list:
    """The planet's peoples as civ.Cultures (index = the planet's own numbering)."""
    return list(_cultures(body.system_seed, body.index))


@lru_cache(maxsize=16)
def _cultures(system_seed: int, index: int) -> tuple:
    from . import civ

    body = system(system_seed).bodies[index]
    if not body.peoples:
        return ()
    return tuple(civ.peoples_of(body.seed, [Language.generate(p.language_seed) for p in body.peoples], body.genesis))


@lru_cache(maxsize=16)
def _surface(system_seed: int, index: int) -> Surface:
    body = system(system_seed).bodies[index]
    eq, pole, shift, sea = genesis.climate(body.genesis)
    bare = body.genesis.life < 4  # nothing grows on its land
    raw = fractal(body.seed, "surface", MAP_W, MAP_H, cell=9, octaves=4)
    wet = fractal(body.seed, "surface-wet", MAP_W, MAP_H, cell=7, octaves=3)
    heat = fractal(body.seed, "surface-heat", MAP_W, MAP_H, cell=12, octaves=2)
    flat = sorted(v for row in raw for v in row)
    level = flat[min(len(flat) - 1, int(len(flat) * sea))]
    top = max(flat[-1] - level, 1e-6)
    alt, temp, wets, biome = [], [], [], []
    for y in range(MAP_H):
        lat = abs(y - (MAP_H - 1) / 2) / ((MAP_H - 1) / 2)  # 0 at the equator, 1 at a pole
        arow, trow, wrow, brow = [], [], [], []
        for x in range(MAP_W):
            a = (raw[y][x] - level) / top
            t = pole + (eq - pole) * (1 - lat**1.3) + 0.15 * (heat[y][x] - 0.5) - max(0.0, a) * 0.45
            m = max(0.0, min(1.0, wet[y][x] + shift))
            arow.append(round(a, 3))
            trow.append(round(t, 3))
            wrow.append(round(m, 3))
            if a < 0:
                b = "glacier" if t < 0.05 else "ocean"
            elif a > 0.82:
                b = "peak"
            elif a > 0.62:
                b = "mountain"
            elif a > 0.42:
                b = "hills"
            else:
                b = lowland(max(0.0, min(1.0, t)), m, a < 0.08, True)
                if bare:
                    b = BARE.get(b, b)
            brow.append(b)
        alt.append(tuple(arow))
        temp.append(tuple(trow))
        wets.append(tuple(wrow))
        biome.append(tuple(brow))
    return Surface(tuple(alt), tuple(temp), tuple(wets), tuple(biome))


def _wrap(a: tuple[int, int], b: tuple[int, int]) -> float:
    dx = abs(a[0] - b[0])
    return math.hypot(min(dx, MAP_W - dx) / 2, a[1] - b[1])  # a cell is twice as wide as it is tall


@lru_cache(maxsize=16)
def _sites(system_seed: int, index: int) -> tuple[Site, ...]:
    body = system(system_seed).bodies[index]
    dead = not body.peoples
    if dead and not (body.genesis.gone or body.genesis.strange):
        return ()  # nothing down there but rock: no reason to land (M19: the ones before, or something strange, are)
    s = body.surface
    r = rng.stream(body.seed, "sites")
    land = [(x, y) for y in range(2, MAP_H - 2) for x in range(MAP_W)
            if s.alt[y][x] >= 0 and s.biome[y][x] not in ("glacier", "peak") and 0.02 < s.temp[y][x]]
    if not land:  # an ice world: its least frozen land
        land = sorted(((x, y) for y in range(MAP_H) for x in range(MAP_W) if s.alt[y][x] >= 0),
                      key=lambda c: -s.temp[c[1]][c[0]])[:40]
    r.shuffle(land)
    n = r.choice([2, 3, 3]) if dead else r.choice([3, 4, 4, 5])
    picked: list[tuple[int, int]] = []
    for _ in range(n):
        def score(c):  # far from the others, and of a climate unlike theirs
            if not picked:
                return r.random()
            return min(_wrap(c, p) / 20 + abs(s.temp[c[1]][c[0]] - s.temp[p[1]][p[0]]) * 2
                       + abs(s.wet[c[1]][c[0]] - s.wet[p[1]][p[0]]) for p in picked)
        best = max(land[:300], key=score, default=None)
        if best is None or (picked and min(_wrap(best, p) for p in picked) < 5):
            break
        picked.append(best)
    peoples = body.peoples
    namers: dict[int, object] = {}
    used: set[str] = set()
    out = []
    for i, (x, y) in enumerate(picked):
        heat, wet = max(0.03, min(1.0, s.temp[y][x] + 0.45 * max(0.0, s.alt[y][x]))), s.wet[y][x] - 0.5  # as at the sea's level
        if dead:  # named in the tongue of the ones before, or in the ship's own words for what it found
            fresh = namers.setdefault(-1, alien.namer(r, dead_language(body), (2, 3), 4))
            name = next((n for n in (fresh() for _ in range(8)) if n not in used), "")
            used.add(name)
            out.append(Site(system_seed, index, i, name, (x, y), round((y - (MAP_H - 1) / 2) / ((MAP_H - 1) / 2), 2),
                            round(heat, 3), round(wet, 3), _shape(s, x, y), ()))
            continue
        near = sorted(peoples, key=lambda p: abs(p.home[0] - heat) + 0.6 * abs(p.home[1] - wet) + r.uniform(0, 0.15))
        count = min(len(near), r.choices([1, 2, 3], weights=[3, 4, 2])[0])
        fresh = namers.setdefault(near[0].index, alien.namer(r, Language.generate(near[0].language_seed), (2, 3), 4))
        name = next((n for n in (fresh() for _ in range(8)) if n not in used), "")
        used.add(name)
        out.append(Site(system_seed, index, i, name, (x, y), round((y - (MAP_H - 1) / 2) / ((MAP_H - 1) / 2), 2),
                        round(heat, 3), round(wet, 3), _sea(body) or _shape(s, x, y), tuple(p.index for p in near[:count])))
    return tuple(out)


def _sea(body) -> str:
    """M29 (fluids.py): on an ocean world every site is islets in a sea that covers nearly all."""
    g = getattr(body.planet, "genesis", None)
    return "sea" if g is not None and (g.kind == "ocean" or g.sea >= 0.85) else ""


def _shape(s: Surface, x: int, y: int) -> str:
    """The lie of the land around a site, from the cells around it."""
    around = [((x + dx) % MAP_W, y + dy) for dx in range(-4, 5) for dy in range(-2, 3) if 0 <= y + dy < MAP_H]
    sea = sum(1 for cx, cy in around if s.alt[cy][cx] < 0) / len(around)
    high = sum(1 for cx, cy in around if s.alt[cy][cx] > 0.42) / len(around)
    if sea > 0.6:
        return "archipelago"
    if sea > 0.35:
        return "island"
    if high > 0.4:
        return "highland"
    if sea > 0.08:
        return "coast"
    return "inland"


def site_of(ref) -> Site | None:
    """The site a run is at ([system seed, planet, site]), or None for the island worlds of before."""
    if not ref:
        return None
    seed, planet, index = (int(v) for v in ref)
    return system(seed).bodies[planet].sites[index]


def world_for(state) -> World:
    """The world of a run: its site's region, or the lone island of its build seed."""
    from . import changes

    world = World(state.build_seed, site_of(getattr(state, "site", None)))
    return changes.apply(world, getattr(state, "site_changes", [])) if getattr(state, "site_changes", None) else world


def seeds(arg: str) -> tuple[int, list[int]]:
    """A build seed as tools take it: a lone island's number, or a site as SYSTEM:PLANET:SITE. Returns (build seed, site)."""
    if ":" not in arg:
        return int(arg), []
    ref = [int(v) for v in arg.split(":")]
    site = site_of(ref)
    assert site is not None
    return site.seed, ref
