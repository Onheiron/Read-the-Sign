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

from . import fluids, inquiry, marks, mysteries, people, perils, rng, strange, tech, timing, troubles, twists, works
from .character import STATS
from .fauna import Species
from .flora import generate_flora, growing
from .materials import Material, planet_materials
from .sim import history as sim_history
from .world import World

APPROACH = {s.lower(): s for s in STATS}  # kept for callers that list the stats
MAX_DEPTH = 4
HOWS_PER_WHAT = [4, 3, 3, 2, 2]
MIN_WHATS = 8

# What each people makes (and trades), and what it values as a gift, from its craft and its homes.
CRAFT_GIVES = {"glass beads": ["glowing", "hard", "brittle"], "dyed cloth": ["fibrous", "soft", "pigmented"],
               "carved bone": ["hard", "sharp", "dense"], "bitter tea": ["healing", "bitter"], "copper tools": ["sharp", "hard", "conductive"],
               "fermented roots": ["nutritious", "healing"], "woven mats": ["fibrous", "soft", "insulating"],
               "smoked meat": ["nutritious", "warm"]}
HOME_VALUES = {"domes of fused glass": "glowing", "houses on tall stilts": "buoyant", "towers of stacked stone": "hard",
               "burrows with round doors": "soft", "tents of stretched hide": "waterproof", "halls walled with giant shells": "resonant",
               "houses woven from living plants": "fibrous", "terraces cut into the rock": "sharp"}
CRAFT_GIVES.update(tech.CRAFT_GIVES)  # M18: what peoples of every level make
HOME_VALUES.update(tech.HOME_VALUES)
COLD = ("tundra", "taiga", "mountain", "peak", "glacier")
WET = ("swamp", "beach", "mangrove")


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
    root: int = 0  # a way at the root of the problem: 1 + the index of its cause (causes.py)
    when: str = ""  # M26 (timing.py)
    ripen: int = 0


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
    problem: Problem | None = None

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
    when: str = ""  # M26: only at an hour or in a season (timing.py)
    ripen: int = 0  # M26: done now, known only in so many days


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
        from . import ecology
        from .cycle import place_fauna

        self.eco = ecology.of(world, self.species, self.flora)
        self.herds = place_fauna(world, self.species)
        self.cost, self.prev = self._walk(world.start)
        self.reach = set(self.cost)
        lms = [lm for lm in world.landmarks.values() if lm.pos in self.reach]
        self.towns = [lm for lm in lms if lm.kind in ("village", "town")]
        self.ancient = [lm for lm in lms if lm.kind == "ruin" and lm.ancient]
        if self.ancient:  # what the Ancients left in their ruins (materials.ANCIENT)
            from .materials import ancient

            self.materials += ancient(world.seed)
        if mysteries.dead(world):  # M19: what the lander carries is all there is to work with, with what lies in the ruins
            self.materials += mysteries.kit_materials()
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

    def _walk(self, start, sea: bool | None = None, land=None):
        """On foot from the landing; then (M29) on over the liquid from every shore, to what cannot be walked to."""
        w = self.world
        if sea is None:
            on_foot = self._walk(start, False)
            return self._walk(start, True, on_foot) if w.civ else on_foot
        if sea:
            lc, lp = land
            cost, prev = dict(lc), dict(lp)
            frontier = sorted((c, t) for t, c in lc.items())
            land = set(lc)
        else:
            cost, prev = {start: 0.0}, {start: None}
            frontier = [(0.0, start)]
        while frontier:
            c, cur = heapq.heappop(frontier)
            if c > cost[cur]:
                continue
            for n in w.neighbours(*cur):
                if not w.walkable(*n):
                    if sea and fluids.wet(w, n) and n not in land and cost[cur] + 1.5 < cost.get(n, 1e9):  # M29: over the liquid
                        cost[n], prev[n] = cost[cur] + 1.5, cur
                        heapq.heappush(frontier, (cost[n], n))
                    continue
                if sea and n in land:  # what you can walk to keeps the cost of walking there
                    continue
                step = 0.6 if n in w.roads else {"mountain": 3.0, "peak": 4.0, "swamp": 2.0, "jungle": 2.0, "mangrove": 2.2,
                                                   "glacier": 2.5, "badlands": 1.8}.get(w.biome_at(*n), 1.0)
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

    def near_tiles(self, pos, radius: int):
        x, y = pos
        return [(x + dx, y + dy) for dx in range(-radius, radius + 1) for dy in range(-radius, radius + 1)
                if self.world.inside(x + dx, y + dy)]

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
    tag: str = ""  # the title it earns (titles.TAGS)
    place: str = ""  # where the title is earned: "Healer of <place>"
    stake: str = ""  # who asks, and what happens if nobody does anything
    win: str = ""  # what happens once it is done
    lose: str = ""  # what happens if every way is closed
    people: int | None = None  # whose title it is
    chain: list = field(default_factory=list)  # why it is so: causes.Link, from the problem up to its root
    twist: dict = field(default_factory=dict)  # M23: a deadline, a charge, a target that moves, a front (twists.py)


# Why a problem matters (M18: the troubles of a people's age weigh more: on a world of engines, they are what is wrong) and how it ends: tag, the stake, the end when it is done, the end when it fails.
STORIES = {
    # M19: what a world with nobody left asks of you (mysteries.py)
    "ore": ("prospector", "The ship's scan has found {thing} near {place}. The ship needs it, and nothing else in the system has it.",
            "The {thing} is aboard. The ship's engineers will be at it for weeks; the drive already runs smoother.",
            "The {thing} stays in the rock near {place}. The ship marks the place for some other landing."),
    "lights": ("seeker", "Lights gather over {place} at night: they part, rejoin, and turn towards the ship as it passes over.",
               "You know what the lights over {place} are now, and so does the ship: it has never logged anything like them.",
               "The lights over {place} go out one night, all at once, and do not come back while you are there."),
    "time": ("seeker", "After a night near {place} the ship's clock and the lander's disagree by hours. Something there is wrong with time.",
             "Time runs true at {place} again. The ship's clock agrees with yours, and you are not sure that you like it.",
             "Time still runs wrong at {place}. The ship will not let another lander down within a day's walk of it."),
    "ice": ("seeker", "Something sings under the ice near {place}: the lander's microphones pick it up through the hull.",
            "You know what sings under the ice near {place}. The ship plays the recording over and over, and nobody aboard speaks.",
            "The song under the ice near {place} stops. Whatever made it has gone deeper, or stopped."),
    "message": ("scholar", "The ones before left something in {place}: one long message, carved and recorded, for whoever came after.",
                "You read the last message of the {P}. The ship keeps it, and now somebody remembers them.",
                "The message in {place} stays unread. Nobody will ever know what the {P} wanted to say."),
    "works": ("machinist", "The machines of the ones before still work round {place}: they dig, build and tear down, for nobody, and they are spreading.",
              "The machines round {place} stop, one after another, and stand where they stopped.",
              "The machines round {place} go on building for nobody, and the land goes under what they build."),
    "cloud": ("listener", "Over {place} the clouds hold still against the wind, and flicker in patterns the ship cannot stop counting.",
              "The cloud over {place} answered you. The ship has a recording of it, and something that might be a name.",
              "The cloud over {place} breaks up in the wind like any other. Whatever was in it is gone."),
    "crystal": ("seeker", "The crystals round {place} grow, seed and spread like living things. The ship wants to know whether they are.",
                "You know how the crystals of {place} grow, and the ship has a name for what they are: not life, and not nothing.",
                "The crystals round {place} keep their secret."),
    # M18: troubles of a people's age (tech.py)
    "smog": ("healer", "The {P} of {place} cough black in the mornings; the harvests round the works come up grey. The old die first.",
             "The air over {place} clears. For the first time in years the {P} can see the hills from their doors.",
             "The air over {place} stays brown. Those who can leave do; the rest learn to live with the cough."),
    "reactor": ("machinist", "Something in the power-house of {place} is leaking. Dead swimmers float in the river, and the children's hair comes out in handfuls.",
                "The power-house of {place} is quiet and sealed. The {P} put a fence round it, and your name on the fence.",
                "The power-house of {place} burns through. The {P} leave everything behind; nobody will live there for a thousand years."),
    "rogue": ("machinist", "The thinking engine that runs {place} has shut its gates and counts the {P} as enemies. The water and the light are off.",
              "The thinking engine of {place} opens its gates. It speaks to the {P} again, slowly, like someone who has been very ill.",
              "The thinking engine of {place} keeps its gates shut. The {P} live outside their own town, and it watches them."),
    "warmachine": ("machinist", "A war engine of the old wars still walks the land round {place}, and fires on anything that moves. The {P} no longer go out by day.",
                   "The war engine stands still at last, rust already in its joints. The {P} of {place} walk out to look at it, and to touch it.",
                   "The war engine still walks. The {P} of {place} dig their homes deeper, and send nobody out."),
    "well": ("healer", "The elders of {place} meet you at the well: the children drink, and sicken. If nothing changes, {place} will be empty by the next season.",
             "The water of {place} runs clear again. The sick get up one by one; the children carry the first clean buckets home, singing.",
             "The {P} leave {place} with their sick on litters. The well is boarded up; its name will be a warning."),
    "fever": ("healer", "The household of the elder of {place} begs you: with the elder go the memory and the law of the {P}.",
              "The fever breaks at dawn. The elder of {place} sits up and asks for water, then for your name, and names you before the whole town.",
              "The elder of {place} dies in the night. The {P} burn the bed and look at you as if you had brought the fever."),
    "beast": ("beastbane", "Herders of {place} show you torn pens. Every night it comes, the {P} lose more; soon they will lose people.",
              "The {thing} troubles {place} no more. The herds go out to graze again, and the herders tell the story with you in it.",
              "The {thing} keeps coming. The {P} abandon their outer pens and pull back behind their walls."),
    "cold": ("warden", "The old of {place} count who will not see the spring. They ask you for the one thing they cannot make: time.",
             "{place} comes through the winter whole. On the first warm day they light a fire in your name.",
             "Winter takes the old and the young of {place}. In spring the {P} bury them and do not speak of you."),
    "famine": ("provider", "The stores of {place} are empty and the harvest is far. The {P} have started eating seed-grain.",
               "{place} eats until the harvest. The first loaf of the new grain is brought to you, still hot.",
               "{place} empties as the {P} walk away to find food elsewhere."),
    "bell": ("bellwright", "Without its bell {place} cannot call the seasons; the {P} will not sow until it rings.",
             "The bell of {place} rings again over the fields. The {P} sow that same day.",
             "The bell of {place} stays cracked. The {P} sow late, and badly."),
    "bridge": ("bridgewright", "{place} is cut off: no traders, no news, no help. Its people cross on rafts, and the river takes one every month.",
               "The road over the {thing} is open again. The first cart across carries your name carved on a beam.",
               "The {thing} stays unbridged. {place} turns its back on the road and grows poor."),
    "flooded": ("delver", "Your ship's signal comes from under the water in {place}. Whatever calls down there is older than every people here.",
                "In the drowned halls of {place} you find what was calling: a cell of the Ancients' power, still warm. Your ship drinks from it.",
                "The water of {place} keeps its secret. The signal fades a little more each night."),
    "dark": ("delver", "Something under {place} calls in a pattern your ship cannot read. The {P} say the dead talk down there.",
             "At the bottom of {place} you find the Ancients' voice: a machine that sings the map of the stars. Your ship listens and learns.",
             "The dark under {place} stays shut. The calling stops one night, and does not come back."),
    "feud": ("peacemaker", "The roads between the {P} and the {Q} are empty. Every year of the feud the young go armed.",
             "The elders of the {P} and the {Q} share a fire. Traders take the old roads again; they call it your peace.",
             "The feud between the {P} and the {Q} flares. Someone burns a granary; each side blames the other."),
    "rebuild": ("builder", "The {P} still sing about {place}. If nobody rebuilds it, the song will be all that is left.",
                "Smoke rises from the hearths of {place} for the first time in generations.",
                "{place} stays a ruin. The {P} stop singing about it."),
    "eclipse": ("lightbringer", "The {P} of {place} say the moons will eat the sun, and the dark will not end. They are packing to flee.",
                "When the moons cross the sun, {place} is ringed with light. The dark passes; the {P} cheer, and remember who lit it.",
                "The dark comes and {place} panics. People flee into the night and not all come back."),
    "herd": ("provider", "The herds of {place} are sick, and the {P} live on them. Without them, {place} will starve before winter.",
             "The herds of {place} stand and graze again. The {P} mark your door with the herd-sign.",
             "The herds of {place} die. The {P} burn the carcasses and go hungry."),
    "last": ("warden", "Only a few {thing} are left. The {P} of {place} say the land dies with them.",
             "The last {thing} raise young again, far from harm. The {P} of {place} count them every spring.",
             "The last {thing} are gone. The land around {place} goes quiet."),
    "nest": ("beastbane", "Something has nested under {place}. At night the floors scratch and children go missing.",
             "The nest under {place} is gone. The {P} fill the holes with stones and sleep again.",
             "The nest under {place} grows. The {P} leave their homes to it."),
    "tongue": ("lorekeeper", "The last speakers of the {P} tongue are old. When they die, the {P} lose every song and every law they had.",
               "The tongue of the {P} is carved where it will last. The young of {place} start learning it from your stones.",
               "The last speaker of the {P} tongue dies, and the {P} start speaking other people's words."),
    "exile": ("peacemaker", "A {P} was cast out of {place} for a crime nobody remembers. Their family asks you to bring them home.",
              "The exile walks back into {place}. Their family holds a feast and keeps a seat for you.",
              "The exile is never seen again. {place} remembers you as one more who could not help."),
    "wedding": ("peacemaker", "A {P} and a {Q} want to marry. Both peoples forbid it; if it fails, it will be blood.",
                "The wedding is held at {place}, both peoples at one table. Their first child is given your name.",
                "The wedding is broken off with knives drawn. The {P} and the {Q} trust each other even less."),
    "slide": ("pathfinder", "A landslide has buried the road to {place}. Nothing goes in or out.",
              "The road to {place} is open again. The first traders through bring news, salt and gratitude.",
              "The road to {place} stays buried. The town withers at the end of a dead road."),
    "marsh": ("warden", "The marsh creeps closer to {place} every year. Fields turn to mud; houses sink.",
              "The marsh is held back from {place}. New fields are dug where the mud stood.",
              "The marsh takes the lower half of {place}. The {P} move uphill and grow poor."),
    "course": ("builder", "The river that fed {place} has changed course in the night. The fields are drying.",
               "Water runs back into the fields of {place}. The {P} dance in the channel.",
               "The fields of {place} dry to dust, and the {P} follow the river away."),
    "machine": ("delver", "Something old is waking under {place}. The ground hums, and the animals have fled.",
                "The machine under {place} goes still and quiet. In its heart you find a part your ship can use.",
                "The machine under {place} wakes fully. Nobody goes near {place} any more."),
    "map": ("pathfinder", "The stone at {place} shows a map, but half of it is worn away. The {P} say it leads to the first home.",
            "You read the stone of {place} whole. The map leads to the first home of the peoples; you are the first to know.",
            "The stone of {place} keeps its other half. The way it showed is forgotten."),
    "tomb": ("lorekeeper", "The tombs of {place} have been broken open and the dead lie in the open. The {P} say they walk at night.",
             "The dead of {place} are laid to rest. The {P} sing for them, and sing your name at the end.",
             "The dead of {place} lie unburied. The {P} curse the place and anyone who walks there."),
    "swarm": ("provider", "The fields of {place} are stripped in a night by swarms of {thing}. The {P} will have nothing to harvest.",
              "The swarms leave the fields of {place}. What is left of the crop ripens, and the {P} bring it in singing.",
              "The {thing} take the last of the crop. {place} faces a hungry year."),
    "migration": ("provider", "The {thing} herds of {place} went to their far grounds and have not come back. The {P} live on them.",
                  "The {thing} come back over the hill to {place}, and the whole town runs out to count them.",
                  "The {thing} never come back. The {P} of {place} eat their seed and then their dogs."),
    "drought": ("provider", "No rain has fallen on {place} since the far sun came. The cisterns are mud.",
                "Water reaches {place} before the last cistern dries. The {P} drink, and then they wash.",
                "The cisterns of {place} dry out. The {P} leave for the hills."),
}
STORIES.update(troubles.STORIES)
STORIES.update(perils.STORIES)  # Carlo (2026-12-19): his own list of perils
STORIES.update(sim_history.STORIES)  # M46: the stories of the years
STORIES.update(twists.STORIES)  # M23: troubles with a twist
STORIES.update(inquiry.STORIES)  # M24: troubles that come as a choice
STORIES.update(works.STORIES)  # M25: great works and prices that move
STORIES.update(timing.STORIES)  # M26: the hour, the season, the way
STORIES.update(people.STORIES)  # M27: the people
STORIES.update(strange.STORIES)  # M28: the strange
STORIES.update(fluids.STORIES)  # M29: the liquid


def _tell(pr: Problem, kind: str, people: int | None = None, **ctx: str) -> Problem:
    tag, stake, win, lose = STORIES[kind]
    pr.tag, pr.place, pr.people = tag, ctx.get("place", ""), people
    pr.stake, pr.win, pr.lose = (t.format(**{"place": "", "P": "", "Q": "", "thing": "", **ctx}) for t in (stake, win, lose))
    return pr


plural = marks.plural


def problems(f: Facts, r: random.Random, lair=None, done: frozenset = frozenset()) -> list[Problem]:
    """Everything wrong on this planet that a quest can grow from. `done`: keys already mended or lost in past runs."""
    lair = lair or (lambda s: None)
    out: list[Problem] = []
    w = f.world
    planet = w.planet
    n = len(f.peoples)

    def add(pr: Problem, kind: str, people: int | None = None, **ctx) -> None:
        if "|".join(map(str, pr.key)) not in done:
            out.append(_tell(pr, kind, people, **ctx))

    for t in f.towns:
        p = f.people_of(t)
        P = f.name(p)
        Q = f.name((p + 1) % n) if n else "strangers"
        biome = w.biome_at(*t.pos)
        toxic = [pl for pl in f.plants_near(t.pos, 3) if not pl.edible]
        if toxic:
            pl = toxic[0]
            m = f.material(f"m:{pl.id}")
            add(Problem(("well", t.name), f"Clean the poisoned well of {t.name}",
                        f"The {m.name} that grow around {t.name} have seeped into its water; the {P} are falling sick.", 1.2, [
                Fix(f"Filter the water of {t.name}", "Craft", Act("bring", "a filter to the well", t.pos), [Need("A filter needs something that soaks up the poison.", have(("absorbent", 5)))]),
                Fix(f"Burn the {m.name} out around the well", "Vigor", Act("burn", f"the {m.name}", t.pos), [Need("They will not burn without fuel.", have(("flammable", 6)))]),
                Fix(f"Brew a cure for the sick of {t.name}", "Intellect", Act("bring", "the cure", t.pos), [Need("A cure needs a healing herb.", have(("healing", 5)))]),
                Fix("Dig a new well upstream", "Endurance", Act("dig", "a well", t.pos), [Need("The ground is stone; you need a hard tool.", have(("hard", 6), ("sharp", 3)))]),
            ]), "well", p, place=t.name, P=P)
        troubles.town(f, t, add)  # Carlo (2026-12-19): many more troubles, read from the town, its land and its age
        perils.town(f, t, add)  # and his own list: wagers, gods, cults, monsters, the trapped, the lost...
        twists.town(f, t, add, lair)  # M23: someone in your care, a target that moves, a front that spreads
        inquiry.town(f, t, add, lair)  # M24: suspects, two truths, sides, a dilemma
        works.town(f, t, add, lair)  # M25: works, debts, convoys, false coin, hoards, sieges
        timing.town(f, t, add, lair)  # M26: a vigil, a bloom, a pass, a pilgrimage
        people.town(f, t, add, lair)  # M27: favours, terms, a trial, a spy, someone held where you may not go
        strange.town(f, t, add, lair)  # M28: an engine that talks, a god to fool, what was brought back, the changed, a masterwork, an apprentice
        add(Problem(("fever", t.name), f"Save the elder of {t.name}", f"The elder of the {P} is burning with a fever nobody here can name.", 0.45, [
            Fix("Make a healing draught", "Intellect", Act("bring", "the draught", t.pos), [Need("You need something that heals.", have(("healing", 6)))]),
            Fix("Ease the pain of the sick", "Empathy", Act("tend", "the sick", t.pos), [Need("You need something that numbs.", have(("numbing", 5)))]),
            Fix("Keep the elder warm through the crisis", "Calm", Act("wait", "by the bed", t.pos), [Need("A blanket must be warm and soft.", have(("warm", 5), ("soft", 4)))]),
            Fix("Fetch healers of another people", "Empathy", Act("talk", "the healers", t.pos),
                [Need("The healers of the other peoples will not come for a stranger.", ("trust", (p + 1) % n))]),
        ]), "fever", p, place=t.name, P=P)
        for sp in f.hunters_near(t.pos, 5)[:1]:
            add(Problem(("beast", sp.id, t.name), f"Stop the {sp.short()} that raids {t.name}",
                        f"A {sp.size} {sp.short()} with {sp.coat} comes out {'at any hour' if sp.active == 'any' else 'by ' + sp.active} and takes the {P}'s herds.", 1.3, [
                Fix("Catch it in a net", "Agility", Act("trap", f"the {sp.short()}", lair(sp)), [Need("A net must be sticky and strong.", have(("sticky", 5), ("fibrous", 5))), Need("You must know where it passes.", ("lair", sp.id))]),
                Fix("Hunt it down", "Courage", Act("defeat", f"the {sp.short()}", lair(sp)), [Need("Its hide turns a common blade.", have(("sharp", 6))), Need("You must find where it sleeps.", ("lair", sp.id))]),
                Fix(f"Lure it away from {t.name} with a strong smell", "Stealth", Act("lure", f"the {sp.short()}", t.pos), [Need("You need a smell it cannot resist.", have(("scented", 6)))]),
                Fix("Scare it off with a terrible noise", "Presence", Act("scare", f"the {sp.short()}", t.pos), [Need("You need something that rings loud.", have(("resonant", 6)))]),
            ]), "beast", p, place=t.name, P=P, thing=sp.short())
            add(Problem(("nest", sp.id, t.name), f"Clear the nest under {t.name}",
                        f"{plural(sp.short()).capitalize()} have dug a nest in the old cellars under {t.name}.", 0.6, [
                Fix("Smoke them out", "Courage", Act("burn", "the nest", t.pos), [Need("You need something that burns and stinks.", have(("flammable", 5), ("scented", 4)))]),
                Fix("Go down and fight them in the dark", "Vigor", Act("defeat", "the nest", t.pos), [Need("Down there you need light.", have(("glowing", 5))), Need("And a sharp edge.", have(("sharp", 6)))]),
                Fix("Listen for the way they come and go, and seal it", "Hearing", Act("seal", "the nest", t.pos), [Need("The seal must set hard.", have(("hard", 5), ("sticky", 5)))]),
            ]), "nest", p, place=t.name, P=P, thing=sp.short())
        if biome in COLD or (planet is not None and planet.tilt > 0.6):
            add(Problem(("cold", t.name), f"Get {t.name} through the coming winter",
                        f"{t.name} stands in the {biome}; the last winter killed the old and the young.", 1.0, [
                Fix("Lay in fuel for the winter", "Endurance", Act("bring", "fuel", t.pos), [Need("You need something that burns long.", have(("flammable", 6)))]),
                Fix("Make warm clothes for the children", "Craft", Act("bring", "clothes", t.pos), [Need("Clothes must be warm and soft.", have(("warm", 5), ("soft", 5)))]),
                Fix("Seal the houses against the wind", "Attention", Act("seal", "the houses", t.pos), [Need("The seal must keep the cold out and stick.", have(("insulating", 5), ("sticky", 4)))]),
            ]), "cold", p, place=t.name, P=P)
        if biome in ("desert", "tundra", "beach", "hills", "badlands", "glacier"):
            edible = [pl for pl in f.plants_near(t.pos, 6) if pl.edible]
            add(Problem(("famine", t.name), f"Feed {t.name} until the harvest",
                        f"The {biome} gives little, and the stores of {t.name} are empty.", 1.0, [
                Fix("Bring in food", "Smell", Act("bring", "food", t.pos), [Need("Food must be filling.", have(("nutritious", 7)))]),
                Fix("Teach them to keep what they have: brew it", "Intellect", Act("teach", "brewing", t.pos), [Need("You need something that ferments.", have(("fermentable", 5)))]),
                Fix(f"Teach them which {edible[0].kind if edible else 'plants'} are safe", "Intellect", Act("talk", t.name, t.pos),
                    [Need("You must be sure yourself.", ("know", "safe food"))]),
                Fix("Open trade with a richer town", "Presence", Act("trade", "a richer town", f.town_pos((p + 1) % n)),
                    [Need("The other peoples do not trade with the hungry.", ("trust", (p + 1) % n))]),
            ]), "famine", p, place=t.name, P=P)
        if biome in ("desert", "grassland", "beach", "savanna", "badlands") and planet is not None and any(s.kind == "wide" for s in planet.stars[1:]):
            add(Problem(("drought", t.name), f"Bring water to {t.name} through the dry season",
                        f"The far sun has come round again, and {t.name} has had no rain since.", 1.0, [
                Fix("Carry water in from the hills", "Endurance", Act("bring", "water", t.pos), [Need("You need skins that hold water.", have(("waterproof", 6)))]),
                Fix("Dig a deep well", "Vigor", Act("dig", "a well", t.pos), [Need("The rock needs a hard, sharp tool.", have(("hard", 6), ("sharp", 4)))]),
                Fix("Find the springs the animals know", "Instinct", Act("reach", "the springs", t.pos), [Need("The animals' ways are hidden.", ("know", "safe food"))]),
            ]), "drought", p, place=t.name, P=P)
        # nature out of balance (ecology.py): a small beast with no hunter left to keep it down; herds that did not come back
        for sp in [s_ for s_ in f.species if s_.size == "small" and s_.temperament != "aggressive" and set(s_.biomes) & f.near(t.pos, 4)
                   and f.eco.ways[s_.id].eaten_by][:1]:
            name = plural(sp.short())
            add(Problem(("swarm", sp.id, t.name), f"Drive the swarms of {name} from the fields of {t.name}",
                        f"Swarms of {name} have come down on the fields of {t.name}; they strip them bare in a night.", 0.8, [
                Fix(f"Ring the fields of {t.name} with snares", "Craft", Act("trap", f"the {name}", t.pos), [Need("Snares want a cord that holds.", have(("fibrous", 5)))]),
                Fix("Smoke them out of the fields", "Endurance", Act("burn", "the swarms", t.pos), [Need("You need something that burns and stinks.", have(("flammable", 5), ("scented", 4)))]),
                Fix("Lure them away with something they love more", "Instinct", Act("lure", f"the {name}", t.pos), [Need("Something sweeter than the crop.", have(("sweet", 6)))]),
            ]), "swarm", p, place=t.name, P=P, thing=name)
        for h in [h_ for h_ in f.herds if h_.away is not None and min(math.dist(h_.home, t.pos), math.dist(h_.away, t.pos)) <= 6][:1]:
            sp = next(s_ for s_ in f.species if s_.id == h.species)
            add(Problem(("migration", sp.id, t.name), f"Bring the {plural(sp.short())} back to {t.name}",
                        f"The {plural(sp.short())} the {P} of {t.name} live on went to their {h.season} grounds, and have not come back.", 0.8, [
                Fix("Find the herds and drive them home", "Instinct", Act("lead", f"the {plural(sp.short())}", h.away), [Need("You must find where they are.", ("lair", sp.id))]),
                Fix("Call them home with a herders' horn", "Presence", Act("lead", "the herds", h.away), [Need("A horn needs something that rings.", have(("resonant", 6)))]),
                Fix(f"Keep {t.name} fed until they come back", "Endurance", Act("bring", "food", t.pos), [Need("Food must be filling.", have(("nutritious", 6)))]),
            ]), "migration", p, place=t.name, P=P, thing=sp.short())
        if biome in ("swamp", "grassland") and any(w.biome_at(*q) == "swamp" for q in f.near_tiles(t.pos, 3)):
            add(Problem(("marsh", t.name), f"Hold back the marsh from {t.name}", f"The marsh creeps up on {t.name}; the low fields are already mud.", 0.8, [
                Fix("Soak up the worst of it", "Attention", Act("drain", "the fields", t.pos), [Need("You need something that drinks water.", have(("absorbent", 7)))]),
                Fix("Dig channels to drain it", "Endurance", Act("dig", "channels", t.pos), [Need("The roots are tough; you need a sharp, hard tool.", have(("hard", 5), ("sharp", 5)))]),
                Fix("Plant a hedge of reeds against it", "Craft", Act("plant", "a reed hedge", t.pos), [Need("The reeds must be tough and fibrous.", have(("fibrous", 6)))]),
            ]), "marsh", p, place=t.name, P=P)
        if any(math.dist(t.pos, q) <= 3 for q in w.river_at):
            add(Problem(("course", t.name), f"Bring the water back to {t.name}", f"The river that fed {t.name} has jumped its bed in a flood.", 0.6, [
                Fix("Dig the old bed open again", "Vigor", Act("dig", "the old bed", t.pos), [Need("You need a hard, sharp tool.", have(("hard", 6), ("sharp", 4)))]),
                Fix("Dam the new course", "Craft", Act("build", "a dam", t.pos), [Need("A dam must be hard and keep water out.", have(("hard", 5), ("waterproof", 5)))]),
            ]), "course", p, place=t.name, P=P)
        grazers = [sp for sp in f.species if sp.temperament != "aggressive" and any(b in sp.biomes for b in (biome,))]
        if grazers:
            g = grazers[0]
            add(Problem(("herd", t.name), f"Cure the herds of {t.name}", f"The {plural(g.short())} the {P} keep are coughing and falling.", 0.8, [
                Fix("Treat the sick animals", "Empathy", Act("tend", "the herds", t.pos), [Need("You need something that heals.", have(("healing", 6)))]),
                Fix("Fence the healthy ones away", "Craft", Act("build", "a fence", t.pos), [Need("A fence needs hard posts and lashings.", have(("hard", 5), ("fibrous", 4)))]),
                Fix("Smell out what made them sick", "Smell", Act("search", "the pastures", t.pos), [Need("You must know which plants are safe.", ("know", "safe food"))]),
            ]), "herd", p, place=t.name, P=P)
            if g.size != "small":
                add(Problem(("last", g.id), f"Save the last {plural(g.short())}", f"Hunters have taken all but a handful of the {plural(g.short())} near {t.name}.", 0.5, [
                    Fix("Lead them to a safe valley", "Instinct", Act("lead", "the herd", lair(g) or t.pos), [Need("You must find where they shelter.", ("lair", g.id))]),
                    Fix("Feed them through the hard months", "Endurance", Act("bring", "fodder", t.pos), [Need("The fodder must be filling.", have(("nutritious", 6)))]),
                    Fix(f"Make the {P} swear to stop the hunt", "Presence", Act("talk", t.name, t.pos), [Need(f"The {P} must trust you.", ("trust", p))]),
                ]), "last", p, place=t.name, P=P, thing=plural(g.short()))
        if planet is not None and len(planet.moons) >= 2:
            add(Problem(("eclipse", t.name), f"Keep {t.name} from panic in the great eclipse",
                        f"The moons of this world will cross the sun soon; the {P} of {t.name} remember the last time.", 0.7, [
                Fix("Light the town through the dark", "Craft", Act("bring", "lamps", t.pos), [Need("Lamps that will not go out: a cold light.", have(("glowing", 6)))]),
                Fix("Keep bonfires burning all through it", "Endurance", Act("bring", "fuel", t.pos), [Need("You need something that burns long.", have(("flammable", 6)))]),
                Fix("Tell them what the Ancients knew of the sky", "Memory", Act("talk", t.name, t.pos), [Need("Only the Ancients' word for it would calm them.", ("know", "the Ancient word"))]),
            ]), "eclipse", p, place=t.name, P=P)
        add(Problem(("bell", t.name), f"Mend the great bell of {t.name}",
                    f"The {P} call the seasons with a bell; it cracked in the last frost, and they will not sow without it.", 0.45, [
            Fix("Cast a new voice for the bell", "Craft", Act("bring", "a new bell", t.pos), [Need("A bell needs something heavy that rings.", have(("resonant", 6), ("dense", 5)))]),
            Fix("Glue the crack shut", "Agility", Act("mend", "the bell", t.pos), [Need("The glue must be strong and hard when set.", have(("sticky", 6), ("hard", 4)))]),
            Fix("Tune it by ear, crack and all", "Hearing", Act("mend", "the bell", t.pos), [Need("You need something soft to damp the crack.", have(("soft", 6)))]),
        ]), "bell", p, place=t.name, P=P)
        if n >= 2 and len(f.towns_of(p)) <= 2:
            add(Problem(("tongue", p), f"Save the tongue of the {P}", f"The {P} are few now, and their young speak the {Q} tongue.", 0.6, [
                Fix("Learn it from the last old speakers", "Tongues", Act("talk", "the old speakers", t.pos), [Need("They speak only to those they trust.", ("trust", p))]),
                Fix("Carve its words in stone", "Craft", Act("carve", "the words", t.pos), [Need("You must know the tongue first.", ("know", f"tongue:{p}")), Need("You need a hard, sharp tool.", have(("hard", 5), ("sharp", 5)))]),
                Fix("Teach the children their songs", "Presence", Act("talk", "the children", t.pos), [Need("You must know the tongue first.", ("know", f"tongue:{p}"))]),
            ]), "tongue", p, place=t.name, P=P, Q=Q)
        if n >= 2:
            add(Problem(("exile", t.name), f"Bring the exile home to {t.name}", f"A {P} was cast out of {t.name} years ago and lives among the {Q}.", 0.4, [
                Fix(f"Plead for the exile before the {P}", "Empathy", Act("talk", t.name, t.pos), [Need(f"The {P} must trust you.", ("trust", p))]),
                Fix(f"Talk the {Q} into letting them go", "Tongues", Act("talk", f"the {Q}", f.town_pos((p + 1) % n)), [Need(f"You need the {Q} tongue.", ("know", f"tongue:{(p + 1) % n}"))]),
                Fix("Bring a gift to buy the old crime back", "Presence", Act("bring", "a gift", t.pos), [Need(f"The {P} value what is {f.values(p)}.", have((f.values(p), 6)))]),
            ]), "exile", p, place=t.name, P=P, Q=Q)
        road = [q for q in f.path(t.pos)[-6:] if q in w.roads and w.biome_at(*q) in ("hills", "mountain")]
        if road:
            add(Problem(("slide", t.name), f"Clear the road to {t.name}", f"A landslide has buried the road to {t.name} in the {w.biome_at(*road[0])}.", 0.9, [
                Fix("Dig the road clear", "Vigor", Act("dig", "the road", road[0]), [Need("The rocks need a hard tool.", have(("hard", 6)))]),
                Fix("Rope a path across the slide", "Agility", Act("build", "a rope path", road[0]), [Need("The rope must be strong and stretch.", have(("fibrous", 5), ("elastic", 4)))]),
                Fix("Find another way through the slopes", "Instinct", Act("reach", t.name, road[0]), [Need("Only the old ones remember the high paths.", ("know", "the ford"))]),
            ]), "slide", p, place=t.name, P=P)
    people.world(f, add)  # M27: the people nobody has met
    fluids.problems(f, add)  # M29: wrecks, raiders, the fog, towns adrift or under the liquid
    perils.world(f, add)  # the perils of the whole land: sickness on every road, a waking mountain, falling stars and moons
    past = getattr(planet, "genesis", None) if planet is not None else None
    wars = any(s.fallen_to is not None for s in w.settlements)
    for t in f.towns:  # M18: the troubles of a people's age, and of the age they fell from
        p = f.people_of(t)
        c = f.peoples[p] if f.peoples else None
        if c is None or c.pid < 0:
            continue
        P, lv, peak = f.name(p), c.tech, c.peak
        furnace = "grown engines" if c.path == "growth" else "furnaces"
        if lv >= 2:
            add(Problem(("smog", t.name), f"Clear the air of {t.name}", f"The {furnace} of {t.name} burn day and night, and the air has turned brown.", 4.0, [
                Fix(f"Fit filters to the {furnace} of {t.name}", "Craft", Act("build", "the filters", t.pos), [Need("A filter must soak up the soot.", have(("absorbent", 6))), Need("The works-masters let no stranger near their fires.", ("trust", p))]),
                Fix("Show the works-masters a cleaner fuel", "Intellect", Act("teach", "a cleaner fuel", t.pos), [Need("A clean fuel burns well and leaves no soot: oily and flammable.", have(("flammable", 6), ("oily", 4))),
                     Need("The works-masters let no stranger near their fires.", ("trust", p))]),
                Fix("Hand out masks to the children", "Empathy", Act("tend", "the children", t.pos), [Need("A mask must breathe and filter.", have(("absorbent", 5), ("soft", 4))), Need("And it must hold its shape: something fibrous to sew it of.", have(("fibrous", 5)))]),
                Fix(f"Persuade the works-masters to bank the {furnace}", "Presence", Act("talk", "the works-masters", t.pos), [Need("The works-masters do not listen to strangers.", ("trust", p))]),
            ]), "smog", p, place=t.name, P=P)
        if lv >= 3 or (peak >= 3 and c.path == "fire"):
            old = "old " if lv < 3 else ""
            add(Problem(("reactor", t.name), f"Seal the {old}power-house of {t.name}",
                        f"The {old}power-house of {t.name} {'was left running when the old world fell' if old else 'has cracked'}, and it leaks.", 5.0, [
                Fix("Seal the cracked core", "Courage", Act("seal", "the core", t.pos), [Need("The seal must be heavy and stop the heat.", have(("dense", 7), ("insulating", 5))), Need(f"The {P} have fenced it off, and let nobody in.", ("trust", p))]),
                Fix("Cool it before it burns through", "Endurance", Act("bring", "something to cool it", t.pos), [Need("You need something cold, and a lot of it.", have(("cold", 6))), Need("You must know where the cooling goes in.", ("know", "the makers' words"))]),
                Fix("Shut it down from its own controls", "Intellect", Act("mend", "the controls", t.pos), [Need("The control lines are cut: they want something that carries a current.", have(("conductive", 6))), Need("The controls answer only to their makers' words.", ("know", "the makers' words"))]),
                Fix(f"Move the {P} out of the wind until it dies down", "Presence", Act("talk", t.name, t.pos), [Need(f"The {P} will not leave their homes on a stranger's word.", ("trust", p)), Need("They want to see the poison with their own eyes: something that glows where it is.", have(("glowing", 5)))]),
            ]), "reactor", p, place=t.name, P=P)
        if lv >= 4 or peak >= 4:
            engine = "nerve-tree" if c.path == "growth" else "thinking engine"
            add(Problem(("rogue", t.name), f"Reason with the {engine} of {t.name}", f"The {engine} of {t.name} has turned on the people it served.", 5.0, [
                Fix("Talk it round with its makers' own words", "Intellect", Act("talk", f"the {engine}", t.pos), [Need("It answers only to the words its makers gave it.", ("know", "the makers' words"))]),
                Fix("Sing to it in the tones it thinks in", "Hearing", Act("talk", f"the {engine}", t.pos), [Need("You need something that rings clear and true.", have(("resonant", 6)))]),
                Fix("Cut it off from its power", "Agility", Act("jam", "its power lines", t.pos),
                    [Need("Its lines would kill whoever cuts them bare-handed: something that stops a current, and an edge.", have(("insulating", 6), ("sharp", 5)))]),
            ]), "rogue", p, place=t.name, P=P)
        if peak >= 3 and ((past is not None and past.fall == "war") or (lv >= 3 and wars)):
            ruin = f.nearest(f.ancient, t.pos) if f.ancient else None
            at = ruin.pos if ruin is not None and math.dist(ruin.pos, t.pos) <= 12 else t.pos
            add(Problem(("warmachine", t.name), f"Stop the war engine that walks near {t.name}", "An engine of the old wars still walks its rounds, and fires at what moves.", 5.0, [
                Fix("Lure it into soft ground with something warm", "Stealth", Act("lure", "the war engine", at), [Need("It hunts by heat: you need something that stays warm.", have(("warm", 6)))]),
                Fix("Blind its eyes", "Agility", Act("jam", "its eyes", at), [Need("Paint that sticks: something pigmented and sticky.", have(("pigmented", 6), ("sticky", 4)))]),
                Fix("Jam its legs", "Craft", Act("jam", "its legs", at), [Need("Its joints need something hard and something that binds.", have(("hard", 6), ("sticky", 5)))]),
                Fix("Give it the old order to stand down", "Memory", Act("read", "the war engine", at), [Need("Only its makers' words would reach it.", ("know", "the makers' words"))]),
            ]), "warmachine", p, place=t.name, P=P)
    for river in w.rivers:
        bridges = [q for q in river.path if q in w.roads and q in f.reach]
        if bridges:
            b = bridges[0]
            t = f.nearest(f.towns, b)
            add(Problem(("bridge", river.name), f"Rebuild the bridge over the {river.name}",
                        f"The bridge near {t.name if t else 'the road'} fell in the spring flood; {t.name if t else 'the town'} is cut off.", 1.1, [
                Fix("Rebuild it with beams and lashings", "Craft", Act("build", "the bridge", b), [Need("Beams must be hard, lashings strong.", have(("hard", 5), ("fibrous", 5)))]),
                Fix("Run a ferry until it is rebuilt", "Intellect", Act("build", "a ferry", b), [Need("A ferry must float.", have(("buoyant", 6)))]),
                Fix("Find the old ford the elders speak of", "Memory", Act("reach", "the ford", b), [Need("Only the old ones remember where it was.", ("know", "the ford"))]),
            ]), "bridge", f.people_of(t) if t else None, place=t.name if t else river.name, thing=river.name)
    for rn in f.ancient:
        wet = any(math.dist(rn.pos, q) <= 3 for q in w.river_at) or w.biome_at(*rn.pos) in WET
        if wet:
            add(Problem(("flooded", rn.name), f"Reach the drowned halls of {rn.name}",
                        "Your ship picked up a signal from under the water that fills the ruin.", 1.0, [
                Fix("Float down through the halls", "Agility", Act("search", rn.name, rn.pos), [Need("You need something that floats you.", have(("buoyant", 7)))]),
                Fix("Dig a channel and drain them", "Endurance", Act("dig", "a channel", rn.pos), [Need("The rock needs a hard, sharp tool.", have(("hard", 6), ("sharp", 4)))]),
                Fix("Seal a pocket of air and dive", "Courage", Act("search", rn.name, rn.pos), [Need("The seal must keep water out.", have(("waterproof", 7)))]),
            ]), "flooded", place=rn.name)
        P = f.name(f.people_of(f.nearest(f.towns, rn.pos))) if f.towns else "locals"
        if not f.towns and w.site is not None:  # nobody here to say what the dead do (M19 has its own mysteries)
            continue
        add(Problem(("dark", rn.name), f"Find what calls from the depths of {rn.name}",
                    "Your ship picked up a faint, patterned signal from the dark under the ruin.", 1.0, [
            Fix("Light your way down", "Perception", Act("search", rn.name, rn.pos), [Need("Fire dies down there: you need a cold light.", have(("glowing", 6)))]),
            Fix("Feel your way by the echoes", "Hearing", Act("search", rn.name, rn.pos), [Need("You need something that rings true.", have(("resonant", 5)))]),
            Fix("Open the singing door at the bottom", "Memory", Act("read", "the door", rn.pos), [Need("The door answers only to the Ancients' word.", ("know", "the Ancient word"))]),
        ]), "dark", place=rn.name, P=P)
        add(Problem(("machine", rn.name), f"Quiet the machine waking under {rn.name}", "The ground hums around the ruin, louder every night.", 0.7, [
            Fix("Find its heart by the hum", "Hearing", Act("search", rn.name, rn.pos), [Need("Down there you need a light that does not burn the air.", have(("glowing", 5)))]),
            Fix("Speak the word that puts it to sleep", "Memory", Act("read", "the machine", rn.pos), [Need("Only the Ancients' word would reach it.", ("know", "the Ancient word"))]),
            Fix("Jam its works", "Craft", Act("jam", "the machine", rn.pos), [Need("You need something hard and something sticky.", have(("hard", 6), ("sticky", 5)))]),
            Fix("Bridge its broken line", "Intellect", Act("mend", "the machine", rn.pos), [Need("The break wants something that carries a current.", have(("conductive", 6)))]),
        ]), "machine", place=rn.name, P=P)
    for st in f.stones:
        t = f.nearest(f.towns, st.pos)
        if t is not None:
            p = f.people_of(t)
            add(Problem(("map", st.name), f"Read the map on {st.name}", f"The stone {st.name} shows a map, half worn away.", 0.6, [
                Fix("Read what is left", "Intellect", Act("read", st.name, st.pos), [Need("It is written in the Ancients' signs.", ("know", "the Ancient word"))]),
                Fix("Rub the worn half onto cloth", "Craft", Act("copy", st.name, st.pos), [Need("You need soft cloth and something that stains.", have(("soft", 5), ("pigmented", 4)))]),
                Fix(f"Ask the {f.name(p)} what their grandmothers said", "Memory", Act("talk", t.name, t.pos), [Need(f"The {f.name(p)} must trust you.", ("trust", p))]),
            ]), "map", p, place=st.name, P=f.name(p))
    if not f.towns and mysteries.of_world(w) is not None:
        for pr, kind, ctx in mysteries.problems(f) + twists.dead(f) + works.dead(f) + strange.dead(f):
            add(pr, kind, None, **ctx)
    pairs: dict[tuple[int, int], list] = {}
    for s in w.settlements:
        if s.fallen is not None and s.fallen_to is not None and s.fallen_to != s.culture:
            pairs.setdefault(tuple(sorted((s.culture, s.fallen_to))), []).append(s)
    for (a, b), fires in pairs.items():
        if not (f.towns_of(a) and f.towns_of(b)):
            continue
        fire = max(fires, key=lambda s: s.fallen)
        A, B = f.name(a), f.name(b)
        add(Problem(("feud", a, b), f"End the feud between the {A} and the {B}",
                    f"In year {fire.fallen} the {f.name(fire.fallen_to)} burned {fire.name}; the roads between them are still empty.", 1.5, [
            Fix("Bring both elders to one fire", "Presence", Act("talk", "both elders", f.town_pos(a)), [Need(f"The {A} must trust you.", ("trust", a)), Need(f"So must the {B}.", ("trust", b))]),
            Fix("Seal the peace with gifts", "Empathy", Act("bring", "gifts", f.town_pos(b)), [Need(f"The {A} value what is {f.values(a)}.", have((f.values(a), 6))),
                                                                       Need(f"The {B} value what is {f.values(b)}.", have((f.values(b), 6)))]),
            Fix(f"Show both what really burned {fire.name}", "Intellect", Act("search", fire.name, fire.pos),
                [Need("The ashes are cold and the night is long.", have(("glowing", 4))), Need(f"The record is in the {f.name(fire.culture)} tongue.", ("know", f"tongue:{fire.culture}"))]),
        ]), "feud", a, place=f.towns_of(a)[0].name, P=A, Q=B)
        add(Problem(("wedding", a, b), f"See a {A} and a {B} married", f"A {A} and a {B} want to marry; their peoples still remember {fire.name}.", 0.6, [
            Fix("Speak for them before both elders", "Presence", Act("talk", "both elders", f.town_pos(a)), [Need(f"The {A} must trust you.", ("trust", a)), Need(f"So must the {B}.", ("trust", b))]),
            Fix("Bring the bride-gifts both peoples demand", "Empathy", Act("bring", "gifts", f.town_pos(b)), [Need(f"The {B} value what is {f.values(b)}.", have((f.values(b), 6)))]),
            Fix("Dye the wedding cloth in the colours of both", "Craft", Act("bring", "the cloth", f.town_pos(a)), [Need("You need cloth and something that stains.", have(("fibrous", 4), ("pigmented", 6)))]),
            Fix("Keep the peace at the feast", "Calm", Act("talk", "the guests", f.town_pos(a)), [Need(f"You must speak the {B} tongue.", ("know", f"tongue:{b}"))]),
        ]), "wedding", a, place=f.towns_of(a)[0].name, P=A, Q=B)
    for s in f.fallen:
        if f.towns_of(s.culture):
            P = f.name(s.culture)
            add(Problem(("rebuild", s.name), f"Help the {P} rebuild {s.name}",
                        f"{s.name} burned in year {s.fallen}; its people still sing about it." if s.fallen_to is not None
                        else f"{s.name} was left empty when hunger came; its people want their homes back.", 0.9, [
                Fix("Raise new walls", "Vigor", Act("build", "walls", s.pos), [Need("Walls need hard stone and a mortar that sticks.", have(("hard", 6), ("sticky", 5)))]),
                Fix("Roof the old hall first", "Craft", Act("build", "a roof", s.pos), [Need("A roof must shed the rain.", have(("waterproof", 6), ("fibrous", 4)))]),
            ] + ([Fix(f"Win back the right to it from the {f.name(s.fallen_to)}", "Presence", Act("talk", f"the {f.name(s.fallen_to)}", f.town_pos(s.fallen_to)),
                      [Need(f"The {f.name(s.fallen_to)} still hold it was theirs to burn.", ("trust", s.fallen_to))])]
                 if s.fallen_to is not None and f.towns_of(s.fallen_to) else [])), "rebuild", s.culture, place=s.name, P=P)
            add(Problem(("tomb", s.name), f"Lay the dead of {s.name} to rest", f"Robbers broke the tombs of {s.name}; the bones lie in the open.", 0.6, [
                Fix("Gather the bones and burn sweet herbs", "Calm", Act("tend", "the tombs", s.pos), [Need("The rites need something sweet-smelling.", have(("scented", 6)))]),
                Fix("Seal the tombs again", "Craft", Act("seal", "the tombs", s.pos), [Need("The seal must set hard.", have(("hard", 5), ("sticky", 5)))]),
                Fix(f"Sing the {P} dead-songs over them", "Tongues", Act("talk", "the dead", s.pos), [Need(f"You need the {P} tongue.", ("know", f"tongue:{s.culture}"))]),
            ]), "tomb", s.culture, place=s.name, P=P)
    for pr in out:  # M23: the races against time and the fronts among the old troubles; M24: the thief's suspects
        twists.shape(f, pr)
        inquiry.shape(f, pr)
        works.shape(f, pr)  # M25: the bridge, the rebuilding in parts; the ransom in money
        timing.shape(f, pr)  # M26: the eclipse on its day; slow ways that heal the land
        strange.shape(f, pr)  # M28: troubles mended by teaching the folk to mend them
    return out


# --- the engine --------------------------------------------------------------------
class Engine:
    def __init__(self, world: World, species: list[Species], event_seed: int) -> None:
        self.world = world
        self.f = Facts(world, species)
        self.f.event_seed = event_seed  # M26: which season this landing comes in (timing.soon)
        self.r = rng.stream(event_seed, "questgen")
        self.twist: dict = {}  # M23: the problem's twist, for rule_charge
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
        if any(fluids.wet(w, t) for t in path) and ("vessel",) not in self.crossed:  # M29: the way crosses the liquid
            self.crossed.add(("vessel",))
            out.append(Need(f"The way there crosses the {fluids.of(w).sea_word}.", ("vessel",)))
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
        choice = key[0] in ("culprit", "chose", "terms", "say")  # M24: a choice keeps every option, as it is
        whole = choice or key[0] in ("part", "stop", "favour", "garb", "lesson", "vessel")  # M25: a part of a work keeps every way to do it
        if not choice:
            self.r.shuffle(fixes)
        if depth <= 1 and not whole and not any(fx.act.verb == "pay" for fx in fixes):  # near the goal every way asks for something first (paying is enough)
            hard = [fx for fx in fixes if fx.needs or fx.ripen or (fx.act.pos and self.f.cost.get(fx.act.pos, 0) > 30)]
            if len(hard) >= 2 - depth:
                fixes = hard
        cap = HOWS_PER_WHAT[min(depth, MAX_DEPTH)]
        for fix in fixes if whole else fixes[:cap] + [fx for fx in fixes[cap:] if fx.ripen]:  # M26: a slow way is always kept
            hid = len(self.hows) + 1
            how = How(hid, fix.text, fix.stat.lower(), fix.stat, (3 if depth == 0 else 2) + self.r.randint(0, 2), fix.act,
                      when=fix.when, ripen=fix.ripen)
            self.hows[hid] = how
            node.hows.append(hid)
            needs = list(fix.needs) + (self.way(fix.act.pos) if depth <= 3 and not choice else [])
            for need in needs:
                if depth >= MAX_DEPTH:
                    break
                if need.key in above or need.key == key:
                    how.buts.append(But(f"{self.say(need.text)} But that is what you are trying to get: a circle.", circular=True,
                                        stat=self.r.choice(["Presence", "Intellect", "Luck", "Calm", "Courage"]), dc=5))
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
            fixes.append(Fix(f"Bind something {p1} to something {p2}", "Craft", Act("craft", req_text(reqs)),
                             [Need(f"The {p1} part must be {p1} {n1} at least.|You still need a {p1} base.|Start with something {p1}.", have(reqs[0])),
                              Need(f"Then it wants something {p2}.|It is no good without something {p2} to hold it.|"
                                   f"The other half: something {p2}.", have(reqs[1]))]))
        if not fixes:
            fixes.append(Fix(f"Search the wild for anything {req_text(reqs)}", "Instinct", Act("search", "the wild")))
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
                return Fix(f"Find where the {m.name} grow", "Smell", Act("search", "the wild"))
            if m.props.get("toxic", 0) >= 6:
                needs.append(Need(f"The {m.name} burn bare skin.", have(("waterproof", 4))))
            for s in f.hunters_near(pos, 2)[:1]:
                if ("past", s.id) in self.crossed:
                    continue
                self.crossed.add(("past", s.id))
                needs.append(Need(f"A {s.short()} hunts where they grow.", ("past", s.id)))
            biome = self.world.biome_at(*pos)
            return Fix(f"Gather {m.name} in the {biome}", "Perception", Act("gather", m.name, pos, m.id), needs)
        if m.kind == "kit":
            return Fix(f"Use the {m.name} the lander carries", "Craft", Act("take", m.name, self.world.start, m.id))
        if m.kind == "ancient":
            rn = f.ancient[0]
            return Fix(f"Search {rn.name} for a {m.name}", "Perception", Act("search", rn.name, rn.pos))
        s = next(x for x in f.species if x.id == m.source)
        needs = [Need(f"You must find a {s.short()} first.", ("lair", s.id))]
        if s.size == "large" and "sharp" not in dict(m.props):
            needs.append(Need(f"A {s.size} {s.short()} will not fall to a bare hand.", have(("sharp", 5))))
        stat = "Vigor" if s.temperament == "aggressive" else "Agility"
        return Fix(f"Take the {m.name.split(s.noun + ' ')[-1]} of a {s.short()}", stat, Act("defeat", f"a {s.short()}", self.lair(s), s.id), needs)

    def rule_trust(self, p: int) -> tuple[str, str, list[Fix]]:
        f = self.f
        c = f.peoples[p]
        if not (f.towns_of(p) or f.towns):  # none of their towns can be reached from here: meet them on the way
            return f"Win the trust of the {c.name}", f"{c.race.description()}", [
                Fix(f"Honour their custom when you meet them: they {c.customs[0]}", "Empathy", Act("talk", c.name, None))]
        t = (f.towns_of(p) or f.towns)[0]
        fixes = [
            Fix(f"Bring the {c.name} a gift", "Empathy", Act("bring", "a gift", t.pos),
                [Need(f"The {c.name} live in {c.homes}: they prize what is {f.values(p)}.", have((f.values(p), 6)))]),
            Fix(f"Speak to the {c.name} in their tongue", "Tongues", Act("talk", t.name, t.pos), [Need("You do not know it.|Their words still sound like birds to you.|Signs and smiles go only so far.", ("know", f"tongue:{p}"))]),
            Fix(f"Honour their custom: they {c.customs[0]}", "Empathy", Act("talk", t.name, t.pos)),
        ]
        own = [k for k in (("well", t.name), ("fever", t.name), ("cold", t.name), ("bell", t.name)) if k in self.problem_keys]
        if own:
            k = own[0]
            pr = self.problem_by[k]
            fixes.append(Fix(f"Help {t.name} first", "Endurance", Act("talk", t.name, t.pos), [Need(pr.why, k)]))
        return f"Win the trust of the {c.name}", f"{c.race.description()} They {c.customs[1]}.", fixes

    def rule_know(self, what: str) -> tuple[str, str, list[Fix]]:
        f = self.f
        if what.startswith("tongue:"):
            p = int(what.split(":")[1])
            c = f.peoples[p]
            t = (f.towns_of(p) or f.towns)[0]
            fixes = [Fix(f"Listen in the market of {t.name} for days", "Hearing", Act("wait", "in the market", t.pos), [Need("They fall silent when a stranger listens.|"
                                                                                                                               "Nobody speaks freely in front of an off-worlder.", ("trust", p))])]
            signs = [s for s in f.signs if s.culture == p]
            if signs:
                fixes.append(Fix("Puzzle out their signposts against the places you know", "Memory", Act("read", "a signpost", signs[0].pos)))
            fixes.append(Fix(f"Travel with a {c.name} caravan", "Presence", Act("reach", "the caravan road", f.road_near(t.pos)),
                             [Need(f"The {c.name} caravans carry no passengers for free.|The caravan master wants a gift first.",
                                   have((f.values(p), 4)))]))
            return f"Learn the {c.name} tongue", f"Their words: {', '.join(c.language.word_for(x) for x in ('friend', 'water', 'fire'))}...", fixes
        if what == "the Ancient word":
            fixes = [Fix(f"Read the stone {st.name}", "Intellect", Act("read", f"the stone {st.name}", st.pos),
                         [Need("The carving is worn almost smooth: only a rubbing would bring it out.|"
                               "Wind has sanded the signs flat; you need something soft to take a rubbing.", have(("soft", 4)))])
                     for st in f.stones[:2]]
            fixes.append(Fix("Listen to the hum of the ruin at night", "Hearing", Act("wait", "a night in the ruin", f.ancient[0].pos if f.ancient else None),
                             [Need("Nights in the ruin are black as pitch.|No fire burns long down there.", have(("glowing", 4)))]))
            if f.peoples and f.towns:  # nobody to ask where no town can be reached
                singers = self.r.randrange(len(f.peoples))
                fixes.append(Fix("Ask the people who still keep the old songs", "Memory", Act("talk", "the singers", f.town_pos(singers)),
                                 [Need("The songs are not sung for strangers.", ("trust", singers))]))
            return "Learn the word that opens the Ancients' doors", "It is carved on the standing stones, if anyone could read them.", fixes
        if what == "the makers' words":  # M18: the words an engine of the old days still answers to
            keepers = [q for q in range(len(f.peoples)) if f.peoples[q].peak >= 3] or list(range(len(f.peoples)))
            fixes = []
            if keepers and f.towns:
                k = keepers[0]
                fixes.append(Fix(f"Ask the {tech.job('keeper', f.peoples[k])}s of the {f.name(k)} for the old records", "Memory",
                                 Act("talk", "the record-keepers", f.town_pos(k)), [Need("The old records are not shown to strangers.", ("trust", k))]))
            if f.ancient:
                fixes.append(Fix(f"Search the old halls of {f.ancient[0].name} for its makers' marks", "Intellect", Act("search", f.ancient[0].name, f.ancient[0].pos),
                                 [Need("The old halls are dark: you need a light.", have(("glowing", 4)))]))
            fixes.append(Fix("Listen to what it says to itself, and learn its words", "Hearing", Act("wait", "within hearing of it")))
            return "Learn the words its makers gave it", "Every engine of the old days answers to the words it was made with.", fixes
        if what == "safe food":
            return "Find out which plants are safe", "Some look alike, and one kind kills.", [
                Fix("Taste a little of each, and wait", "Smell", Act("eat", "a little of each"),
                    [Need("One of them might kill you: keep a remedy at hand.", have(("healing", 4)))]),
                Fix("Watch what the grazers eat", "Perception", Act("wait", "near a herd")),
            ]
        if not f.peoples:  # nobody to ask (a dead world): only what you find for yourself
            return f"Find out about {what}", "Nobody is left to tell you.", [Fix("Walk the land until you find it", "Perception", Act("search", "the land"))]
        return f"Find out about {what}", "Only the old ones remember.", [
            Fix("Ask the oldest in the nearest town", "Empathy", Act("talk", "the elders", f.town_pos(self.people_near())),
                [Need("The elders talk only to friends.", ("trust", self.people_near()))]),
            Fix("Search the old maps of the signposts", "Memory", Act("read", "the signposts", f.signs[0].pos if f.signs else None),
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
            Fix(f"Follow the {s.short()} tracks through the {biome}", "Smell", Act("reach", f"the {biome}", lair)),
            Fix(f"Wait for the {s.short()} {when} and follow it home", "Stealth", Act("wait", f"in the {biome}", lair)),
        ]
        if s.temperament == "aggressive":
            fixes.append(Fix(f"Bait the {s.short()} with something it loves", "Instinct", Act("wait", "by the bait", lair),
                             [Need(f"The {s.short()} follows its nose before its eyes.|Bait needs a smell that carries.|"
                                  f"Meat alone will not draw a {s.short()}: it wants something sharper on the wind.", have(("scented", 4)))]))
        elif self.f.towns:  # nobody to ask on a dead world
            fixes.append(Fix(f"Ask the herders where the {s.short()} beds down", "Presence", Act("talk", "the herders", self.f.town_pos(self.people_near())),
                             [Need(f"Herders keep the {s.short()} grounds to themselves.", ("trust", self.people_near()))]))
        return f"Find where the {s.short()} sleeps", f"It roams the {', '.join(s.biomes)} {hours}.", fixes

    def rule_past(self, sid: str) -> tuple[str, str, list[Fix]]:
        s = next(x for x in self.f.species if x.id == sid)
        return f"Get past the {s.short()}", f"A {s.size}, {s.temperament} {s.short()} with {s.coat}.", [
            Fix(f"Slip past the {s.short()} while it hunts elsewhere", "Stealth", Act("wait", "for your moment")),
            Fix(f"Fight your way past the {s.short()}", "Courage", Act("defeat", f"the {s.short()}"), [Need(f"Its {s.coat} turns a knife.|Bare hands will not do against a {s.size} {s.short()}.|"
                                                                      "You need an edge that bites.", have(("sharp", 5)))]),
            Fix(f"Mask your smell from the {s.short()}", "Stealth", Act("craft", "a mask of smells"), [Need(f"The {s.short()} knows your smell by now.|Your own smell must be buried under a stronger one.|"
                      "Off-world skin smells like nothing here, and that alone gives you away.", have(("scented", 5)))]),
        ]

    def rule_cross(self, name: str) -> tuple[str, str, list[Fix]]:
        river = next(r for r in self.world.rivers if r.name == name)
        mid = river.path[len(river.path) // 2]
        return f"Cross the {name}", "It is wide and fast.", [
            Fix(f"Ford the {name} where it runs shallow", "Endurance", Act("reach", f"the {name}", mid)),
            Fix(f"Build a raft for the {name}", "Craft", Act("craft", "a raft"), [Need(f"The {name} would swallow plain wood.|A raft wants something that floats high.|"
                                                                            "Whatever you lash together must ride the current.", have(("buoyant", 5)))]),
            Fix(f"Swing across the {name} on a line", "Agility", Act("craft", "a line"), [Need("The line must hold your weight.|A line across that water must stretch, not snap.|"
                                                                                       "Rope of grass would snap at the first swing.", have(("fibrous", 5), ("elastic", 3)))]),
        ]

    def rule_range(self, rid) -> tuple[str, str, list[Fix]]:
        pl = self.world.planet
        thin = pl is not None and pl.air == "thin"
        return f"Get over the {pl.rock + ' ' if pl else ''}mountains", "The passes are high" + (" and the air is thin." if thin else "."), [
            Fix("Climb straight over", "Endurance", Act("reach", "the ridge", rid), [Need("Your body is new and the cold is deep.", have(("warm", 5)))] if thin else []),
            Fix("Find the pass the caravans use", "Instinct", Act("reach", "the pass", rid)),
            Fix("Rope up the cliff", "Agility", Act("craft", "a rope"), [Need("A rope must be strong and give a little.", have(("fibrous", 5), ("elastic", 4)))]),
        ]

    def rule_charge(self) -> tuple[str, str, list[Fix]]:
        """M23: someone or something put in your care (twists.py)."""
        ch = self.twist.get("charge") or {}
        return ch.get("text", "Take it into your care"), ch.get("why", ""), list(ch.get("take", []))

    def rule_culprit(self) -> tuple[str, str, list[Fix]]:
        """M24: who did it, one of the suspects (inquiry.py): accusing is a choice, not a roll."""
        ch = self.twist.get("choice") or {}
        return ch.get("text", "Find who did it"), ch.get("why", ""), [
            Fix(o["label"], "", Act("accuse", o["name"], ch["at"])) for o in ch.get("options", [])]

    def rule_terms(self) -> tuple[str, str, list[Fix]]:
        """M27: terms to offer, a way to meet them (people.py): a choice, not a roll."""
        ch = self.twist.get("choice") or {}
        return ch.get("text", "Find the terms"), ch.get("why", ""), [
            Fix(o["label"], "", Act("decide", o["label"], ch["at"])) for o in ch.get("options", [])]

    def rule_favour(self, k: int) -> tuple[str, str, list[Fix]]:
        """M27: a link of a chain of favours (people.py)."""
        st = self.twist.get("favours", [])[k]
        return st["text"], st["about"], list(st["fixes"])

    def rule_garb(self, people_: int) -> tuple[str, str, list[Fix]]:
        """M27: the garb of a people, to pass for one of them (people.py)."""
        return people.rule_garb(self.f, people_)

    def rule_chose(self, k: str) -> tuple[str, str, list[Fix]]:
        """M24: one option of a choice (inquiry.py): what you believe, whose side you take, what you save."""
        ch = self.twist.get("choice") or {}
        o = next(o for o in ch["options"] if o["key"] == k)
        return o["text"], o["about"], [Fix(o["act"], "", Act("decide", o["label"], ch["at"]))]

    def rule_part(self, k: str) -> tuple[str, str, list[Fix]]:
        """M25: a part of a work (works.py)."""
        pt = next(x for x in (self.twist.get("project") or {}).get("parts", []) if x["key"] == k)
        return pt["text"], pt["about"], list(pt["fixes"])

    def rule_say(self, k: int) -> tuple[str, str, list[Fix]]:
        """M28: a line of a talk with what is not human (strange.py): each answer a choice, each line after the one before."""
        ch = self.twist.get("choice") or {}
        ln = ch["lines"][k]
        prev = [Need("First you must answer what it said before.", ("say", k - 1))] if k else []
        return ln["text"], ln["about"], [Fix(o["label"], "", Act("decide", o["label"], ch["at"]), list(prev)) for o in ln["options"]]

    def rule_vessel(self) -> tuple[str, str, list[Fix]]:
        """M29: a boat to go out on the liquid (fluids.py)."""
        v = self.twist.get("vessel") or {}
        fixes = list(v.get("fixes", []))
        if not fixes:  # the nearest port to the landing, or a hull of your own on the shore
            ports = sorted((t for t in self.f.towns if fluids.port(self.world, t) and self.world.walkable(*t.pos) and not fluids.wet(self.world, t.pos)),
                           key=lambda t: (self.f.cost.get(t.pos, 99), t.pos))
            if ports:
                fixes = fluids.vessel_fixes(self.f, ports[0])
            else:
                shore = min((t for t in self.f.reach if not fluids.wet(self.world, t) and any(fluids.wet(self.world, n) for n in self.world.neighbours(*t))),
                            key=lambda t: (self.f.cost.get(t, 99), t), default=self.world.start)
                fixes = [Fix("Build a boat on the shore", "Craft", Act("build", "a boat", shore),
                             [Need(f"A hull for the {fluids.of(self.world).sea_word}.", have(*fluids.LIQUIDS[fluids.of(self.world).solvent][3]))])]
        return "Get a boat", f"What you must do lies over the {fluids.of(self.world).sea_word}.", fixes

    def rule_lesson(self, k: int) -> tuple[str, str, list[Fix]]:
        """M28: a lesson for an apprentice (strange.py)."""
        ls = self.twist.get("lessons", [])[k]
        return ls["text"], ls["about"], list(ls["fixes"])

    def rule_stop(self, k: int) -> tuple[str, str, list[Fix]]:
        """M26: a stop of a pilgrimage, in the order of the songs (timing.py)."""
        st = self.twist.get("stops", [])[k]
        return st["text"], st["about"], list(st["fixes"])

    def rule_journey(self) -> tuple[str, str, list[Fix]]:
        return "Get ready for a long road", "Food and strength run out on the way.", [
            Fix("Carry food that keeps", "Perception", Act("gather", "food"), [Need("It must be filling.", have(("nutritious", 6)))]),
            Fix("Go light and hunt on the way", "Instinct", Act("wait", "on the way")),
            Fix("Go by the roads, from village to village", "Presence", Act("reach", "the road")),
        ]


def generate(world: World, species: list[Species], event_seed: int, done: frozenset = frozenset(),
             push: frozenset = frozenset()) -> Quest:
    """The run's one quest: a problem of the planet, drawn by weight, grown into a graph. `done`: keys settled before;
    `push`: problems grown from one left undone here (deeds.ESCALATE), much likelier to be the one."""
    from .deeds import pushed

    e = Engine(world, species, event_seed)
    probs = problems(e.f, e.r, e.lair, done) or problems(e.f, e.r, e.lair)
    if not probs:
        raise ValueError("this planet offers no problem to build a quest on")
    from .sim import quests as sim_quests

    found = sim_quests.troubles(world, species, event_seed)  # M43: what is really wrong down there now
    sim_first = sim_quests.apply(world, probs, found, done, event_seed) if found else []
    take_sim = bool(sim_first) and e.r.random() < 0.75
    e.problem_keys = {pr.key for pr in probs}
    e.problem_by = {pr.key: pr for pr in probs}
    seen = {str(k).split("|", 1)[0] for k in done}
    kinds: dict[str, int] = {}
    for pr in probs:
        kinds[pr.key[0]] = kinds.get(pr.key[0], 0) + 1
    best: Quest | None = None
    best_score: tuple = ()
    options = list(probs)
    least = 2 if mysteries.dead(world) else 3  # a dead world's troubles are short walks to strange places; no one to win over
    while options:
        first = [j for j, pr in enumerate(options) if pushed(pr, push)]  # what grew from a problem left undone comes first
        if not first and take_sim:  # M43: then what is really wrong in a town now (sim/quests.py)
            first = [j for j, pr in enumerate(options) if pr in sim_first]
        # Carlo (2026-12-19, "always the same ones"): every kind of trouble is as likely as any other, and the kinds this site
        # has already seen come up far less (a weight above 1 no longer makes a kind rule)
        i = first[0] if first else e.r.choices(range(len(options)), weights=[
            (0.15 if pr.key[0] in seen else 1.0) * min(1.0, pr.weight) / kinds[pr.key[0]] for pr in options])[0]
        pr = options.pop(i)
        e.reset()
        e.twist = pr.twist
        root = e.what(pr.key, 0, (), pr.fixes, pr.text, pr.why)
        _with_causes(e, root, pr, probs)
        _with_clues(e, pr)
        q = Quest(world.seed, event_seed, pr.why, root, e.whats, e.hows, {m.id: m for m in e.f.materials}, pr)
        score = (q.cost() >= least, len(q.whats) >= MIN_WHATS, len(q.whats))
        if pushed(pr, push):  # what grew from what was left undone is the quest, however small (deeds.ESCALATE)
            best = q
            break
        if best is None or score > best_score:
            best, best_score = q, score
        if score[0] and score[1]:
            break
    assert best is not None
    return best


def _with_causes(e: Engine, root: int, pr: Problem, probs: list[Problem]) -> None:
    """Why the problem is so (causes.py): a step to find out each cause, and a way at the root for each that can be acted on."""
    from . import causes

    pr.chain = causes.chain(e.f, pr, probs, e.r, e.lair)
    for i, lk in enumerate(pr.chain):
        first = [Need(f"First you must know: {marks.uncap(pr.chain[i - 1].question)}", ("cause", i - 1))] if i else []
        fixes = [Fix(lk.look, lk.stat, Act("search", "the signs", lk.pos), list(first))]
        if lk.knower is not None:
            stat = "Presence" if lk.knower.temper in ("proud", "stubborn", "greedy") else "Empathy"
            fixes.insert(0, Fix(f"Ask {lk.knower.label()}", stat, Act("talk", str(lk.knower.name), lk.knower.pos, lk.knower.id), list(first)))
        cid = e.what(("cause", i), 2, (pr.key,), fixes, lk.question, lk.text)
        if lk.fix is None:
            continue
        hid = len(e.hows) + 1
        how = How(hid, lk.fix.text, lk.fix.stat.lower(), lk.fix.stat, 2 + e.r.randint(0, 2), lk.fix.act, root=i + 1)
        e.hows[hid] = how
        e.whats[root].hows.append(hid)
        how.buts.append(But("You must know why first.", cid))
        for need in list(lk.fix.needs) + e.way(lk.fix.act.pos):
            how.buts.append(But(e.say(need.text), e.what(need.key, 1, (pr.key,))))


def _with_clues(e: Engine, pr: Problem) -> None:
    """M24: what you can find out before you choose (inquiry.py): a step for each clue, asked or looked for."""
    for i, cl in enumerate((pr.twist or {}).get("choice", {}).get("clues", [])):
        e.what(("clue", i), 2, (pr.key,), cl["fixes"], cl["q"], cl["a"])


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
        order = sorted(w.hows, key=lambda h: (-chance(stats.get(q.hows[h].stat, 5), q.hows[h].dc), len(q.hows[h].buts)))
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
            if r.random() < chance(stats.get(h.stat, 5), h.dc):
                log.append(f"{'  ' * depth}+ {h.text} [{h.stat} {stats.get(h.stat, 5)} vs {h.dc}]: done")
                solved.add(wid)
                return True
            log.append(f"{'  ' * depth}x {h.text} [{h.stat} {stats.get(h.stat, 5)} vs {h.dc}]: failed, closed")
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
