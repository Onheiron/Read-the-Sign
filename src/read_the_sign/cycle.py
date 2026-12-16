"""The run's rhythm (feature flag "cycle"): MOVE -> SOLVE -> LOOT -> CHOOSE.

MOVE: you pick a destination you can see or know, and walk the whole way. Every
hour on the road rolls for an event, weighted by the tile (biome, road, towns
near, night, weather) and by your stats. Events that ask for something stop the
walk there; things only seen (a herd on a ridge, a stand of plants) are noted
and told in the recap when you arrive.

SOLVE: an event or a new place opens an encounter: a few ways to deal with it,
each a stat (plus what you carry or know). The roll has five degrees: epic
failure, failure, neutral, success, epic success.

LOOT: the outcome may open a find, from the place and the event, one rarity up
for an epic success and one down for a poor result.

CHOOSE: back to the rolled description of where you stand and its moves.

Animals live on the map: every species has a few homes (dens, herds) placed when
the planet is built. At any hour a herd is near its home, if it is awake.
"""

from __future__ import annotations

import heapq
import math
import random
from collections.abc import Callable
from dataclasses import dataclass, field

from . import clock, items, rng
from .fauna import SIZES, Species
from .game import Action, Scene, Write
from .state import RunState
from .world import World

DEGREES = ["epic failure", "failure", "neutral", "success", "epic success"]
DC = 16
HOMES = {"small": 6, "medium": 4, "large": 2}
ROAD_HOURS = 1.2  # hours per tile: twice the old pace, so a trip eats food and daylight
TILE_HOURS = {"mountain": 6.0, "peak": 8.0, "swamp": 4.0, "jungle": 4.0, "forest": 2.8, "taiga": 2.8, "hills": 2.6, "desert": 3.0}
OPEN_HOURS = 2.0
ACT_HOURS = 3  # talking, searching, reading a stone
WOODS = ("forest", "jungle", "taiga", "swamp")


def plural(name: str) -> str:
    if name.endswith(("s", "x", "sh", "ch")):
        return name + "es"
    if name.endswith("y") and name[-2:-1] not in "aeiou":
        return name[:-1] + "ies"
    return name + "s"


# --- animals on the map -------------------------------------------------------
@dataclass
class Herd:
    id: str
    species: str
    home: tuple[int, int]
    count: int


def place_fauna(world: World, species: list[Species]) -> list[Herd]:
    """Each species gets fixed homes in its biomes, chosen when the planet is built."""
    out: list[Herd] = []
    for s in species:
        if s.id == "machine":
            continue
        r = rng.stream(world.seed, "herds", s.id)
        tiles = sorted(t for t in ((x, y) for y in range(world.height) for x in range(world.width))
                       if world.walkable(*t) and world.biome_at(*t) in s.biomes and math.dist(t, world.start) > 3)
        r.shuffle(tiles)
        homes: list[tuple[int, int]] = []
        for t in tiles:
            if len(homes) >= HOMES[s.size]:
                break
            if all(math.dist(t, h) > 6 for h in homes):
                homes.append(t)
        for i, h in enumerate(homes):
            n = {"small": r.randint(3, 8), "medium": r.randint(1, 4), "large": 1}[s.size]
            out.append(Herd(f"{s.id}-{i}", s.id, h, n))
    return out


def awake(s: Species, period: str) -> bool:
    night = period in ("night", "dusk")
    return s.active == "any" or (s.active == "night") == night


def herd_pos(world: World, herd: Herd, turn: int) -> tuple[int, int]:
    """Where a herd roams at this hour: near its home, moving every few hours."""
    r = rng.stream(world.seed, "roam", herd.id, str(turn // 4))
    x, y = herd.home
    for _ in range(3):
        nx, ny = x + r.randint(-1, 1), y + r.randint(-1, 1)
        if world.inside(nx, ny) and world.walkable(nx, ny) and math.dist((nx, ny), herd.home) <= 2.5:
            x, y = nx, ny
    return (x, y)


# --- the way --------------------------------------------------------------------
def tile_hours(world: World, t: tuple[int, int]) -> float:
    return ROAD_HOURS if t in world.roads else TILE_HOURS.get(world.biome_at(*t), OPEN_HOURS)


KNOWN, SEEN, UNKNOWN = 0.7, 0.9, 1.25  # a way you have walked, ground you have seen, ground you only guess at


def route(world: World, start: tuple[int, int], goal: tuple[int, int], factor=None) -> list[tuple[int, int]]:
    """The quickest walk as you know the land (roads fast, mountains slow, known ways faster), without the start tile."""
    if start == goal:
        return []
    factor = factor or (lambda _t: 1.0)
    floor = ROAD_HOURS * KNOWN * 0.5
    best = {start: 0.0}
    prev: dict[tuple[int, int], tuple[int, int]] = {}
    frontier = [(math.dist(start, goal) * floor, 0.0, start)]
    while frontier:
        _f, c, cur = heapq.heappop(frontier)
        if cur == goal:
            break
        if c > best[cur]:
            continue
        for n in world.neighbours(*cur):
            if not world.walkable(*n):
                continue
            nc = c + tile_hours(world, n) * factor(n) * math.dist(cur, n)
            if nc < best.get(n, 1e9):
                best[n], prev[n] = nc, cur
                heapq.heappush(frontier, (nc + math.dist(n, goal) * floor, nc, n))
    if goal not in prev:
        return []
    path = [goal]
    while path[-1] in prev and prev[path[-1]] != start:
        path.append(prev[path[-1]])
    return path[::-1]


def hours(world: World, path: list[tuple[int, int]], factor=None, start: tuple[int, int] | None = None) -> int:
    factor = factor or (lambda _t: 1.0)
    prev = start or (path[0] if path else None)
    total = 0.0
    for t in path:
        total += tile_hours(world, t) * factor(t) * (math.dist(prev, t) if prev and prev != t else 1.0)
        prev = t
    return max(1, math.ceil(total))


# --- solving -----------------------------------------------------------------------
def degree(margin: int) -> int:
    """0 epic failure .. 4 epic success."""
    if margin <= -7:
        return 0
    if margin <= -2:
        return 1
    if margin <= 2:
        return 2
    if margin <= 7:
        return 3
    return 4


def chance_of_success(stat: int, bonus: int) -> float:
    """The chance of at least a success (margin >= 3) on d20 + 2*stat + bonus - DC."""
    need = DC + 3 - 2 * stat - bonus
    return min(1.0, max(0.0, (21 - need) / 20))


def odds(stat: int, bonus: int) -> str:
    c = chance_of_success(stat, bonus)
    return "sure" if c >= 0.9 else "good odds" if c >= 0.6 else "even odds" if c >= 0.35 else "poor odds"


@dataclass
class Option:
    label: str
    stat: str | None  # None: no roll, the outcome is fixed
    resolve: Callable[[int], Scene | None]  # gets the degree
    bonus: int = 0
    why: str = ""  # what helps (a tool, something you know)
    idle: bool = False  # walking away: the loot is poorer


@dataclass
class Encounter:
    title: str
    text: str
    options: list[Option] = field(default_factory=list)
    source: str = ""  # where the LOOT after it comes from (default: the place)
    loot: str = ""  # how the LOOT is told


LOOT_INTRO = {"village": "Before you go, they press something into your hands.", "traveller": "You go through what there is.",
              "ruin": "Among the stones something is left.", "road": "By the side of the way lies something.",
              "small_creature": "What the hunt leaves you.", "medium_creature": "What the hunt leaves you.",
              "large_creature": "What the hunt leaves you."}


class EncounterScene(Scene):
    """SOLVE: one encounter, a few ways out, five degrees of outcome."""

    def __init__(self, state: RunState, write: Write, back, enc: Encounter) -> None:
        super().__init__(state, write)
        self.back = back
        self.enc = enc

    def header(self) -> str:
        return f"== SOLVE ==\n[{self.enc.title}]"

    def describe(self) -> str:
        return self.enc.text

    def actions(self) -> list[Action]:
        stats = self.back.character.stats
        out = []
        for o in self.enc.options:
            if o.stat is None:
                out.append(Action(o.label, self._pick(o)))
            else:
                helped = f", {o.why}" if o.why else ""
                out.append(Action(f"{o.label} [{o.stat}{helped}, {odds(stats[o.stat], o.bonus)}]", self._pick(o)))
        return out

    def _pick(self, o: Option):
        def run() -> Scene | None:
            before = self.state.turn
            finds_before = len(self.state.pending_finds)
            self.back._slept = 0
            self._degree = 2
            nxt = self._resolve(o)
            if (len(self.state.pending_finds) == finds_before and not self.state.over
                    and nxt is None and hasattr(self.back, "queue_find")):
                # every SOLVE ends in a LOOT: richer for a good outcome, poorer for a bad one or for walking away
                d = 1 if o.idle else self._degree
                source = self.enc.source or self.back.find_source()
                intro = self.enc.loot or LOOT_INTRO.get(source, "You look over what the place offers.")
                self.back.queue_find(source, f"solve:{self.state.turn}:{self.enc.title}:{o.label}", intro, d - 2)
            body = getattr(self.back, "_body", None)
            if body is not None and getattr(self.back, "survive", False) and not self.state.over:
                nxt = body(max(0, self.state.turn - before)) or nxt  # hours spent solving cost food and energy too
            return nxt if nxt is not None else self.back.resume()

        return run

    def _resolve(self, o: Option) -> Scene | None:
        if o.stat is None:
            return o.resolve(2)
        r = rng.stream(self.state.event_seed, "solve", self.enc.title, o.label, str(self.state.turn))
        roll = r.randint(1, 20)
        d = degree(roll + 2 * self.back.character.stats[o.stat] + o.bonus - DC)
        self._degree = d
        self.write(f"({o.stat} roll {roll}: {DEGREES[d]})")
        return o.resolve(d)


# --- events on the way ---------------------------------------------------------------
class Events:
    """Rolls and builds the events of a walk, for one WorldScene."""

    def __init__(self, scene) -> None:
        self.s = scene

    @property
    def world(self) -> World:
        return self.s.world

    def r(self, *names: str) -> random.Random:
        return rng.stream(self.s.state.event_seed, "event", str(self.s.state.turn), *names)

    def roll(self, tile: tuple[int, int], prev: tuple[int, int], step: int, met: set[str]) -> Encounter | None:
        """One hour on the way: maybe an event that needs solving."""
        w, st, c = self.world, self.s.state, self.s.character
        if st.turn < 12:  # the first hours after landing are quiet
            return None
        r = self.r(f"{tile}", str(step))
        period = clock.moment(st.turn).period
        night = period in ("night", "dusk")
        road = tile in w.roads
        biome = w.biome_at(*tile)
        # a hunter awake near the way
        for herd, sp, pos in self.s.herds_near(tile, 2):
            if sp.temperament == "aggressive" and herd.id not in met and r.random() < 0.45 - 0.05 * c.mod("Stealth"):
                met.add(herd.id)
                return self.beast(herd, sp, pos)
        if tile in w.river_at and prev not in w.river_at and not road and "ford" not in met and r.random() < 0.6:
            met.add("ford")
            return self.ford(w.river_at[tile])
        towns = [lm for lm in w.landmarks.values() if lm.kind in ("village", "town", "ruin")]
        near_town = any(math.dist(tile, lm.pos) <= 3 for lm in towns)
        table = [
            ("robbers", (0.01 + 0.02 * night) if road else 0.0),
            ("travellers", 0.025 if road and not night else 0.0),
            ("trap", 0.03 if near_town and not road else 0.0),
            ("lost", max(0.0, 0.05 - 0.012 * c.mod("Perception")) * self.s.lost_factor(tile) if biome in WOODS and not road else 0.0),
            ("weather", 0.012),
            ("sickness", 0.03 if (tile in w.river_at or biome == "swamp") else 0.004),
            ("glint", 0.02 if not road else 0.0),
        ]
        day = clock.moment(st.turn).day
        for kind, p in table:
            once = f"event:{kind}:{day}"
            if kind not in met and once not in st.claimed and r.random() < p:
                met.add(kind)
                st.claimed.append(once)
                return getattr(self, kind)()
        return None

    # helpers -----------------------------------------------------------------------
    def hurt(self, n: int, cause: str) -> None:
        st = self.s.state
        st.hp -= n
        if st.hp <= 0:
            st.hp, st.over = 0, True
            self.s.write("It is too much. You fall and do not get up.")
            st.journal.append(cause)

    def lose_item(self, what: str) -> None:
        st = self.s.state
        goods = [i for i in st.inventory if i["id"] not in ("food",)] or list(st.inventory)
        if not goods:
            st.food = max(0, st.food - 2)
            self.s.write(f"You have nothing to lose but your strength: {what}.")
            return
        item = self.r("lose").choice(goods)
        st.inventory.remove(item)
        self.s.write(f"You lose the {items.name(item)}: {what}.")

    def wait(self, h: int) -> None:
        self.s.state.turn += 2 * h

    def find(self, source: str, key: str, intro: str, shift: int = 0) -> None:
        self.s.queue_find(source, key, intro, shift)

    def has(self, item_id: str) -> int:
        return items.bonus(self.s.state.inventory, item_id)

    def material(self, prop: str) -> int:
        return max((i.get("props", {}).get(prop, 0) for i in self.s.state.inventory if i["id"] == "material"), default=0)

    def key(self, kind: str) -> str:
        return f"{kind}:{self.s.state.turn}"

    # the events ----------------------------------------------------------------------
    def beast(self, herd: Herd, sp: Species, pos) -> Encounter:
        name = self.s.creature_word(sp)
        creature = {"id": herd.id, "species": sp.id, "pos": list(pos), "hp": SIZES[sp.size]["hp"]}

        def fight(ambush: bool):
            from .life import CombatScene

            self.s.state.creatures = [k for k in self.s.state.creatures if k["id"] != herd.id] + [creature]
            return CombatScene(self.s.state, self.s.write, creature, sp, self.s, ambush=ambush)

        def slip(d: int):
            if d <= 1:
                self.s.write(f"A stone turns under your foot. The {name} has you.")
                return fight(True)
            if d == 2:
                self.s.write(f"The {name} watches you go a long way round.")
                self.wait(2)
            else:
                self.s.write(f"You are gone before the {name} lifts its head.")
            if d == 4:
                self.s.write(f"From cover you mark where it beds down: its den is near {self.s.place_words(herd.home)}.")
                self.s._note(f"The {name} has a den near {self.s.place_words(herd.home)}.")
            return None

        def scare(d: int):
            if d <= 1:
                self.s.write(f"Your shout only makes the {name} angry.")
                return fight(d == 0)
            self.s.write(f"The {name} {'backs off, then bolts' if d >= 3 else 'hesitates, then turns away'}.")
            if d == 4:
                self.find(f"{sp.size}_creature", self.key("scared"), "It leaves behind what it was eating.", 0)
            return None

        loud = self.has("lantern") + 2 * (self.material("resonant") >= 5)
        d = self.world.direction_to(self.s.pos, tuple(pos))
        where = f"to the {d}" if d else "right in front of you"
        return Encounter(f"A {name}", f"A {sp.size} {name} with {sp.coat} stands {where}, "
                                      "and it has seen something move. It is hungry and it is not afraid.", [
            Option("Fight it", None, lambda d: fight(False)),
            Option("Slip away through cover", "Stealth", slip),
            Option("Stand tall and make noise", "Presence", scare, loud, "something loud" if loud else ""),
        ])

    def ford(self, river) -> Encounter:
        def wade(d: int):
            if d <= 1:
                self.s.write(f"The {river.name} takes your legs. You come out far downstream, bruised.")
                self.hurt(3 if d == 0 else 1, f"Drowned in the {river.name}.")
                if d == 0:
                    self.lose_item("the current tears it away")
                self.wait(2)
            else:
                self.s.write(f"You cross the {river.name}{' easily' if d >= 3 else ', soaked to the chest'}.")
                if d == 4:
                    self.find("wild", self.key("ford"), "Something bright lies in the shallows.", 0)

        def around(_d: int):
            self.s.write(f"You walk the bank until the {river.name} narrows. It costs you six hours.")
            self.wait(3)

        rope = self.has("rope") + 2 * (self.material("fibrous") >= 5)
        floats = 2 * (self.material("buoyant") >= 5)
        opts = [Option("Wade across", "Vigor", wade),
                Option("Look for stepping stones", "Perception", wade)]
        if rope:
            opts.append(Option("Tie a line and cross on it", "Agility", wade, rope + 2, "a line"))
        if floats:
            opts.append(Option("Float across on what you carry", "Agility", wade, floats + 2, "something that floats"))
        opts.append(Option("Walk round (6h)", None, around))
        return Encounter(f"The {river.name}", f"The {river.name} runs fast and deep across your way, and there is no bridge here.", opts)

    def robbers(self) -> Encounter:
        r = self.r("robbers")
        people = self.s.nearest_people(self.s.pos)

        def fight(d: int):
            if d <= 1:
                self.s.write("They are too many. They beat you and take what they want.")
                self.hurt(4 if d == 0 else 2, "Killed by robbers on the road.")
                self.lose_item("taken by the robbers")
            elif d == 2:
                self.s.write("Blows on both sides; they break off and vanish into the brush.")
                self.hurt(1, "Killed by robbers on the road.")
            else:
                self.s.write("You drive them off." if d == 3 else "You knock the leader down; the rest run, leaving their bundles.")
                if d == 4:
                    self.find("road", self.key("robbers"), "The robbers dropped their bundles.", 1)

        def talk(d: int):
            if d <= 1:
                self.s.write("They laugh at your words, and take their toll anyway.")
                self.lose_item("their toll for the road")
            elif d == 2:
                self.s.write("They let you pass for a share of your food.")
                self.s.state.food = max(0, self.s.state.food - 2)
            else:
                self.s.write("They let you pass." if d == 3 else "By the end they are telling you which roads are safe.")
                if d == 4:
                    self.find("traveller", self.key("robbers"), "They share news of the road.", 0)

        def run_(d: int):
            if d <= 1:
                self.s.write("They catch you in a few strides.")
                self.hurt(2, "Killed by robbers on the road.")
                self.lose_item("taken by the robbers")
            else:
                self.s.write("You run until the road is empty behind you.")
                self.wait(1)

        tongue = 3 if people is not None and self.s.knows_people(people) else 0
        who = f"{self.world.cultures[people].name} " if people is not None else ""
        return Encounter("Robbers", f"{r.choice(['Three', 'Four', 'Five'])} {who}men step out on the road ahead, "
                                    "blades out. One holds out an open hand.", [
            Option("Fight them", "Vigor", fight, self.has("blade"), "a blade" if self.has("blade") else ""),
            Option("Talk your way past", "Presence", talk, tongue, "you know their ways" if tongue else ""),
            Option("Run", "Agility", run_),
        ])

    def travellers(self) -> Encounter:
        people = self.s.nearest_people(self.s.pos)
        c = self.world.cultures[people] if people is not None else None
        who = f"{c.name} travellers in {c.dress}" if c else "travellers"

        def trade(d: int):
            if d == 0:
                self.s.write("You misread their manners; they walk on, offended.")
            elif d == 1:
                self.s.write("They have nothing they will part with.")
            else:
                self.s.write("They open their packs.")
                self.find("traveller", self.key("trade"), "They spread their goods by the road.", d - 3)

        def news(d: int):
            if d <= 1:
                self.s.write("They have no time for a stranger.")
            else:
                self.s.write("They talk for a while.")
                self.s.rumour(self.r("news"))

        return Encounter("Travellers", f"A group of {who} comes along the road.", [
            Option("Offer to trade", "Presence", trade),
            Option("Ask for news", "Intellect", news),
            Option("Walk on", None, lambda d: None),
        ])

    def trap(self) -> Encounter:
        def spot(d: int):
            if d <= 1:
                self.s.write("A noose snaps tight round your ankle and hoists you off the ground.")
                self.hurt(2 if d == 0 else 1, "Died hanging in a trap.")
                self.wait(3 if d == 0 else 2)
            else:
                self.s.write("You step over the snare." if d < 4 else "You spring the snare with a stick and take it with you.")
                if d == 4:
                    from . import pack

                    pack.add_item(self.s.state, self.s.write, items.make("snare", "common"))

        return Encounter("A trap", "The grass ahead lies too flat, and a sapling is bent where no wind bends it.", [
            Option("Look for the trigger", "Perception", spot),
            Option("Jump clear of it", "Agility", spot),
        ])

    def lost(self) -> Encounter:
        def find_way(d: int):
            st = self.s.state
            if d <= 1:
                x, y = self.s.pos
                r = self.r("lost")
                spots = [(x + dx, y + dy) for dx in range(-3, 4) for dy in range(-3, 4)
                         if self.world.inside(x + dx, y + dy) and self.world.walkable(x + dx, y + dy)]
                st.pos = list(r.choice(spots))
                self.wait(4 if d == 0 else 2)
                self.s.write("You walk in circles for hours and come out somewhere you do not know.")
            elif d == 2:
                self.wait(1)
                self.s.write("It takes you two hours to find your bearings.")
            else:
                self.s.write("You find the way again.")
                if d == 4:
                    self.find("wild", self.key("lost"), "On the way back you stumble on something.", 0)

        sky = "the stars" if clock.moment(self.s.state.turn).period in ("night", "dusk") else "the light"
        return Encounter("Lost", "The trees close in and every way looks the same. You are no longer sure where you are.", [
            Option(f"Read {sky}", "Intellect", find_way),
            Option("Find your own tracks", "Perception", find_way),
            Option("Climb high and look", "Agility", find_way),
        ])

    def weather(self) -> Encounter:
        w, pos = self.world, self.s.pos
        biome = w.biome_at(*pos)
        kind = "blizzard" if biome in ("tundra", "taiga", "mountain", "peak") else "heat" if biome in ("desert", "beach") \
            else "fog" if biome == "swamp" else "storm"
        text = {"blizzard": "The wind turns and snow comes in sideways. You cannot see your hands.",
                "heat": "The air shimmers; the ground is too hot to touch and there is no shade.",
                "fog": "A fog rises from the water, thick and sour. You cannot see two steps ahead.",
                "storm": "The sky goes black and a storm breaks over you."}[kind]

        def shelter(d: int):
            st = self.s.state
            if d <= 1:
                self.s.write("You find no shelter. It wears you down.")
                st.energy = max(0, st.energy - (3 if d == 0 else 2))
                self.hurt(2 if d == 0 else 0, f"Killed by the {kind}.")
                self.wait(2)
            elif d == 2:
                self.s.write("You wait it out, cold and miserable.")
                self.wait(3)
            else:
                self.s.write("You find good shelter and rest while it passes." if d == 3 else "You shelter in a hollow where someone sheltered before you.")
                st.energy = min(10, st.energy + 1)
                self.wait(2)
                if d == 4:
                    self.find(self.s.find_source(), self.key("shelter"), "Whoever sheltered here left something.", 0)

        def push(d: int):
            if d <= 1:
                self.s.write(f"The {kind} beats you back. You stagger on, spent.")
                self.s.state.energy = max(0, self.s.state.energy - 3)
                self.hurt(1, f"Killed by the {kind}.")
            else:
                self.s.write(f"You push on through the {kind}.")

        warm = 2 * (self.material("warm") >= 5) + self.has("bedroll")
        return Encounter(f"A {kind}", text, [
            Option("Find shelter", "Intellect", shelter, warm, "you can keep warm" if warm else ""),
            Option("Push on through it", "Vigor", push),
            Option("Sit tight and wait", "Attention", shelter),
        ])

    def sickness(self) -> Encounter:
        def endure(d: int):
            st = self.s.state
            if d <= 1:
                self.s.write("Fever takes you. You lie shaking for half a day.")
                self.hurt(3 if d == 0 else 2, "Died of a fever.")
                st.energy = max(0, st.energy - 2)
                self.wait(6 if d == 0 else 4)
            elif d == 2:
                self.s.write("Your stomach turns for two hours, then settles.")
                self.wait(1)
            else:
                self.s.write("You shake it off.")

        healing = self.has("salve") + 2 * (self.material("healing") >= 5)
        return Encounter("Sick", "The water you drank sits wrong. Your skin goes cold and your guts cramp.", [
            Option("Rest and let it pass", "Attention", endure),
            Option("Walk it off", "Vigor", endure),
            Option("Treat yourself", "Intellect", endure, healing, "something that heals" if healing else ""),
        ])

    def glint(self) -> Encounter:
        def search(d: int):
            if d <= 1:
                self.s.write("Whatever it was, you cannot find it again." + (" You cut your hand on a thorn looking." if d == 0 else ""))
                if d == 0:
                    self.hurt(1, "Bled out in the wild.")
            else:
                self.find(self.s.find_source(), self.key("glint"), "You turn it up from under the leaves.", d - 3)
            self.wait(1)

        return Encounter("Something off the path", "Something catches the light a little way off the path.", [
            Option("Search for it (2h)", "Perception", search),
            Option("Leave it", None, lambda d: None),
        ])


# --- the body gives out on the way -----------------------------------------------------
def starving(scene) -> Encounter:
    """Out of food on the road: gamble on what you carry, forage, or hunt."""
    from . import pack

    st = scene.state
    flora = {p.id: p for p in scene.flora}

    def name_of(p) -> str:
        return scene.codex.ref(p) if scene.codex is not None else p.short()

    def eat_unknown(item: dict):
        def resolve(d: int):
            plant = flora.get(item.get("plant", ""))
            st.inventory.remove(item)
            if plant is None or plant.edible:
                st.food = min(10, st.food + item["food"])
                scene.write(f"You eat the {item['name']}. It stays down. (+{item['food']} food)")
                if plant is not None:
                    pack.learn_plant(st, plant, safe=True, codex=scene.codex)
                return
            if d >= 3:
                scene.write(f"The first bite of {item['name']} numbs your tongue. You spit it out in time.")
            else:
                harm = plant.harm if d <= 1 else max(1, plant.harm // 2)
                st.hp -= harm
                st.food = min(10, st.food + 1)
                scene.write(f"The {item['name']} burn in your throat. You retch and shake. (-{harm} health)")
                if st.hp <= 0:
                    st.hp, st.over = 0, True
                    st.journal.append(f"Poisoned by {plant.look()} on the road.")
            pack.learn_plant(st, plant, safe=False, codex=scene.codex)
            return

        return resolve

    def forage(d: int):
        return _forage(scene, d)

    def hunt(d: int):
        st.turn += 3
        if d <= 1:
            scene.write("You chase shadows for hours and come back empty-handed.")
            st.energy = max(0, st.energy - 1)
            return
        gain = {2: 2, 3: 4, 4: 6}[d]
        st.food = min(10, st.food + gain)
        scene.write(f"You bring down something small and eat it half raw. (+{gain} food)")
        return

    unknown = [i for i in st.inventory if i["id"] == "food" and not i.get("safe")]
    opts = [Option(f"Taste the {i['name']}", "Perception", eat_unknown(i)) for i in unknown[:2]]
    opts.append(Option("Forage along the way (2h)", "Perception", forage))
    if any(True for _ in scene.herds_near(scene.pos, 4)):
        opts.append(Option("Hunt something (3h)", "Agility", hunt, items.bonus(st.inventory, "snare"),
                           "a snare" if items.bonus(st.inventory, "snare") else ""))
    return Encounter("Starving", "Your stomach is a knot and your hands shake. You will not get much further without food.", opts)


def _forage(scene, d: int) -> None:
    """Two hours looking for food among what grows where you stand."""
    from . import pack

    st = scene.state

    def name_of(p) -> str:
        return scene.codex.ref(p) if scene.codex is not None else p.short()

    st.turn += 2
    plants = [p for p in scene.described_plants() if f"poison:{p.id}" not in st.knowledge]
    good = [p for p in plants if p.edible]
    if d <= 1 or not plants:
        scene.write("You find nothing you dare to eat here." if d == 1 or not plants else "You find nothing, and the search leaves you weaker.")
        if d == 0:
            st.energy = max(0, st.energy - 1)
        return
    if d == 2 or not good:
        p = plants[0]
        scene.write(f"You gather some {name_of(p)}. You cannot tell if they are safe.")
        pack.add_item(st, scene.write, pack.food_from_plant(p, st, scene.codex))
        return
    if good:
        p = good[0]
        st.food = min(10, st.food + p.food + (2 if d == 4 else 0))
        scene.write(f"You find {name_of(p)} and watch a small creature eat them first. Safe. You eat your fill.")
        pack.learn_plant(st, p, safe=True, codex=scene.codex)
    else:
        scene.write("Everything here looks wrong to eat, and you know better than to try.")
    return


def exhausted(scene) -> Encounter:
    """Out of strength on the road: rest where you are, look for a better place, or force yourself on."""
    st = scene.state

    def rest(d: int):
        st.turn += 8
        scene._slept = 8
        scene._sleep_outdoors(8)

    def shelter(d: int):
        if d <= 1:
            st.turn += 2
            scene.write("You find no shelter, only wasted strength. You drop where you stand.")
            if d == 0:
                st.hp -= 1
            return rest(d)
        st.turn += 8
        scene._slept = 8
        gain = 5 if d == 2 else 7
        st.energy = min(10, st.energy + gain + items.bonus(st.inventory, "bedroll"))
        if scene.life:
            st.hp = min(scene.character.hp_max, st.hp + 3)
        scene.write("You find an overhang out of the wind and sleep deeply." if d < 4
                    else "You find a dry hollow, and someone's old cache in the back of it.")
        if d == 4:
            scene.queue_find(scene.find_source(), f"cache:{st.turn}", "An old traveller's cache.", 0)
        return None

    def tonic(d: int):
        it = next(i for i in st.inventory if i["id"] == "tonic")
        st.energy = min(10, st.energy + items.amount("tonic", it["rarity"]))
        it["uses"] -= 1
        if it["uses"] <= 0:
            st.inventory.remove(it)
        scene.write("You drink the tonic. It tastes of rust, but you can stand again.")

    def forage_then_rest(d: int):
        _forage(scene, d)
        return rest(d)

    opts = [Option("Lie down and sleep here (8h)", None, rest),
            Option("Look for a sheltered place to sleep", "Perception", shelter),
            Option("Look for food, then sleep here (10h)", "Perception", forage_then_rest)]
    if any(i["id"] == "tonic" for i in st.inventory):
        opts.append(Option("Drink a tonic", None, tonic))
    return Encounter("Exhausted", "Your legs shake and the ground keeps tilting. You cannot walk another step like this.", opts)


# --- encounters at places ---------------------------------------------------------------
def village_greeting(scene, lm) -> Encounter:
    people = lm.peoples[0] if lm.peoples else lm.culture
    c = scene.world.cultures[people] if people is not None and scene.world.cultures else None
    who = f"{c.name} in {c.dress}" if c else "People"
    key = f"village:{lm.pos}"

    def greet(d: int):
        st = scene.state
        if d == 0:
            scene.write("Your words come out as an insult. They close their doors on you.")
            st.claimed.append(key)
            return
        if d == 1:
            scene.write("They are polite, but no more.")
        elif d == 2:
            scene.write(f"They make you welcome in {lm.name}.")
        else:
            scene.write(f"They make you welcome in {lm.name}, and someone runs to fetch the elders.")
            st.hp = scene.character.hp_max
        scene._note(f"Reached the {lm.kind} {lm.name}.")
        if d == 4:
            scene.rumour(rng.stream(st.event_seed, "greet", lm.name))
        scene.queue_find("village", key, "They bring out gifts for the stranger.", min(d - 2, 1))
        return

    known = 4 if people is not None and scene.knows_people(people) else 0
    gift = bool([i for i in scene.state.inventory if i["id"] != "food"])
    opts = [Option("Greet them in their own words", "Intellect", greet, known, "you know their tongue" if known else ""),
            Option("Show open hands and wait", "Attention", greet)]
    if gift:
        def give(d: int):
            if d >= 2:
                goods = [i for i in scene.state.inventory if i["id"] != "food"]
                item = min(goods, key=lambda i: items.RARITIES.index(i["rarity"]) if "rarity" in i else 0)
                scene.state.inventory.remove(item)
                scene.write(f"You give them the {items.name(item)}.")
            return greet(min(4, d + 1) if d >= 2 else d)

        opts.append(Option("Offer a gift from your pack", "Presence", give))
    custom = f" Like all the {c.name}, they {c.customs[0]}." if c else ""
    return Encounter(lm.name, f"{who} come out to meet you at the edge of {lm.name}.{custom}", opts)


def stone_riddle(scene, lm) -> Encounter | None:
    """A word to answer, in one of the peoples' tongues: you may remember it, if you have been among them."""
    cultures = scene.world.cultures
    if not cultures:
        return None
    r = rng.stream(scene.state.event_seed, "riddle", lm.name)
    concept = r.choice(["water", "fire", "friend", "sun", "stone", "home", "death", "road"])
    people = r.randrange(len(cultures))
    c = cultures[people]
    right = c.language.word_for(concept)
    wrong = [o.language.word_for(concept) for o in cultures if o.index != people]
    wrong += [c.language.word_for(x) for x in ("river", "night", "child") if x != concept]
    words = [right] + [w for w in dict.fromkeys(wrong) if w != right][:2]
    r.shuffle(words)
    remember = scene.knows_people(people)

    def answer(word: str):
        def resolve(d: int):
            if word != right:
                scene.write(f"You say \"{word}\". Nothing happens, then a crack runs across the carving: it will not ask again.")
                return
            if d <= 1:
                scene.write(f"You say \"{word}\", but you stumble over it. The stone stays silent.")
                return
            scene.write(f"You say \"{word}\". The carving answers with a deep hum; a slab slides aside.")
            scene._note(f"The stone {lm.name} opened to the {c.name} word for {concept}, \"{word}\".")
            scene.queue_find("ruin", f"riddle:{lm.name}", "Behind the slab lies an old hollow.", d - 2)
            return

        return resolve

    opts = []
    for wd in words:
        hint = remember and wd == right
        opts.append(Option(f"Say \"{wd}\"", "Intellect", answer(wd), 4 if hint else 0, "you have heard it" if hint else ""))
    opts.append(Option("Leave the stone alone", None, lambda d: None, idle=True))
    return Encounter(f"The stone {lm.name}", f"Under the carving, in the {c.name} script, a single word is asked for: "
                                             f"their word for \"{concept}\".", opts)


# --- SOLVE on arrival: every place you walk to asks something of you -----------------------
ALT = {"Vigor": "Agility", "Agility": "Vigor", "Perception": "Attention", "Attention": "Perception",
       "Intellect": "Perception", "Presence": "Intellect", "Luck": "Perception", "Stealth": "Agility"}
APPROACH = {"Vigor": "Force your way through it", "Agility": "Do it quick and light", "Perception": "Watch and pick your moment",
            "Intellect": "Think it through first", "Presence": "Talk your way through it", "Luck": "Trust your luck",
            "Attention": "Take it slowly, step by step", "Stealth": "Do it unseen"}
TIER_INTRO = {"small": "On your way", "big": "A big step", "critical": "A hard test"}


def saga_encounter(scene, node) -> Encounter:
    """An event of the saga, met where it happens: its own way, a harder other way, or leave it for now."""
    from . import saga as saga_mod

    play = scene.saga
    st = scene.state
    bonus, why = play.bonus(node, scene)
    base = bonus + DC - node.dc
    mal = node.malus

    def attempt(d: int):
        st.turn += scene.quest_hours
        for line in play.resolve(node.id, d, scene):
            scene.write(line)
            scene._note(line)
        scene._saga_check()

    def wait_night(d: int):
        for _ in range(48):
            if clock.moment(st.turn).period in ("night", "dusk"):
                break
            st.turn += 1
        scene.write("You wait for the dark.")
        return EncounterScene(st, scene.write, scene, saga_encounter(scene, node))

    lv = node.level
    title = f"Step {lv + 1} of {saga_mod.CYCLES * 3}: {node.text}"
    text = f"{TIER_INTRO[node.tier]}: {node.text[0].lower()}{node.text[1:]}"
    text += f", {node.purpose}." if node.purpose and node.id != play.saga.goal else "."
    if play.bonus(node, scene)[0] and any(k[0] == "have" for k in node.needs):
        text += " What you carry will help."
    if node.twist:
        text += f" But {node.twist_text[0].lower()}{node.twist_text[1:].rstrip('.')}."
    leave = Option("Leave it for now and go elsewhere", None, lambda d: None, idle=True)
    if not play.can_try(node, scene):
        return Encounter(title, text, [Option("Wait here for nightfall", None, wait_night), leave])
    alt = ALT.get(node.stat, "Luck")
    opts = [Option(f"{node.text} ({scene.quest_hours}h)", node.stat, attempt, base + 2 * mal.get(node.stat, 0), why),
            Option(f"{APPROACH[alt]} ({scene.quest_hours}h)", alt, attempt, base - 3 + 2 * mal.get(alt, 0),
                   ", ".join(x for x in (why, "the harder way") if x)),
            leave]
    return Encounter(title, text, opts)


def town_encounter(scene, lm) -> Encounter | None:
    """Back in a town you know: news, the streets, a bed."""
    folk = {"village": "villagers", "town": "townsfolk"}.get(lm.kind, "locals")
    opts = []
    if scene._talk_key() not in scene.state.claimed:
        opts.append(Option(f"Ask the {folk} for news ({ACT_HOURS}h)", None, lambda d: scene._talk()))
    if lm.peoples and scene._streets_key() not in scene.state.claimed:
        opts.append(Option(f"Walk the streets ({ACT_HOURS}h)", None, lambda d: scene._streets()))
    opts.append(Option("Take a bed at the inn until morning", None, lambda d: scene._inn()))
    opts.append(Option("Just pass through", None, lambda d: None, idle=True))
    return Encounter(lm.name, f"You are in {lm.name} again.", opts)


def ruin_encounter(scene, lm) -> Encounter | None:
    key = f"searched:{lm.pos}:{clock.moment(scene.state.turn).day}"
    if f"ruin:{lm.pos}" in scene.state.claimed or key in scene.state.claimed:
        return None
    what = "the ruin" if lm.kind == "ruin" else "the stone"
    label = "Search the rubble" if lm.kind == "ruin" else "Study the carvings"

    def look(d: int):
        scene.state.claimed.append(key)
        return scene._inspect()

    return Encounter(lm.name, f"You stand at {what} of {lm.name}.",
                     [Option(f"{label} ({ACT_HOURS}h)", None, look),
                      Option("Leave it be", None, lambda d: None, idle=True)])


def wild_encounter(scene) -> Encounter | None:
    """Open land: what you can do with what you were just told is here. Once a day for each place."""
    st = scene.state
    day = clock.moment(st.turn).day
    key = f"find:{scene.pos[0]},{scene.pos[1]}:{day}"
    if key in st.claimed:
        key = f"find:{scene.pos[0]},{scene.pos[1]}:{st.turn}"
    plants = scene.described_plants()
    river = scene.pos in scene.world.river_at
    names = [scene.codex.ref(p) if scene.codex is not None else p.short() for p in plants]
    source = scene.find_source()

    def search(d: int):
        st.turn += ACT_HOURS
        if d == 0:
            st.hp -= 1
            scene.write("You cut your hands on something sharp and find nothing worth keeping. (-1 health)")
            st.claimed.append(key)
            return
        where = " and ".join(names) if names else "the ground"
        scene.queue_find(source, key, f"You go through the {where}" + (" and the shallows" if river else "") + ".", d - 2)

    opts = []
    if plants or river:
        what = names[0] if names else "the river"
        opts.append(Option(f"Gather from the {what} ({ACT_HOURS}h)" if plants else f"Fish the shallows ({ACT_HOURS}h)",
                           "Perception", search))
    # only an animal the description told you of, by the name it gave
    told = [f for f in scene.current() if f.kind == "creature" and (f.detailed or f.data["known"])]
    beasts = [c for f in told for c in st.creatures if c["id"] == f.data["creature"] and c["species"] in scene.species]
    if beasts:
        c = beasts[0]
        sp = scene.species[c["species"]]
        name = next(f.data["short"] for f in told if f.data["creature"] == c["id"])

        def hunt(d: int):
            st.turn += ACT_HOURS
            if d <= 1:
                scene.write(f"The {name} is gone before you get close." if d else f"The {name} turns on you. (-2 health)")
                if d == 0:
                    st.hp -= 2
                st.claimed.append(key)
                return
            scene._find_meat = (sp.short(), SIZES[sp.size]["hp"] // 2 + 1)
            scene._find_beast = sp
            scene.queue_find(f"{sp.size}_creature", key, f"You bring down the {name}.", d - 2)

        snare = items.bonus(st.inventory, "snare")
        opts.append(Option(f"Hunt the {name} ({ACT_HOURS}h)", "Agility", hunt, snare, "a snare" if snare else ""))
    if not plants and not river:
        opts.insert(0, Option(f"Look the place over ({ACT_HOURS}h)", "Perception", search))
    hungry = " Your stomach reminds you that food is never far from your mind." if st.food <= 6 else ""
    return Encounter(scene.place_title(), f"You take stock of the place.{hungry}", opts)


def place_encounter(scene) -> Encounter | None:
    """SOLVE: the event of the place you reached, if it has one."""
    lm = scene.world.landmarks.get(scene.pos)
    if scene.saga is not None and not scene.state.over:
        here = scene.saga.here(scene.pos)
        if here:
            return saga_encounter(scene, here[0])
    if lm is not None:
        if lm.kind in ("village", "town"):
            if f"village:{lm.pos}" not in scene.state.claimed and scene.state.reputation <= 0:
                return village_greeting(scene, lm)
            return town_encounter(scene, lm)
        if lm.kind == "stone" and f"riddle-asked:{lm.name}" not in scene.state.claimed:
            scene.state.claimed.append(f"riddle-asked:{lm.name}")
            enc = stone_riddle(scene, lm)
            if enc is not None:
                return enc
        if lm.kind in ("ruin", "stone"):
            enc = ruin_encounter(scene, lm)
            if enc is not None:
                return enc
        if lm.kind == "signpost":
            scene._inspect()
    return wild_encounter(scene)


def landing(scene) -> Encounter:
    """The first SOLVE: bringing the lander down. Its stores are the first LOOT."""
    st = scene.state
    planet = scene.world.planet

    def down(d: int):
        if d == 0:
            st.hp -= 3
            scene.write("The lander hits hard and skids. You crawl out bruised; half the stores are crushed. (-3 health)")
        elif d == 1:
            st.hp -= 1
            scene.write("A rough landing: the hull groans, a crate splits open. (-1 health)")
        elif d == 2:
            scene.write("The lander settles with a lurch. Nothing broken.")
        else:
            scene.write("You bring it down soft as a leaf." if d == 3 else "A perfect landing, and the hold opens without a scratch.")

    air = f" through the {planet.air_word()} air" if planet is not None and hasattr(planet, "air_word") else ""
    sky = f" under a {planet.sky} sky" if planet is not None else ""
    return Encounter("Landing", f"The lander shakes{air}{sky}. The ground comes up fast. How do you bring it down?",
                     [Option("Pick a clear patch and aim for it", "Perception", down),
                      Option("Fly it down by hand", "Agility", down),
                      Option("Leave it to the autopilot", None, down)],
                     source="traveller", loot="You go through the lander's stores before you set out.")
