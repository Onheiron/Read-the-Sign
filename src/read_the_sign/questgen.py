"""The quest engine: one big quest per run, generated as a graph of WHAT / HOW / BUT.

A WHAT is something that must come true ("end the feud between the A and the B").
Each WHAT has a few HOWs, the ways to get there; any one of them is enough. A HOW
is an action the game knows (reach, talk, search, defeat, read, bring, gather, wait)
and a check on a stat: it can fail, and a failed HOW is closed for good. Before you
can try a HOW, each of its BUTs must be dealt with: every BUT is a new WHAT, with
its own HOWs and BUTs. A BUT that would lead back to a WHAT above it is a circle:
it becomes a dilemma, broken only by a stat check.

Nothing is invented: every WHAT, HOW and BUT is taken from what the planet
generated (its peoples and their traits and customs, its history of fires and
conquests, its towns, ruins, stones and signposts, its beasts and plants). The
same WHAT reached twice is one node: the graph is shared, not a tree.

The run is won when the root WHAT comes true, and lost when it has no HOW left.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field

from . import rng
from .civ import YEARS
from .fauna import Species
from .flora import Plant, generate_flora
from .world import World

APPROACH = {"force": "Vigor", "words": "Presence", "wit": "Intellect", "eye": "Perception", "stealth": "Stealth",
            "gift": "Presence", "patience": "Attention", "luck": "Luck", "nimble": "Agility"}
MAX_DEPTH = 4
BUT_CHANCE = [1.0, 0.85, 0.6, 0.35, 0.0]  # chance that a possible BUT is real, by depth of the WHAT
HOWS_PER_WHAT = [4, 3, 3, 2, 2]
# How a people's weakness gets in the way of making peace with them.
GRUDGE = {"frail": "have buried too many of their own to forgive", "clumsy": "never forget who laughed at them",
          "short-sighted": "see only their own side of it", "easily distracted": "forget every promise by the next moon",
          "loud": "shout down anyone who speaks for the other side", "blunt": "say things that start new fights"}
FOOD_LAYERS = ("ground", "shrub", "water")


@dataclass
class Act:
    verb: str  # reach, talk, search, defeat, read, bring, gather, wait
    target: str  # a name for people to read
    pos: tuple[int, int] | None = None
    ref: str = ""  # species id, plant id ...

    def text(self) -> str:
        where = f" ({self.pos[0]},{self.pos[1]})" if self.pos else ""
        return f"{self.verb} {self.target}{where}"


@dataclass
class But:
    text: str
    what: int | None = None  # the WHAT it becomes
    circular: bool = False  # leads back up the graph: a dilemma, broken by a check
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

    def cost(self) -> int:
        """The fewest actions that solve the root, if every check succeeds."""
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
            h = self.hows[hid]
            return 1 + sum(1 if b.circular else what(b.what, path) for b in h.buts if b.what is not None or b.circular)

        return int(what(self.root, frozenset()))

    def depth(self) -> int:
        return max(w.depth for w in self.whats.values())


# --- what the planet offers ---------------------------------------------------
class Facts:
    def __init__(self, world: World, species: list[Species], flora: list[Plant]) -> None:
        from .quest import reachable

        self.world = world
        self.species = [s for s in species if s.id != "machine"]
        self.flora = flora
        self.reach = reachable(world, world.start)
        self.peoples = world.cultures
        lms = [lm for lm in world.landmarks.values() if lm.pos in self.reach]
        self.towns = [lm for lm in lms if lm.kind in ("village", "town")]
        self.ancient = [lm for lm in lms if lm.kind == "ruin" and lm.ancient]
        self.stones = [lm for lm in lms if lm.kind == "stone"]
        self.signs = [lm for lm in lms if lm.kind == "signpost"]
        self.fallen = [s for s in world.settlements if s.fallen is not None and s.pos in self.reach]
        self.conquered = [s for s in world.settlements if s.fallen is None and s.peoples and s.peoples[0] != s.culture
                          and s.pos in self.reach]
        self.hunters = [s for s in self.species if s.temperament == "aggressive"]
        self.grazers = [s for s in self.species if s.temperament == "skittish"]

    def name(self, p: int) -> str:
        return self.peoples[p].name

    def town(self, name: str):
        return next((t for t in self.towns if t.name == name), None)

    def fallen_town(self, name: str):
        return next((s for s in self.fallen if s.name == name), None)

    def people_of(self, town) -> int:
        return town.peoples[0] if town.peoples else (town.culture or 0)

    def towns_of(self, p: int) -> list:
        return sorted((t for t in self.towns if self.people_of(t) == p), key=lambda t: math.dist(t.pos, self.world.start))

    def biomes_near(self, pos, radius: int = 6) -> set[str]:
        x0, y0 = pos
        return {self.world.biome_at(x, y) for y in range(y0 - radius, y0 + radius + 1) for x in range(x0 - radius, x0 + radius + 1)
                if self.world.inside(x, y)}

    def threats_to(self, pos) -> list[Species]:
        near = self.biomes_near(pos)
        return [s for s in self.hunters if set(s.biomes) & near]

    def lair(self, s: Species, r: random.Random, near=None) -> tuple[int, int] | None:
        near = near or self.world.start
        tiles = sorted(p for p in self.reach if self.world.biome_at(*p) in s.biomes and 4 <= math.dist(p, near) <= 16
                       and p not in self.world.landmarks)
        return r.choice(tiles) if tiles else None

    def growing_near(self, pos, edible: bool) -> list[Plant]:
        near = self.biomes_near(pos, 4)
        return [p for p in self.flora if p.edible == edible and p.layer in FOOD_LAYERS and set(p.biomes) & near]

    def nearest(self, items, pos):
        return min(items, key=lambda x: math.dist(x.pos, pos)) if items else None


# --- the engine ------------------------------------------------------------------
@dataclass
class HowSpec:
    text: str
    approach: str
    act: Act
    buts: list[tuple[str, tuple]] = field(default_factory=list)  # (text, key of the WHAT it becomes)


class Engine:
    def __init__(self, world: World, species: list[Species], event_seed: int) -> None:
        self.world = world
        self.f = Facts(world, species, generate_flora(world))
        self.r = rng.stream(event_seed, "questgen")
        self.whats: dict[int, What] = {}
        self.hows: dict[int, How] = {}
        self.by_key: dict[tuple, int] = {}
        self.lairs: dict[str, tuple[int, int] | None] = {}
        self.ranges = _ranges(world)

    def pick(self, options: list[str]) -> str:
        return self.r.choice(options)

    def lair(self, s: Species, near=None) -> tuple[int, int] | None:
        if s.id not in self.lairs:
            self.lairs[s.id] = self.f.lair(s, self.r, near)
        return self.lairs[s.id]

    # building the graph
    def what(self, key: tuple, depth: int, above: tuple[tuple, ...]) -> int:
        if key in self.by_key:
            return self.by_key[key]
        text, why = self.describe(key)
        wid = len(self.whats) + 1
        node = What(wid, key, text, why, depth)
        self.whats[wid] = node
        self.by_key[key] = wid
        specs = [s for s in RULES[key[0]](self, *key[1:]) if s is not None]
        self.r.shuffle(specs)
        if depth == 0:  # the goal itself is never one errand away: keep the ways that have something in the way
            hard = [sp for sp in specs if sp.buts or self.obstacles(sp.act)]
            specs = hard if len(hard) >= 2 else specs
        for spec in specs[:HOWS_PER_WHAT[min(depth, MAX_DEPTH)]]:
            hid = len(self.hows) + 1
            stat = APPROACH[spec.approach]
            dc = (4 if depth == 0 else 3) + self.r.randint(0, 2)
            how = How(hid, spec.text, spec.approach, stat, dc, spec.act)
            self.hows[hid] = how
            node.hows.append(hid)
            for text, bkey in spec.buts + (self.obstacles(spec.act) if depth <= 2 else []):
                if depth >= MAX_DEPTH or self.r.random() > BUT_CHANCE[min(depth, MAX_DEPTH)]:
                    continue
                if bkey in above or bkey == key:
                    stat2 = self.r.choice(["Presence", "Intellect", "Luck"])
                    how.buts.append(But(f"{text} And that is the very thing you are trying to fix: a circle.",
                                        circular=True, stat=stat2, dc=5 + self.r.randint(0, 1)))
                    continue
                how.buts.append(But(text, self.what(bkey, depth + 1, above + (key,))))
        return wid

    def obstacles(self, act: Act) -> list[tuple[str, tuple]]:
        """What the land puts between the landing site and the place of an action."""
        if act.pos is None:
            return []
        w, start = self.world, self.world.start
        n = max(abs(act.pos[0] - start[0]), abs(act.pos[1] - start[1]))
        line = [(round(start[0] + (act.pos[0] - start[0]) * i / n), round(start[1] + (act.pos[1] - start[1]) * i / n))
                for i in range(1, n)] if n > 1 else []
        out: list[tuple[str, tuple]] = []
        river = next((w.river_at[t] for t in line if t in w.river_at), None)
        if river is not None:
            out.append((f"The river {river.name} runs across the way there.", ("river", river.name)))
        high = [t for t in line if t in self.ranges and math.dist(t, act.pos) > 2]
        if len(high) >= 2:
            out.append(("The way there crosses the mountains.", ("mountains", self.ranges[high[0]])))
        if math.dist(start, act.pos) > 20:
            days = round(math.dist(start, act.pos) * 1.5 / 24 + 0.5)
            out.append((f"It is {days} days on foot, and the land on the way feeds nobody.", ("journey", act.target)))
        return out

    def describe(self, key: tuple) -> tuple[str, str]:
        f, k = self.f, key[0]
        if k == "end_feud":
            a, b = f.name(key[1]), f.name(key[2])
            lines = [c for c in f.world.chronicle if a in c and b in c]
            return f"End the feud between the {a} and the {b}", " ".join(lines[-2:]) or f"The {a} and the {b} do not trade or marry."
        if k == "trust":
            p = f.peoples[key[1]]
            return f"Win the trust of the {p.name}", f"The {p.name} are {p.race.traits[0]} but {p.race.weakness}; they {p.customs[0]}."
        if k == "tongue":
            if key[1] < 0:
                return "Learn to read the words of the Ancients", "Their marks are on every stone, and nobody alive reads them."
            return f"Learn enough of the {f.name(key[1])} tongue", "Words are carved on their signposts and spoken in their streets."
        if k == "record":
            s = f.fallen_town(key[1])
            return f"Find out what really happened at {key[1]}", (f"{key[1]} of the {f.name(s.culture)} burned in year {s.fallen}; "
                                                                  f"the {f.name(s.fallen_to)} are blamed.")
        if k == "prove":
            s = self.species_by(key[1])
            return f"Make the {f.name(key[2])} see the {s.short()} as a danger", f"It is a {s.size}, {s.temperament} beast with {s.coat}."
        if k == "lair":
            s = self.species_by(key[1])
            return f"Find where the {s.short()} sleeps", f"It roams the {', '.join(s.biomes)}, by {s.active}."
        if k == "threat":
            s = self.species_by(key[1])
            return f"Free {key[2]} from the {s.short()}", f"A {s.size} {s.short()} with {s.coat} hunts around {key[2]}."
        if k == "uncover":
            return f"Uncover what the Ancients left in {key[1]}", "Your ship picked up a faint, patterned signal from that ruin."
        if k == "seal":
            return f"Open the way into {key[1]}", "The Ancients sealed their halls."
        if k == "resettle":
            s = f.fallen_town(key[2])
            return f"Help the {f.name(key[1])} return to {key[2]}", (f"They lost it to the {f.name(s.fallen_to)} in year {s.fallen}, "
                                                                     "and still sing about it.")
        if k == "feed":
            return f"Get {key[1]} through the hungry season", "The stores are low and the fields are poor."
        if k == "gift":
            p = f.peoples[key[1]]
            return f"Find a gift worthy of the {p.name}", f"The {p.name} {p.customs[1]}."
        if k == "weapon":
            return "Find a weapon fit for a giant", "Nothing you carry would scratch it."
        if k == "river":
            return f"Cross the river {key[1]}", "It is wide and fast, and there is no ferry."
        if k == "mountains":
            pl = f.world.planet
            rock = f"{pl.rock} " if pl else ""
            return f"Get across the {rock}mountains", "The peaks stand in the way."
        if k == "journey":
            return f"Get ready for the long road to {key[1]}", "Food and strength run out on the way."
        return key[0], ""

    def species_by(self, sid: str) -> Species:
        return next(s for s in self.f.species if s.id == sid)


# --- the rules: for each kind of WHAT, the HOWs the planet allows, each with its possible BUTs ---------
def _end_feud(e: Engine, a: int, b: int) -> list[HowSpec | None]:
    f = e.f
    A, B = f.name(a), f.name(b)
    ta, tb = (f.towns_of(a) or f.towns)[0], (f.towns_of(b) or f.towns)[0]
    out: list[HowSpec | None] = []
    fires = [s for s in f.fallen if {s.culture, s.fallen_to} == {a, b}]
    if fires:
        fire = max(fires, key=lambda s: s.fallen)
        out.append(HowSpec(e.pick([f"Bring out the truth about the fire at {fire.name}", f"Settle who really burned {fire.name}"]), "wit",
                           Act("talk", f"the elders of {ta.name} and {tb.name}", ta.pos),
                           [(f"It happened {YEARS - fire.fallen} years ago, and nobody who saw it is alive.", ("record", fire.name)),
                            (f"The {f.name(fire.culture)} will not listen to anyone who has not shared their grief.",
                             ("trust", fire.culture))]))
    for s in f.hunters:
        if set(s.biomes) & (f.biomes_near(ta.pos) | f.biomes_near(tb.pos)):
            lair = e.lair(s, ta.pos)
            if lair is None:
                continue
            calm = tb if not set(s.biomes) & f.biomes_near(tb.pos) else ta
            who = b if calm is tb else a
            out.append(HowSpec(f"Unite them against the {s.short()}", "force", Act("defeat", f"the {s.short()}", lair, s.id),
                               [(f"The {f.name(who)} do not fear the {s.short()}: it never comes near {calm.name}.", ("prove", s.id, who)),
                                ("Nobody knows where it sleeps.", ("lair", s.id))]))
            break
    wa = f.peoples[a].race.weakness
    out.append(HowSpec(e.pick(["Clear the old grudge with honest words", "Talk the grudge out of them, elder by elder"]), "words",
                       Act("talk", f"the elders of {ta.name}", ta.pos),
                       [(f"The {A} {GRUDGE.get(wa, 'are slow to forgive')}.", ("trust", a)),
                        (f"The {B} {f.peoples[b].customs[0]}, and expect the same of you.", ("gift", b))]))
    mixed = [t for t in f.towns if a in t.peoples and b in t.peoples]
    if mixed:
        t = mixed[0]
        con = next((s for s in f.conquered if s.name == t.name), None)
        buts = [(f"{t.name} was taken by force, and the {f.name(con.culture)} have not forgotten.", ("trust", con.culture))] if con else []
        out.append(HowSpec(f"Show them {t.name}, where both peoples already live side by side", "words", Act("talk", t.name, t.pos), buts))
    if f.stones and f.ancient:
        st = f.nearest(f.stones, ta.pos)
        out.append(HowSpec("Remind them of the Ancients both peoples honour", "wit", Act("read", f"the stone {st.name}", st.pos),
                           [("Nobody remembers what the Ancients taught.", ("uncover", f.nearest(f.ancient, st.pos).name))]))
    out.append(HowSpec(f"Carry messages between {ta.name} and {tb.name} until the elders agree to meet", "patience",
                       Act("reach", tb.name, tb.pos), [(f"{tb.name} does not open its gates to a friend of the {A}.", ("trust", b))]))
    return out


def _trust(e: Engine, p: int) -> list[HowSpec | None]:
    f = e.f
    P = f.peoples[p]
    towns = f.towns_of(p) or f.towns
    t = towns[0]
    out: list[HowSpec | None] = [
        HowSpec(f"Bring the {P.name} a gift they value", "gift", Act("bring", f"a gift to {t.name}", t.pos),
                [(f"The {P.name} {P.customs[1]}; a stranger's trinket means nothing to them.", ("gift", p))]),
        HowSpec(f"Speak to the {P.name} in their own tongue", "wit", Act("talk", t.name, t.pos),
                [(f"You do not know a word of the {P.name} tongue.", ("tongue", p))]),
        HowSpec(f"Honour their ways: they {P.customs[0]}", "words", Act("talk", t.name, t.pos), []),
    ]
    threats = f.threats_to(t.pos)
    if threats:
        s = threats[0]
        out.append(HowSpec("Help them with what they fear most", "force", Act("talk", t.name, t.pos),
                           [(f"A {s.short()} takes their herds, and they think of nothing else.", ("threat", s.id, t.name))]))
    return out


def _tongue(e: Engine, p: int) -> list[HowSpec | None]:
    f = e.f
    if p < 0:  # the Ancients
        out: list[HowSpec | None] = []
        for st in f.stones[:2]:
            out.append(HowSpec(f"Copy the marks of the stone {st.name} and compare them", "wit", Act("read", f"the stone {st.name}", st.pos)))
        if f.ancient:
            r = f.ancient[-1]
            out.append(HowSpec(f"Search {r.name} for a carving with words and pictures side by side", "eye",
                               Act("search", r.name, r.pos)))
        leave = [c for c in f.peoples if "Ancients" in " ".join(c.customs)]
        if leave:
            c = leave[0]
            t = (f.towns_of(c.index) or f.towns)[0]
            out.append(HowSpec(f"Ask the {c.name}, who still leave food for the Ancients", "words", Act("talk", t.name, t.pos),
                               [(f"The {c.name} keep those words for their own.", ("trust", c.index))]))
        return out or [HowSpec("Puzzle the marks out alone, night after night", "patience", Act("wait", "three nights"))]
    P = f.peoples[p]
    t = (f.towns_of(p) or f.towns)[0]
    out = [HowSpec(f"Listen for days in the streets of {t.name}", "patience", Act("talk", t.name, t.pos),
                   [(f"{t.name} has no love for strangers who stare.", ("trust", p))])]
    signs = [s for s in f.signs if s.culture == p]
    if signs:
        s = signs[0]
        out.append(HowSpec("Puzzle out a signpost they carved, against the places you know", "wit", Act("read", "a signpost", s.pos)))
    if f.world.roads:
        road = sorted(f.world.roads & f.reach)
        if road:
            pos = road[len(road) // 2]
            out.append(HowSpec(f"Walk with a {P.name} caravan and learn as you go", "words", Act("reach", "the road", pos)))
    return out


def _record(e: Engine, name: str) -> list[HowSpec | None]:
    f = e.f
    s = f.fallen_town(name)
    out: list[HowSpec | None] = []
    buts = []
    den = [h for h in f.hunters if set(h.biomes) & f.biomes_near(s.pos, 2)]
    if den:
        buts.append((f"A {den[0].short()} has made its den among the ashes.", ("threat", den[0].id, name)))
    out.append(HowSpec(f"Search the ashes of {name}", "eye", Act("search", name, s.pos), buts))
    if f.stones:
        st = f.nearest(f.stones, s.pos)
        out.append(HowSpec(f"Read the stone {st.name}, which remembers the old towns", "wit", Act("read", f"the stone {st.name}", st.pos),
                           [(f"It is carved in the tongue of the {f.name(s.culture)}, as it was spoken then.", ("tongue", s.culture))]))
    kin = f.towns_of(s.culture)
    if kin:
        t = kin[0]
        out.append(HowSpec(f"Ask the oldest of {t.name}", "words", Act("talk", t.name, t.pos),
                           [("The old ones will not speak of the fire to a stranger.", ("trust", s.culture))]))
    foes = f.towns_of(s.fallen_to)
    if foes:
        t = foes[0]
        out.append(HowSpec(f"Find the song the {f.name(s.fallen_to)} of {t.name} sing about their victory", "stealth",
                           Act("talk", t.name, t.pos)))
    return out


def _prove(e: Engine, sid: str, p: int) -> list[HowSpec | None]:
    f = e.f
    s = e.species_by(sid)
    lair = e.lair(s)
    P = f.name(p)
    biome = f.world.biome_at(*lair) if lair else s.biomes[0]
    return [
        HowSpec(f"Bring the {P} a trophy of the {s.short()}", "force", Act("defeat", f"the {s.short()}", lair, sid),
                [("Nobody knows where it sleeps.", ("lair", sid))]),
        HowSpec(f"Lead a {P} hunter to its trail", "eye", Act("reach", f"its trail in the {biome}", lair),
                [(f"The {P} will not follow a stranger into the {biome}.", ("trust", p))]),
        HowSpec(f"Let the {P} see it hunt, from a safe place", "stealth", Act("wait", f"by its trail in the {biome}", lair)),
    ]


def _lair(e: Engine, sid: str) -> list[HowSpec | None]:
    f = e.f
    s = e.species_by(sid)
    lair = e.lair(s)
    if lair is None:
        return [HowSpec(f"Wander until you cross the {s.short()}", "luck", Act("wait", "in the wild"))]
    biome = f.world.biome_at(*lair)
    t = f.nearest(f.towns, lair)
    out: list[HowSpec | None] = [HowSpec(f"Follow its tracks through the {biome}", "eye", Act("reach", f"the {biome}", lair))]
    if t:
        out.append(HowSpec(f"Ask the hunters of {t.name}", "words", Act("talk", t.name, t.pos)))
    when = "after dark" if s.active == "night" else "at first light"
    out.append(HowSpec(f"Wait for it {when} and follow it home", "stealth", Act("wait", f"near the {biome}", lair)))
    return out


def _threat(e: Engine, sid: str, place: str) -> list[HowSpec | None]:
    f = e.f
    s = e.species_by(sid)
    lair = e.lair(s)
    t = f.town(place)
    buts = [("Nobody knows where it sleeps.", ("lair", sid))]
    if s.size == "large":
        buts.append(("It is bigger than anything you have fought.", ("weapon",)))
    out: list[HowSpec | None] = [HowSpec(f"Hunt the {s.short()} down", "force", Act("defeat", f"the {s.short()}", lair, sid), buts)]
    poison = f.growing_near(lair or f.world.start, edible=False)
    if poison:
        pl = poison[0]
        b2 = [(f"Nobody in {place} knows which plant it fears.", ("trust", f.people_of(t)))] if t else []
        out.append(HowSpec(f"Drive it off with the smoke of {pl.colour} {pl.form}", "wit", Act("gather", f"{pl.colour} {pl.form}", None, pl.id), b2))
    out.append(HowSpec(f"Lead it far from {place}, into the wild", "nimble", Act("reach", "its hunting ground", lair),
                       [("Nobody knows where it sleeps.", ("lair", sid))]))
    return out


def _weapon(e: Engine) -> list[HowSpec | None]:
    f = e.f
    out: list[HowSpec | None] = []
    if f.ancient:
        r = f.ancient[0]
        out.append(HowSpec(f"Search {r.name} for a weapon of the Ancients", "eye", Act("search", r.name, r.pos),
                           [(f"The halls of {r.name} are sealed.", ("seal", r.name))]))
    smiths = [c for c in f.peoples if "tools" in c.craft or "copper" in c.craft]
    if smiths:
        c = smiths[0]
        t = (f.towns_of(c.index) or f.towns)[0]
        out.append(HowSpec(f"Have the {c.name} of {t.name} forge you a spear", "gift", Act("bring", t.name, t.pos),
                           [(f"The {c.name} want something worthy in return.", ("gift", c.index))]))
    out.append(HowSpec("Lay a trap at a narrow pass", "wit", Act("wait", "at a pass")))
    return out


def _uncover(e: Engine, name: str) -> list[HowSpec | None]:
    f = e.f
    r = next(x for x in f.ancient if x.name == name)
    out: list[HowSpec | None] = [HowSpec(f"Search {name} to its depths", "eye", Act("search", name, r.pos),
                                         [("The way in is sealed.", ("seal", name))])]
    if f.stones:
        st = f.nearest(f.stones, r.pos)
        out.append(HowSpec(f"Read the stones that name {name}", "wit", Act("read", f"the stone {st.name}", st.pos),
                           [("The Ancients wrote in a tongue nobody speaks now.", ("tongue", -1))]))
    guards = [h for h in f.hunters if set(h.biomes) & f.biomes_near(r.pos, 3)]
    if guards:
        g = guards[0]
        out.append(HowSpec(f"Follow the {g.short()} that goes in and out of {name}", "stealth", Act("reach", name, r.pos),
                           [(f"The {g.short()} does not like to be followed.", ("threat", g.id, name))]))
    return out


def _seal(e: Engine, name: str) -> list[HowSpec | None]:
    f = e.f
    r = next(x for x in f.ancient if x.name == name)
    out: list[HowSpec | None] = [HowSpec("Force the seal", "force", Act("search", name, r.pos))]
    if f.stones:
        st = f.nearest(f.stones, r.pos)
        out.append(HowSpec(f"Find the opening word on the stone {st.name}", "wit", Act("read", f"the stone {st.name}", st.pos),
                           [("The word is in the tongue of the Ancients.", ("tongue", -1))]))
    out.append(HowSpec("Find a crack the builders missed", "luck", Act("search", name, r.pos)))
    return out


def _resettle(e: Engine, p: int, name: str) -> list[HowSpec | None]:
    f = e.f
    s = f.fallen_town(name)
    out: list[HowSpec | None] = []
    den = [h for h in f.hunters if set(h.biomes) & f.biomes_near(s.pos, 3)]
    out.append(HowSpec(f"Clear the ruins of {name}", "force", Act("search", name, s.pos),
                       [(f"A {den[0].short()} has made its home among the stones.", ("threat", den[0].id, name))] if den else []))
    if s.fallen_to is not None and s.fallen_to != p and f.towns_of(s.fallen_to):
        t = f.towns_of(s.fallen_to)[0]
        out.append(HowSpec(f"Win back the right to {name} from the {f.name(s.fallen_to)}", "words", Act("talk", t.name, t.pos),
                           [(f"The {f.name(s.fallen_to)} still hold that {name} was theirs to burn.", ("end_feud", *sorted((p, s.fallen_to))))]))
    if f.stones:
        st = f.nearest(f.stones, s.pos)
        out.append(HowSpec(f"Find the old boundary stone of {name}", "wit", Act("read", f"the stone {st.name}", st.pos),
                           [(f"The boundary is written in the old {f.name(p)} script.", ("tongue", p))]))
    exiles = [t for t in f.towns if p in t.peoples and f.people_of(t) != p]
    if exiles:
        t = exiles[0]
        out.append(HowSpec(f"Gather the {f.name(p)} families scattered in {t.name}", "words", Act("talk", t.name, t.pos),
                           [(f"The {f.name(p)} of {t.name} have made a life there, and fear to lose it.", ("trust", p))]))
    return out


def _feed(e: Engine, name: str) -> list[HowSpec | None]:
    f = e.f
    t = f.town(name)
    p = f.people_of(t)
    out: list[HowSpec | None] = []
    food = f.growing_near(t.pos, edible=True)
    if food:
        pl = food[0]
        like = [q for q in f.flora if not q.edible and q.form == pl.form and q.id != pl.id]
        buts = [(f"They fear it: it looks just like the {like[0].colour} {like[0].form}, which is poison.", ("trust", p))] if like else []
        out.append(HowSpec(f"Show them that the {pl.colour} {pl.form} is good to eat", "wit",
                           Act("gather", f"{pl.colour} {pl.form}", None, pl.id), buts))
    if f.grazers:
        g = f.grazers[0]
        out.append(HowSpec(f"Hunt {g.short()}s for their stores", "nimble", Act("defeat", f"a {g.short()}", e.lair(g, t.pos), g.id)))
    others = [o for o in f.towns if o.name != name]
    if others:
        o = f.nearest(others, t.pos)
        q = f.people_of(o)
        buts = []
        threat = [h for h in f.hunters if set(h.biomes) & f.biomes_near(o.pos, 4)]
        if threat:
            buts.append((f"The road to {o.name} crosses the hunting ground of a {threat[0].short()}.", ("threat", threat[0].id, o.name)))
        if q != p and any({s.culture, s.fallen_to} == {p, q} for s in f.fallen):
            buts.append((f"The {f.name(q)} of {o.name} will not trade with the {f.name(p)}.", ("end_feud", *sorted((p, q)))))
        out.append(HowSpec(f"Open the road to {o.name} for trade", "words", Act("reach", o.name, o.pos), buts))
    return out


def _gift(e: Engine, p: int) -> list[HowSpec | None]:
    f = e.f
    out: list[HowSpec | None] = []
    for c in f.peoples:
        if c.index != p and f.towns_of(c.index):
            t = f.towns_of(c.index)[0]
            out.append(HowSpec(f"Trade for {c.craft} in {t.name}", "gift", Act("bring", c.craft, t.pos),
                               [(f"The {c.name} want {f.peoples[p].craft} in return.", ("gift", c.index))]))
            break
    if f.ancient:
        r = f.ancient[-1]
        out.append(HowSpec(f"Search {r.name} for something old and beautiful", "luck", Act("search", r.name, r.pos)))
    sweet = [q for q in f.flora if q.edible and q.layer in FOOD_LAYERS]
    if sweet:
        q = sweet[0]
        out.append(HowSpec(f"Gather {q.colour} {q.form}, which do not grow near them", "eye",
                           Act("gather", f"{q.colour} {q.form}", None, q.id)))
    return out


def _river(e: Engine, name: str) -> list[HowSpec | None]:
    f = e.f
    river = next(r for r in f.world.rivers if r.name == name)
    mid = river.path[len(river.path) // 2]
    out: list[HowSpec | None] = [HowSpec(f"Ford the {name} where it runs shallow", "force", Act("reach", f"the {name}", mid))]
    bridge = [t for t in river.path if t in f.world.roads]
    if bridge:
        out.append(HowSpec("Find the bridge where the road crosses it", "eye", Act("reach", "the bridge", bridge[0])))
    wood = [p for p in f.flora if p.layer in ("canopy", "water")]
    if wood:
        p = wood[0]
        out.append(HowSpec(f"Build a raft from {p.colour} {p.form}", "wit", Act("gather", f"{p.colour} {p.form}", None, p.id)))
    out.append(HowSpec("Swim it at night, when it runs slow", "nimble", Act("wait", "for the night by the river", mid)))
    return out


def _mountains(e: Engine, where: tuple[int, int]) -> list[HowSpec | None]:
    f = e.f
    out: list[HowSpec | None] = []
    buts = []
    if f.world.planet is not None and f.world.planet.air == "thin":
        buts.append(("The air up there is too thin for a body that is still new.", ("journey", "the high passes")))
    out.append(HowSpec("Climb straight over the ridge", "force", Act("reach", "the ridge", where), buts))
    out.append(HowSpec("Find the pass the caravans use", "eye", Act("reach", "the pass", where)))
    t = f.nearest(f.towns, where)
    if t:
        p = f.people_of(t)
        out.append(HowSpec(f"Hire a {f.name(p)} guide in {t.name}", "words", Act("talk", t.name, t.pos),
                           [(f"The guides of {t.name} want {f.peoples[p].craft} for their trouble.", ("gift", p))]))
    return out


def _journey(e: Engine, target: str) -> list[HowSpec | None]:
    f = e.f
    out: list[HowSpec | None] = []
    food = [p for p in f.flora if p.edible and p.layer in FOOD_LAYERS]
    if food:
        p = food[0]
        out.append(HowSpec(f"Fill your bag with {p.colour} {p.form}, which keeps", "eye", Act("gather", f"{p.colour} {p.form}", None, p.id)))
    if f.towns:
        t = f.towns[0]
        out.append(HowSpec(f"Buy travel food in {t.name}", "gift", Act("bring", "something to trade", t.pos)))
    if f.world.roads:
        out.append(HowSpec("Go by the roads, from village to village", "patience", Act("wait", "a few more days on the road")))
    out.append(HowSpec("Go light and fast, and hunt on the way", "nimble", Act("wait", "on the way")))
    return out


RULES = {
    "end_feud": _end_feud, "trust": _trust, "tongue": _tongue, "record": _record, "prove": _prove, "lair": _lair,
    "threat": _threat, "weapon": lambda e: _weapon(e), "uncover": _uncover, "seal": _seal, "resettle": _resettle,
    "feed": _feed, "gift": _gift, "river": _river, "mountains": _mountains, "journey": _journey,
}


# --- the root: the planet's sharpest tension ----------------------------------------
def tensions(e: Engine) -> list[tuple[float, tuple, str]]:
    f = e.f
    out: list[tuple[float, tuple, str]] = []
    pairs: dict[tuple[int, int], int] = {}
    for s in f.world.settlements:
        if s.fallen is not None and s.fallen_to is not None and s.fallen_to != s.culture:
            pairs[tuple(sorted((s.culture, s.fallen_to)))] = pairs.get(tuple(sorted((s.culture, s.fallen_to))), 0) + 1
        if s.fallen is None and s.peoples and s.peoples[0] != s.culture:
            pairs[tuple(sorted((s.culture, s.peoples[0])))] = pairs.get(tuple(sorted((s.culture, s.peoples[0]))), 0) + 1
    for (a, b), n in pairs.items():
        if f.towns_of(a) and f.towns_of(b):
            out.append((2.0 + n, ("end_feud", a, b), f"{n} fire(s) and conquest(s) between the {f.name(a)} and the {f.name(b)} in the chronicle"))
    for t in f.towns:
        for s in f.threats_to(t.pos)[:1]:
            if e.lair(s, t.pos):
                out.append((1.5, ("threat", s.id, t.name), f"a {s.size} {s.short()} hunts around {t.name}"))
    for s in f.fallen:
        if f.towns_of(s.culture):
            out.append((1.5, ("resettle", s.culture, s.name), f"the {f.name(s.culture)} lost {s.name} in year {s.fallen}"))
    for r in f.ancient:
        out.append((1.2, ("uncover", r.name), f"a signal from the ruin {r.name}"))
    for t in f.towns:
        if f.world.biome_at(*t.pos) in ("tundra", "taiga", "desert", "beach"):
            out.append((1.0, ("feed", t.name), f"{t.name} stands on poor land ({f.world.biome_at(*t.pos)})"))
    # a kind of tension weighs the same however many towns or ruins offer it
    count: dict[str, int] = {}
    for _w, key, _t in out:
        count[key[0]] = count.get(key[0], 0) + 1
    return [(w / count[key[0]], key, t) for w, key, t in out]


MIN_WHATS = 7  # a run's quest must be a real graph, not a single errand


def generate(world: World, species: list[Species], event_seed: int) -> Quest:
    """The run's one quest: the planet's tensions, drawn by weight, until one grows into a full graph."""
    e = Engine(world, species, event_seed)
    options = tensions(e)
    if not options:
        raise ValueError("this planet offers no tension to build a quest on")
    best: Quest | None = None
    while options:
        i = e.r.choices(range(len(options)), weights=[w for w, _k, _t in options])[0]
        _w, key, why = options.pop(i)
        e.whats, e.hows, e.by_key = {}, {}, {}
        root = e.what(key, 0, ())
        q = Quest(world.seed, event_seed, why, root, e.whats, e.hows)
        if best is None or len(q.whats) > len(best.whats):
            best = q
        if len(q.whats) >= MIN_WHATS:
            break
    assert best is not None
    return best


def _ranges(world: World) -> dict[tuple[int, int], tuple[int, int]]:
    """Each mountain tile, mapped to the first tile of its range (tiles that touch are one range)."""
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
            out.append(f"{indent}   HOW [{h.approach}, {h.stat} {h.dc}] {h.text}  -> {h.act.text()}")
            for b in h.buts:
                if b.circular:
                    out.append(f"{indent}      BUT {b.text}  -> dilemma: {b.stat} {b.dc}")
                else:
                    out.append(f"{indent}      BUT {b.text}")
                    what(b.what, indent + "         ", "WHAT")

    what(q.root, "", "GOAL")
    return out
