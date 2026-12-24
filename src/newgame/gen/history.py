"""The past of a site: some three hundred years of what its peoples did, rationalised, never scripted.

After Caves of Qud: each turn a deed is picked among those the state allows (a people with a
grown town founds another on free good land; two neighbours go to war; a lean town is left;
a ruin is built on again; a people learns bronze when its land has ore and its years are
enough), then given its cause from the state of those involved (revenge for a burning they
remember, a sacred thing held by the others, land both want, a lean year). If the state holds
no cause, one is made up and written into the past first (a bride refused), so every deed has
a reason that the tellers can give or deny.

Every deed is an entity of kind "past" (verb, year, who did it, to whom, where, why, who led
it, what was taken); every town that stood and fell is a ruin, a place you can walk to; every
great thing made is a relic, kept in a town or lost in a ruin. The present is where the history
stops: the towns standing, their peoples, who lives among whom and what they feel for each other.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from ..core.known import BROAD
from ..core.rng import stream
from ..core.store import Store
from ..data import peoples as D
from . import biomes as B
from . import peoples as P
from .land import Land
from .tongue import Namer

GAP = 9             # tiles between sites at least
SITES = 14          # good spots for a town, at most
MAX_TOWNS = 8       # towns standing at once
MIN_TOWNS = 3


@dataclass
class Site:
    i: int
    x: int
    y: int
    score: float
    cap: int                                 # how big it can grow (1..8)
    people: str = ""                         # who holds it now
    state: str = "empty"                     # empty, town, ruin
    name: str = ""
    names: list[tuple[str, str, int]] = field(default_factory=list)   # (people, name, year) it was called
    size: int = 0
    founded: int = -1
    fell: int = -1
    fate: str = ""                           # a ruin's: burned, left, old
    mix: dict[str, float] = field(default_factory=dict)              # other peoples living there
    older: str = ""                          # what stood here before ("gone": the ones before; a people)


@dataclass
class Deed:
    verb: str
    year: int
    a: str                                   # the people who did it
    site: int = -1
    b: str = ""                              # the people it was done to
    cause: str = ""
    leader: str = ""                         # a name in the doers' tongue
    whom: str = ""                           # a name in the others' tongue (a bride, a leader who fell)
    relic: int = -1
    frm: int = -1                            # the town they came from
    dead: int = 0
    level: str = ""
    stone: int = -1                          # the stone raised to it
    old_name: str = ""                       # what the town was called before it was taken
    why: int = -1                            # the deed it answered


@dataclass
class Relic:
    what: str
    gloss: str
    name: str
    made_by: str
    made: int
    maker: str
    at: int                                  # a site
    lost: bool = False                       # under a ruin's stones
    taken: int = -1                          # the deed that carried it off


@dataclass
class Stone:
    x: int
    y: int
    deed: int
    by: str


@dataclass
class History:
    years: int
    sites: list[Site]
    deeds: list[Deed]
    relics: list[Relic]
    stones: list[Stone]
    first: dict[str, int]                    # each people's first year (they count from it)
    feeling: dict[tuple[str, str], float]    # what a people feels for another now (- hate, + friendship)

    def living(self) -> list[Site]:
        return [s for s in self.sites if s.state == "town"]


class _Run:
    def __init__(self, seed: int, land: Land, store: Store, peoples: list[str], namers: dict[str, Namer],
                 sites: list[Site]) -> None:
        self.seed, self.land, self.store = seed, land, store
        self.peoples, self.namers = peoples, namers
        self.rng = stream(seed, "history")
        self.year = 0
        self.deeds: list[Deed] = []
        self.relics: list[Relic] = []
        self.stones: list[Stone] = []
        self.first: dict[str, int] = {}
        self.wrongs: dict[tuple[str, str], list[tuple[int, float]]] = {}     # (by, to) -> (year, weight)
        self.sites = sites
        self.pending: list[tuple[int, str, Site]] = []

    def dist(self, a: Site, b: Site) -> float:
        return math.hypot(a.x - b.x, a.y - b.y)

    def towns(self, people: str = "") -> list[Site]:
        return [s for s in self.sites if s.state == "town" and (not people or s.people == people)]

    def seat(self, people: str) -> Site | None:
        own = self.towns(people)
        return max(own, key=lambda s: (s.size, -s.founded)) if own else None

    def name(self, people: str, syllables: int | None = None) -> str:
        return self.namers[people](syllables)

    def grudge(self, by: str, to: str) -> float:
        """How much ``to`` holds against ``by`` now: old wrongs fade."""
        return sum(w * math.exp(-(self.year - y) / 90) for y, w in self.wrongs.get((by, to), ()))

    def feeling(self, a: str, b: str) -> float:
        return -self.grudge(b, a) + 0.5 * sum(1 for d in self.deeds if d.verb in ("peace", "wed") and {d.a, d.b} == {a, b}
                                              and self.year - d.year < 120)

    def wrong(self, by: str, to: str, weight: float) -> None:
        self.wrongs.setdefault((by, to), []).append((self.year, weight))

    def add(self, deed: Deed) -> int:
        self.deeds.append(deed)
        return len(self.deeds) - 1

    # ------------------------------------------------------------------------------------- the start
    def begin(self) -> None:
        rng = self.rng
        # the ones before: one or two ruins older than any song
        gone = next(p for p in self.store.of_kind("people") if self.store.get(p, "gone"))
        olds = rng.sample(self.sites[len(self.sites) // 3:], min(len(self.sites) // 3, rng.choice((1, 1, 2))))
        for s in olds:
            s.state, s.fate, s.people = "ruin", "old", gone
            s.name = self.name(gone)
            s.names.append((gone, s.name, -999))
            what, gloss = rng.choice(D.GONE_RELICS)
            self.relics.append(Relic(what, gloss, self.name(gone, 2), gone, -999, "", s.i, lost=True))
        free = [s for s in self.sites if s.state == "empty"]
        seats: list[Site] = []
        for people in self.peoples:
            if not free:
                break
            if not seats:
                s = max(free, key=lambda s: s.score)
            else:
                s = max(free, key=lambda s: min(self.dist(s, t) for t in seats) * (0.6 + s.score / 100))
            seats.append(s)
            free.remove(s)
            year = 0 if not self.first else rng.randrange(0, 36, D.TURN)
            self.first[people] = year
            P.settle(self.seed, self.land, self.store, people, (s.x, s.y))
            self.pending.append((year, people, s))

    def arrive(self) -> None:
        """Peoples come to the land in their own years: each founds its first town."""
        for item in list(self.pending):
            year, people, s = item
            if year <= self.year:
                self.pending.remove(item)
                if s.state != "empty":
                    s = max((t for t in self.sites if t.state == "empty"), key=lambda t: t.score, default=None)
                    if s is None:
                        continue
                self._found(s, people, self.year, frm=-1)
                self.deeds[-1].verb = "came"

    def _found(self, s: Site, people: str, year: int, frm: int) -> int:
        old = s.state == "ruin"
        if old:
            s.older = s.people
            for r in self.relics:
                if r.lost and r.at == s.i:
                    r.lost = False          # dug up when they built on the old stones; theirs now
        s.state, s.people, s.size, s.founded, s.fell, s.fate = "town", people, 1, year, -1, ""
        s.mix = {}
        s.name = self.name(people)
        s.names.append((people, s.name, year))
        verb = "rebuilt" if old else "founded"
        return self.add(Deed(verb, year, people, s.i, b=s.older if old else "", leader=self.name(people), frm=frm))

    # --------------------------------------------------------------------------------------- deeds
    def candidates(self) -> list[tuple[float, str, tuple]]:
        out: list[tuple[float, str, tuple]] = []
        W = D.WEIGHTS
        towns = self.towns()
        living = sorted({s.people for s in towns})
        for people in living:
            if len(towns) < MAX_TOWNS:
                own = self.towns(people)
                for t in own:
                    if t.size < 3:
                        continue
                    for s in self.sites:
                        if s.state == "empty" and self.dist(s, t) <= D.REACH:
                            others = [o for o in towns if o.people != people]
                            if others and min(self.dist(s, o) for o in others) < 6:
                                continue
                            out.append((W["found"] * s.score / 100 / max(1, len(own)), "found", (people, t.i, s.i)))
            nxt = P.can_learn(self.store, people, self.year - self.first[people])
            if nxt and max(t.size for t in self.towns(people)) >= (3 if nxt == "bronze" else 5):
                out.append((W["learn"], "learn", (people, nxt)))
            own = self.towns(people)
            if len([r for r in self.relics if r.made_by == people]) < 2:
                for t in own:
                    if t.size >= 4 and not any(r.at == t.i for r in self.relics):
                        out.append((W["make"] / len(own), "make", (people, t.i)))
        for a in living:
            for b in living:
                if a == b:
                    continue
                ta, tb = self.towns(a), self.towns(b)
                d = min(self.dist(x, y) for x in ta for y in tb)
                if d > D.NEAR:
                    continue
                feel = self.feeling(a, b)
                out.append((W["war"] * (1 + max(0.0, -feel)) * (1.4 - d / D.NEAR), "war", (a, b)))
                if a < b and feel < -0.5:
                    out.append((W["peace"] * min(3.0, -feel), "peace", (a, b)))
                if feel >= 0:
                    for t in tb:
                        if t.size >= 2:
                            src = [x for x in ta if x.size >= 4 and self.dist(x, t) <= D.NEAR]
                            if src:
                                out.append((W["migrate"] / len(tb), "migrate", (a, src[0].i, t.i)))
        if len(towns) > MIN_TOWNS:
            for t in towns:
                if t.size <= 2 and t.cap <= 4 and len(self.towns(t.people)) > 1:
                    out.append((W["abandon"], "abandon", (t.i,)))
        if len(towns) < MAX_TOWNS:
            for s in self.sites:
                if s.state != "ruin" or (s.fate != "old" and self.year - s.fell < 40) or (s.fate == "old" and self.year < 120):
                    continue
                near = [t for t in towns if self.dist(s, t) <= D.REACH and t.size >= 2]
                if near:
                    t = min(near, key=lambda t: self.dist(s, t))
                    w = W["rebuild"] * (2.5 if len(towns) <= MIN_TOWNS else 1.0) * (0.15 if s.fate == "old" else 1.0)
                    out.append((w, "rebuild", (t.people, t.i, s.i)))
        return out

    def turn(self) -> None:
        for t in self.towns():
            if t.size < t.cap and self.rng.random() < 0.55:
                t.size += 1
        if self.rng.random() < 0.3:
            return
        options = self.candidates()
        if not options:
            return
        # each kind of deed weighs as its data says (war and peace by how bitter things are), shared among its cases
        total: dict[str, float] = {}
        top: dict[str, float] = {}
        for w, kind, _ in options:
            total[kind] = total.get(kind, 0.0) + w
            top[kind] = max(top.get(kind, 0.0), w)
        weights = [w / total[kind] * D.WEIGHTS[kind] * (top[kind] if kind in ("war", "peace") else 1.0)
                   for w, kind, _ in options]
        _, kind, args = self.rng.choices(options, weights=weights)[0]
        getattr(self, f"do_{kind}")(*args)

    def do_found(self, people: str, frm: int, to: int) -> None:
        self.sites[frm].size -= 1
        self._found(self.sites[to], people, self.year, frm)

    def do_rebuild(self, people: str, frm: int, to: int) -> None:
        self.sites[frm].size = max(1, self.sites[frm].size - 1)
        self._found(self.sites[to], people, self.year, frm)

    def do_learn(self, people: str, level: str) -> None:
        self.store.set(people, "level", level)
        P.homes(self.store, people)
        seat = self.seat(people)
        self.add(Deed("learned", self.year, people, seat.i if seat else -1, level=level, leader=self.name(people)))

    def do_make(self, people: str, at: int) -> None:
        what, gloss = P.relic_kind(self.store, people, self.rng)
        maker = self.name(people)
        self.relics.append(Relic(what, gloss, self.name(people, 2), people, self.year, maker, at))
        self.add(Deed("made", self.year, people, at, relic=len(self.relics) - 1, leader=maker))

    def do_migrate(self, people: str, frm: int, to: int) -> None:
        t = self.sites[to]
        t.mix[people] = min(0.4, t.mix.get(people, 0.0) + 0.15)
        self.sites[frm].size -= 1
        self.add(Deed("moved", self.year, people, to, b=t.people, frm=frm, leader=self.name(people)))

    def do_abandon(self, at: int) -> None:
        s = self.sites[at]
        cause = self.rng.choice(("fever", "drought", "hunger"))
        s.state, s.fate, s.fell = "ruin", "left", self.year
        self._flee(s, s.people)
        self.add(Deed("left", self.year, s.people, at, cause=cause, leader=self.name(s.people)))

    def do_peace(self, a: str, b: str) -> None:
        ta, tb = self.towns(a), self.towns(b)
        x, y = min(((p, q) for p in ta for q in tb), key=lambda pq: self.dist(*pq))
        stone = self._stone((x.x + y.x) // 2, (x.y + y.y) // 2, by=a)
        i = self.add(Deed("peace", self.year, a, x.i, b=b, leader=self.name(a), whom=self.name(b), stone=stone))
        if stone >= 0:
            self.stones[stone].deed = i
        if self.rng.random() < 0.5:
            self.add(Deed("wed", self.year, a, y.i, b=b, leader=self.name(a), whom=self.name(b), why=i))
        self.wrongs.pop((a, b), None)
        self.wrongs.pop((b, a), None)

    def _why_war(self, a: str, b: str) -> tuple[str, int]:
        """The cause of a war, from the state; made up and written into the past if none is there."""
        past = [i for i, d in enumerate(self.deeds) if d.a == b and d.b == a and d.verb in ("burned", "took")
                and self.year - d.year < 150]
        if past:
            return "revenge", past[-1]
        held = [r for r in self.relics if r.made_by == a and self.sites[r.at].people == b and not r.lost]
        if held:
            return "relic", held[0].taken
        ta, tb = self.towns(a), self.towns(b)
        between = [s for s in self.sites if s.state == "empty"
                   and min(self.dist(s, t) for t in ta) < D.REACH and min(self.dist(s, t) for t in tb) < D.REACH]
        if between and self.rng.random() < 0.6:
            return "land", -1
        if self.rng.random() < 0.45:
            return "hunger", -1
        # nothing in the state: a slight is written into the past first
        i = self.add(Deed("refused", self.year - self.rng.randint(1, 5), b, tb[0].i, b=a,
                          leader=self.name(b), whom=self.name(a)))
        return "insult", i

    def do_war(self, a: str, b: str) -> None:
        rng = self.rng
        ta, tb = self.towns(a), self.towns(b)
        target = min(tb, key=lambda t: min(self.dist(t, s) for s in ta))
        cause, why = self._why_war(a, b)
        strength = sum(s.size for s in ta if self.dist(s, target) < D.NEAR * 1.3) + rng.uniform(0, 4)
        guard = target.size * 1.4 + sum(s.size for s in tb if s is not target and self.dist(s, target) < 12) * 0.5 \
            + rng.uniform(0, 4)
        if len(tb) == 1:
            guard *= 1.6                      # a people fights hardest for its last town
        leader = self.name(a)
        if strength <= guard:
            self.add(Deed("repulsed", self.year, a, target.i, b=b, cause=cause, leader=leader, whom=self.name(b),
                          dead=rng.randint(3, 20), why=why))
            self.wrong(a, b, 0.8)
            self.wrong(b, a, 0.4)
            return
        last = len(tb) == 1 or len(self.towns()) <= MIN_TOWNS
        burn = not last and rng.random() < (0.6 if cause == "revenge" else 0.35)
        dead = rng.randint(5, 25) * (2 if burn else 1)
        held = [k for k, r in enumerate(self.relics) if r.at == target.i and not r.lost]
        if burn:
            i = self.add(Deed("burned", self.year, a, target.i, b=b, cause=cause, leader=leader, whom=self.name(b),
                              dead=dead, why=why))
            target.state, target.fate, target.fell = "ruin", "burned", self.year
            self._flee(target, b)
            self.wrong(a, b, 3.0)
        else:
            old = target.name
            i = self.add(Deed("took", self.year, a, target.i, b=b, cause=cause, leader=leader, whom=self.name(b),
                              dead=dead, why=why))
            target.mix = {b: 0.35, **{k: v for k, v in target.mix.items() if k != a}}
            target.people = a
            if rng.random() < 0.5:
                target.name = self.name(a)
                target.names.append((a, target.name, self.year))
                self.deeds[i].old_name = old
            self.wrong(a, b, 2.0)
        seat = self.seat(a)
        for k in held:
            r = self.relics[k]
            if seat is not None and (not burn or rng.random() < 0.55):
                r.at, r.taken = seat.i, i
            else:
                r.lost, r.taken = True, i
            self.deeds[i].relic = k
        if not burn and rng.random() < 0.4 or burn and rng.random() < 0.25:
            near = seat or target
            stone = self._stone(near.x, near.y, by=a, deed=i)
            self.deeds[i].stone = stone

    def _flee(self, s: Site, people: str) -> None:
        own = [t for t in self.towns(people) if t is not s]
        if own:
            to = min(own, key=lambda t: self.dist(t, s))
            to.size = min(to.cap + 1, to.size + max(1, s.size // 2))
        s.size = 0

    def _stone(self, x: int, y: int, by: str, deed: int = -1) -> int:
        """A standing stone on open ground near (x, y), away from towns."""
        land = self.land
        rng = stream(self.seed, "history", "stone", len(self.stones))
        best = None
        for _ in range(40):
            sx, sy = x + rng.randint(-4, 4), y + rng.randint(-4, 4)
            if not (2 <= sx < land.w - 2 and 2 <= sy < land.h - 2) or land.water[sy, sx] or land.river[sy, sx]:
                continue
            if not B.BIOMES[int(land.biome[sy, sx])].open or any(max(abs(sx - s.x), abs(sy - s.y)) < 2 for s in self.sites):
                continue
            if any((st.x, st.y) == (sx, sy) for st in self.stones):
                continue
            best = (sx, sy)
            break
        if best is None:
            return -1
        self.stones.append(Stone(best[0], best[1], deed, by))
        return len(self.stones) - 1

    def run(self, years: int) -> None:
        self.begin()
        self.arrive()
        while self.year + D.TURN <= years:          # the last turn ends by the present, never after it
            self.year += D.TURN
            self.arrive()
            self.turn()
        self.year = years


def sites(seed: int, land: Land, score: np.ndarray) -> list[Site]:
    """The good spots for a town, far enough apart to farm round each: where the history can build."""
    rng = stream(seed, "history", "sites")
    flat = [(float(score[y, x]) + rng.random() * 6, x, y) for y in range(land.h) for x in range(land.w) if score[y, x] > 0]
    flat.sort(reverse=True)
    chosen: list[tuple[float, int, int]] = []
    for s, x, y in flat:
        if len(chosen) >= SITES:
            break
        if all(max(abs(x - a), abs(y - b)) >= GAP for _, a, b in chosen):
            chosen.append((s, x, y))
    best = max((s for s, *_ in chosen), default=1.0)
    return [Site(i, x, y, s, max(2, min(8, round(2 + 6 * (s / best) ** 2)))) for i, (s, x, y) in enumerate(chosen)]


def peoples_for(seed: int, spots: list[Site]) -> int:
    """How many peoples came to the land: none to an empty land, fewer to a small one."""
    if not spots:
        return 0
    want = stream(seed, "peoples", "count").choice((2, 2, 3, 3, 3, 4))
    return max(1, min(want, (len(spots) + 1) // 3))


def build(seed: int, land: Land, store: Store, peoples: list[str], namers: dict[str, Namer], spots: list[Site]) -> History:
    rng = stream(seed, "history", "length")
    years = rng.randint(*D.YEARS)
    run = _Run(seed, land, store, peoples, namers, spots)
    run.run(years)
    feeling = {(a, b): round(run.feeling(a, b), 2) for a in peoples for b in peoples if a != b}
    return History(years, run.sites, run.deeds, run.relics, run.stones, run.first, feeling)


def write(seed: int, land: Land, store: Store, h: History, town_ids: dict[int, str]) -> None:
    """Put the past in the store: ruins and stones as places, relics, and every deed."""
    site_id: dict[int, str] = dict(town_ids)
    for s in h.sites:
        if s.state != "ruin":
            continue
        rid = store.new("place", type="ruin", x=s.x, y=s.y, height=round(float(land.height[s.y, s.x])), seen_by=BROAD,
                        size="great" if s.cap >= 6 else "middling" if s.cap >= 3 else "small", fate=s.fate,
                        name=s.name, people=s.people, fell=s.fell, names=tuple(s.names), older=s.older,
                        look=store.get(s.people, "look", "") if s.fate == "old" else "",
                        hidden=("name", "people", "fell", "names", "older"))
        site_id[s.i] = rid
        _things(seed, store, rid, s, h)
    for s in h.sites:
        if s.i in town_ids:
            store.put(town_ids[s.i], founded=s.founded, names=tuple(s.names), older=s.older,
                      mix=tuple(sorted(s.mix.items())))
    stone_id: dict[int, str] = {}
    for k, st in enumerate(h.stones):
        stone_id[k] = store.new("place", type="stone", x=st.x, y=st.y, height=round(float(land.height[st.y, st.x])),
                                seen_by=BROAD, by=st.by, hidden=("deed", "by"))
    relic_id: dict[int, str] = {}
    for k, r in enumerate(h.relics):
        relic_id[k] = store.new("relic", what=r.what, gloss=r.gloss, name=r.name, made_by=r.made_by, made=r.made,
                                maker=r.maker, at=site_id.get(r.at, ""), lost=r.lost)
    deed_id: dict[int, str] = {}
    for k, d in enumerate(h.deeds):
        deed_id[k] = store.new("past", verb=d.verb, year=d.year, ago=h.years - d.year, a=d.a, b=d.b,
                               at=site_id.get(d.site, ""), cause=d.cause, leader=d.leader, whom=d.whom,
                               relic=relic_id.get(d.relic, ""), frm=site_id.get(d.frm, ""), dead=d.dead, level=d.level,
                               stone=stone_id.get(d.stone, ""), old_name=d.old_name)
    for k, d in enumerate(h.deeds):
        if d.why >= 0:
            store.set(deed_id[k], "why", deed_id[d.why])
    for k, st in enumerate(h.stones):
        if st.deed >= 0:
            store.set(stone_id[k], "deed", deed_id[st.deed])
    for k, r in enumerate(h.relics):
        if r.taken >= 0:
            store.set(relic_id[k], "taken", deed_id[r.taken])
    for people, first in h.first.items():
        store.set(people, "first", first)
    for (a, b), v in h.feeling.items():
        store.set(a, f"feels:{b}", v)
    store.put("history", kind="history", years=h.years)


def _things(seed: int, store: Store, rid: str, s: Site, h: History) -> None:
    """What lies in a ruin, deepest last: the things of those who lived there, and any relic lost in it."""
    rng = stream(seed, "history", "things", s.i)
    people = s.people
    out: list[tuple[str, str]] = []
    if s.fate == "old":
        out += [(f"gone:{k}", t) for k, t in enumerate(rng.sample(D.GONE_THINGS, 2))]
    else:
        craft = store.get(people, "craft")
        if craft in D.THINGS:
            out.append((f"{craft}:{int(s.fate == 'burned')}", D.THINGS[craft][s.fate == "burned"]))
        level = store.get(people, "level")
        if level in D.LEVEL_THINGS and rng.random() < 0.7:
            out.append((level, D.LEVEL_THINGS[level]))
        out.append((f"common:{s.i}", rng.choice(D.COMMON_THINGS)))
    for depth, (key, name) in enumerate(out):
        store.new("find", at=rid, of=f"thing:{key}:{s.i}", name=name, made_by=people, depth=depth)
    for k, r in enumerate(h.relics):
        if r.lost and r.at == s.i:
            store.new("find", at=rid, of=f"relic:{k}", name=r.gloss, made_by=r.made_by, depth=len(out), relic=True)


def counted(store: Store, people: str, year: int) -> int:
    """The year of a deed as a people counts it: from their first town."""
    return year - store.get(people, "first", 0) + 1


def ruins_of(store: Store) -> list[str]:
    return [e for e in store.of_kind("place") if store.get(e, "type") == "ruin"]

