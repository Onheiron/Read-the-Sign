"""Planet generation: altitude, climate, biomes, rivers, landmarks.

Everything is derived from the build seed, so a planet can be rebuilt
from its seed alone and never needs to be saved.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from . import marks, rng
from .lang import Language
from .noise import fractal

WIDTH = 64
HEIGHT = 64
SEA_LEVEL = 0.42

DIRS = {
    "north": (0, -1),
    "northeast": (1, -1),
    "east": (1, 0),
    "southeast": (1, 1),
    "south": (0, 1),
    "southwest": (-1, 1),
    "west": (-1, 0),
    "northwest": (-1, -1),
}

WATER = {"ocean", "lake"}
SETTLEMENTS = {"village", "town"}
TALL_COVER = {"forest", "jungle", "taiga", "mangrove"}
RELIEF_BIOMES = {"mountain", "peak"}
GENTLE = {"grassland", "forest", "beach", "hills", "savanna"}  # where people camp by the road


@dataclass
class Landmark:
    kind: str  # ruin, stone, signpost, village
    name: str
    pos: tuple[int, int]
    inscription: list[str] = field(default_factory=list)  # concepts, written in the planet language
    points_to: tuple[int, int] | None = None
    culture: int | None = None  # which people built it (civ)
    ancient: bool = True  # ruins of the Ancients, as opposed to fallen towns
    story: str = ""  # what history says about it
    peoples: tuple[int, ...] = ()  # who lives there now, the biggest group first (flag "peoples")

    def __post_init__(self) -> None:
        if self.kind != "signpost":  # a signpost is not a place with a name of its own
            self.name = marks.Name(self.name, "place", f"{self.pos[0]},{self.pos[1]}")


@dataclass
class River:
    name: str
    path: list[tuple[int, int]]  # source to mouth

    def __post_init__(self) -> None:
        self.name = marks.Name(self.name, "river", str(self.name))


def lowland(t: float, m: float, low: bool, rich: bool = False) -> str:
    """What covers land below the hills, by warmth `t` and wetness `m` (0..1); `low`: close to the sea's level. `rich`: the
    regions of the star system (M11), whose climates run further, add glacier (the coldest), badlands (the hottest and
    driest), savanna (hot and half dry) and mangrove (hot, wet, at the sea's edge)."""
    if rich:
        if t < 0.08:
            return "glacier"
        if t > 0.68 and m < 0.22 and t > 0.82:
            return "badlands"
        if t > 0.68 and 0.35 <= m < 0.5:
            return "savanna"
        if t > 0.72 and m > 0.7 and low:
            return "mangrove"
    if t < 0.3:
        return "taiga" if m > 0.5 else "tundra"
    if t > 0.68:
        if m < 0.35:
            return "desert"
        return "jungle" if m > 0.62 else "grassland"
    if m > 0.72 and low:
        return "swamp"
    return "forest" if m > 0.48 else "grassland"


class World:
    def __init__(self, seed: int, site=None) -> None:
        """`site`: a site of the star system (system.Site), whose region this is; None for a lone island world."""
        self.seed = seed
        self.site = site
        self.width, self.height = WIDTH, HEIGHT
        if site is None:
            self.language = Language.generate(rng.derive_seed(seed, "language"))
            r = rng.stream(seed, "world", "names")
            self.name = self.language.name(r, 2, 3)
        else:
            self.language = site.language()  # place names are in the tongue of the people most at home here
            self.name = site.name
        self.afloat: dict[tuple[int, int], str] = {}  # M29: towns that float on the liquid or lie under it (fluids.py)
        self._terrain()
        self._climate()
        self._rivers()
        self._biomes()
        from . import features

        self.civ = features.enabled("civ")
        self.planet = None
        if site is not None:
            self.planet = site.body.planet
        elif features.enabled("alien"):
            from . import alien

            self.planet = alien.generate(seed, self.language)
        self.cultures: list = []
        self.chronicle: list[str] = []
        self.history: list[dict] = []  # M34: the chronicle's events as data (civ.simulate, tales.py)
        self.settlements: list = []  # every settlement history founded, the fallen ones included (civ.Settlement)
        self.roads: set[tuple[int, int]] = set()
        self.road_ways: list[list[tuple[int, int]]] = []  # each road as it runs, settlement to settlement
        self.camps: set[tuple[int, int]] = set()  # roadside camps, only on gentle ground: you eat and sleep there
        self.changes: list[dict] = []  # what earlier landings left on the land (changes.py), laid on by changes.apply
        self._landmarks()
        if self.civ:
            self._civilise()
        self.start = self._start()

    # --- generation -------------------------------------------------------
    def _terrain(self) -> None:
        base = fractal(self.seed, "altitude", self.width, self.height, cell=16, octaves=5)
        cx, cy = (self.width - 1) / 2, (self.height - 1) / 2
        shape = self.site.shape if self.site is not None else "island"
        fine = fractal(self.seed, "islets", self.width, self.height, cell=7, octaves=3) if shape in ("archipelago", "sea") else None
        r = rng.stream(self.seed, "world", "shape")
        toward = r.uniform(0, 2 * math.pi)  # a coast: where the sea lies
        self.alt = []
        for y in range(self.height):
            row = []
            for x in range(self.width):
                d = math.hypot((x - cx) / cx, (y - cy) / cy) / math.sqrt(2)
                edge = min(x, y, self.width - 1 - x, self.height - 1 - y) < 2
                if shape == "island":
                    a = base[y][x] * 0.9 + 0.45 - (1.0 if edge else d) ** 1.4 * 1.1  # a ring of sea around the map edge
                elif shape == "archipelago":
                    a = (base[y][x] * 0.5 + fine[y][x] * 0.7) + 0.12 - (1.0 if edge else d) ** 1.2 * 0.75
                elif shape == "coast":  # the sea on one side, the land running on past the map on the others
                    u = ((x - cx) / cx * math.cos(toward) + (y - cy) / cy * math.sin(toward))
                    a = base[y][x] * 0.9 + 0.5 - max(0.0, u + 0.25) ** 1.3 * 0.9
                elif shape == "sea":  # M29: a world under its liquid: islets in a sea that covers nearly everything
                    a = base[y][x] * 0.45 + fine[y][x] * 0.75 - 0.18 - (1.0 if edge else d) ** 1.2 * 0.4
                elif shape == "highland":
                    a = base[y][x] * 1.1 + 0.42 - d**2 * 0.15
                else:  # inland: land all round, its lakes in the hollows
                    a = base[y][x] * 0.9 + 0.38 - d**2 * 0.1
                row.append(max(0.0, a))
            self.alt.append(row)

    def _climate(self) -> None:
        heat = fractal(self.seed, "heat", self.width, self.height, cell=24, octaves=3)
        wet = fractal(self.seed, "moisture", self.width, self.height, cell=12, octaves=4)
        self.temp, self.moist = [], []
        site = self.site
        for y in range(self.height):
            trow, mrow = [], []
            lat = y / (self.height - 1)  # north is cold, south is warm
            if site is not None:  # the site's warmth (at its usual height), a little colder toward its pole
                base = site.heat + (0.24 if site.lat < 0 else -0.24) * (lat - 0.5)
            for x in range(self.width):
                above = max(0.0, self.alt[y][x] - SEA_LEVEL)
                if site is None:
                    trow.append(max(0.0, min(1.0, 0.15 + 0.6 * lat + 0.25 * heat[y][x] - above * 0.9)))
                    mrow.append(wet[y][x])
                else:
                    trow.append(max(0.0, min(1.0, base + 0.25 * (heat[y][x] - 0.5) - (above - 0.2) * 0.6)))
                    mrow.append(max(0.0, min(1.0, wet[y][x] + site.wet)))
            self.temp.append(trow)
            self.moist.append(mrow)

    def _rivers(self) -> None:
        r = rng.stream(self.seed, "world", "rivers")
        self.rivers: list[River] = []
        self.river_at: dict[tuple[int, int], River] = {}
        self.lakes: set[tuple[int, int]] = set()
        sources = [
            (x, y)
            for y in range(self.height)
            for x in range(self.width)
            if self.alt[y][x] > 0.6 and self.moist[y][x] > 0.4
        ]
        r.shuffle(sources)
        for src in sources[:12]:
            if src in self.river_at or len(self.rivers) >= 5:
                continue
            path = [src]
            x, y = src
            while self.alt[y][x] >= SEA_LEVEL and len(path) < 200:
                nxt = min(self.neighbours(x, y), key=lambda p: self.alt[p[1]][p[0]])
                if self.alt[nxt[1]][nxt[0]] >= self.alt[y][x]:
                    self.lakes.add((x, y))  # a basin: the river pools into a lake
                    break
                if nxt in self.river_at:  # joins another river
                    path.append(nxt)
                    break
                path.append(nxt)
                x, y = nxt
            if len(path) < 6:
                continue
            river = River(self.language.name(r, 2, 3), path)
            self.rivers.append(river)
            for p in path:
                self.river_at.setdefault(p, river)

    def _biome_for(self, x: int, y: int) -> str:
        a, t, m = self.alt[y][x], self.temp[y][x], self.moist[y][x]
        if (x, y) in self.lakes:
            return "lake"
        if a < SEA_LEVEL:
            return "ocean"
        if a < SEA_LEVEL + 0.02:
            if self.site is not None and t < 0.08:
                return "glacier"
            if self.site is not None and t > 0.72 and m > 0.7:
                return "mangrove"
            return "beach" if t > 0.25 else "tundra"
        if a > self._peak_level:
            return "peak"
        if a > self._mountain_level:
            return "mountain"
        if a > self._hill_level:
            return "hills"
        return lowland(t, m, a < SEA_LEVEL + 0.1, self.site is not None)

    def _biomes(self) -> None:
        # Relief thresholds are quantiles of the land, so every planet has
        # some hills and a few peaks whatever its overall height.
        land = sorted(a for row in self.alt for a in row if a >= SEA_LEVEL) or [1.0]
        q = lambda f: land[min(len(land) - 1, int(len(land) * f))]
        high = self.site is not None and self.site.shape == "highland"
        self._hill_level, self._mountain_level, self._peak_level = (q(0.45), q(0.75), q(0.93)) if high else (q(0.72), q(0.88), q(0.97))
        self.biome = [[self._biome_for(x, y) for x in range(self.width)] for y in range(self.height)]

    def _landmarks(self) -> None:
        r = rng.stream(self.seed, "world", "landmarks")
        land = [
            (x, y)
            for y in range(self.height)
            for x in range(self.width)
            if self.walkable(x, y) and self.biome[y][x] not in ("peak",)
        ]
        r.shuffle(land)
        self.landmarks: dict[tuple[int, int], Landmark] = {}
        kinds = ["ruin", "ruin", "ruin", "stone", "stone", "stone", "stone"]
        for pos in land:
            if not kinds:
                break
            if any(math.dist(pos, p) < 8 for p in self.landmarks):
                continue
            kind = kinds.pop()
            self.landmarks[pos] = Landmark(kind, self.language.name(r, 2, 3), pos)
        if self.civ:
            return  # settlements, roads and signposts come from history
        self.village = self._place_village(r, land)
        targets = [lm for lm in self.landmarks.values() if lm.kind in ("ruin", "village")]
        signs = 0
        for pos in land:
            if signs >= 6 or not targets:
                break
            if pos in self.landmarks or any(math.dist(pos, p) < 5 for p in self.landmarks):
                continue
            target = min(targets, key=lambda lm: math.dist(pos, lm.pos))
            inscription = [target.kind, target.name.lower(), self.direction_to(pos, target.pos) or "here"]
            self.landmarks[pos] = Landmark("signpost", "signpost", pos, inscription, target.pos)
            signs += 1

    def _dead_cities(self) -> None:
        """A dead world (M19): nobody lives here. The towns the ones before built in their history all stand as ruins now,
        their roads under the dust; every one of them is an Ancient ruin, with its depths."""
        from . import civ
        from .genesis import when
        from .system import gone_culture

        self.cultures, self.roads, self.road_ways, self.village = [], set(), [], None
        g = self.site.body.genesis
        gone = gone_culture(self.site.system_seed, self.site.planet)
        self.gone = gone
        if gone is None:
            self.settlements = []
            return
        death = next((e.ago for e in g.eras if e.kind == "death"), 0.0)
        settlements, self.chronicle = civ.simulate(self, [gone], list(self.landmarks))
        self.settlements = []
        for st in settlements:
            st.fallen, st.fallen_to = st.fallen if st.fallen is not None else civ.YEARS, None
            self.settlements.append(st)
            kind = "city" if st.size >= 4 else "town"
            story = f"Once {st.name}, a {kind} of the {gone.name}. It died with them and with their world, {when(death)}."
            self.landmarks[st.pos] = Landmark("ruin", st.name, st.pos, culture=None, ancient=True, story=story)

    def _civilise(self) -> None:
        from . import civ

        self.gone = None  # M19: the ones before, on a dead world (system.gone_culture)
        if self.site is not None and not self.site.peoples:
            self._dead_cities()
            return
        self.cultures = civ.make_cultures(self, self.seed) if self.site is None else civ.site_cultures(self.site)
        taken = list(self.landmarks)
        settlements, self.chronicle = civ.simulate(self, self.cultures, taken)
        self.settlements = settlements
        from . import fluids

        fluids.settle(self, settlements)  # M29: on a world all under its liquid, towns on it and under it
        alive = [s for s in settlements if s.fallen is None]
        for s in settlements:
            c = self.cultures[s.culture]
            if s.fallen is None:
                story = f"A {s.kind} of the {c.name}, founded in year {s.founded}."
                peoples = tuple(s.peoples or [s.culture])
                if len(peoples) > 1:
                    others = " and ".join(self.cultures[p].name for p in peoples if p != s.culture)
                    story += f" The {others} live there too now."
                self.landmarks[s.pos] = Landmark(s.kind, s.name, s.pos, culture=s.culture, ancient=False, story=story + fluids.story(self, s.pos),
                                                 peoples=peoples)
            else:
                story = f"Once {s.name}, a {s.kind} of the {c.name}, burned by the {self.cultures[s.fallen_to].name} in year {s.fallen}."
                self.landmarks[s.pos] = Landmark("ruin", s.name, s.pos, culture=s.culture, ancient=False, story=story)
        cx, cy = self.width / 2, self.height / 2
        self.village = min(
            (self.landmarks[s.pos] for s in alive), key=lambda lm: math.dist(lm.pos, (cx, cy)), default=None
        )
        self.roads = civ.build_roads(self, [s.pos for s in alive], self.road_ways)
        # signposts where roads meet or every few steps, pointing to the nearest settlement
        r = rng.stream(self.seed, "world", "signs")
        towns = [self.landmarks[s.pos] for s in alive]
        candidates = sorted(self.roads)
        r.shuffle(candidates)
        signs = 0
        for pos in candidates:
            if signs >= 8:
                break
            if pos in self.landmarks or any(math.dist(pos, p) < 5 for p in self.landmarks):
                continue
            target = min(towns, key=lambda lm: math.dist(pos, lm.pos))
            culture = target.culture or 0
            inscription = [target.kind, target.name.lower(), self.direction_to(pos, target.pos) or "here"]
            self.landmarks[pos] = Landmark("signpost", "signpost", pos, inscription, target.pos, culture=culture)
            signs += 1
        ancient = [lm for lm in self.landmarks.values() if lm.kind == "ruin" and lm.ancient]
        for pos in [p for p in candidates if p not in self.landmarks][:40]:
            if signs >= 11 or not ancient:
                break
            if any(math.dist(pos, p) < 5 for p in self.landmarks):
                continue
            target = min(ancient, key=lambda lm: math.dist(pos, lm.pos))
            inscription = ["ruin", target.name.lower(), self.direction_to(pos, target.pos) or "here"]
            self.landmarks[pos] = Landmark("signpost", "signpost", pos, inscription, target.pos, culture=0)
            signs += 1

        self._camps(alive)

    def _camps(self, alive: list) -> None:
        """Camps along the roads, a day's walk or less apart, only where the land is gentle (Carlo: none in the wilds)."""
        r = rng.stream(self.seed, "world", "camps")
        stops = [s.pos for s in alive]
        road = [p for p in sorted(self.roads) if p not in self.landmarks and self.biome_at(*p) in GENTLE]
        r.shuffle(road)
        for pos in road:
            if any(math.dist(pos, p) < 6 for p in stops):
                continue
            self.camps.add(pos)
            stops.append(pos)

    def language_of(self, lm: Landmark) -> Language:
        if self.cultures and lm.culture is not None:
            return self.cultures[lm.culture].language
        return self.language

    def _place_village(self, r, land: list[tuple[int, int]]) -> Landmark | None:
        """One village, on gentle ground by a river or the coast, away from the other landmarks."""
        cx, cy = self.width / 2, self.height / 2
        good = []
        for x, y in land:
            if self.biome[y][x] not in ("grassland", "forest", "beach"):
                continue
            if not 4 <= math.dist((x, y), (cx, cy)) <= 18:
                continue
            if any(math.dist((x, y), p) < 6 for p in self.landmarks):
                continue
            near_water = any(
                n in self.river_at or self.biome_at(*n) in WATER for n in self.neighbours(x, y)
            )
            if near_water:
                good.append((x, y))
        if not good:
            return None
        pos = r.choice(good)
        village = Landmark("village", self.language.name(r, 2, 3), pos)
        self.landmarks[pos] = village
        return village

    def _start(self) -> tuple[int, int]:
        r = rng.stream(self.seed, "world", "start")
        cx, cy = self.width // 2, self.height // 2
        good = [
            (x, y)
            for y in range(self.height)
            for x in range(self.width)
            if self.biome[y][x] in ("grassland", "forest", "beach", "taiga")
        ]
        if not good:
            good = [(x, y) for y in range(self.height) for x in range(self.width) if self.walkable(x, y)]
        good.sort(key=lambda p: math.dist(p, (cx, cy)))
        return r.choice(good[:20])

    # --- queries ----------------------------------------------------------
    def inside(self, x: int, y: int) -> bool:
        return 0 <= x < self.width and 0 <= y < self.height

    def road_ahead(self, pos: tuple[int, int], sight: set[tuple[int, int]]) -> list[list[tuple[int, int]]]:
        """Standing on a road, the ways it runs on from here (Carlo: "follow the road", both ways): each way as the tiles
        you would walk, from the next one on, as far as you can see it, up to the first place on it or to a fork (where
        two roads that ran together part, you would have to choose again). The first tile says which way it goes."""
        runs: list[list[tuple[int, int]]] = []
        for way in self.road_ways:
            for i, t in enumerate(way):
                if t == pos:
                    runs += [r for r in (way[i + 1:], way[:i][::-1]) if r]
        ways: dict[tuple[int, int], list[list[tuple[int, int]]]] = {}
        for r in runs:  # the same way twice (two roads that share it) is one way, up to where they part
            ways.setdefault(r[0], []).append(r)
        out = []
        for _first, same in sorted(ways.items()):
            tiles: list[tuple[int, int]] = []
            for k in range(min(len(r) for r in same)):
                t = same[0][k]
                if any(r[k] != t for r in same) or t not in sight:
                    break
                tiles.append(t)
                if t in self.landmarks and self.landmarks[t].kind != "signpost":
                    break  # a place on the road: you stop there
            if tiles:
                out.append(tiles)
        return out

    def neighbours(self, x: int, y: int) -> list[tuple[int, int]]:
        return [(x + dx, y + dy) for dx, dy in DIRS.values() if self.inside(x + dx, y + dy)]

    def walkable(self, x: int, y: int) -> bool:
        return self.inside(x, y) and (self.biome_at(x, y) not in WATER or (x, y) in self.afloat)  # M29: a town on the liquid

    def biome_at(self, x: int, y: int) -> str:
        return self.biome[y][x]

    def land_fraction(self) -> float:
        cells = [b for row in self.biome for b in row]
        return sum(b not in WATER for b in cells) / len(cells)

    @staticmethod
    def bearing(a: tuple[int, int], b: tuple[int, int]) -> marks.Name | None:
        """The direction from a to b as the text says it (marked); `direction_to` is the same as data."""
        d = World.direction_to(a, b)
        return marks.direction(d) if d else None

    @staticmethod
    def direction_to(a: tuple[int, int], b: tuple[int, int]) -> str | None:
        dx, dy = b[0] - a[0], b[1] - a[1]
        if dx == 0 and dy == 0:
            return None
        angle = math.degrees(math.atan2(dx, -dy)) % 360  # 0 = north, clockwise
        names = ["north", "northeast", "east", "southeast", "south", "southwest", "west", "northwest"]
        return names[int((angle + 22.5) // 45) % 8]
