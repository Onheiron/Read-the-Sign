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

from . import (
    biology,
    clock,
    deeds,
    ecology,
    eras,
    fluids,
    forward,
    inquiry,
    items,
    marks,
    moods,
    people,
    perils,
    prep,
    rng,
    signs,
    spoils,
    strange,
    survival,
    timing,
    transport,
    troubles,
    twists,
    works,
)
from .codex import plant_ref
from .fauna import SIZES, Species
from .flora import growing
from .game import Action, Scene, Write
from .sim import history as sim_history
from .sim import play as sim_play
from .state import RunState
from .world import World

DEGREES = ["epic failure", "failure", "neutral", "success", "epic success"]
DC = 16
HOMES = {"small": 6, "medium": 4, "large": 2}
ROAD_HOURS = 1.2  # hours per tile: twice the old pace, so a trip eats food and daylight
TILE_HOURS = {"mountain": 6.0, "peak": 8.0, "swamp": 4.0, "jungle": 4.0, "forest": 2.8, "taiga": 2.8, "hills": 2.6, "desert": 3.0,
              "glacier": 5.0, "badlands": 3.6, "mangrove": 4.5, "savanna": 2.2}
OPEN_HOURS = 2.0
ACT_HOURS = 3  # talking, searching, reading a stone
WOODS = ("forest", "jungle", "taiga", "swamp", "mangrove")


plural = marks.plural


# --- animals on the map -------------------------------------------------------
@dataclass
class Herd:
    id: str
    species: str
    home: tuple[int, int]
    count: int
    away: tuple[int, int] | None = None  # its other grounds (ecology.py), where it spends `season`
    season: str = ""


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
        gone = ecology.away_season(world, s)
        for i, h in enumerate(homes):
            n = {"small": r.randint(3, 8), "medium": r.randint(1, 4), "large": 1}[s.size]
            hid = f"{s.id}-{i}"
            out.append(Herd(hid, s.id, h, n, ecology.away_home(world, s, hid, h) if gone else None, gone))
    if world.changes:  # what earlier landings did to the beasts here (changes.py)
        from . import changes

        out = changes.herds(world, species, out)
    return out


def awake(s: Species, period: str) -> bool:
    night = period in ("night", "dusk")
    return s.active == "any" or (s.active == "night") == night


def herd_ground(herd: Herd, season: str = "") -> tuple[int, int]:
    """Where a herd lives this season: its home, or its other grounds in the season it goes there."""
    return herd.away if herd.away is not None and season and season == herd.season else herd.home


def herd_pos(world: World, herd: Herd, turn: int, season: str = "") -> tuple[int, int]:
    """Where a herd roams at this hour: near its ground of the season, moving every few hours."""
    r = rng.stream(world.seed, "roam", herd.id, str(turn // 4))
    home = herd_ground(herd, season)
    x, y = home
    for _ in range(3):
        nx, ny = x + r.randint(-1, 1), y + r.randint(-1, 1)
        if world.inside(nx, ny) and world.walkable(nx, ny) and math.dist((nx, ny), home) <= 2.5:
            x, y = nx, ny
    return (x, y)


# --- the way --------------------------------------------------------------------
def tile_hours(world: World, t: tuple[int, int]) -> float:
    return ROAD_HOURS if t in world.roads else TILE_HOURS.get(world.biome_at(*t), OPEN_HOURS)


KNOWN, SEEN, UNKNOWN = 0.7, 0.9, 1.25  # a way you have walked, ground you have seen, ground you only guess at


def route(world: World, start: tuple[int, int], goal: tuple[int, int], factor=None, water=None) -> list[tuple[int, int]]:
    """The quickest walk as you know the land (roads fast, mountains slow, known ways faster), without the start tile.
    `water` (M29, fluids.py): the hours a tile of the liquid costs you, or None where you cannot go on it."""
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
            wc = water(n) if water is not None else None
            if wc is not None:  # over the liquid, in your hull
                nc = c + wc * math.dist(cur, n)
            elif not world.walkable(*n):
                continue
            else:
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
    if margin <= -9:  # M35: was -7; a body bad at something still risks the worst, an average one seldom
        return 0
    if margin <= -2:
        return 1
    if margin <= 2:
        return 2
    if margin <= 7:
        return 3
    return 4


BODY = ("health", "food", "energy", "attention")  # what a SOLVE can change, told as badges (marks.change)


def _body_now(st) -> dict[str, int]:
    return {"health": st.hp, "food": st.food, "energy": st.energy, "attention": st.attention}


def tell_changes(scene) -> None:
    """Tell, as one line of badges, what has changed in your body since the SOLVE began (`scene._ledger`), and start
    counting again from here. Outside a SOLVE there is no ledger and nothing is told."""
    before = getattr(scene, "_ledger", None)
    if before is None:
        return
    now = _body_now(scene.state)
    told = [marks.change(k, now[k] - before[k]) for k in BODY if now[k] != before[k]]
    if told:
        scene.write(" ".join(told))
    scene._ledger = now


def wound(scene, n: int, cause: str) -> int:
    """Lose health, told as a badge (in a SOLVE with everything else it changed so far); at zero the run is over."""
    st = scene.state
    was = st.hp
    n, spared = forward.spare(scene, n)  # M40: a body still whole is not killed by one blow
    st.hp = max(0, st.hp - n)
    for line in sim_play.share_wound(scene, n, cause):  # M44: who walks with you is in it too
        scene.write(line)
    if spared:
        scene.write(spared)
    if getattr(scene, "_ledger", None) is None:
        if was - st.hp:
            scene.write(marks.change("health", st.hp - was))
    elif st.hp <= 0:  # in a SOLVE the badges come after what happened, but before you fall
        tell_changes(scene)
    world = getattr(scene, "world", None)
    if world is not None and 0 < st.hp and n >= max(3, scene.character.hp_max // 3):  # a heavy wound, told the site's way
        said = moods.hurt(scene, rng.stream(scene.state.event_seed, "hurt", str(st.turn)))
        if said:
            scene.write(said)
        from . import needs

        torn = needs.tear(st, rng.stream(scene.state.event_seed, "tear", str(st.turn)))  # M32: the suit may tear
        if torn:
            scene.write(torn)
    if world is not None and 0 < st.hp:
        for line in twists.shared_wound(scene, n):  # M23: the one you guard may be caught in it too
            scene.write(line)
    if st.hp <= 0 and not st.over:
        st.over = True
        scene.write(moods.death(scene) if world is not None else "It is too much. You fall and do not get up.")
        st.journal.append(cause)
    return n


def turned_on(scene, creature: dict, sp, text: str):
    """A hunt gone badly wrong: the quarry turns on you, and you fight it (life.CombatScene, it strikes first). The fight
    decides, and you can still drive it off or run (Carlo, 2026-12-18: no hunt kills you in one line)."""
    from .life import CombatScene

    st = scene.state
    creature = dict(creature, hp=creature.get("hp", SIZES[sp.size]["hp"]), pos=list(creature.get("pos") or scene.pos))
    st.creatures = [k for k in st.creatures if k["id"] != creature["id"]] + [creature]
    scene.write(text)
    return CombatScene(st, scene.write, creature, sp, scene, ambush=True)


def epic(scene, heavy: bool = True) -> int:
    """What an epic failure costs. Heavy (a crash, a river, a night out among hunters): half your health or more, so it
    kills you if you were already hurt. Light (picking, foraging, building): a fifth or more."""
    hp = scene.character.hp_max
    r = rng.stream(scene.state.event_seed, "epic", str(scene.state.turn), str(scene.state.hp))
    if heavy:
        return hp // 2 + r.randint(0, hp // 3)
    # M35: a light mishap (a bite while picking, a cut at work) hurts but does not kill a body that was standing;
    # one already at the end of its strength can still go down
    cost = hp // 5 + r.randint(1, hp // 5)
    return min(cost, scene.state.hp - 1) if scene.state.hp > hp // 4 else cost


def chance_of_success(stat: int, bonus: int) -> float:
    """The chance of getting through (degree 2 or better, margin >= -1) on d20 + 2*stat + bonus - DC: what every SOLVE
    and quest step counts as not failing (M35: the odds used to count only a clear success, and read worse than they were)."""
    need = DC - 1 - 2 * stat - bonus
    return min(1.0, max(0.0, (21 - need) / 20))


def odds(stat: int, bonus: int) -> str:
    c = chance_of_success(stat, bonus)
    return "sure" if c >= (1.0 if prep.on() else 0.9) else "good odds" if c >= 0.6 else "even odds" if c >= 0.35 else "poor odds"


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
    kind: str = ""  # what sort of trouble it is, for titles: beast, river, people, weather, sick, food, sleep, wild, ...
    people: int | None = None  # whose people it is about, if anyone's
    yields: bool = False  # M38: it gives what it gives itself (a plant gathered, a beast brought down): no find after it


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

    def titled(self, o: Option) -> tuple[int, str]:
        """What the avatar's titles add here."""
        from . import titles

        held = [titles.Title.from_dict(t) for t in self.state.titles]
        n, why = titles.bonus(held, o.stat, self.enc.kind, self.state.build_seed, self.enc.people) if held else (0, "")
        m, how = deeds.people_bonus(self.state, self.enc.people)  # what this people thinks of you (deeds.py)
        f, by = sim_play.follower_bonus(self.state, self.enc.kind, o.stat)  # M44: who walks with you
        return n + m + f, ", ".join(w for w in (why, how, by) if w)

    def actions(self) -> list[Action]:
        stats = self.back.character.stats
        out = []
        for o in self.enc.options:
            if o.stat is None:
                out.append(Action(o.label, self._pick(o)))
            else:
                extra, title = self.titled(o)
                frail = forward.on() and forward.frail(self.state, self.back.character.hp_max)  # M40: said before, not after
                helped = ", ".join(w for w in ("⚠ a bad failure could kill you" if frail else "", o.why, title) if w)
                helped = f", {helped}" if helped else ""
                sure = f" ({prep.need(stats[o.stat], o.bonus + extra)}+ on the d20)" if prep.on() else ""  # M37: the exact number
                out.append(Action(f"{o.label} [{o.stat}{helped}, {odds(stats[o.stat], o.bonus + extra)}]{sure}", self._pick(o)))
        return out

    def _pick(self, o: Option):
        def run() -> Scene | None:
            before = self.state.turn
            finds_before = len(self.state.pending_finds)
            self.back._slept = 0
            self._degree = 2
            self.back._ledger = _body_now(self.state)  # what the outcome changes is told as badges after it
            try:
                nxt = self._resolve(o)
                tell_changes(self.back)
            finally:
                self.back._ledger = None
            if self.state.hp <= 0 and not self.state.over:
                wound(self.back, 0, f"Died: {marks.lower(self.enc.title)}.")
            if self._degree == 0 and o.stat is not None and not self.state.over:
                deeds.did(self.state, "epic_survived")
            if (len(self.state.pending_finds) == finds_before and not self.state.over
                    and nxt is None and hasattr(self.back, "queue_find") and not (o.idle and prep.on())  # M37: walking away wins nothing
                    and spoils.after_solve(self.enc, o, self._degree)):  # M38: only what you did there gives
                # every SOLVE ends in a LOOT: richer for a good outcome, poorer for a bad one or for walking away
                d = 1 if o.idle else self._degree
                source = self.enc.source or self.back.find_source()
                if spoils.on() and not self.enc.source and self.enc.kind == "people":  # M38: people give what people have
                    lm = self.back.world.landmarks.get(tuple(self.back.pos))
                    source = "village" if lm is not None and lm.kind in ("village", "town") else "traveller"
                intro = self.enc.loot or LOOT_INTRO.get(source, "You look over what the place offers.")
                self.back.queue_find(source, f"solve:{self.state.turn}:{self.enc.title}:{o.label}", intro, d - 2,
                                     d if spoils.on() else None)
            body = getattr(self.back, "_body", None)
            if body is not None and getattr(self.back, "survive", False) and not self.state.over:
                waited, self.back._waited = getattr(self.back, "_waited", 0), 0  # M26: hours waited were counted as they went
                nxt = body(max(0, self.state.turn - before - waited)) or nxt  # hours spent solving cost food and energy too
            return nxt if nxt is not None else self.back.resume()

        return run

    def _resolve(self, o: Option) -> Scene | None:
        if o.stat is None:
            return o.resolve(2)
        r = rng.stream(self.state.event_seed, "solve", self.enc.title, o.label, str(self.state.turn))
        roll = r.randint(1, 20)
        d = degree(roll + 2 * self.back.character.stats[o.stat] + o.bonus + self.titled(o)[0] - DC)
        self._degree = d
        self.write(marks.block("roll", f"{o.stat} roll {roll}: {DEGREES[d]}", d))
        return o.resolve(d)


# --- events on the way ---------------------------------------------------------------
# How you go (Carlo, 2026-12-17): name, time factor, what it means
PACES = {
    "rush": ("Rush", 0.7, "faster, but you tire sooner, notice nothing on the way, and may get lost or hurt"),
    "walk": ("Walk", 1.0, "as you always do"),
    "stroll": ("Stroll", 1.3, "slower; you pick food as you go, eat to stay fed, and rest whenever you can"),
    "forage": ("Forage", 1.4, "slower; you take one of every plant you pass and eat what you can spare; thorns and sap"),
    "hunt": ("Hunt", 1.0, "you go after every creature you see: it takes hours, and it can hurt you"),
    "crawl": ("Crawl", 1.8, "much slower, but little ever finds you"),
}
PACES.update(transport.PACES)  # M21: riding, driving, and the fares (transport.py)
PACES.update(fluids.PACES)  # M29: sailing, flying (fluids.py)
# Which events each pace draws more (or less) of
PACE_EVENTS = {
    "rush": {"lost": 3.0, "stumble": 4.0},
    "forage": {"stumble": 3.0, "sap": 1.0, "sickness": 2.0},
    "hunt": {"stumble": 3.0},
    "crawl": {"*": 0.25},
}
PACE_EVENTS.update(transport.PACE_EVENTS)
PACE_EVENTS.update(fluids.PACE_EVENTS)


class Events:
    """Rolls and builds the events of a walk, for one WorldScene."""

    def __init__(self, scene) -> None:
        self.s = scene

    @property
    def world(self) -> World:
        return self.s.world

    def r(self, *names: str) -> random.Random:
        return rng.stream(self.s.state.event_seed, "event", str(self.s.state.turn), *names)

    def roll(self, tile: tuple[int, int], prev: tuple[int, int], step: int, met: set[str], pace: str = "walk") -> Encounter | None:
        """One hour on the way: maybe an event that needs solving. How you go draws some events and keeps others off."""
        w, st, c = self.world, self.s.state, self.s.character
        weight = PACE_EVENTS.get(pace, {})
        quiet = weight.get("*", 1.0)
        if st.turn < 12:  # the first hours after landing are quiet
            return None
        r = self.r(f"{tile}", str(step))
        if pace == "fly" or not w.walkable(*tile):  # M29: out on the liquid or up in the air, its own dangers
            day = clock.moment(st.turn).day
            for kind, p in fluids.table(self.s, tile, pace):
                once = f"event:{kind}:{day}"
                if kind not in met and once not in st.claimed and r.random() < p * quiet:
                    met.add(kind)
                    st.claimed.append(once)
                    enc = fluids.event(self, kind)
                    enc.kind = fluids.EVENTS[kind]
                    return enc
            return None
        period = clock.moment(st.turn).period
        night = period in ("night", "dusk")
        road = tile in w.roads
        biome = w.biome_at(*tile)
        # a hunter awake near the way, or a wary beast guarding its young in its breeding season (ecology.py)
        eco, season = getattr(self.s, "eco", None), self.s.season() if hasattr(self.s, "season") else ""
        warned = 0.6 if companion_size(self.s) == "small" else 1.0  # a small beast at your heels hears them first
        for herd, sp, pos in self.s.herds_near(tile, 2):
            guarding = (eco is not None and sp.temperament == "wary" and eco.breeding(sp.id, season)
                        and math.dist(tile, herd_ground(herd, season)) <= 2)
            sense = biology.notice(w, sp, night, pace, eco)  # M30: heat-sight finds you by night, the eyeless hear you
            if (sp.temperament == "aggressive" or guarding) and herd.id not in met \
                    and r.random() < (0.45 - 0.05 * c.mod("Stealth")) * quiet * warned * sense:
                met.add(herd.id)
                enc = self.beast(herd, sp, pos)
                enc.kind = "beast"
                return enc
        if tile in w.river_at and prev not in w.river_at and not road and "ford" not in met and r.random() < 0.6 * max(quiet, 0.5):
            met.add("ford")
            enc = self.ford(w.river_at[tile])
            enc.kind = "river"
            return enc
        towns = [lm for lm in w.landmarks.values() if lm.kind in ("village", "town", "ruin")]
        near_town = any(math.dist(tile, lm.pos) <= 3 for lm in towns)
        table = [
            ("robbers", signs.robbers(self.s, tile, (0.01 + 0.02 * night) if road else 0.0)),  # M39: they keep to watched stretches
            ("travellers", 0.025 if road and not night else 0.0),
            ("trap", 0.03 if near_town and not road else 0.0),
            ("lost", max(0.0, 0.05 - 0.012 * c.mod("Perception")) * self.s.lost_factor(tile) if biome in WOODS and not road else 0.0),
            ("weather", 0.012),
            ("sickness", 0.03 if (tile in w.river_at or biome in ("swamp", "mangrove")) else 0.004),
            ("glint", 0.02 if not road else 0.0),
            ("stumble", 0.006 if not road else 0.002),
            ("sap", 0.03 if not road and growing(w, self.s.flora, tile) else 0.0),
            ("stranger", (0.03 if road else 0.01) if not night and w.cultures else 0.0),  # deeds.py
            ("thief", 0.03 if road and near_town and st.inventory else 0.0),
        ]
        if pace == "rush" and biome not in WOODS and not road:  # rushing, you can lose your way anywhere
            table[3] = ("lost", 0.015 * self.s.lost_factor(tile))
        if companion_size(self.s) == "medium":  # it knows its land, and you follow it
            table[3] = ("lost", table[3][1] * 0.5)
        table[3] = ("lost", table[3][1] * (1 - items.bonus(st.inventory, "compass") / 100))  # a needle that points north
        table += [(k, moods.chance(self.s, k, road, night)) for k in moods.EVENTS]  # M18: what this site's mood brings
        table += [(k, eras.chance(self.s, k, road, night)) for k in eras.EVENTS]  # M20: what the roads of their age bring
        table += [(k, transport.chance(self.s, k, pace) / max(quiet, 0.01)) for k in transport.EVENTS]  # M21: your mount, your vehicle
        mw = moods.WEIGHT.get(moods.name(w), {})
        table = [(k, p * weight.get(k, 0.0 if k == "sap" else 1.0) * quiet * mw.get(k, 1.0)) for k, p in table]
        day = clock.moment(st.turn).day
        for kind, p in table:
            once = f"event:{kind}:{day}"
            if kind not in met and once not in st.claimed and r.random() < p:
                met.add(kind)
                st.claimed.append(once)
                enc = getattr(self, kind)()
                if enc is None:
                    continue
                if kind == "robbers":  # M39: now you know they watch this stretch
                    signs.ambushed(self.s, tile)
                enc.kind = {"robbers": "people", "travellers": "people", "trap": "wild", "lost": "wild", "weather": "weather",
                            "sickness": "sick", "glint": "wild", "stumble": "wild", "sap": "sick", "stranger": "people",
                            "thief": "people", **moods.EVENTS, **eras.EVENTS, **transport.EVENTS}[kind]
                return enc
        return None

    # helpers -----------------------------------------------------------------------
    def hurt(self, n: int, cause: str) -> None:
        wound(self.s, n, cause)

    def lose_item(self, what: str) -> None:
        st = self.s.state
        from . import economy

        if economy.purse(st):  # M22: what they want first is your money
            n = economy.take_half(st)
            self.s.write(f"You lose {n} of your coins and tokens: {what}.")
            return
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
                if hasattr(self.s, "_found_den"):
                    self.s._found_den(herd, herd.home)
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
        d = self.world.bearing(self.s.pos, tuple(pos))
        where = f"to the {d}" if d else "right in front of you"
        eco = getattr(self.s, "eco", None)
        why = ("It is their breeding season, and it is guarding its young." if eco is not None and eco.breeding(sp.id, self.s.season())
               else "It is hungry and it is not afraid.")
        return Encounter(f"A {name}", f"A {sp.size} {name} with {sp.coat} stands {where}, "
                                      f"and it has seen something move. {why}", [
            Option("Fight it", None, lambda d: fight(False)),
            Option("Slip away through cover", "Stealth", slip),
            Option("Stand tall and make noise", "Courage", scare, loud, "something loud" if loud else ""),
        ])

    def ford(self, river) -> Encounter:
        def wade(d: int):
            if d <= 1:
                self.s.write(f"The {river.name} drags you under and rolls you along the stones." if d == 0
                             else f"The {river.name} takes your legs. You come out far downstream, bruised.")
                self.hurt(epic(self.s) if d == 0 else 2, f"Drowned in the {river.name}.")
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
        opts = [Option("Wade across", "Endurance", wade),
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
                self.hurt(epic(self.s) if d == 0 else 3, "Killed by robbers on the road.")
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
                self.s.write("They laugh at your words, and take their toll anyway." if d else
                             "Something you say makes the leader's face go still. They beat you and leave you in the ditch.")
                self.lose_item("their toll for the road")
                if d == 0:
                    self.hurt(epic(self.s), "Beaten to death by robbers on the road.")
            elif d == 2:
                self.s.write("They let you pass for a share of your food.")
                self.s.state.food = max(0, self.s.state.food - 2)
            else:
                self.s.write("They let you pass." if d == 3 else "By the end they are telling you which roads are safe.")
                if d == 4:
                    self.find("traveller", self.key("robbers"), "They share news of the road.", 0)

        def run_(d: int):
            if d <= 1:
                self.s.write("They catch you in a few strides." if d else "They catch you, and they are angry now.")
                self.hurt(epic(self.s) if d == 0 else 2, "Killed by robbers on the road.")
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
                self.s.write("You misread their manners and they take you for a thief. A blade flashes before they walk on.")
                self.hurt(3, "Killed by travellers on the road.")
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
                for line in signs.tell_roads(self.s, self.s.pos, 1) if signs.on() else []:  # M39: they know the roads
                    self.s.write(line)

        return Encounter("Travellers", f"A group of {who} comes along the road.", [
            Option("Offer to trade", "Empathy", trade),
            Option("Ask for news", "Tongues", news),
            Option("Walk on", None, lambda d: None),
        ])

    def trap(self) -> Encounter:
        def spot(d: int):
            if d <= 1:
                self.s.write("A noose snaps tight round your ankle and hoists you off the ground." if d else
                             "Stakes spring up out of the grass. One goes through your leg.")
                self.hurt(epic(self.s) if d == 0 else 2, "Died in a trap.")
                self.wait(3 if d == 0 else 2)
            else:
                self.s.write("You step over the snare." if d < 4 else "You spring the snare with a stick and take it with you.")
                if d == 4:
                    from . import pack

                    pack.add_item(self.s.state, self.s.write, items.make("snare", "common"))

        return Encounter("A trap", "The grass ahead lies too flat, and a sapling is bent where no wind bends it.", [
            Option("Look for the trigger", "Instinct", spot),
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
                st.unsure = max(st.unsure, 3)  # mind.py: you do not know where you came out
                self.wait(4 if d == 0 else 2)
                self.s.write("You walk in circles for hours and come out somewhere you do not know.")
                if d == 0:
                    self.s.write("On the way you fall down a gully in the half-dark.")
                    self.hurt(epic(self.s, heavy=False), "Lost in the woods, and never found.")
            elif d == 2:
                self.wait(1)
                self.s.write("It takes you two hours to find your bearings.")
            else:
                self.s.write("You find the way again.")
                st.unsure = 0
                if d == 4:
                    self.find("wild", self.key("lost"), "On the way back you stumble on something.", 0)

        sky = "the stars" if clock.moment(self.s.state.turn).period in ("night", "dusk") else "the light"
        return Encounter("Lost", "The trees close in and every way looks the same. You are no longer sure where you are.", [
            Option(f"Read {sky}", "Intellect", find_way),
            Option("Find your own tracks", "Memory", find_way),
            Option("Climb high and look", "Agility", find_way),
        ])

    def weather(self) -> Encounter:
        w, pos = self.world, self.s.pos
        biome = w.biome_at(*pos)
        kind = "blizzard" if biome in ("tundra", "taiga", "mountain", "peak", "glacier") else \
            "heat" if biome in ("desert", "beach", "badlands", "savanna") else "fog" if biome in ("swamp", "mangrove") else "storm"
        text = {"blizzard": "The wind turns and snow comes in sideways. You cannot see your hands.",
                "heat": "The air shimmers; the ground is too hot to touch and there is no shade.",
                "fog": "A fog rises from the water, thick and sour. You cannot see two steps ahead.",
                "storm": "The sky goes black and a storm breaks over you."}[kind]

        def shelter(d: int):
            st = self.s.state
            if d <= 1:
                self.s.write("You find no shelter. It wears you down.")
                st.energy = max(0, st.energy - (3 if d == 0 else 2))
                self.hurt(epic(self.s) if d == 0 else 1, f"Killed by the {kind}.")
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
                self.s.write(f"The {kind} beats you back. You stagger on, spent." if d else f"The {kind} knocks you flat, and keeps at you.")
                self.s.state.energy = max(0, self.s.state.energy - 3)
                self.hurt(epic(self.s) if d == 0 else 2, f"Killed by the {kind}.")
            else:
                self.s.write(f"You push on through the {kind}.")

        warm = 2 * (self.material("warm") >= 5) + self.has("bedroll") + self.has("firekit")
        return Encounter(f"A {kind}", text, [
            Option("Find shelter", "Instinct", shelter, warm, "you can keep warm" if warm else ""),
            Option("Push on through it", "Endurance", push),
            Option("Sit tight and wait", "Calm", shelter),
        ])

    def stranger(self) -> Encounter:
        return deeds.stranger(self)

    # M18: the events of a site's mood (moods.py)
    def thrown(self) -> Encounter:  # M21 (transport.py)
        return transport.thrown(self)

    def breakdown(self) -> Encounter:
        return transport.breakdown(self)

    def patrol(self) -> Encounter:  # M20 (eras.py)
        return eras.patrol(self)

    def wire(self) -> Encounter:
        return eras.wire(self)

    def blast(self) -> Encounter:
        return eras.blast(self)

    def train(self) -> Encounter:
        return eras.train(self)

    def watcher(self) -> Encounter:
        return moods.watcher(self)

    def carcass(self) -> Encounter:
        return moods.carcass(self)

    def engine(self) -> Encounter:
        return moods.engine(self)

    def drone(self) -> Encounter:
        return moods.drone(self)

    def press(self) -> Encounter:
        return moods.press(self)

    def thief(self) -> Encounter | None:
        return deeds.thief(self)

    def sickness(self) -> Encounter:
        def endure(d: int):
            st = self.s.state
            if d <= 1:
                deeds.fever(st, self.r("fever"))
                self.s.write("Fever takes you. You lie shaking for half a day, and it does not let go: it will stay with you for days.")
                self.hurt(epic(self.s) if d == 0 else 3, "Died of a fever.")
                st.energy = max(0, st.energy - 2)
                self.wait(6 if d == 0 else 4)
            elif d == 2:
                self.s.write("Your stomach turns for two hours, then settles.")
                self.wait(1)
            else:
                self.s.write("You shake it off.")

        healing = self.has("salve") + 2 * (self.material("healing") >= 5)
        return Encounter("Sick", "The water you drank sits wrong. Your skin goes cold and your guts cramp.", [
            Option("Rest and let it pass", "Calm", endure),
            Option("Walk it off", "Endurance", endure),
            Option("Treat yourself", "Craft", endure, healing, "something that heals" if healing else ""),
        ])

    def stumble(self) -> Encounter:
        def catch(d: int):
            if d <= 1:
                n = epic(self.s, heavy=False) if d == 0 else 2
                self.s.write("Your foot goes into a hole and something in your ankle gives." if d else
                             "You go down hard on the rocks, and lie there a long while before you can stand.")
                self.hurt(n, "Broke on the rocks by the way.")
                self.wait(1 if d else 3)
            else:
                self.s.write("You catch yourself in time." if d < 4 else "You roll with the fall and come up on your feet.")

        return Encounter("A bad step", "The ground gives way under your foot.", [
            Option("Throw yourself clear", "Agility", catch),
            Option("Grab for a hold", "Instinct", catch),
        ])

    def sap(self) -> Encounter:
        plants = growing(self.world, self.s.flora, tuple(self.s.pos))
        name = plant_ref(self.s.codex, plants[0]) if plants else "the leaves"

        def wash(d: int):
            if d <= 1:
                n = epic(self.s, heavy=False) if d == 0 else 3
                self.s.write(f"The sap of the {name} burns into your skin and the burning climbs your arm." if d else
                             f"The {name} were poison to the touch. Your throat swells and the world goes grey.")
                self.hurt(n, f"Poisoned by the {name}.")
                self.wait(2)
            else:
                self.s.write("You get it off before it bites deep." if d < 4 else "You know this burn: you scrub it out with mud.")

        return Encounter("Sap on your hands", f"Your hands sting where you picked the {name}. The skin is going white.", [
            Option("Wash it off at once", "Instinct", wash),
            Option("Treat it", "Craft", wash, self.has("salve"), "a salve" if self.has("salve") else ""),
            Option("Bear it", "Calm", wash),
        ])

    def glint(self) -> Encounter:
        def search(d: int):
            if d <= 1:
                self.s.write("Whatever it was, you cannot find it again." + (" You cut your hand on a thorn looking." if d == 0 else ""))
                if d == 0:
                    self.hurt(epic(self.s, heavy=False), "Bled out in the wild.")
            else:
                self.s.write("It was nothing but a wet stone catching the sun; but looking for it you turn up something else."
                             if d == 2 else "There it is, half buried under the leaves.")
                self.find(self.s.find_source(), self.key("glint"), "What you turned up.", d - 3)
            self.wait(1)

        return Encounter("Something off the path", "Something catches the light a little way off the path.", [
            Option("Search for it (2h)", "Perception", search),
            Option("Leave it", None, lambda d: None),
        ])


# --- the body gives out on the way -----------------------------------------------------
def starving(scene, early: bool = False) -> Encounter:
    """Out of food on the road: gamble on what you carry, forage, or hunt. `early` (M35): hungry with nothing you are
    sure of in your bag, the road stops you while you still have the strength to find out."""
    from . import pack

    st = scene.state
    flora = {p.id: p for p in scene.flora}

    def name_of(p) -> str:
        return plant_ref(scene.codex, p)

    def eat_unknown(item: dict):
        def resolve(d: int):
            plant = flora.get(item.get("plant", ""))
            st.inventory.remove(item)
            if plant is None or plant.edible:
                survival.eat(st, item["food"])
                scene.write(f"You eat the {items.name(item)}. It stays down.")
                if plant is not None:
                    pack.learn_plant(st, plant, safe=True, codex=scene.codex)
                return
            if d >= 3:
                scene.write(f"The first bite of {items.name(item)} numbs your tongue. You spit it out in time.")
            else:
                harm = plant.harm + epic(scene, heavy=False) if d == 0 else plant.harm if d == 1 else max(1, plant.harm // 2)
                survival.eat(st, 1)
                scene.write(f"The {items.name(item)} burn in your throat. You retch and shake.")
                wound(scene, harm, f"Poisoned by {plant.look()} on the road.")
            pack.learn_plant(st, plant, safe=False, codex=scene.codex)
            return

        return resolve

    def forage(d: int):
        return _forage(scene, d, desperate=True)

    def hunt(d: int):
        st.turn += 3
        if d <= 1:
            st.energy = max(0, st.energy - 1)
            if d:
                scene.write("You chase shadows for hours and come back empty-handed.")
                return None
            near = sorted(scene.herds_near(scene.pos, 4), key=lambda t: math.dist(t[2], scene.pos))
            if not near:
                scene.write("You chase shadows for hours and come back empty-handed.")
                return None
            h, sp, p = near[0]
            return turned_on(scene, {"id": h.id, "species": sp.id, "pos": list(p)}, sp,
                             "What you chase turns, and it is bigger than you thought.")
        gain = {2: 2, 3: 4, 4: 6}[d]
        survival.eat(st, gain)
        scene.write("You bring down something small and eat it half raw.")
        return

    def or_die(resolve):
        """M32: starving with nothing found, you do not drop dead there: you go on, and the hunger eats your health hour
        by hour (survival.drain) until you find food, a village or your lander's locker."""
        def run(d: int):
            began = st.turn
            fight = resolve(d)
            if fight is not None:
                return fight  # the quarry turned on you: the fight comes first, the hunger after
            if st.food <= 0 and not st.over:
                hours = max(1, st.hp) * (st.food_hours or survival.FOOD_HOURS) - (st.turn - began)  # M46: the hours it took count
                scene.write(f"You find nothing. You go on with nothing in you: at this rate the hunger will have you in about {hours}h."
                            if hours > 1 else "You find nothing, and you have nothing left to go on with.")
        return run

    left = max(1, st.hp) * (st.food_hours or survival.FOOD_HOURS) if st.food <= 0 else 99

    def short(h: int) -> str:
        """M46: what you would spend of the little time the hunger leaves you."""
        return f"; you have about {left}h left in you" if left <= 2 * h else ""

    unknown = [i for i in st.inventory if i["id"] == "food" and not i.get("safe")  # M46: never what you know is poison
               and f"poison:{i.get('plant')}" not in st.knowledge]
    unknown.sort(key=lambda i: f"tested:{i.get('plant')}" in st.claimed)  # what you have not tested yet comes first
    opts = [Option(f"Test the {items.name(i)} before you eat (1h{short(1)})", None, _step2(scene, test_food(scene, i))) for i in unknown[:1]]
    opts += [Option(f"Taste the {items.name(i)}", "Smell", or_die(eat_unknown(i))) for i in unknown[:2]]
    opts.append(Option(f"Forage along the way (2h{short(2)})", "Smell", or_die(forage)))
    if any(True for _ in scene.herds_near(scene.pos, 4)):
        opts.append(Option(f"Hunt something (3h{short(3)})", "Instinct", or_die(hunt), items.bonus(st.inventory, "snare"),
                           "a snare" if items.bonus(st.inventory, "snare") else ""))
    if early:
        opts.append(Option("Push on and hope for better", None, lambda d: None, idle=True))
        return Encounter("Hungry", "You are hungry, and nothing in your bag is food you are sure of. Better find out now, "
                         "while you still have the strength.", opts, kind="food", yields=spoils.on())
    return Encounter("Starving", "Your stomach is a knot and your hands shake. You will not get much further without food.", opts, kind="food", yields=spoils.on())


def test_food(scene, item: dict) -> Encounter:
    """M32: find out if something you carry is food without eating a meal of it: smell it, or touch a little to your lip
    and wait. A poison found that way hurts only a little."""
    from . import pack

    st = scene.state
    plant = next((p for p in scene.flora if p.id == item.get("plant")), None)
    name = items.name(item)

    def learn(safe: bool) -> None:
        if plant is not None:
            pack.learn_plant(st, plant, safe=safe, codex=scene.codex)
        for i in st.inventory:
            if i.get("plant") == item.get("plant") and safe:
                i["safe"] = True

    if f"tested:{item.get('plant')}" not in st.claimed:
        st.claimed.append(f"tested:{item.get('plant')}")

    def smell(d: int):
        st.turn += 1
        good = plant is None or plant.edible
        if d >= 3:
            scene.write(f"You know that smell now: the {name} " + ("are food." if good else "are poison. You will not eat them."))
            learn(good)
        elif d == 2:
            scene.write(f"The {name} smell " + ("of nothing that warns you" if good else "sharp, a little like burning") + "; you cannot be sure.")
        else:
            scene.write(f"The {name} smell of the bag and of your hands. You learn nothing.")

    def lip(d: int):
        st.turn += 2
        good = plant is None or plant.edible
        if good:
            scene.write(f"You touch a crumb of the {name} to your lip and wait two hours. Nothing burns, nothing numbs: they are food.")
            learn(True)
            return
        harm = 0 if d >= 2 else (1 if d == 1 else max(1, plant.harm // 2))
        scene.write(f"A crumb of the {name} on your lip, and it numbs at once" + (": you spit and rinse, and the numbness passes." if not harm
                                                                                  else ". Your mouth swells and your head spins."))
        if harm:
            wound(scene, harm, f"Poisoned by {plant.look()}, testing it.")
        learn(False)

    return Encounter(f"Testing the {name}", f"You have some {name} in your bag and do not know if they are food.", [
        Option("Smell them, and think of what smelled so before (1h)", "Smell", smell),
        Option("Touch a crumb to your lip and wait (2h)", "Calm", lip),
        Option("Leave them be", None, lambda d: scene.write("You leave them in the bag, untried."), idle=True)], kind="food", yields=spoils.on())


def _patch_with(st) -> dict | None:
    """Something to patch a torn suit with: a sticky material, or a made cloth that is waterproof."""
    mats = [m for m in st.inventory if m["id"] == "material" and (m.get("props", {}).get("sticky", 0) >= 4
                                                                  or m.get("props", {}).get("waterproof", 0) >= 5)]
    return max(mats, key=lambda m: sum(m.get("props", {}).values()), default=None)


def mend_gear(scene, it: dict, patch: dict) -> Encounter:
    """M32: a torn suit patched by hand: it holds, or it holds for now."""
    from . import needs

    st = scene.state

    def go(d: int):
        st.turn += 2
        if patch in st.inventory:
            st.inventory.remove(patch)
        if d >= 2:
            needs.mend(it)
            scene.write(f"The patch of {items.name(patch)} holds: your {items.name(it)} keeps its charge again.")
        elif d == 1:
            scene.write(f"The patch peels away as soon as you move. Your {items.name(it)} still leaks.")
        else:
            it["charge"] = max(0.0, it.get("charge", 0) - 6)
            scene.write(f"You make the tear worse working at it, and the {items.name(it)} loses charge while it is open.")

    return Encounter(f"A torn {items.name(it)}", f"Your {items.name(it)} leaks through its tear; the {items.name(patch)} could close it.", [
        Option(f"Work the {items.name(patch)} into the tear (2h)", "Craft", go),
        Option("Leave it for now", None, lambda d: None, idle=True)], kind="craft")


def _forage(scene, d: int, desperate: bool = False) -> None:
    """Two hours looking for food among what grows where you stand. Desperate (starving), you eat what you find
    even when you cannot tell if it is safe."""
    from . import pack

    st = scene.state

    def name_of(p) -> str:
        return plant_ref(scene.codex, p)

    st.turn += 2
    plants = [p for p in scene.described_plants() if f"poison:{p.id}" not in st.knowledge]
    good = [p for p in plants if p.edible]
    if d <= 1 or (not plants and d == 2):
        if d == 0:
            n = epic(scene, heavy=False)
            scene.write("Something under the leaves bites your hand, and the bite swells and burns.")
            st.energy = max(0, st.energy - 1)
            wound(scene, n, "Bitten by something under the leaves, looking for food.")
        else:
            scene.write("You find nothing you dare to eat here.")
        return
    if not good and d >= 3:  # a success always finds something: poison told by its smell, roots and grubs dug up instead
        n = d - 2
        survival.eat(st, n)
        if plants:
            pack.learn_plant(st, plants[0], safe=False, codex=scene.codex)
            scene.write(f"Your nose warns you off the {name_of(plants[0])}: poison. You dig instead, and find roots and grubs "
                        f"enough to keep you going.")
        else:
            scene.write("Nothing that grows here is safe, but you dig, and find roots and grubs enough to keep you going.")
        return
    if (d == 2 or not good) and desperate:
        p = (good or plants)[0]  # M35: what grows here to eat, if anything does
        if p.edible:
            survival.eat(st, p.food)
            scene.write(f"Too hungry to wait, you eat some {name_of(p)}. They stay down.")
            pack.learn_plant(st, p, safe=True, codex=scene.codex)
        else:
            survival.eat(st, 1)
            scene.write(f"Too hungry to wait, you eat some {name_of(p)}. They burn in your throat.")
            pack.learn_plant(st, p, safe=False, codex=scene.codex)
            wound(scene, p.harm, f"Poisoned by {p.look()} on the road.")
        return
    if d == 2 or not good:
        p = plants[0]
        scene.write(f"You gather some {name_of(p)}. You cannot tell if they are safe.")
        pack.add_item(st, scene.write, pack.food_from_plant(p, st, scene.codex))
        return
    if good:
        p = good[0]
        survival.eat(st, p.food + (2 if d == 4 else 0))
        scene.write(f"You find {name_of(p)} and watch a small creature eat them first. Safe. You eat your fill.")
        pack.learn_plant(st, p, safe=True, codex=scene.codex)
    else:
        scene.write("Everything here looks wrong to eat, and you know better than to try.")
    return


def slope(scene, tile) -> Encounter:
    """Ground too steep to walk up: climb it, or look for a way round (Carlo: no silent slip and back to CHOOSE)."""
    st = scene.state
    peak = scene.world.biome_at(*tile) == "peak"

    def block():
        key = f"{tile[0]},{tile[1]}"
        if key not in st.blocked:
            st.blocked.append(key)

    def climb(d: int):
        st.turn += 2
        if d >= 2:
            st.pos = list(tile)
            scene.learn_tiles([tile], walked=True)
            scene.write("You find holds in the rock and pull yourself up." if d < 4 else
                        "You go up the rock as if you had always lived on it, and see far from the top.")
            return
        block()
        if d == 1:
            scene.write("Halfway up the stones give under your feet and you slide back down. Not this way.")
            return
        n = epic(scene, heavy=peak)
        scene.write("A hold breaks. You fall, and hit every rock on the way down.")
        wound(scene, n, "Fell from a cliff.")

    def round_it(d: int):
        block()
        st.turn += 1 if d >= 2 else 3
        scene.write("You find a longer way round, between the rocks." if d >= 2 else
                    "You lose hours along the foot of the rock. There is no easy way up here: you will have to go round.")
        if d == 0:
            n = epic(scene, heavy=False)
            scene.write("Loose stones come down on you while you search.")
            wound(scene, n, "Crushed by falling stones.")

    def go_round(_d: int):  # M40: no roll, only hours
        block()
        st.turn += 4
        scene.write("You turn back and take the long way round. It costs you hours, nothing more.")

    rope = items.bonus(st.inventory, "rope")
    deadly = forward.on() and st.hp <= max(2, scene.character.hp_max // 2)
    opts = [Option("Climb it (2h" + ("; a fall could kill you as you are" if deadly else "") + ")", "Agility", climb,
                   rope // 10 if rope else 0, "a rope" if rope else ""),
            Option("Look for a way round", "Perception", round_it)]
    if forward.on():
        opts.append(Option("Turn back and go the long way round (4h, no roll)", None, go_round))
    return Encounter("A steep slope", "The ground ahead rises too steeply to walk.", opts, kind="climb")


def woken(scene, why: str) -> Encounter:
    """Something finds you while you sleep in the open."""
    hunters = [sp for _h, sp, _p in scene.herds_near(scene.pos, 4) if sp.temperament == "aggressive"]
    what = f"a {scene.creature_word(hunters[0])}" if hunters else "something"

    def outcome(d: int):
        if d >= 2:
            scene.write(f"You drive {what} off into the dark, and sleep no more that night." if d < 4 else
                        marks.cap(what) + " goes, and leaves its tracks behind: you learn its ways.")
            return
        n = epic(scene, heavy=bool(hunters)) if d == 0 else 2 + len(hunters)
        scene.write(marks.cap(what) + " is on you before you are fully awake.")
        wound(scene, n, f"Killed in your sleep by {what}.")

    return Encounter("Woken", f"{why} You wake: {what} is moving close.", [
        Option("Stand and fight it off", "Courage", outcome),
        Option("Slip away", "Stealth", outcome),
        Option("Lie still and wait", "Calm", outcome),
    ], kind="sleep")


def exhausted(scene) -> Encounter:
    """Out of strength on the road: rest where you are, look for a better place, or force yourself on."""
    st = scene.state

    def rest(d: int):
        if d == 0:
            st.turn += 4
            scene._slept = 4
            hunters = [sp for _h, sp, _p in scene.herds_near(scene.pos, 4) if sp.temperament == "aggressive"]
            what = f"A {scene.creature_word(hunters[0])}" if hunters else "Something"
            n = epic(scene)
            scene.write(f"{what} finds you in the dark. You wake under its weight, and fight it off half-blind.")
            wound(scene, n, f"Killed in your sleep by {marks.lower(what)}.")
            if not st.over:
                scene._sleep_outdoors(2)
            return
        if d == 1:
            st.turn += 8
            scene._slept = 8
            scene.write("Cold creeps up from the ground and things move around you all night. You hardly close your eyes.")
            wound(scene, 2, "Died of cold in the night.")
            if not st.over:
                scene._sleep_outdoors(3)
            return
        st.turn += 8
        scene._slept = 8
        scene._sleep_outdoors(8)

    def shelter(d: int):
        if d <= 1:
            st.turn += 2
            scene.write("You find no shelter, only wasted strength. You drop where you stand.")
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
        if not st.over:
            return rest(2)

    # sleeping in the open is a roll too: cover helps, hunters awake nearby make it worse
    biome = scene.world.biome_at(*scene.pos)
    cover = 2 * (biome in WOODS)
    hunters = sum(1 for _h, sp, _p in scene.herds_near(scene.pos, 4) if sp.temperament == "aggressive")
    safe = cover - 3 * min(hunters, 2)
    why = "cover" if safe > 0 else "hunters about" if safe < 0 else ""
    opts = [Option("Lie down and sleep here (8h)", "Hearing", rest, safe, why),
            Option("Look for a sheltered place to sleep", "Instinct", shelter),
            Option("Look for food, then sleep here (10h)", "Smell", forage_then_rest)]
    if any(i["id"] == "tonic" for i in st.inventory):
        opts.append(Option("Drink a tonic", None, tonic))
    return Encounter("Exhausted", "Your legs shake and the ground keeps tilting. You cannot walk another step like this.", opts, kind="sleep")


# --- encounters at places ---------------------------------------------------------------
def village_greeting(scene, lm) -> Encounter:
    people = lm.peoples[0] if lm.peoples else lm.culture
    c = scene.world.cultures[people] if people is not None and scene.world.cultures else None
    who = f"{c.name} in {c.dress}" if c else "People"
    from .eras import gate

    at_gate = gate(scene.world, lm)  # M20: who meets a stranger at the gate of their age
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
    opts = [Option("Greet them in their own words", "Tongues", greet, known, "you know their tongue" if known else ""),
            Option("Show open hands and wait", "Calm", greet)]
    if gift:
        def give(d: int):
            if d >= 2:
                goods = [i for i in scene.state.inventory if i["id"] != "food"]
                item = min(goods, key=lambda i: items.RARITIES.index(i["rarity"]) if "rarity" in i else 0)
                scene.state.inventory.remove(item)
                scene.write(f"You give them the {items.name(item)}.")
            return greet(min(4, d + 1) if d >= 2 else d)

        opts.append(Option("Offer a gift from your pack", "Empathy", give))
    custom = f" Like all the {c.name}, they {c.customs[0]}." if c else ""
    meet = (f"At the gate of {lm.name} you are stopped by {at_gate}. Behind, {who} turn to look." if at_gate else
            f"{who} come out to meet you at the edge of {lm.name}.")
    return Encounter(lm.name, f"{meet}{custom}", opts, kind="people", people=people)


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

    # Carlo (2026-12-18): a roll must tell what happened. Saying a word you pick is no roll: it is right or it is not.
    # Trying to call the word to mind is the Memory roll, and the roll decides which word comes out.
    def say(word: str, d: int) -> None:
        if word != right:
            scene.write(f"You say \"{word}\". Nothing happens, then a crack runs across the carving: it will not ask again.")
            return
        scene.write(f"You say \"{word}\". The carving answers with a deep hum; a slab slides aside.")
        scene._note(f"The stone {lm.name} opened to the {c.name} word for {concept}, \"{word}\".")
        scene.queue_find("ruin", f"riddle:{lm.name!s}", "Behind the slab lies an old hollow.", d - 2)

    def recall(d: int) -> None:
        if d >= 2:
            scene.write(f"The {c.name} word comes back to you." if d < 4 else
                        f"You hear it as the {c.name} say it, and the carving's script reads clearly now.")
            say(right, d)
        elif d == 1:
            scene.write("Nothing comes. You do not dare to guess, and the stone stays silent.")
        else:
            wrong_word = next(w for w in words if w != right)
            scene.write("A word comes to you, sure as anything.")
            say(wrong_word, d)

    opts = [Option(f"Call their word for \"{concept}\" to mind", "Memory", recall, 4 if remember else 0,
                   "you have been among them" if remember else "")]
    for wd in words:  # a guess: no roll, and walking off with a guess gives a poorer find
        hint = remember and wd == right
        opts.append(Option(f"Say \"{wd}\"" + (" (you have heard it)" if hint else ""), None,
                           lambda d, wd=wd: say(wd, 2), idle=True))
    opts.append(Option("Leave the stone alone", None, lambda d: None, idle=True))
    return Encounter(f"The stone {lm.name}", f"Under the carving, in the {c.name} script, a single word is asked for: "
                                             f"their word for \"{concept}\".", opts, kind="lore")


# --- SOLVE on arrival, in two steps ---------------------------------------------------------
# Step 1: a roll of what you could do here (always food and sleep, the problem of the quest if one is
# here, and a few of what the place offers: gather a named plant, hunt a named animal, talk, trade,
# search, read, work on what you carry). Step 2: the one you chose, as a challenge with its ways. Its outcome
# feeds the LOOT and the CHOOSE.


def _old_days(scene, lm, people, degree: int) -> None:
    """M34: the old ones tell you of the old days their way (tales.py); a stranger they do not warm to hears nothing."""
    from . import tales

    st = scene.state
    st.claimed.append(f"old-days:{lm.name!s}:{st.turn // 24}")
    st.turn += ACT_HOURS
    if degree <= 1:
        scene.write("They talk of the weather and the price of salt; the old days are not for a stranger's ears.")
        return
    tales.tell(scene, people, str(lm.name), "An old one remembers")
    if degree >= 4:
        tales.tell(scene, people, str(lm.name), "Another adds")


def _k(kind: str, enc: Encounter, people: int | None = None) -> Encounter:
    enc.kind, enc.people = kind, people if people is not None else enc.people
    return enc


NODE_KIND = {"swarm": "food", "migration": "food", "trust": "people", "know": "lore", "lair": "beast", "past": "beast", "cross": "river", "range": "wild",
             "journey": "wild", "filler": "wild", "beast": "beast", "nest": "beast", "well": "sick", "fever": "sick",
             "herd": "sick", "cold": "weather", "eclipse": "weather", "famine": "food", "drought": "food", "bell": "build",
             "bridge": "river", "rebuild": "build", "course": "build", "marsh": "build", "slide": "wild", "flooded": "ruin",
             "dark": "ruin", "machine": "ruin", "map": "lore", "tomb": "lore", "tongue": "lore", "feud": "people",
             "wedding": "people", "exile": "people", "last": "beast",
             "smog": "sick", "reactor": "build", "rogue": "lore", "warmachine": "ruin",
             "ore": "build", "lights": "lore", "time": "ruin", "ice": "wild", "message": "lore", "works": "ruin", "cloud": "lore", "crystal": "lore"}
NODE_KIND.update(troubles.NODE_KIND)  # Carlo (2026-12-19): the troubles of troubles.py
NODE_KIND.update(perils.NODE_KIND)
NODE_KIND.update(sim_history.NODE_KIND)  # M46: the stories of the years
NODE_KIND.update(twists.NODE_KIND)  # M23
NODE_KIND.update(inquiry.NODE_KIND)  # M24
NODE_KIND.update(works.NODE_KIND)  # M25
NODE_KIND.update(timing.NODE_KIND)  # M26
NODE_KIND.update(people.NODE_KIND)  # M27
NODE_KIND.update(strange.NODE_KIND)  # M28
NODE_KIND.update(fluids.NODE_KIND)  # M29
garb_passes = people.passes  # M27: inside functions `people` is often a local name


def _step2(scene, enc: Encounter):
    """Step 1's options open step 2: the challenge itself."""
    return lambda d: EncounterScene(scene.state, scene.write, scene, enc)


def challenge(scene, node) -> Encounter:
    """A step of the quest, met where it is (Carlo, 2026-12-18: say why, how hard, and what a failure costs): what it is
    and what it is for, the ways you can try now with their odds and their stake, and what the others still need."""
    play = scene.saga
    st = scene.state
    goal = node.id == play.saga.goal
    title = ("Your goal: " if goal else "") + marks.cap(node.text)
    kind = NODE_KIND.get(str(node.key[0]), "")
    people = node.key[1] if node.key[0] == "trust" and isinstance(node.key[1], int) else None
    from . import changes
    from .sim import quests as sim_quests

    live = goal and bool(sim_quests.aim(play))  # M44: a trouble of the living world is told as it is now (twists.status)
    text = "" if live else node.about or ""
    if node.purpose:
        text += f" You need it {node.purpose}."
    if goal and changes.pressure(st, play):  # the trouble grew while you were on your way (changes.py)
        text += " " + ["", "It is worse than when you landed.", "It is much worse than when you landed.",
                       "It has grown as bad as it can be."][changes.pressure(st, play)]
    if goal:  # M23: the days left, the one in your care, the target, the front
        text += "".join(" " + x for x in twists.status(play, scene))
    elif node.part:  # M25: the work as it stands
        from . import works

        text += "".join(" " + x for x in works.status(play, scene))
    elif node.choice or node.clue:  # M24: what you know before you choose
        from . import inquiry

        text += "".join(" " + x for x in inquiry.board(play, scene))
    opts = []
    waiting: list[str] = []
    elsewhere: list[str] = []
    chosen: set[int] = set()
    waits: set[str] = set()
    for i, way in enumerate(node.ways):
        if play.way_closed(node, i):
            continue
        if not play.way_here(node, way, scene.pos):  # a cause: each way is where it is
            elsewhere.append(f"{marks.cap(way.text)} ({scene.place_label(way.pos)}).")
            continue
        ok, bonus, why = play.ready(node, way, scene)
        if not ok:
            offered = False
            for c in way.needs:  # M24: a choice to make here first is made here, from the step that waits on it
                need = play.saga.nodes[c]
                if need.choice and not play.done(need) and not play.closed(need) and \
                        any(math.dist(p, scene.pos) <= 1.5 for p in play.places(need)):
                    offered = True
                    need = _first_choice(play, need, scene)  # M28: a talk is answered line by line, the first one first
                    if need is not None and need.id not in chosen:
                        chosen.add(need.id)
                        opts += [_decide(scene, play, need, k, w) for k, w in enumerate(need.ways) if not play.way_closed(need, k)]
                elif need.part and need.id not in chosen and not play.done(need) and not play.closed(need):  # M25: a part of the work done here
                    chosen.add(need.id)
                    opts += [o for o in challenge(scene, need).options if not o.idle]
            if offered:
                continue
            if way.when and why.startswith("only ") and way.when not in waits:  # M26: its hour can be waited for here
                h = timing.until(scene, way.when)
                if h is not None and h <= 24 * 30:
                    waits.add(way.when)
                    opts.append(_wait(scene, node, way.when, h))
            line = f"{marks.cap(play.way_label(node, i))}: {why}" + ("" if marks.plain(why).endswith(("?", ".", "!")) else ".")
            if line not in waiting:  # two ways at the root wait on the same question
                waiting.append(line)
            continue

        def attempt(d: int, i=i, using=None, tried=0, pos="risky", eff="standard"):
            st.turn += scene.quest_hours
            if forward.on():  # M40: what the spot risks and what the try can win
                if pos == "controlled" and d == 0:
                    scene.write(forward.careful(scene))
                    d = 1
                if eff == "great" and d == 2:
                    d = 3
                if eff == "limited" and d == 2:
                    for line in forward.half(scene, node, i):
                        scene.write(line)
                        scene._note(line)
                    prep.clear(st, node.id)
                    return None

            def settle(d: int):
                play.using, play.tried_bonus = list(using or []), tried
                for line in play.resolve(node.id, i, d, scene):
                    scene.write(line)
                    scene._note(line)
                if d == 1 and forward.on() and pos == "desperate" and not st.over:
                    for line in forward.hurt(scene):
                        scene.write(line)
                scene._saga_check()

            if d == 1 and prep.on():  # M37: it failed; you may pay to get it through
                offer = prep.bargain(scene, play, node, i, settle)
                if offer is not None:
                    return offer
            settle(d)

        if way.cost:  # M25: paid, not rolled
            opts.append(_pay(scene, play, node, i, way))
            continue
        if not way.stat:  # M24: a choice, not a roll
            opts.append(_decide(scene, play, node, i, way))
            continue
        stake = "⚠ critical" if play.critical(node, i) else "minor"
        dc = play.dc(node, way)
        mat = next((play.saga.nodes[c] for c in way.needs if play.saga.nodes[c].material and not play.done(play.saga.nodes[c])), None)
        if prep.on() and mat is not None:  # M37: you choose what to use; how well it fits is the bonus
            from .saga import job_of

            choices = prep.choices(st.inventory, mat.key[1:], mat.much, job_of(mat))
            best = prep.fit(choices[0], mat.key[1:]) if choices else 0
            rest = ", ".join(x for x in why.split(", ") if x and not x.startswith("with the "))
            pos = forward.position(scene, play, node, i) if forward.on() else "risky"
            for ms in choices:
                b = bonus - best + prep.fit(ms, mat.key[1:])
                eff = forward.effect(scene, play, node, i, prep.fit(ms, mat.key[1:])) if forward.on() else "standard"
                said = f", {forward.words(pos, eff)}" if forward.on() else ""
                opts.append(Option(f"{way.text}, using the {prep.names(ms)} (+{prep.fit(ms, mat.key[1:])}; {scene.quest_hours}h, "
                                   f"{difficulty_word(dc)}, {stake}{said})", way.stat,
                                   lambda d, a=attempt, ms=ms, b=b, pos=pos, eff=eff: a(d, using=ms, tried=b, pos=pos, eff=eff),
                                   b + DC - dc, rest))
            continue
        label = way.text + (f" {why}" if why.startswith("with the ") else "")
        pos = forward.position(scene, play, node, i) if forward.on() else "risky"
        eff = forward.effect(scene, play, node, i) if forward.on() else "standard"
        said = f", {forward.words(pos, eff)}" if forward.on() else ""
        opts.append(Option(f"{label} ({scene.quest_hours}h, {difficulty_word(dc)}, {stake}{said})", way.stat,
                           lambda d, a=attempt, b=bonus, pos=pos, eff=eff: a(d, tried=b, pos=pos, eff=eff), bonus + DC - dc,
                           "" if why.startswith("with the ") else why))
    if waiting:
        text += " Not yet: " + " ".join(waiting)
    if elsewhere:
        text += " Elsewhere: " + " ".join(elsewhere)
    if any("critical" in o.label for o in opts):
        text += " A critical way is your last chance: if it fails, the quest is lost."
    if prep.on() and any(o.stat for o in opts):  # M37: get ready before you try
        opts += prep.options(scene, node)
    if not opts:
        text += " There is nothing you can try here yet."
    opts.append(Option("Leave it for now", None, lambda d: None, idle=True))
    return Encounter(title, text.strip(), opts, kind=kind, people=people)


def _wait(scene, node, when: str, hours: int) -> Option:
    """M26: stay where you are until the hour comes, then try it."""
    def wait(_d: int):
        for line in timing.wait(scene, hours):
            scene.write(line)
        if scene.state.over or scene.state.food <= 0:
            return None
        return EncounterScene(scene.state, scene.write, scene, challenge(scene, node))

    return Option(f"Wait here until {timing.until_words(when)} (about {timing.span(hours)})", None, wait)


def _first_choice(play, node, scene):
    """The choice to make first: this one if it can be made now, else the one it waits on."""
    for _ in range(6):
        ready = [w for w in node.ways if play.ready(node, w, scene)[0]]
        if ready:
            return node
        nxt = next((play.saga.nodes[c] for w in node.ways for c in w.needs
                    if play.saga.nodes[c].choice and not play.done(play.saga.nodes[c]) and not play.closed(play.saga.nodes[c])), None)
        if nxt is None:
            return None
        node = nxt
    return None


def _decide(scene, play, node, i: int, way) -> Option:
    """M24: a choice, made and not rolled (who did it, what is true, whose side): it closes the others."""
    def decide(_d: int):
        scene.state.turn += 1
        for line in play.choose(node, i, scene):
            scene.write(line)
            scene._note(line)
        scene._saga_check()

    label = way.text if node.key[0] in ("culprit", "terms", "say") else f"{marks.cap(node.text)}: {marks.uncap(way.text)}"
    return Option(f"{label} ({play.stake(node, i)})", None, decide)


def _pay(scene, play, node, i: int, way) -> Option:
    """M25: a way that costs money, paid and done (no roll)."""
    from . import works

    _ok, what = works.payable(play, scene, way)

    def go(_d: int):
        scene.state.turn += 1
        for line in works.pay(play, node, i, scene):
            scene.write(line)
            scene._note(line)
        scene._saga_check()

    return Option(f"{way.text} ({'' if marks.plain(what) in marks.plain(way.text) else what + ', '}no roll)", None, go)


def difficulty_word(dc: int) -> str:
    from .saga import difficulty

    return difficulty(dc)


def gather(scene, plant) -> Encounter:
    from . import materials, matter

    st = scene.state
    name = plant_ref(scene.codex, plant)
    raw = materials.of_plant(scene.world.seed, plant)
    guard = matter.guard(plant, raw.props) if matter.on() and not matter.tough_hands(st) else ""

    def pick(d: int, bare: bool = True):
        st.turn += ACT_HOURS
        if guard and bare and d >= 1:  # M43: it fights bare hands
            what, hurt = matter.GUARDS[guard]
            if d <= 3:
                scene.write(hurt)
                cut = 1 if d >= 2 else 2
                wound(scene, min(cut, st.hp - 1) if d >= 2 else cut, f"Bled out from {what}.")  # M46: done well, it hurts but does not kill
                d = max(1, d - 1)
            if scene.codex is not None:
                scene.codex.note(plant.id, f"Bare hands suffer from {what}: take it with a blade or wrapped hands.")
        if d <= 1:
            if d:
                scene.write(f"The {name} come apart in your hands; nothing worth keeping.")
            else:
                n = epic(scene, heavy=False)
                scene.write(f"The {name} sting. Your hands swell and your heart races.")
                wound(scene, n, f"Stung to death by {name}.")
            return
        m = materials.of_plant(scene.world.seed, plant)
        part = m.name.split()[-1]
        props = {p: min(9, v + (1 if d == 4 else 0)) for p, v in m.props.items()}
        now = scene.eco.plant_now(plant.id, scene.season()) if getattr(scene, "eco", None) is not None else ""
        if now in ("in fruit", "in bloom") and not biology.can_see(scene.world, st):  # M30: colours your eyes cannot see
            scene.write(biology.unseen_line(scene.world) + " You take what you can by touch.")
            now = ""
        if now == "in fruit":  # the year of the plant (ecology.py): in fruit it feeds more, in bloom it smells stronger
            props["nutritious"] = min(9, props.get("nutritious", 0) + 2)
            scene.write(f"The {name} are heavy with fruit: you take the best of it.")
        elif now == "in bloom":
            props["scented"] = min(9, props.get("scented", 0) + 2)
            scene.write(f"The {name} are in bloom, and their scent clings to your hands.")
        item = {"id": "material", "mat": m.id, "name": f"{name} {part}", "props": props, "rarity": "uncommon", "uses": 1}
        from . import pack

        if pack.add_item(st, scene.write, item):
            best = ", ".join(f"{p} {v}" for p, v in sorted(props.items(), key=lambda kv: -kv[1])[:3])
            scene.write(f"You pack the {items.name(item)}: {best}.")
            if scene.codex is not None:
                scene.codex.note(plant.id, f"Its {part}: {best}.")
        if spoils.on() and d >= 3 and plant.food and f"poison:{plant.id}" not in st.knowledge:  # M38: done well, some to eat too
            food = {"id": "food", "plant": plant.id, "name": marks.plain(f"{'basket' if d == 4 else 'handful'} of {name}"),
                    "food": plant.food * (3 if d == 4 else 2), "safe": f"safe:{plant.id}" in st.knowledge, "uses": 1}
            if pack.add_item(st, scene.write, food):
                scene.write(f"You also take a {items.name(food)} to eat"
                            + ("." if food["safe"] else ", though you do not know yet if it is safe."))

    warn = f" (bare-handed: {matter.GUARDS[guard][0]} will hurt)" if guard else ""
    opts = [Option(f"Pick them with care{warn} ({ACT_HOURS}h)", "Perception", pick),
            Option(f"Strip what you can, fast{warn} ({ACT_HOURS}h)", "Agility", pick, -2)]
    blade = items.in_hand(st.inventory, "blade")
    if blade:  # a blade in hand cuts clean: more of the good part, and less of a mess
        opts.insert(0, Option(f"Cut them clean with your blade ({ACT_HOURS}h)", "Craft", lambda d: pick(d, False),
                              items.amount("blade", blade["rarity"]) + 1, "a blade in hand"))
    wrap = matter.wraps(st) if guard else None
    if wrap is not None:  # M43: a hide or a cloth round your hands
        opts.insert(0, Option(f"Wrap your hands in the {wrap['name']} and pick them ({ACT_HOURS}h)", "Perception",
                              lambda d: pick(d, False)))
    text = f"You look the {name} over: what could they be good for?"
    if guard:
        text += f" {marks.cap(matter.GUARDS[guard][0])} would not be kind to bare hands."
    return Encounter(f"The {name}", text, kind="wild", options=opts, yields=spoils.on())


def hunt(scene, c, name: str) -> Encounter:
    st = scene.state
    sp = scene.species[c["species"]]

    def go(d: int):
        st.turn += ACT_HOURS
        if d <= 1:
            if d:
                scene.write(f"The {name} is gone before you get close.")
                return None
            return turned_on(scene, c, sp, f"The {name} turns on you, and you were too close.")
        scene._find_meat = (name, SIZES[sp.size]["hp"] // 2 + 1) if not sp.machine else None
        scene._find_beast = sp
        deeds.did(st, "hunted")
        scene.write(f"You bring down the {name}.")
        if not sp.machine:  # M43: one fewer in its herd, and the land's hunters notice
            feed = sim_play.hungry_town_near(scene, 3)  # M44: a hungry town near comes out to carry it home
            meat = {"small": 6, "medium": 30, "large": 90}.get(sp.size, 10)
            sim_play.act(scene, "hunt", species=sp.id, pos=list(scene.pos), feed=feed[0] if feed else "", meat=meat if feed else 0)
            if feed:
                scene.write(f"Folk from {feed[1]} come out at the news and carry the {name} home between them: "
                            "there will be meat in the town tonight.")
        if sp.size != "small":
            gather = biology.scavengers(scene, scene.pos)  # M30: what eats what others kill
            if gather:
                scene.write(gather)
        scene.queue_find(f"{sp.size}_creature", f"hunt:{c['id']}:{st.turn}", f"What is left of the {name}.", d - 2,
                         d if spoils.on() else None)

    snare = items.bonus(st.inventory, "snare")
    # what you know of the land helps (ecology.py): a poisoned edge, a bait it comes to, knowing its signs
    help_, why = 0, []
    if best_prop(st, "toxic") >= 6:
        help_, why = help_ + 2, why + ["a poisoned edge"]
    if f"signs:{sp.id}" in st.knowledge:
        help_, why = help_ + 1, why + ["you know its signs"]
    bait = 2 if best_prop(st, "scented") >= 5 else 0
    sense, felt = biology.stalk(scene.world, sp, clock.moment(st.turn).period, getattr(scene, "eco", None))  # M30: its senses
    help_, why = help_ + sense, why + felt
    stalk = ", ".join(why + (["a bait"] if bait else []))
    run = ", ".join(why + (["a snare"] if snare else []))
    return Encounter(f"The {name}", f"The {name} has not seen you yet.",
                     [Option(f"Stalk it ({ACT_HOURS}h)", "Stealth", go, help_ + bait, stalk),
                      Option(f"Run it down ({ACT_HOURS}h)", "Agility", go, snare + help_, run)])


def best_prop(st, prop: str) -> int:
    """The most of a property any material you carry has."""
    return max((i["props"].get(prop, 0) for i in st.inventory if i["id"] == "material"), default=0)


def companion_size(scene) -> str:
    """The size of the beast that follows you, or "" (ecology.py: tame)."""
    sid = getattr(scene.state, "companion", "")
    sp = scene.species.get(sid) if sid and hasattr(scene, "species") else None
    return sp.size if sp is not None else ""


COMPANION = {"small": "it hears danger before you do", "medium": "it knows its land, and you lose your way less",
             "large": "it carries you: you go faster"}


def tame(scene, c, name: str, sp, item: dict) -> Encounter:
    """Feed a beast what it eats and it may follow you (ecology.py)."""
    st = scene.state

    def go(d: int):
        st.turn += ACT_HOURS
        if item in st.inventory:
            st.inventory.remove(item)
        if d <= 1:
            if d:
                scene.write(f"The {name} snatches the {items.name(item)} and is gone.")
                return
            scene.write(f"The {name} takes fright and lashes out as it bolts.")
            wound(scene, max(1, epic(scene, heavy=False) // 2), f"Kicked to death by a {name}.")
            return
        if d == 2:
            scene.write(f"The {name} eats from your hand, then wanders back to its own.")
            return
        st.companion = sp.id
        deeds.did(st, "tamed")
        scene.write(f"The {name} eats from your hand, and when you go, it follows. {marks.cap(COMPANION[sp.size])}.")
        scene._note(f"A {name} follows you: {COMPANION[sp.size]}.")
        st.creatures = [k for k in st.creatures if k["id"] != c["id"]]

    return Encounter(f"The {name}", f"The {name} lifts its head at the smell of the {items.name(item)}: it eats those.", kind="beast",
                     options=[Option(f"Hold it out, and wait ({ACT_HOURS}h)", "Empathy", go),
                              Option(f"Toss it closer, bit by bit ({ACT_HOURS}h)", "Calm", go)])


WORK_SHOWN = 6  # the most kinds of work offered at once


def work(scene, crafts=None) -> Encounter:
    """Work on what you carry (crafting.py): every option is one thing your hands could make here, from what the
    materials are; what your quest could use first."""
    from . import crafting, pack

    st = scene.state
    crafts = crafting.possible(scene) if crafts is None else crafts

    def do(c):
        def go(d: int):
            st.turn += c.hours
            if d <= 1:
                if d:
                    scene.write("It does not come out right; you put the pieces back in your pack.")
                    return
                for m in c.used:
                    if m in st.inventory:
                        st.inventory.remove(m)
                n = epic(scene, heavy=False)
                scene.write("It slips, snaps and lays your hand open; what you were working is ruined.")
                wound(scene, n, "Bled out from a careless cut.")
                return
            thing = c.result(d)
            deeds.did(st, "made_tool" if c.kind == "tool" else "made")
            if c.key in ("ferment", "distil", "tonic", "salve"):
                deeds.did(st, "brewed")
            for m in c.used:
                if m in st.inventory:
                    st.inventory.remove(m)
            if pack.add_item(st, scene.write, thing):
                if thing["id"] == "material":
                    best = ", ".join(f"{p} {v}" for p, v in list(thing["props"].items())[:3])
                    scene.write(f"You make {items.with_article(thing)}: {best}.")
                elif thing["id"] == "food":
                    scene.write(f"You make {items.with_article(thing)}" +
                                (", and the boiling takes the bite out of it." if thing.get("safe") else
                                 "; something bitter is still in it."))
                else:
                    scene.write(f"You make {items.with_article(thing)}: {items.BY_ID[thing['id']].text.format(n=items.amount(thing['id'], thing['rarity']))}.")
                if c.use:
                    scene.write(f"It could help {c.use}.")
        return go

    shown = crafts[:WORK_SHOWN]
    fire = crafting.fire_here(scene)
    text = "You lay out what you carry." + (f" There is {fire} to work by." if fire else " There is no fire here.")
    return Encounter("Work on what you carry", text, kind="build", options=[
        Option(f"{c.label}{f': it could help {c.use}' if c.use else ''} ({c.hours}h)", c.stat, do(c), c.bonus, c.why) for c in shown])


def camp(scene) -> Encounter:
    """Sleeping anywhere: in the open, or somewhere sheltered if you can find it."""
    enc = exhausted(scene)
    return Encounter("Camp", "You look for a place to sleep.", enc.options, kind="sleep")


def food(scene) -> Encounter:
    """Eating anywhere: forage what grows here, or hunt something small."""
    enc = starving(scene)
    return Encounter("Food", "You look for something to eat.", enc.options, kind="food", yields=spoils.on())


def _inspect_or_fall(scene, lm, d: int) -> None:
    if d >= 2:
        scene._inspect()
    elif d == 1:
        scene.write("You find only dust.")
    else:
        n = epic(scene, heavy=lm.kind == "ruin")
        scene.write("A wall gives way and comes down on you." if lm.kind == "ruin" else
                     "You climb the stone for a better look, and fall.")
        wound(scene, n, f"Crushed at {lm.name}." if lm.kind == "ruin" else f"Fell from {lm.name}.")


def place_encounter(scene) -> Encounter | None:
    """SOLVE, step 1: what you could do here. Greetings and riddles are SOLVEs of their own, the first time."""
    st = scene.state
    lm = scene.world.landmarks.get(scene.pos)
    if lm is not None and lm.kind in ("village", "town"):
        sim_play.arrive(scene)  # M42: a stranger in town is news
        for line in sim_play.welcome(scene, lm):  # M44: what they have heard of you
            scene.write(line)
        judged = deeds.trial(scene, lm)  # a people that thinks ill of you (deeds.py)
        if judged is not None:
            return judged
        people = lm.peoples[0] if lm.peoples else lm.culture
        if f"village:{lm.pos}" not in st.claimed and st.reputation <= 0 and deeds.standing(st, people) <= 0:
            return village_greeting(scene, lm)
    if lm is not None and lm.kind == "stone" and f"riddle-asked:{lm.name!s}" not in st.claimed:
        st.claimed.append(f"riddle-asked:{lm.name!s}")
        enc = stone_riddle(scene, lm)
        if enc is not None:
            return enc
    if lm is not None and lm.kind == "signpost":
        scene._inspect()
    fixed: list[Option] = []
    extra: list[Option] = []
    below = None  # a trouble that lies down under this ruin is met at the bottom (depths.py)
    if lm is not None and lm.kind == "ruin" and scene.saga is not None:
        from . import depths

        below = depths.trouble_node(scene, lm)
    if scene.saga is not None and not st.over:
        for node in scene.saga.here(scene.pos)[:2]:
            if below is not None and node.id == below.id:
                continue
            fixed.append(Option(node.text, None, _step2(scene, challenge(scene, node))))
    if lm is not None and lm.kind in ("village", "town"):
        folk = {"village": "villagers", "town": "townsfolk"}[lm.kind]
        town_people = lm.peoples[0] if lm.peoples else lm.culture
        if scene._talk_key() not in st.claimed:
            asks = [Option(f"Ask {p.name}, the {p.job}, {_about(scene)} ({ACT_HOURS}h)", _folk_stat(p), _talk_to(scene, p))
                    for p in _folk_here(scene)]
            fixed.append(Option(f"Talk to the {folk}", None, _step2(scene, _k("people", Encounter(  # the folk are always there to ask
                lm.name, f"The {folk} of {lm.name} eye the stranger.", asks +
                [Option(f"Ask for news ({ACT_HOURS}h)", "Presence", lambda d: scene._talk() if d >= 2 else scene.write("Nobody has time for you.")),
                 Option(f"Listen in the square ({ACT_HOURS}h)", "Hearing",
                        lambda d: scene._talk() if d >= 2 else scene.write("You hear nothing new."))]), town_people))))
        rite = deeds.ceremony(scene, lm)
        if rite is not None:
            fixed.append(Option(rite.title, None, _step2(scene, rite)))
        market = scene.world.cultures[town_people] if town_people is not None and scene.world.cultures and \
            (f"banned:{lm.name!s}" not in st.claimed or garb_passes(scene, town_people)) and not sim_play.shunned(scene, lm) else None  # M27: in their garb
        from . import tales

        if market is not None and tales.events(scene.world) and f"old-days:{lm.name!s}:{st.turn // 24}" not in st.claimed \
                and tales.next_for(scene, town_people, str(lm.name)) is not None:  # M34: the history, as they tell it
            extra.append(Option("Ask the old ones about the old days", None, _step2(scene, _k("talk", Encounter(lm.name,
                f"The old ones of {lm.name} sit in the shade; the {market.name} remember things their own way.", [
                    Option(f"Sit with them and listen ({ACT_HOURS}h)", "Empathy", lambda d: _old_days(scene, lm, town_people, d))]),
                town_people))))
        for hn, hi, hp in forward.helpers(scene) if forward.on() else []:  # M40: someone offered to show you how
            def shown(_d, hn=hn, hi=hi, hp=hp):
                st.turn += 2
                for line in forward.show(scene, hn, hi, hp):
                    scene.write(line)
                    scene._note(line)
            fixed.append(Option(f"Ask {hp.name} to show you how to {marks.uncap(hn.ways[hi].text)} (2h)", None, shown))
        if f"stole:{lm.name!s}:{st.turn // 24}" not in st.claimed and sim_play.on():  # M44: or you could take what you need
            extra.append(Option(f"Steal food from the granary of {lm.name} by night", None, _step2(scene, _steal(scene, lm, town_people, "granary"))))
            if market is not None:
                extra.append(Option("Lift food from the market stalls", None, _step2(scene, _steal(scene, lm, town_people, "market"))))
        for comp in sim_play.companions(scene):  # M44: someone who thinks well of you would walk with you
            def come(_d, comp=comp):
                st.turn += 1
                scene.write(sim_play.follow(scene, comp))
            again = ", who walked with you before, to walk with you again" if sim_play.walked_before(scene, comp) else ", the " + comp.job + ", to walk with you"
            extra.append(Option(f"Ask {comp.name}{again} (1h)", None, come))
        if st.follower and st.follower.get("town") == sim_play.town_key(scene):
            def home(_d):
                st.turn += 1
                scene.write(sim_play.let_go(scene))
            fixed.append(Option(f"Let {st.follower['name']} go home (1h)", None, home))
        short = sim_play.need(scene)  # M43: what the living town is short of, and what you could do about it
        gift = _gift(scene, lm, town_people, short)
        if gift is not None:
            fixed.append(Option(f"Give food to the granary of {lm.name}", None, _step2(scene, gift)))
        tend = _tend(scene, lm, town_people, short)
        if tend is not None:
            fixed.append(Option(f"Tend the sick of {lm.name}", None, _step2(scene, tend)))
        if signs.on() and f"asked:{lm.name!s}:{st.turn // 24}" not in st.claimed:  # M39: the roads and the folk
            fixed.append(Option("Ask about the roads and the folk", None, _step2(scene, signs.ask(scene, lm, town_people))))
        if market is not None:  # M22: a market of prices and money (economy.py)
            from . import economy

            fixed.append(Option("Go to the market", None, economy.open_market(scene, lm, market)))  # always there
            hired = economy.hire(scene, lm, market)
            if hired is not None:
                extra.append(Option("Look for paid work", None, _step2(scene, hired)))
    elif lm is not None and lm.kind in ("ruin", "stone"):
        what, stat = ("Search the ruin", "Perception") if lm.kind == "ruin" else ("Study the stone", "Intellect")
        extra.append(Option(what, None, _step2(scene, _k("ruin" if lm.kind == "ruin" else "lore", Encounter(lm.name, f"You stand before {lm.name}.", [
            Option(f"{what} ({ACT_HOURS}h)", stat, lambda d: _inspect_or_fall(scene, lm, d))])))))
        from . import tales

        carved = tales.carving(scene.world, lm)  # M34: what its makers carved there
        if carved is not None and f"tale:{carved[0]}:c" not in st.knowledge:
            P = scene.world.cultures[carved[1]].name
            if scene.knows_people(carved[1]):
                extra.append(Option(f"Read the carving in the {P} tongue", None, _step2(scene, _k("lore", Encounter(lm.name,
                    f"Words of the {P} are cut into {lm.name}.", [Option("Read it (1h)", None, lambda d: tales.read_carving(scene, lm))])))))
            else:
                extra.append(Option(f"Make out the carving in the {P} tongue", None, _step2(scene, _k("lore", Encounter(lm.name,
                    f"Words of the {P} are cut into {lm.name}; you have never been among them.", [
                        Option("Puzzle out the words (1h)", "Tongues", lambda d: tales.read_carving(scene, lm, d))])))))
        if lm.kind == "ruin":  # the way down, always there (depths.py, M16)
            from . import depths

            label = f"Go down under {lm.name}" + (f": {marks.uncap(below.text)}" if below is not None else "")
            fixed.append(Option(label, None, _step2(scene, depths.entry(scene, lm))))
    season = scene.season() if hasattr(scene, "season") else ""
    for p in scene.described_plants():
        if getattr(scene, "eco", None) is not None and scene.eco.plant_now(p.id, season) == "died back":
            continue  # nothing above ground till spring
        name = plant_ref(scene.codex, p)
        from . import materials

        use = scene.saga.use_of({"id": "material", "props": materials.of_plant(scene.world.seed, p).props}) if scene.saga else ""
        if use:  # what your quest needs grows here: always worth gathering, and you are told why
            fixed.append(Option(f"Gather {name}: they could help {use}", None, _step2(scene, gather(scene, p))))
        else:
            extra.append(Option(f"Gather {name}", None, _step2(scene, gather(scene, p))))
    told = [f for f in scene.current() if f.kind == "creature" and (f.detailed or f.data["known"])]
    wanted = scene.saga.wanted() if scene.saga is not None else {}
    # a beast your quest needs is always worth a hunt (Carlo: met on the way, not searched for in its den)
    told.sort(key=lambda f: 0 if next((k["species"] for k in st.creatures if k["id"] == f.data["creature"]), "") in wanted else 1)
    for f in told[:1]:
        c = next((k for k in st.creatures if k["id"] == f.data["creature"]), None)
        if c is not None and c["species"] in scene.species:
            name = f.data["name"] if f.data.get("named") else f.data["short"]
            step = wanted.get(c["species"])
            label = f"Hunt the {name}" + (f": its body could help {step.purpose}" if step is not None else "")
            (fixed if step is not None else extra).append(Option(label, None, _step2(scene, _k("beast", hunt(scene, c, name)))))
            meal = _food_for(scene, c["species"])
            sp = scene.species[c["species"]]
            if meal is not None and not st.companion and sp.temperament != "aggressive":
                fixed.append(Option(f"Feed the {name} the {items.name(meal)}: it eats those", None,
                                    _step2(scene, tame(scene, c, name, sp, meal))))
    untried = [i for i in st.inventory if i["id"] == "food" and not i.get("safe") and i.get("plant")
               and f"safe:{i['plant']}" not in st.knowledge and f"poison:{i['plant']}" not in st.knowledge]
    if untried:  # M32: find out what you carry before you have to gamble on it
        (fixed if st.food <= 8 else extra).append(Option(f"Test the {items.name(untried[0])} you carry", None,
                                                         _step2(scene, _k("food", test_food(scene, untried[0])))))
    for it in [g for g in st.inventory if g.get("gear") and g.get("torn")][:1]:
        patch = _patch_with(st)
        if patch is not None:  # M32: a torn suit patched with something sticky and tight
            fixed.append(Option(f"Patch your {items.name(it)} with the {items.name(patch)}", None, _step2(scene, mend_gear(scene, it, patch))))
    tame_ride = transport.break_in(scene) if st.companion and not st.mount else None
    if tame_ride is not None:  # M21: the beast that follows you could carry you
        fixed.append(Option(f"Break your {tame_ride.title[4:]} to ride", None, _step2(scene, tame_ride)))
    from . import crafting

    crafts = crafting.possible(scene)
    if not (lm is not None and lm.kind in ("village", "town")):
        for trader in sim_play.travellers(scene)[:1]:  # M44: a trader of the living world on the road beside you
            extra.append(Option(f"Rob {trader.name}, a trader on the road", None, _step2(scene, _rob(scene, trader))))
    if crafts:  # your hands are always there: what you carry can always be worked, when it can become something
        fixed.append(Option("Work on what you carry" + (f": you could make something to help {crafts[0].use}" if crafts[0].use else ""),
                            None, _step2(scene, work(scene, crafts))))
    fixed += held_verbs(scene, lm)
    # Carlo: eating and sleeping are never choices: villages, towns and camps feed you and let you sleep by themselves
    # (WorldScene._wayside), and you sleep out when you are spent. Out in the wild you may look for food when hungry.
    settled = lm is not None and lm.kind in ("village", "town")
    if not settled and (st.food <= 6 or not (fixed or extra)):
        fixed.append(Option("Look for food", None, _step2(scene, food(scene))))
    # the roll: what the place offers you this time (one more with a keen eye)
    r = rng.stream(st.event_seed, "solve-roll", str(st.turn), f"{scene.pos}")
    k = 2 + (scene.character.mod("Perception") >= 2)
    r.shuffle(extra)
    return Encounter(scene.place_title(), "What do you do here?", fixed[:1] + extra[:k] + fixed[1:])


HIGH = ("hills", "mountain", "peak", "badlands", "glacier")


def held_verbs(scene, lm) -> list[Option]:
    """What a tool in your hand lets you do here (M14: "tools are held and change what you can do"): look far through
    a spyglass from high ground, take the sap of a plant in a vessel; and
    what a snare in your pack lets you do where beasts graze."""
    from . import crafting, materials, pack

    st, out = scene.state, []
    inv = st.inventory
    here = scene.world.biome_at(*scene.pos)
    if items.in_hand(inv, "spyglass") and (here in HIGH or (lm is not None and lm.kind in ("ruin", "stone"))):
        def survey(d: int):
            st.turn += ACT_HOURS
            if d <= 1:
                scene.write("The haze lies thick over the land: you make out nothing you did not know.")
                return
            far = sorted((math.dist(scene.pos, m.pos), m.pos, m) for m in scene.world.landmarks.values()
                         if m.kind in ("village", "town", "ruin", "stone") and not scene.located(m.pos)
                         and 4 < math.dist(scene.pos, m.pos) <= 18)
            seen = far[:d - 1]
            if not seen:
                scene.write("You sweep the land through the glass: nothing out there you do not know already.")
            for _dist, pos, m in seen:
                st.knowledge.append(f"noted:{pos[0]},{pos[1]}")
                scene.write(f"Through the glass you make out {scene.kind_of(pos)}, to the {scene.world.bearing(scene.pos, pos) or 'far'}.")
        out.append(Option("Survey the land through your spyglass", None, _step2(scene, Encounter(
            "The spyglass", "From up here the land lies open, if the air is clear.", kind="wild",
            options=[Option(f"Sweep the land, slowly ({ACT_HOURS}h)", "Perception", survey, items.bonus(inv, "spyglass"))]))))
    if items.in_hand(inv, "vessel"):
        for pl in scene.described_plants():
            if not any(w in pl.trait for w in ("sap", "resin", "drip", "sticky", "ooze")):
                continue
            m = materials.of_plant(scene.world.seed, pl)
            name = plant_ref(scene.codex, pl)
            raw = {"id": "material", "mat": m.id, "name": marks.plain(f"{name} {m.name.split()[-1]}"), "props": m.props, "rarity": "uncommon"}

            def sap(d: int, raw=raw, name=name):
                st.turn += ACT_HOURS
                if d <= 1:
                    scene.write(f"The {name} give you nothing but a sticky mess." if d else f"The sap of the {name} burns your hands.")
                    if not d:
                        wound(scene, epic(scene, heavy=False), f"Burnt by the sap of {name}.")
                    return
                thing = crafting.made(crafting.BY_PROCESS["distil"], raw, None, d)
                thing["name"] = marks.plain(f"sap of {name}")
                if pack.add_item(st, scene.write, thing):
                    scene.write(f"Drop by drop your vessel fills: {', '.join(f'{p} {v}' for p, v in thing['props'].items())}.")
            out.append(Option(f"Collect the sap of the {name} in your vessel", None, _step2(scene, Encounter(
                f"The {name}", f"The {name} weep where they are cut.", kind="wild",
                options=[Option(f"Cut, and wait for it to run ({ACT_HOURS}h)", "Calm", sap, items.bonus(inv, "vessel"))]))))
            break
    snare = items.bonus(inv, "snare")
    settled = lm is not None and lm.kind in ("village", "town")
    if snare and not settled:
        prey = [(h, sp) for h, sp, _p in scene.herds_near(scene.pos, 3) if sp.temperament != "aggressive" and sp.size != "large"]
        if prey:
            h, sp = prey[0]
            name = scene.creature_word(sp)

            def wait(d: int):
                st.turn += 6
                if d <= 1:
                    scene.write("Nothing comes to your snare but the wind." if d else
                                f"Something far bigger than a {name} comes to your snare, and finds you beside it.")
                    if not d:
                        wound(scene, epic(scene, heavy=False), "Torn apart beside a snare.")
                    return
                scene._find_meat = (name, SIZES[sp.size]["hp"] // 2 + 1) if not sp.machine else None
                scene._find_beast = sp
                scene.write(f"A {name} walks into your snare.")
                scene.queue_find(f"{sp.size}_creature", f"snare:{h.id}:{st.turn}", "What the snare caught.", d - 2)
            out.append(Option(f"Set your snare where the {plural(name)} pass", None, _step2(scene, _k("beast", Encounter(
                "Your snare", f"There are tracks of {plural(name)} all about.", options=[
                    Option("Set it and wait out of sight (6h)", "Instinct", wait, snare // 4)])))))
    return out


def teach(scene, p) -> list[str]:
    """What a person shows you of the land, by what their role sees (ecology.py): a healer the uses of a plant, a hunter
    the signs and call of a beast, a herder where a herd goes for the season. One thing each time, never twice."""
    eco, st = getattr(scene, "eco", None), scene.state
    if eco is None:
        return []
    near = [*scene.world.neighbours(*p.pos), p.pos]
    people = scene.world.cultures[p.people].name if scene.world.cultures else "the folk here"
    if p.role in ("healer", "keeper"):
        land = {scene.world.biome_at(*q) for q in near}
        plants = sorted((pl for pl in scene.flora if set(pl.biomes) & land and eco.years[pl.id].uses), key=lambda pl: pl.id)
        for pl in plants:
            if f"uses:{pl.id}" not in st.knowledge:
                st.knowledge.append(f"uses:{pl.id}")
                name = plant_ref(scene.codex, pl)
                line = eco.uses_text(pl.id, f"the {people}")
                if scene.codex is not None:
                    scene.codex.add(pl.id, str(name), line)
                    scene.codex.note(pl.id, eco.year_text(pl.id))
                return [f"{p.name} shows you the {name}: {marks.uncap(line)} {eco.year_text(pl.id)}"]
    if p.role in ("hunter", "herder", "ferryman"):
        beasts = sorted((sp for sp in scene.species.values() if sp.id in eco.ways and set(sp.biomes) & {scene.world.biome_at(*q) for q in near}),
                        key=lambda sp: (sp.temperament != "aggressive") if p.role == "hunter" else (not eco.ways[sp.id].away, sp.id))
        for sp in beasts:
            what = "ways" if p.role == "herder" and eco.ways[sp.id].away else "signs"
            if f"{what}:{sp.id}" in st.knowledge:
                continue
            scene._learn_ways(sp, what)
            name = scene.creature_word(sp)
            w = eco.ways[sp.id]
            if what == "ways":
                herd = next((h for h in scene.herds if h.species == sp.id and h.away is not None), None)
                if herd is not None:
                    scene._found_den(herd, herd.away)
                    way = scene.world.bearing(herd.home, herd.away) or "far side"
                    return [f"{p.name} tells you where the {plural(name)} go: in {w.away} they leave for grounds to the {way}, and come back after."]
            scene._learn_ways(sp, "call")
            return [f"{p.name} teaches you the signs of the {name}: {w.track}, {w.sign}, and its call, {w.call}."
                    + (f" It breeds in {w.breeds}: keep away from its young then." if sp.temperament != "skittish" else "")]
    return []


def _food_for(scene, sid: str):
    """Something in your pack this beast eats (ecology.py), or None."""
    eco = getattr(scene, "eco", None)
    if eco is None or sid not in eco.ways:
        return None
    plants = {i for k, i in eco.ways[sid].eats if k == "plant"}
    return next((it for it in scene.state.inventory if (it.get("plant") in plants) or
                 (it["id"] == "material" and str(it.get("mat", "")).removeprefix("m:") in plants)), None)


# --- the folk (folk.py): persons with a name, who know some things and believe others ------------------------------
def _folk_here(scene) -> list:
    """Who you could ask here: those who know a cause still open first, then the others; three at most."""
    from . import folk

    here = folk.at(scene.world, scene.pos)
    play = scene.saga
    knowers = set()
    if play is not None:
        for i, lk in enumerate(play.links()):
            node = play.cause_node(i)
            if lk.knower is not None and node is not None and not play.done(node):
                knowers.add(lk.knower.id)
    from .sim import play as sim_play

    here = [p for p in here if p.id in knowers or sim_play.alive(scene, p)]  # M42: the dead are not asked
    return sorted(here, key=lambda p: (p.id not in knowers, p.role != "elder", p.id))[:3]


def _folk_stat(p) -> str:
    return "Presence" if p.temper in ("proud", "stubborn", "greedy") else "Empathy"


def _about(scene) -> str:
    play = scene.saga
    if play is None or play.won() or play.lost():
        return "about this place"
    return "about what is wrong"


def meet(scene, p) -> None:
    """A person goes into the encyclopedia the first time you speak to them."""
    key = f"talked:{p.people}:"
    if f"{key}{p.id}" not in scene.state.deeds:
        scene.state.deeds.append(f"{key}{p.id}")
    from .sim import play as sim_play

    if sim_play.on():  # M47: who they are goes into the journal's People tab
        sim_play.met(scene, p)
    if scene.codex is None:
        return
    c = scene.world.cultures[p.people] if scene.world.cultures else None
    scene.codex.add(f"folk:{p.id}", str(p.name), p.look(c))
    scene.codex.note(f"folk:{p.id}", f"They would value something {p.want}.")


def _talk_to(scene, p) -> Callable[[int], None]:
    from . import causes

    def go(d: int) -> None:
        st = scene.state
        st.turn += ACT_HOURS
        meet(scene, p)
        regard = sim_play.regard_of(scene, p)  # M44: what they have heard of you
        if regard <= -40 and d <= 3:
            scene.write(f"{p.name} has heard what you did, and turns away without a word.")
            return
        if regard >= 30:
            scene.write(f"{p.name} greets you warmly: word of what you did has come before you.")
        if d <= 1:
            scene.write(f"{p.name} hears you out, then turns back to their work." if d else
                        f"{p.name} takes your questions badly, and the whole square watches you go.")
            return
        if signs.on() and signs.learn_want(st, p):  # M39: what they really value
            scene.write(f"{p.name} would value anything {p.want}.")
            st.quest_notes.append(marks.plain(f"{p.label()} values anything {p.want}."))
        if p.role == "healer" and deeds.cure(st):  # a long fever (deeds.py)
            scene.write(f"{p.name} looks in your eyes, feels your brow, and brews you something foul. By evening the fever breaks.")
        for line in teach(scene, p):  # what their role sees of the land (ecology.py)
            scene.write(line)
        for line in sim_play.news(scene, p):  # M42: what they have heard lately, true or not
            scene.write(line)
        play = scene.saga
        if play is None or play.won() or play.lost():
            scene.write(f"{p.name} talks about the weather, the harvest, the roads. They would value something {p.want}, if you have it.")
            return
        links = play.links()
        r = rng.stream(st.event_seed, "folk", p.id)
        open_ = [lk.knower for i, lk in enumerate(links) if lk.knower is not None and not play.done(play.cause_node(i))]
        said = causes.belief(scene.world, p, play.saga.problem, links, r, open_[0] if open_ else None)
        mine = [i for i, lk in enumerate(links) if lk.knower is not None and lk.knower.id == p.id]
        if mine:
            scene.write(f"{p.name} tells you what they have seen.")
            for i in mine:
                node = play.cause_node(i)
                if node is not None:
                    for line in play.learn(node, scene):
                        scene.write(line)
                        scene._note(line)
        else:
            scene.write(f"{p.name} says: {said}")
            st.quest_notes.append(f"{p.label()}, says: {said}")
            who = open_[0] if open_ else None
            if who is not None and who.id != p.id and who.pos != scene.pos and f"gossip:{who.pos[0]},{who.pos[1]}" not in st.knowledge:
                st.knowledge.append(f"gossip:{who.pos[0]},{who.pos[1]}")  # you are shown the way there
                scene.write(f"They tell you the way to {scene.place_label(who.pos)}, to the {scene.world.bearing(scene.pos, who.pos)}.")
        if scene.codex is not None:
            scene.codex.note(f"folk:{p.id}", f"On what is wrong: {said}")

    return go


def landing(scene) -> Encounter:
    """The first SOLVE: bringing the lander down. Its stores are the first LOOT."""
    planet = scene.world.planet

    def down(d: int):
        if d == 0:
            n = epic(scene) + 2
            scene.write("The lander hits hard, rolls and breaks open. You come to in the wreck, bleeding.")
            wound(scene, n, "Died in the wreck of the lander.")
        elif d == 1:
            wound(scene, 3, "Died in a rough landing.")
            scene.write("A rough landing: the hull groans, a crate splits open, your head hits the frame.")
        elif d == 2:
            scene.write("The lander settles with a lurch. Nothing broken.")
        else:
            scene.write("You bring it down soft as a leaf." if d == 3 else "A perfect landing, and the hold opens without a scratch.")

    steady = 2 if "stabilisers" in scene.state.unlocks else 0
    why = "stabilisers" if steady else ""
    air = f" through the {planet.air_word()} air" if planet is not None and hasattr(planet, "air_word") else ""
    sky = f" under {'an' if planet.sky[:1] in 'aeiou' else 'a'} {planet.sky} sky" if planet is not None else ""
    return Encounter("Landing", f"The lander shakes{air}{sky}. The ground comes up fast. How do you bring it down?",
                     [Option("Pick a clear patch and aim for it", "Perception", down, steady, why),
                      Option("Fly it down by hand", "Agility", down, steady, why),
                      Option("Leave it to the autopilot", "Luck", down, steady, why)],
                     source="lander", loot="You go through the lander's stores before you set out.", kind="landing")


# --- M43: what you do for a town of the living world ---------------------------------------------------------------------
def _gift(scene, lm, people, short):
    """Their granary is low: give them food you carry and know is safe. It goes into the granary (sim), and they remember."""
    st = scene.state
    if "hunger" not in short:
        return None
    food = [it for it in st.inventory if (it["id"] == "food" and (it.get("safe") or f"safe:{it.get('plant')}" in st.knowledge))
            or it["id"] == "rations"]
    if not food:
        return None
    worth = sum(it.get("food", 0) if it["id"] == "food" else 3 * it.get("uses", 1) for it in food)

    def give(d: int, keep: bool = False):
        st.turn += 1
        given = [it for it in food if not keep or it["id"] == "food"]
        n = sum(it.get("food", 0) if it["id"] == "food" else 3 * it.get("uses", 1) for it in given)
        for it in given:
            if it in st.inventory:
                st.inventory.remove(it)
        sim_play.act(scene, "give", town=sim_play.town_key(scene), food=round(n * 4))  # a helping feeds a house for a meal
        deeds.did(st, "helped", people, scene.world.cultures[people].name if people is not None else "")
        if people is not None:
            deeds.shift(st, people, 1)
        scene.write(f"You empty your bag into the granary of {lm.name}. It is not much against what they lack, "
                    f"but they will not forget who gave it.")

    days = short["hunger"]
    text = (f"The granary of {lm.name} holds {'nothing' if days < 0.5 else f'food for about {days:g} days'}. "
            f"What you carry would feed them for a few meals: worth about {worth}.")
    opts = [Option("Give them everything you carry that is safe to eat (1h)", None, give)]
    if any(it["id"] == "rations" for it in food) and any(it["id"] == "food" for it in food):
        opts.append(Option("Give them the food, and keep your rations (1h)", None, lambda d: give(d, True)))
    return Encounter(lm.name, text, opts, kind="people", people=people, yields=True)


def _tend(scene, lm, people, short):
    """The fever is in their houses: sit with the sick (Empathy), with something that heals if you carry it."""
    st = scene.state
    if not short.get("fever"):
        return None
    herb = max((m for m in st.inventory if m.get("id") == "material" and m["props"].get("healing", 0) >= 4),
               key=lambda m: m["props"]["healing"], default=None)

    def tend(d: int):
        st.turn += ACT_HOURS
        if d <= 1:
            scene.write("You do what you can, and it is not enough: the fever does not break in any of them.")
            if d == 0:
                scene.write("By evening you are shivering yourself.")
                st.ill_until = max(getattr(st, "ill_until", 0), st.turn + 48)
            return
        if herb is not None and herb in st.inventory:
            st.inventory.remove(herb)
        cured = sim_play.act(scene, "heal", town=sim_play.town_key(scene), n={2: 1, 3: 2, 4: 3}[d] + (herb is not None))
        n = len([c for c in cured.split(",") if c])
        deeds.did(st, "helped", people, scene.world.cultures[people].name if people is not None else "")
        if people is not None and n:
            deeds.shift(st, people, 1)
        scene.write(f"You sit with the sick of {lm.name} through the worst of it. "
                    + (f"By morning the fever has broken in {'one of them' if n == 1 else f'{n} of them'}." if n else
                       "They are resting easier, but none of them is out of it."))

    label = (f"Sit with them, with your {herb['name']} ({ACT_HOURS}h)" if herb is not None else
             f"Sit with them, with nothing but water and patience ({ACT_HOURS}h)")
    text = f"The fever is in {short['fever']} of the folk of {lm.name}. Their families keep the doors shut."
    return Encounter(lm.name, text, [Option(label, "Empathy", tend, 2 if herb is not None else -2)], kind="people",
                     people=people, yields=True)


def _steal(scene, lm, people, what: str):
    """M44: take food from a town's granary by night [Stealth] or its stalls [Agility]. Seen, and the town knows it was you."""
    from . import pack as pack_mod

    st = scene.state

    def go(d: int):
        st.turn += ACT_HOURS
        st.claimed.append(f"stole:{lm.name!s}:{st.turn // 24}")
        n = {0: 0, 1: 0, 2: 4, 3: 6, 4: 10}[d]
        seen = d <= 2
        sim_play.act(scene, "steal", town=sim_play.town_key(scene), what=what, n=n * 3, seen=seen)
        if n:
            food = {"id": "food", "name": f"{'sack' if n > 6 else 'bundle'} of stolen {'grain' if what == 'granary' else 'food'}",
                    "food": n, "safe": True, "uses": 1}
            pack_mod.add_item(st, scene.write, food)
        if seen:
            deeds.did(st, "robbed", people, scene.world.cultures[people].name if people is not None else "")
            deeds.shift(st, people, -1)
        if d == 4:
            scene.write("Nobody sees you come and nobody sees you go. In the morning they will count and count again.")
        elif d == 3:
            scene.write("You get away with it. A dog barks, and then is quiet.")
        elif d == 2:
            scene.write("You get away with it, but a face at a window saw you. By morning the whole town will know.")
        elif d == 1:
            scene.write("A shout goes up before you have anything. You run, and they know your face now.")
        else:
            scene.write("They catch you at it. They beat you and throw you out of the gate.")
            wound(scene, 3, "Beaten for a thief.")
            deeds.shift(st, people, -1)
            st.claimed.append(f"banned:{lm.name!s}")

    opt = (Option(f"Slip into the granary after dark ({ACT_HOURS}h)", "Stealth", go) if what == "granary" else
           Option(f"Take what you can while the stallholders look away ({ACT_HOURS}h)", "Agility", go))
    text = (f"The granary of {lm.name} is a dark shape at the edge of the square. What is in it is all they have."
            if what == "granary" else f"The stalls of {lm.name} are crowded; nobody watches every basket.")
    return Encounter(lm.name, text, [opt], kind="people", people=people, yields=True)


def _rob(scene, trader):
    """M44: rob a trader of the living world on the road. They will know your face, and say so in every town."""
    from . import pack as pack_mod

    st = scene.state

    def go(d: int):
        st.turn += 1
        if d <= 1:
            scene.write(f"{trader.name} is quicker than you thought, and fights like one who has been robbed before.")
            wound(scene, 3 if d else 6, "Killed robbing a trader.")
            deeds.did(st, "robbed", trader.people, scene.world.cultures[trader.people].name if scene.world.cultures else "")
            return
        got = sim_play.rob(scene, trader)
        food = sum(int(float(x.split(":")[1])) for x in got.split(",") if x.startswith("food:")) if got else 0
        coin = sum(int(float(x.split(":")[1])) for x in got.split(",") if x.startswith("coin:")) if got else 0
        from . import economy

        if coin and scene.world.cultures:
            economy.add(st, trader.people, coin)
        if food:
            pack_mod.add_item(st, scene.write, {"id": "food", "name": "a trader's provisions", "food": min(8, food), "safe": True,
                                                "uses": 1})
        deeds.did(st, "robbed", trader.people, scene.world.cultures[trader.people].name if scene.world.cultures else "")
        deeds.shift(st, trader.people, -1)
        scene.write(f"You take what {trader.name} carries" + (f": {coin} in coin" if coin else "") + ". "
                    f"{trader.name} looks at you a long while before going on: they will know your face in every town.")

    return Encounter(f"{trader.name}, on the road", f"{trader.name}, a trader, is on the road beside you, alone, with a laden pack.",
                     [Option("Take the pack by force (1h)", "Courage", go), Option("Threaten and see (1h)", "Presence", go)],
                     kind="people", people=trader.people, yields=True)
