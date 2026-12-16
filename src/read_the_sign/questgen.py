"""The quest engine: one big quest per run, generated as a graph of WHAT / HOW / BUT.

The goal is a PROBLEM of the planet: something in a bad state that the world itself
produced (a well poisoned by a plant that grows next to it, a bridge down on a road,
a beast that hunts near a town, a feud from the chronicle, a dark or flooded or
sealed ruin, a town that will freeze or starve...). A problem lists FIXES; a fix is a
verb, a stat check and what it NEEDS: properties of materials ("sticky 5 and fibrous
5" for a net), trust, knowledge, a way past a beast.

Every need is a new WHAT, solved by generic rules over the planet's facts:
- HAVE a property: gather the plant whose material has it, take it from an animal,
  trade for it with a people whose craft gives it, or bind two materials together;
- TRUST of a people: a gift of the property they value, their tongue, honouring a
  custom, or fixing a problem of their own town;
- KNOW something (a tongue, a lair, an Ancient word): ask, read, watch;
- GET PAST a beast, CROSS a river or a mountain range on the real walking path
  (each crossing appears once per quest, where it is first needed).

A HOW is an action plus a check: a failed HOW is closed for good. The run is lost
when the goal has no HOW left. The same WHAT is one node; a need that leads back
up the graph becomes a dilemma, broken only by a check.
"""

from __future__ import annotations

import heapq
import math
import random
from dataclasses import dataclass, field

from . import rng
from .fauna import Species
from .flora import generate_flora, growing
from .materials import Material, planet_materials
from .world import World

STATS = ["Vigor", "Agility", "Perception", "Intellect", "Presence", "Luck", "Attention", "Stealth"]
APPROACH = {s.lower(): s for s in STATS}  # kept for callers that list the stats
MAX_DEPTH = 4
HOWS_PER_WHAT = [4, 3, 3, 2, 2]
MIN_WHATS = 8

# What each people makes (and trades), and what it values as a gift, from its craft and its homes.
CRAFT_GIVES = {"glass beads": ["glowing", "hard"], "dyed cloth": ["fibrous", "soft"], "carved bone": ["hard", "sharp"],
               "bitter tea": ["healing"], "copper tools": ["sharp", "hard"], "fermented roots": ["nutritious", "healing"],
               "woven mats": ["fibrous", "soft"], "smoked meat": ["nutritious", "warm"]}
HOME_VALUES = {"domes of fused glass": "glowing", "houses on tall stilts": "buoyant", "towers of stacked stone": "hard",
               "burrows with round doors": "soft", "tents of stretched hide": "waterproof", "halls walled with giant shells": "resonant",
               "houses woven from living plants": "fibrous", "terraces cut into the rock": "sharp"}
COLD = ("tundra", "taiga", "mountain", "peak")
WET = ("swamp", "beach")


@dataclass
class Act:
    verb: str
    target: str
    pos: tuple[int, int] | None = None
    ref: str = ""

    def text(self) -> str:
        where = f" ({self.pos[0]},{self.pos[1]})" if self.pos else ""
        return f"{self.verb} {self.target}{where}"


@dataclass
class But:
    text: str
    what: int | None = None
    circular: bool = False
    stat: str = ""
    dc: int = 0


@dataclass
class How:
    id: int
    text: str
    approach: str
    stat: str
    dc: int
    act: Act
    buts: list[But] = field(default_factory=list)


@dataclass
class What:
    id: int
    key: tuple
    text: str
    why: str
    depth: int
    hows: list[int] = field(default_factory=list)


@dataclass
class Quest:
    build_seed: int
    event_seed: int
    tension: str
    root: int
    whats: dict[int, What]
    hows: dict[int, How]
    materials: dict[str, Material] = field(default_factory=dict)

    def cost(self) -> int:
        """The fewest actions that solve the goal, if every check succeeds."""
        memo: dict[int, float] = {}

        def what(wid: int, path: frozenset) -> float:
            if wid in memo:
                return memo[wid]
            if wid in path:
                return math.inf
            best = min((how(h, path | {wid}) for h in self.whats[wid].hows), default=math.inf)
            memo[wid] = best
            return best

        def how(hid: int, path: frozenset) -> float:
            return 1 + sum(1 if b.circular else what(b.what, path) for b in self.hows[hid].buts)

        return int(what(self.root, frozenset()))

    def depth(self) -> int:
        return max(w.depth for w in self.whats.values())


@dataclass
class Need:
    """Something a fix or a source needs, as a WHAT key and the line that explains it."""
    text: str
    key: tuple


@dataclass
class Fix:
    text: str
    stat: str
    act: Act
    needs: list[Need] = field(default_factory=list)


def have(*reqs: tuple[str, int]) -> tuple:
    return ("have",) + tuple(sorted(reqs))


def req_text(reqs) -> str:
    return " and ".join(f"{p} {n}+" for p, n in reqs)


# --- what the planet offers ---------------------------------------------------
class Facts:
    def __init__(self, world: World, species: list[Species]) -> None:
        self.world = world
        self.species = [s for s in species if s.id != "machine"]
        self.flora = generate_flora(world)
        self.materials = planet_materials(world.seed, self.flora, self.species)
        self.cost, self.prev = self._walk(world.start)
        self.reach = set(self.cost)
        lms = [lm for lm in world.landmarks.values() if lm.pos in self.reach]
        self.towns = [lm for lm in lms if lm.kind in ("village", "town")]
        self.ancient = [lm for lm in lms if lm.kind == "ruin" and lm.ancient]
        self.stones = [lm for lm in lms if lm.kind == "stone"]
        self.signs = [lm for lm in lms if lm.kind == "signpost"]
        self.fallen = [s for s in world.settlements if s.fallen is not None and s.pos in self.reach]
        self.hunters = [s for s in self.species if s.temperament == "aggressive"]
        self.peoples = world.cultures
        self.ranges = _ranges(world)
        self.where: dict[str, list[tuple[int, int]]] = {p.id: [] for p in self.flora}
        for tile in sorted(self.reach):
            for p in growing(world, self.flora, tile):
                self.where[p.id].append(tile)

    def _walk(self, start):
        w = self.world
        cost, prev = {start: 0.0}, {start: None}
        frontier = [(0.0, start)]
        while frontier:
            c, cur = heapq.heappop(frontier)
            if c > cost[cur]:
                continue
            for n in w.neighbours(*cur):
                if not w.walkable(*n):
                    continue
                step = 0.6 if n in w.roads else {"mountain": 3.0, "peak": 4.0, "swamp": 2.0, "jungle": 2.0}.get(w.biome_at(*n), 1.0)
                if cost[cur] + step < cost.get(n, 1e9):
                    cost[n], prev[n] = cost[cur] + step, cur
                    heapq.heappush(frontier, (cost[n], n))
        return cost, prev

    def path(self, pos) -> list[tuple[int, int]]:
        out = []
        while pos is not None and pos in self.prev:
            out.append(pos)
            pos = self.prev[pos]
        return out[::-1]

    def name(self, p: int) -> str:
        return self.peoples[p].name

    def people_of(self, town) -> int:
        return town.peoples[0] if town.peoples else (town.culture or 0)

    def towns_of(self, p: int) -> list:
        return sorted((t for t in self.towns if self.people_of(t) == p), key=lambda t: self.cost[t.pos])

    def town_pos(self, p: int):
        towns = self.towns_of(p) or self.towns
        return towns[0].pos if towns else None

    def road_near(self, pos):
        roads = [t for t in self.world.roads if t in self.reach]
        return min(roads, key=lambda t: math.dist(t, pos)) if roads else pos

    def values(self, p: int) -> str:
        return HOME_VALUES.get(self.peoples[p].homes, "glowing")

    def near(self, pos, radius: float) -> set[str]:
        x0, y0 = pos
        r = int(radius)
        return {self.world.biome_at(x, y) for y in range(y0 - r, y0 + r + 1) for x in range(x0 - r, x0 + r + 1)
                if self.world.inside(x, y) and math.dist(pos, (x, y)) <= radius}

    def hunters_near(self, pos, radius: float = 5) -> list[Species]:
        b = self.near(pos, radius)
        return [s for s in self.hunters if set(s.biomes) & b]

    def plants_near(self, pos, radius: float = 3) -> list:
        seen = []
        for p in self.flora:
            if any(math.dist(t, pos) <= radius for t in self.where[p.id]):
                seen.append(p)
        return seen

    def material(self, mid: str) -> Material:
        return next(m for m in self.materials if m.id == mid)

    def nearest(self, items, pos):
        return min(items, key=lambda x: math.dist(x.pos, pos)) if items else None


def _ranges(world: World) -> dict[tuple[int, int], tuple[int, int]]:
    out: dict[tuple[int, int], tuple[int, int]] = {}
    for y in range(world.height):
        for x in range(world.width):
            if (x, y) in out or world.biome_at(x, y) not in ("mountain", "peak"):
                continue
            stack = [(x, y)]
            out[(x, y)] = (x, y)
            while stack:
                cur = stack.pop()
                for n in world.neighbours(*cur):
                    if n not in out and world.biome_at(*n) in ("mountain", "peak"):
                        out[n] = (x, y)
                        stack.append(n)
    return out


# --- problems: what is wrong on this planet, and the fixes each allows ----------------------------------------------
@dataclass
class Problem:
    key: tuple
    text: str
    why: str
    weight: float
    fixes: list[Fix]


def problems(f: Facts, r: random.Random, lair=None) -> list[Problem]:
    lair = lair or (lambda s: None)
    out: list[Problem] = []
    w = f.world
    for t in f.towns:
        p = f.people_of(t)
        P = f.name(p)
        biome = w.biome_at(*t.pos)
        toxic = [pl for pl in f.plants_near(t.pos, 3) if not pl.edible]
        if toxic:
            pl = toxic[0]
            m = f.material(f"m:{pl.id}")
            out.append(Problem(("well", t.name), f"Clean the poisoned well of {t.name}",
                               f"The {m.name} that grow around {t.name} have seeped into its water; the {P} are falling sick.", 1.2, [
                Fix(f"Filter the water of {t.name}", "Intellect", Act("bring", "a filter to the well", t.pos), [Need("A filter needs something that soaks up the poison.", have(("absorbent", 5)))]),
                Fix(f"Burn the {m.name} out around the well", "Vigor", Act("burn", f"the {m.name}", t.pos), [Need("They will not burn without fuel.", have(("flammable", 6)))]),
                Fix(f"Brew a cure for the sick of {t.name}", "Intellect", Act("bring", "the cure", t.pos), [Need("A cure needs a healing herb.", have(("healing", 5)))]),
                Fix("Dig a new well upstream", "Vigor", Act("dig", "a well", t.pos), [Need("The ground is stone; you need a hard tool.", have(("hard", 6), ("sharp", 3)))]),
            ]))
        out.append(Problem(("fever", t.name), f"Save the elder of {t.name}", f"The elder of the {P} is burning with a fever nobody here can name.", 0.45, [
            Fix("Make a healing draught", "Intellect", Act("bring", "the draught", t.pos), [Need("You need something that heals.", have(("healing", 6)))]),
            Fix("Keep the elder warm through the crisis", "Attention", Act("wait", "by the bed", t.pos), [Need("A blanket must be warm and soft.", have(("warm", 5), ("soft", 4)))]),
            Fix("Fetch healers of another people", "Presence", Act("talk", "the healers", t.pos),
                [Need("The healers of the other peoples will not come for a stranger.", ("trust", (p + 1) % len(f.peoples)))]),
        ]))
        for s in f.hunters_near(t.pos, 5)[:1]:
            out.append(Problem(("beast", s.id, t.name), f"Stop the {s.short()} that raids {t.name}",
                               f"A {s.size} {s.short()} with {s.coat} comes out {'at any hour' if s.active == 'any' else 'by ' + s.active} and takes the {P}'s herds.", 1.3, [
                Fix("Catch it in a net", "Agility", Act("trap", f"the {s.short()}", lair(s)), [Need("A net must be sticky and strong.", have(("sticky", 5), ("fibrous", 5))), Need("You must know where it passes.", ("lair", s.id))]),
                Fix("Hunt it down", "Vigor", Act("defeat", f"the {s.short()}", lair(s)), [Need("Its hide turns a common blade.", have(("sharp", 6))), Need("You must find where it sleeps.", ("lair", s.id))]),
                Fix(f"Lure it away from {t.name} with a strong smell", "Stealth", Act("lure", f"the {s.short()}", t.pos), [Need("You need a smell it cannot resist.", have(("scented", 6)))]),
                Fix("Scare it off with a terrible noise", "Presence", Act("scare", f"the {s.short()}", t.pos), [Need("You need something that rings loud.", have(("resonant", 6)))]),
            ]))
        if biome in COLD or (w.planet is not None and w.planet.tilt > 0.6):
            out.append(Problem(("cold", t.name), f"Get {t.name} through the coming winter",
                               f"{t.name} stands in the {biome}; the last winter killed the old and the young.", 1.0, [
                Fix("Lay in fuel for the winter", "Vigor", Act("bring", "fuel", t.pos), [Need("You need something that burns long.", have(("flammable", 6)))]),
                Fix("Make warm clothes for the children", "Intellect", Act("bring", "clothes", t.pos), [Need("Clothes must be warm and soft.", have(("warm", 5), ("soft", 5)))]),
                Fix("Seal the houses against the wind", "Attention", Act("seal", "the houses", t.pos), [Need("The seal must keep the wet out and stick.", have(("waterproof", 5), ("sticky", 4)))]),
            ]))
        if biome in ("desert", "tundra", "beach", "hills"):
            edible = [pl for pl in f.plants_near(t.pos, 6) if pl.edible]
            out.append(Problem(("famine", t.name), f"Feed {t.name} until the harvest",
                               f"The {biome} gives little, and the stores of {t.name} are empty.", 1.0, [
                Fix("Bring in food", "Perception", Act("bring", "food", t.pos), [Need("Food must be filling.", have(("nutritious", 7)))]),
                Fix(f"Teach them which {edible[0].kind if edible else 'plants'} are safe", "Intellect", Act("talk", t.name, t.pos),
                    [Need("You must be sure yourself.", ("know", "safe food"))]),
                Fix("Open trade with a richer town", "Presence", Act("trade", "a richer town", f.town_pos((p + 1) % len(f.peoples))),
                    [Need("The other peoples do not trade with the hungry.", ("trust", (p + 1) % len(f.peoples)))]),
            ]))
        out.append(Problem(("bell", t.name), f"Mend the great bell of {t.name}",
                           f"The {P} call the seasons with a bell; it cracked in the last frost, and they will not sow without it.", 0.45, [
            Fix("Cast a new voice for the bell", "Intellect", Act("bring", "a new bell", t.pos), [Need("A bell needs something that rings.", have(("resonant", 7)))]),
            Fix("Glue the crack shut", "Agility", Act("mend", "the bell", t.pos), [Need("The glue must be strong and hard when set.", have(("sticky", 6), ("hard", 4)))]),
        ]))
    for river in w.rivers:
        bridges = [p for p in river.path if p in w.roads and p in f.reach]
        if bridges:
            b = bridges[0]
            t = f.nearest(f.towns, b)
            out.append(Problem(("bridge", river.name), f"Rebuild the bridge over the {river.name}",
                               f"The bridge near {t.name if t else 'the road'} fell in the spring flood; {t.name if t else 'the town'} is cut off.", 1.1, [
                Fix("Rebuild it with beams and lashings", "Vigor", Act("build", "the bridge", b), [Need("Beams must be hard, lashings strong.", have(("hard", 5), ("fibrous", 5)))]),
                Fix("Run a ferry until it is rebuilt", "Intellect", Act("build", "a ferry", b), [Need("A ferry must float.", have(("buoyant", 6)))]),
                Fix("Find the old ford the elders speak of", "Perception", Act("reach", "the ford", b), [Need("Only the old ones remember where it was.", ("know", "the ford"))]),
            ]))
    for rn in f.ancient:
        wet = any(math.dist(rn.pos, p) <= 3 for p in w.river_at) or w.biome_at(*rn.pos) in WET
        if wet:
            out.append(Problem(("flooded", rn.name), f"Reach the drowned halls of {rn.name}",
                               "Your ship picked up a signal from under the water that fills the ruin.", 1.0, [
                Fix("Float down through the halls", "Agility", Act("search", rn.name, rn.pos), [Need("You need something that floats you.", have(("buoyant", 7)))]),
                Fix("Dig a channel and drain them", "Vigor", Act("dig", "a channel", rn.pos), [Need("The rock needs a hard, sharp tool.", have(("hard", 6), ("sharp", 4)))]),
                Fix("Seal a pocket of air and dive", "Stealth", Act("search", rn.name, rn.pos), [Need("The seal must keep water out.", have(("waterproof", 7)))]),
            ]))
        out.append(Problem(("dark", rn.name), f"Find what calls from the depths of {rn.name}",
                           "Your ship picked up a faint, patterned signal from the dark under the ruin.", 1.0, [
            Fix("Light your way down", "Perception", Act("search", rn.name, rn.pos), [Need("Fire dies down there: you need a cold light.", have(("glowing", 6)))]),
            Fix("Feel your way by the echoes", "Attention", Act("search", rn.name, rn.pos), [Need("You need something that rings true.", have(("resonant", 5)))]),
            Fix("Open the singing door at the bottom", "Intellect", Act("read", "the door", rn.pos), [Need("The door answers only to the Ancients' word.", ("know", "the Ancient word"))]),
        ]))
    pairs: dict[tuple[int, int], list] = {}
    for s in w.settlements:
        if s.fallen is not None and s.fallen_to is not None and s.fallen_to != s.culture:
            pairs.setdefault(tuple(sorted((s.culture, s.fallen_to))), []).append(s)
    for (a, b), fires in pairs.items():
        if not (f.towns_of(a) and f.towns_of(b)):
            continue
        fire = max(fires, key=lambda s: s.fallen)
        A, B = f.name(a), f.name(b)
        out.append(Problem(("feud", a, b), f"End the feud between the {A} and the {B}",
                           f"In year {fire.fallen} the {f.name(fire.fallen_to)} burned {fire.name}; the roads between them are still empty.", 1.5, [
            Fix("Bring both elders to one fire", "Presence", Act("talk", "both elders", f.town_pos(a)), [Need(f"The {A} must trust you.", ("trust", a)), Need(f"So must the {B}.", ("trust", b))]),
            Fix("Seal the peace with gifts", "Presence", Act("bring", "gifts", f.town_pos(b)), [Need(f"The {A} value what is {f.values(a)}.", have((f.values(a), 6))),
                                                                           Need(f"The {B} value what is {f.values(b)}.", have((f.values(b), 6)))]),
            Fix(f"Show both what really burned {fire.name}", "Intellect", Act("search", fire.name, fire.pos),
                [Need("The ashes are cold and the night is long.", have(("glowing", 4))), Need(f"The record is in the {f.name(fire.culture)} tongue.", ("know", f"tongue:{fire.culture}"))]),
        ]))
    for s in f.fallen:
        if f.towns_of(s.culture):
            out.append(Problem(("rebuild", s.name), f"Help the {f.name(s.culture)} rebuild {s.name}",
                               f"{s.name} burned in year {s.fallen}; its people still sing about it.", 0.9, [
                Fix("Raise new walls", "Vigor", Act("build", "walls", s.pos), [Need("Walls need hard stone and a mortar that sticks.", have(("hard", 6), ("sticky", 5)))]),
                Fix("Roof the old hall first", "Agility", Act("build", "a roof", s.pos), [Need("A roof must shed the rain.", have(("waterproof", 6), ("fibrous", 4)))]),
                Fix(f"Win back the right to it from the {f.name(s.fallen_to)}", "Presence", Act("talk", f"the {f.name(s.fallen_to)}", f.town_pos(s.fallen_to)),
                    [Need(f"The {f.name(s.fallen_to)} still hold it was theirs to burn.", ("trust", s.fallen_to))]),
            ]))
    return out


# --- the engine --------------------------------------------------------------------
class Engine:
    def __init__(self, world: World, species: list[Species], event_seed: int) -> None:
        self.world = world
        self.f = Facts(world, species)
        self.r = rng.stream(event_seed, "questgen")
        self.reset()
        self.lairs: dict[str, tuple[int, int] | None] = {}

    def reset(self) -> None:
        self.whats: dict[int, What] = {}
        self.hows: dict[int, How] = {}
        self.by_key: dict[tuple, int] = {}
        self.said: dict[str, int] = {}
        self.crossed: set[tuple] = set()  # rivers, ranges and long roads already in the graph

    def lair(self, s: Species) -> tuple[int, int] | None:
        if s.id not in self.lairs:
            tiles = sorted(p for p in self.f.reach if self.world.biome_at(*p) in s.biomes and p not in self.world.landmarks
                           and 5 <= math.dist(p, self.world.start) <= 24)
            self.lairs[s.id] = self.r.choice(tiles) if tiles else None
        return self.lairs[s.id]

    def way(self, pos) -> list[Need]:
        """What lies on the real walking path to a place: each crossing once per quest."""
        if pos is None or pos not in self.f.reach:
            return []
        w, out = self.world, []
        path = self.f.path(pos)
        river = next((w.river_at[t] for t in path if t in w.river_at and t not in w.roads), None)
        if river is not None and ("cross", river.name) not in self.crossed:
            self.crossed.add(("cross", river.name))
            out.append(Need(f"The {river.name} runs across the way, and there is no bridge on it.", ("cross", river.name)))
        high = [t for t in path if t in self.f.ranges]
        if len(high) >= 3:
            rid = self.f.ranges[high[0]]
            if ("range", rid) not in self.crossed:
                self.crossed.add(("range", rid))
                out.append(Need("The only way there climbs over the mountains.", ("range", rid)))
        if self.f.cost[pos] > 30 and ("journey",) not in self.crossed:
            self.crossed.add(("journey",))
            out.append(Need(f"It is {round(self.f.cost[pos] * 1.3 / 24 + 0.5)} days away, through land that feeds nobody.", ("journey",)))
        return out

    def what(self, key: tuple, depth: int, above: tuple, fixes: list[Fix] | None = None, text: str = "", why: str = "") -> int:
        if key in self.by_key:
            return self.by_key[key]
        if fixes is None:
            text, why, fixes = self.rule(key)
        wid = len(self.whats) + 1
        node = What(wid, key, text, why, depth)
        self.whats[wid] = node
        self.by_key[key] = wid
        fixes = list(fixes)
        self.r.shuffle(fixes)
        if depth <= 1:  # near the goal every way asks for something first: no two-step wins
            hard = [fx for fx in fixes if fx.needs or (fx.act.pos and self.f.cost.get(fx.act.pos, 0) > 30)]
            if len(hard) >= 2 - depth:
                fixes = hard
        for fix in fixes[:HOWS_PER_WHAT[min(depth, MAX_DEPTH)]]:
            hid = len(self.hows) + 1
            how = How(hid, fix.text, fix.stat.lower(), fix.stat, (3 if depth == 0 else 2) + self.r.randint(0, 2), fix.act)
            self.hows[hid] = how
            node.hows.append(hid)
            needs = list(fix.needs) + (self.way(fix.act.pos) if depth <= 3 else [])
            for need in needs:
                if depth >= MAX_DEPTH:
                    break
                if need.key in above or need.key == key:
                    how.buts.append(But(f"{self.say(need.text)} But that is what you are trying to get: a circle.", circular=True,
                                        stat=self.r.choice(["Presence", "Intellect", "Luck"]), dc=5))
                    continue
                how.buts.append(But(self.say(need.text), self.what(need.key, depth + 1, above + (key,))))
        return wid

    def say(self, text: str) -> str:
        """Lines with variants ("a|b|c") rotate, so one graph does not repeat itself."""
        options = text.split("|")
        n = self.said.get(text, self.r.randrange(len(options)))
        self.said[text] = n + 1
        return options[n % len(options)]

    # generic rules -------------------------------------------------------------------
    def rule(self, key: tuple) -> tuple[str, str, list[Fix]]:
        return getattr(self, "rule_" + key[0])(*key[1:])

    def rule_have(self, *reqs) -> tuple[str, str, list[Fix]]:
        f = self.f
        fixes: list[Fix] = []
        ok = [m for m in f.materials if all(m.props.get(p, 0) >= n for p, n in reqs)]
        self.r.shuffle(ok)
        for m in ok[:3]:
            fixes.append(self.source(m))
        for c in f.peoples:
            gives = CRAFT_GIVES.get(c.craft, [])
            if all(p in gives for p, _n in reqs) and f.towns_of(c.index):
                t = f.towns_of(c.index)[0]
                fixes.append(Fix(f"Trade for {c.craft} in {t.name}", "Presence", Act("trade", c.craft, t.pos),
                                 [Need(f"The {c.name} ask for something {f.values(c.index)} in return.", have((f.values(c.index), 4)))]))
                break
        if len(reqs) == 2:
            (p1, n1), (p2, _n2) = reqs
            fixes.append(Fix(f"Bind something {p1} to something {p2}", "Intellect", Act("craft", req_text(reqs)),
                             [Need(f"The {p1} part must be {p1} {n1} at least.|You still need a {p1} base.|Start with something {p1}.", have(reqs[0])),
                              Need(f"Then it wants something {p2}.|It is no good without something {p2} to hold it.|"
                                   f"The other half: something {p2}.", have(reqs[1]))]))
        if not fixes:
            fixes.append(Fix(f"Search the wild for anything {req_text(reqs)}", "Luck", Act("search", "the wild")))
        names = ", ".join(m.text() for m in ok[:3]) or "nothing on this planet alone"
        return f"Get something {req_text(reqs)}", f"On this planet: {names}.", fixes

    def source(self, m: Material) -> Fix:
        f = self.f
        if m.kind == "plant":
            plant = next(p for p in f.flora if p.id == m.source)
            spots = sorted(f.where[plant.id], key=lambda t: f.cost[t])
            pos = spots[0] if spots else None
            needs = []
            if pos is None:
                return Fix(f"Find where the {m.name} grow", "Luck", Act("search", "the wild"))
            if m.props.get("toxic", 0) >= 6:
                needs.append(Need(f"The {m.name} burn bare skin.", have(("waterproof", 4))))
            for s in f.hunters_near(pos, 2)[:1]:
                if ("past", s.id) in self.crossed:
                    continue
                self.crossed.add(("past", s.id))
                needs.append(Need(f"A {s.short()} hunts where they grow.", ("past", s.id)))
            biome = self.world.biome_at(*pos)
            return Fix(f"Gather {m.name} in the {biome}", "Perception", Act("gather", m.name, pos, m.id), needs)
        s = next(x for x in f.species if x.id == m.source)
        needs = [Need(f"You must find a {s.short()} first.", ("lair", s.id))]
        if s.size == "large" and "sharp" not in dict(m.props):
            needs.append(Need(f"A {s.size} {s.short()} will not fall to a bare hand.", have(("sharp", 5))))
        stat = "Vigor" if s.temperament == "aggressive" else "Agility"
        return Fix(f"Take the {m.name.split(s.noun + ' ')[-1]} of a {s.short()}", stat, Act("defeat", f"a {s.short()}", self.lair(s), s.id), needs)

    def rule_trust(self, p: int) -> tuple[str, str, list[Fix]]:
        f = self.f
        c = f.peoples[p]
        t = (f.towns_of(p) or f.towns)[0]
        fixes = [
            Fix(f"Bring the {c.name} a gift", "Presence", Act("bring", "a gift", t.pos),
                [Need(f"The {c.name} live in {c.homes}: they prize what is {f.values(p)}.", have((f.values(p), 6)))]),
            Fix(f"Speak to the {c.name} in their tongue", "Intellect", Act("talk", t.name, t.pos), [Need("You do not know it.|Their words still sound like birds to you.|Signs and smiles go only so far.", ("know", f"tongue:{p}"))]),
            Fix(f"Honour their custom: they {c.customs[0]}", "Presence", Act("talk", t.name, t.pos)),
        ]
        own = [k for k in (("well", t.name), ("fever", t.name), ("cold", t.name), ("bell", t.name)) if k in self.problem_keys]
        if own:
            k = own[0]
            pr = self.problem_by[k]
            fixes.append(Fix(f"Help {t.name} first", "Vigor", Act("talk", t.name, t.pos), [Need(pr.why, k)]))
        return f"Win the trust of the {c.name}", f"{c.race.description()} They {c.customs[1]}.", fixes

    def rule_know(self, what: str) -> tuple[str, str, list[Fix]]:
        f = self.f
        if what.startswith("tongue:"):
            p = int(what.split(":")[1])
            c = f.peoples[p]
            t = (f.towns_of(p) or f.towns)[0]
            fixes = [Fix(f"Listen in the market of {t.name} for days", "Attention", Act("wait", "in the market", t.pos), [Need("They fall silent when a stranger listens.|"
                                                                                                                               "Nobody speaks freely in front of an off-worlder.", ("trust", p))])]
            signs = [s for s in f.signs if s.culture == p]
            if signs:
                fixes.append(Fix("Puzzle out their signposts against the places you know", "Intellect", Act("read", "a signpost", signs[0].pos)))
            fixes.append(Fix(f"Travel with a {c.name} caravan", "Presence", Act("reach", "the caravan road", f.road_near(t.pos)),
                             [Need(f"The {c.name} caravans carry no passengers for free.|The caravan master wants a gift first.",
                                   have((f.values(p), 4)))]))
            return f"Learn the {c.name} tongue", f"Their words: {', '.join(c.language.word_for(x) for x in ('friend', 'water', 'fire'))}...", fixes
        if what == "the Ancient word":
            fixes = [Fix(f"Read the stone {st.name}", "Intellect", Act("read", f"the stone {st.name}", st.pos),
                         [Need("The carving is worn almost smooth: only a rubbing would bring it out.|"
                               "Wind has sanded the signs flat; you need something soft to take a rubbing.", have(("soft", 4)))])
                     for st in f.stones[:2]]
            fixes.append(Fix("Listen to the hum of the ruin at night", "Attention", Act("wait", "a night in the ruin", f.ancient[0].pos if f.ancient else None),
                             [Need("Nights in the ruin are black as pitch.|No fire burns long down there.", have(("glowing", 4)))]))
            if f.peoples:
                singers = self.r.randrange(len(f.peoples))
                fixes.append(Fix("Ask the people who still keep the old songs", "Presence", Act("talk", "the singers", f.town_pos(singers)),
                                 [Need("The songs are not sung for strangers.", ("trust", singers))]))
            return "Learn the word that opens the Ancients' doors", "It is carved on the standing stones, if anyone could read them.", fixes
        if what == "safe food":
            return "Find out which plants are safe", "Some look alike, and one kind kills.", [
                Fix("Taste a little of each, and wait", "Luck", Act("eat", "a little of each"),
                    [Need("One of them might kill you: keep a remedy at hand.", have(("healing", 4)))]),
                Fix("Watch what the grazers eat", "Perception", Act("wait", "near a herd")),
            ]
        return f"Find out about {what}", "Only the old ones remember.", [
            Fix("Ask the oldest in the nearest town", "Presence", Act("talk", "the elders", f.town_pos(self.people_near())),
                [Need("The elders talk only to friends.", ("trust", self.people_near()))]),
            Fix("Search the old maps of the signposts", "Intellect", Act("read", "the signposts", f.signs[0].pos if f.signs else None),
                [Need("The maps are in a tongue you do not read.", ("know", f"tongue:{self.people_near()}"))]),
            Fix("Walk the banks until you find it", "Perception", Act("search", "the banks")),
        ]

    def people_near(self) -> int:
        t = min(self.f.towns, key=lambda t: self.f.cost[t.pos]) if self.f.towns else None
        return self.f.people_of(t) if t else 0

    def rule_lair(self, sid: str) -> tuple[str, str, list[Fix]]:
        s = next(x for x in self.f.species if x.id == sid)
        lair = self.lair(s)
        biome = self.world.biome_at(*lair) if lair else s.biomes[0]
        when = "after dark" if s.active == "night" else "at first light"
        hours = "at any hour" if s.active == "any" else f"by {s.active}"
        fixes = [
            Fix(f"Follow the {s.short()} tracks through the {biome}", "Perception", Act("reach", f"the {biome}", lair)),
            Fix(f"Wait for the {s.short()} {when} and follow it home", "Stealth", Act("wait", f"in the {biome}", lair)),
        ]
        if s.temperament == "aggressive":
            fixes.append(Fix(f"Bait the {s.short()} with something it loves", "Intellect", Act("wait", "by the bait", lair),
                             [Need(f"The {s.short()} follows its nose before its eyes.|Bait needs a smell that carries.|"
                                  f"Meat alone will not draw a {s.short()}: it wants something sharper on the wind.", have(("scented", 4)))]))
        else:
            fixes.append(Fix(f"Ask the herders where the {s.short()} beds down", "Presence", Act("talk", "the herders", self.f.town_pos(self.people_near())),
                             [Need(f"Herders keep the {s.short()} grounds to themselves.", ("trust", self.people_near()))]))
        return f"Find where the {s.short()} sleeps", f"It roams the {', '.join(s.biomes)} {hours}.", fixes

    def rule_past(self, sid: str) -> tuple[str, str, list[Fix]]:
        s = next(x for x in self.f.species if x.id == sid)
        return f"Get past the {s.short()}", f"A {s.size}, {s.temperament} {s.short()} with {s.coat}.", [
            Fix(f"Slip past the {s.short()} while it hunts elsewhere", "Stealth", Act("wait", "for your moment")),
            Fix(f"Fight your way past the {s.short()}", "Vigor", Act("defeat", f"the {s.short()}"), [Need(f"Its {s.coat} turns a knife.|Bare hands will not do against a {s.size} {s.short()}.|"
                                                                      "You need an edge that bites.", have(("sharp", 5)))]),
            Fix(f"Mask your smell from the {s.short()}", "Intellect", Act("craft", "a mask of smells"), [Need(f"The {s.short()} knows your smell by now.|Your own smell must be buried under a stronger one.|"
                      "Off-world skin smells like nothing here, and that alone gives you away.", have(("scented", 5)))]),
        ]

    def rule_cross(self, name: str) -> tuple[str, str, list[Fix]]:
        river = next(r for r in self.world.rivers if r.name == name)
        mid = river.path[len(river.path) // 2]
        return f"Cross the {name}", "It is wide and fast.", [
            Fix(f"Ford the {name} where it runs shallow", "Vigor", Act("reach", f"the {name}", mid)),
            Fix(f"Build a raft for the {name}", "Intellect", Act("craft", "a raft"), [Need(f"The {name} would swallow plain wood.|A raft wants something that floats high.|"
                                                                            "Whatever you lash together must ride the current.", have(("buoyant", 5)))]),
            Fix(f"Swing across the {name} on a line", "Agility", Act("craft", "a line"), [Need("The line must hold your weight.|A line across that water must stretch, not snap.|"
                                                                                       "Rope of grass would snap at the first swing.", have(("fibrous", 5), ("elastic", 3)))]),
        ]

    def rule_range(self, rid) -> tuple[str, str, list[Fix]]:
        pl = self.world.planet
        thin = pl is not None and pl.air == "thin"
        return f"Get over the {pl.rock + ' ' if pl else ''}mountains", "The passes are high" + (" and the air is thin." if thin else "."), [
            Fix("Climb straight over", "Vigor", Act("reach", "the ridge", rid), [Need("Your body is new and the cold is deep.", have(("warm", 5)))] if thin else []),
            Fix("Find the pass the caravans use", "Perception", Act("reach", "the pass", rid)),
            Fix("Rope up the cliff", "Agility", Act("craft", "a rope"), [Need("A rope must be strong and give a little.", have(("fibrous", 5), ("elastic", 4)))]),
        ]

    def rule_journey(self) -> tuple[str, str, list[Fix]]:
        return "Get ready for a long road", "Food and strength run out on the way.", [
            Fix("Carry food that keeps", "Perception", Act("gather", "food"), [Need("It must be filling.", have(("nutritious", 6)))]),
            Fix("Go light and hunt on the way", "Agility", Act("wait", "on the way")),
            Fix("Go by the roads, from village to village", "Presence", Act("reach", "the road")),
        ]


def generate(world: World, species: list[Species], event_seed: int) -> Quest:
    """The run's one quest: a problem of the planet, drawn by weight, grown into a graph."""
    e = Engine(world, species, event_seed)
    probs = problems(e.f, e.r, e.lair)
    if not probs:
        raise ValueError("this planet offers no problem to build a quest on")
    e.problem_keys = {pr.key for pr in probs}
    e.problem_by = {pr.key: pr for pr in probs}
    kinds: dict[str, int] = {}
    for pr in probs:
        kinds[pr.key[0]] = kinds.get(pr.key[0], 0) + 1
    best: Quest | None = None
    best_score: tuple = ()
    options = list(probs)
    while options:
        i = e.r.choices(range(len(options)), weights=[pr.weight / kinds[pr.key[0]] for pr in options])[0]
        pr = options.pop(i)
        e.reset()
        root = e.what(pr.key, 0, (), pr.fixes, pr.text, pr.why)
        q = Quest(world.seed, event_seed, pr.why, root, e.whats, e.hows, {m.id: m for m in e.f.materials})
        score = (q.cost() >= 3, len(q.whats) >= MIN_WHATS, len(q.whats))
        if best is None or score > best_score:
            best, best_score = q, score
        if score[0] and score[1]:
            break
    assert best is not None
    return best


def _problem_rule(e: Engine, key: tuple) -> tuple[str, str, list[Fix]]:
    pr = e.problem_by[key]
    return pr.text, pr.why, pr.fixes


for _kind in ("well", "fever", "beast", "cold", "famine", "bell", "bridge", "flooded", "dark", "feud", "rebuild"):
    setattr(Engine, "rule_" + _kind, lambda self, *args, _k=_kind: _problem_rule(self, (_k,) + args))


# --- playing it through, for tests and examples -------------------------------------
def chance(stat: int, dc: int) -> float:
    return max(0.1, min(0.95, 0.55 + 0.1 * (stat - dc)))


def simulate(q: Quest, stats: dict[str, int], seed: int) -> tuple[bool, list[str]]:
    """A player who tries the HOWs that suit their build first. Returns (won, what happened)."""
    r = random.Random(seed)
    log: list[str] = []
    solved: set[int] = set()
    failed: set[int] = set()

    def try_what(wid: int, depth: int) -> bool:
        if wid in solved:
            return True
        if wid in failed:
            return False
        w = q.whats[wid]
        order = sorted(w.hows, key=lambda h: (-chance(stats[q.hows[h].stat], q.hows[h].dc), len(q.hows[h].buts)))
        for hid in order:
            h = q.hows[hid]
            ok = True
            for b in h.buts:
                if b.circular:
                    if r.random() < chance(stats[b.stat], b.dc):
                        log.append(f"{'  ' * depth}  broke the circle ({b.stat})")
                    else:
                        log.append(f"{'  ' * depth}  stuck in a circle ({b.stat}): this way is closed")
                        ok = False
                        break
                elif not try_what(b.what, depth + 1):
                    ok = False
                    break
            if not ok:
                continue
            if r.random() < chance(stats[h.stat], h.dc):
                log.append(f"{'  ' * depth}+ {h.text} [{h.stat} {stats[h.stat]} vs {h.dc}]: done")
                solved.add(wid)
                return True
            log.append(f"{'  ' * depth}x {h.text} [{h.stat} {stats[h.stat]} vs {h.dc}]: failed, closed")
        failed.add(wid)
        log.append(f"{'  ' * depth}! no way left to: {w.text}")
        return False

    return try_what(q.root, 0), log


# --- text ---------------------------------------------------------------------
def render(q: Quest) -> list[str]:
    out = [f"TENSION: {q.tension}"]
    shown: set[int] = set()

    def what(wid: int, indent: str, label: str) -> None:
        w = q.whats[wid]
        if wid in shown:
            out.append(f"{indent}{label} #{wid} {w.text}  (shared: see above)")
            return
        shown.add(wid)
        out.append(f"{indent}{label} #{wid} {w.text}")
        if w.why:
            out.append(f"{indent}     ({w.why})")
        for hid in w.hows:
            h = q.hows[hid]
            out.append(f"{indent}   HOW [{h.stat} {h.dc}] {h.text}  -> {h.act.text()}")
            for b in h.buts:
                if b.circular:
                    out.append(f"{indent}      BUT {b.text}  -> dilemma: {b.stat} {b.dc}")
                else:
                    out.append(f"{indent}      BUT {b.text}")
                    what(b.what, indent + "         ", "WHAT")

    what(q.root, "", "GOAL")
    return out
