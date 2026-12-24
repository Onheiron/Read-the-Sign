"""A quest: a real person's trouble, the ways to mend it, and the steps of each way as a graph.

Built in three passes, after Doran & Parberry and Dormans:
1. the trouble (story.troubles) names the giver and why they ask;
2. each strategy of that trouble (data.quests) is expanded symbol by symbol; each symbol is a
   rule of story.registry, declared with its kind (story/kinds): ``<learn F>`` is nothing if you
   know F, else asking someone who truly knows it (one of two, when two do: two routes);
   ``<have I>`` is nothing if you carry it, else getting it where it really is; a knower may
   want a favour first;
3. the steps are cast onto real people, herds, plants and towns, with thresholds (alive,
   grown, well, reachable, really able); a role is cast by the trouble's kind (``cast_<role>``)
   or here; a strategy that cannot be cast is left out.

This module names no kind of trouble: what is particular to one lives in its own module.

Each step needs others first (``needs`` is a list of alternatives, each a list of steps
that must all be done): the locks and keys of the mission graph. The goal needs any way's
last step, and is reached in the world's own terms (story.progress). story.validate proves
the graph can be finished before it is given.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field

import numpy as np

from ..core.known import Known
from ..core.rng import stream
from ..data import quests as D
from ..gen.ways import hours_from
from ..sim.engine import T
from .registry import FACTS, KINDS, RULES
from .troubles import Trouble, hale

Dnf = tuple[tuple[str, ...], ...]       # alternatives, each a set of steps all needed
TRUE: Dnf = ((),)                       # nothing needed
FALSE: Dnf = ()                         # cannot be had
MAX_ALTS = 6


@dataclass
class Step:
    id: str
    verb: str
    roles: dict[str, object]
    at: str                              # a town, "herd:..", "plant:.." (where it grows), "" anywhere
    needs: Dnf = TRUE
    stat: str = ""
    dc: int = 0
    hours: float = 1.0
    way: str = ""                        # the first way it was made for
    rule: str = ""                       # the rule of the grammar that made it (story.registry)


@dataclass
class Quest:
    id: str
    trouble: Trouble
    hour: float                          # when it was given
    steps: dict[str, Step] = field(default_factory=dict)
    ways: dict[str, str] = field(default_factory=dict)      # way -> its last step
    cast: dict[str, object] = field(default_factory=dict)    # every role, as cast
    closed: set[str] = field(default_factory=set)            # steps that can no longer be done
    status: str = "open"                                     # open, mended, passed (mended without you), lost

    @property
    def kind(self) -> str:
        return self.trouble.kind

    @property
    def town(self) -> str:
        return self.trouble.town

    @property
    def giver(self) -> str:
        return self.trouble.giver

    @property
    def goal_needs(self) -> Dnf:
        return tuple((last,) for last in self.ways.values())


def and_(*parts: Dnf) -> Dnf:
    out: list[tuple[str, ...]] = [()]
    for p in parts:
        if not p:
            return FALSE
        out = [tuple(dict.fromkeys(a + b)) for a in out for b in p]
    seen = list(dict.fromkeys(out))
    return tuple(seen[:MAX_ALTS])


def or_(*parts: Dnf) -> Dnf:
    out: list[tuple[str, ...]] = []
    for p in parts:
        if p == TRUE:
            return TRUE
        out += [c for c in p if c not in out]
    return tuple(out[:MAX_ALTS])


class CastFailed(Exception):
    """A role could not be cast: the strategy is left out."""


class Builder:
    def __init__(self, world, known: Known, trouble: Trouble, qid: str, variant: int = 0) -> None:
        self.world, self.known, self.trouble = world, known, trouble
        self.sim = world.sim
        self.st = world.store
        self.q = Quest(qid, trouble, world.hour)
        self.rng: random.Random = stream(world.seed, "quest", trouble.key, variant)
        self.t = self.sim.town_of[trouble.town]
        self.reach = reach_from(world)
        self.way = ""
        self.depth = 0          # favours asked inside a favour: none
        self.jitter: dict[int, float] = {}
        self.kind = KINDS[trouble.kind]

    # casting --------------------------------------------------------------------------------
    def reachable(self, x: int, y: int) -> bool:
        return bool(np.isfinite(self.reach[y, x]))

    def town_ok(self, tid: str) -> bool:
        return self.reachable(self.st.get(tid, "x"), self.st.get(tid, "y"))

    def person_ok(self, pid: str, *, home: bool = True) -> bool:
        i = self.sim.row[pid]
        if not hale(self.sim, i) or self.sim.trade[i] == T["child"] or i in self.sim.trips:
            return False
        return self.town_ok(self.sim.towns[int(self.sim.home[i] if home else self.sim.at[i])])

    def town_of(self, pid: str) -> str:
        return self.sim.towns[int(self.sim.home[self.sim.row[pid]])]

    def near(self, rows: list[int]) -> list[int]:
        """Rows by how far their town lies from the troubled one, this town first."""
        st, sim = self.st, self.sim
        tx, ty = st.get(self.trouble.town, "x"), st.get(self.trouble.town, "y")

        def d(i: int) -> float:
            t = sim.towns[int(sim.home[i])]
            if i not in self.jitter:
                self.jitter[i] = stream(self.world.seed, "near", self.trouble.key, i).random() * 0.5
            return math.hypot(st.get(t, "x") - tx, st.get(t, "y") - ty) + self.jitter[i]
        return sorted(rows, key=d)

    def knowers(self, trades: tuple[str, ...], *, exclude: tuple[str, ...] = (), k: int = 2,
                fact: str = "", about: str = "") -> list[str]:
        sim = self.sim
        busy = {self.trouble.giver, *exclude}
        rows = [int(i) for i in np.nonzero(sim.alive & np.isin(sim.trade, [T[t] for t in trades]))[0]]
        rows = [i for i in self.near(rows) if sim.ids[i] not in busy and self.person_ok(sim.ids[i])
                and (not fact or FACTS[fact].knows(self.world, sim.ids[i], about))]
        return [sim.ids[i] for i in rows[:k]]

    def herd_ok(self, h: str) -> bool:
        return self.st.get(h, "count") > 0 and self.reachable(self.st.get(h, "x"), self.st.get(h, "y"))

    def plant_spot(self, pid: str) -> tuple[int, int] | None:
        """The nearest tile to the town, that can be walked to, where the plant grows."""
        life = self.world.life
        k = life.plants.index(pid)
        ys, xs = np.nonzero(life.grows[k] & np.isfinite(self.reach))
        if not len(xs):
            return None
        tx, ty = self.st.get(self.trouble.town, "x"), self.st.get(self.trouble.town, "y")
        j = int(np.argmin(np.hypot(xs - tx, ys - ty)))
        if math.hypot(xs[j] - tx, ys[j] - ty) > 18:
            return None
        return int(xs[j]), int(ys[j])

    def role(self, name: str) -> object:
        """Cast a role once; the same name is the same entity throughout the quest."""
        if name in self.q.cast:
            return self.q.cast[name]
        own = getattr(self.kind, f"cast_{name}", None)
        if own is not None:
            value = own(self)
        elif name.startswith("want_"):
            value = self.cast_want(name[5:])
        elif name in self.trouble.roles and not hasattr(self, f"cast_{name}"):
            value = self.trouble.roles[name]
        else:
            value = getattr(self, f"cast_{name}")()
        if value in (None, "", ()):
            raise CastFailed(name)
        self.q.cast[name] = value
        return value

    def cast_town(self) -> str:
        return self.trouble.town

    def cast_giver(self) -> str:
        return self.trouble.giver

    def cast_elder(self) -> str:
        e = self.st.get(self.trouble.town, "elder")
        busy = (self.trouble.giver, *(v for k, v in self.trouble.roles.items() if k in ("a", "b")))
        return e if e and e not in busy and self.person_ok(e) else ""

    def cast_want(self, of: str) -> object:
        """What someone in the quest values."""
        return self.st.get(self.role(of), "want")

    # the grammar ----------------------------------------------------------------------------
    def step(self, verb: str, roles: dict[str, object], at: str, needs: Dnf, stat: str | None = None,
             dc: int | None = None, rule: str = "") -> Dnf:
        if not needs:
            return FALSE
        key = self.key(verb, roles)
        for st in self.q.steps.values():
            if self.key(st.verb, st.roles) == key:
                # done once, whatever way it serves; here it also waits on what led to it here
                return ((st.id,),) if needs in (TRUE, st.needs) else and_(((st.id,),), needs)
        base_stat, base_dc, hours = D.STEPS[verb]
        sid = f"{self.q.id}.{len(self.q.steps)}"
        self.q.steps[sid] = Step(sid, verb, dict(roles), at, needs, base_stat if stat is None else stat,
                                 base_dc if dc is None else dc, hours, self.way, rule or verb)
        return ((sid,),)

    @staticmethod
    def key(verb: str, roles: dict[str, object]) -> tuple:
        return (verb, tuple(sorted((k, str(v)) for k, v in roles.items() if k != "favour")))

    def meet(self, pid: str, after: Dnf) -> Dnf:
        if self.known.get(pid, "met"):
            return after
        return self.step("meet", {"person": pid}, self.town_of(pid), after)

    def favour(self, pid: str, after: Dnf) -> Dnf:
        """A knower who wants something first: bring it and give it to them."""
        want = self.st.get(pid, "want")
        if self.depth or not want or stream(self.world.seed, "favour", pid, self.trouble.key).random() >= D.FAVOUR:
            return after
        self.depth += 1
        try:
            got = self.have_thing(want, after)
        except CastFailed:
            return after
        finally:
            self.depth -= 1
        return self.step("give", {"item": want, "to": pid, "favour": True}, self.town_of(pid), got, rule="give want")

    def ask(self, pid: str, fact: str, about: object, after: Dnf, *, stat: str | None = None, dc: int | None = None,
            **more: object) -> Dnf:
        first = and_(self.meet(pid, TRUE), after)    # finding them waits on nothing; asking waits on both
        if FACTS[fact].favour:
            first = self.favour(pid, first)
        return self.step("ask", {"person": pid, "fact": fact, "about": about, **more}, self.town_of(pid), first,
                         stat, dc, rule=f"ask {fact}")

    def learn(self, fact: str, about: object, after: Dnf, **extra: object) -> Dnf:
        """Know a fact about something: nothing if you do, else asking one of those who truly know."""
        f = FACTS[fact]
        if f.known(self.world, self.known, self.q, about, extra):
            return after
        people = f.candidates(self, about, ())
        return or_(*(self.ask(p, fact, about, after, **extra) for p in people)) if people else FALSE

    def have_thing(self, thing: object, after: Dnf, amount: int = 1) -> Dnf:
        """Gather a plant where it grows, or hunt for meat; nothing if you already carry it."""
        if carried(self.world, thing) >= amount:
            return after
        if thing == "meat":
            herds = [h for h in self.sim.herds if self.st.get(self.st.get(h, "species"), "diet") in ("grazer", "browser")
                     and self.herd_ok(h)]
            if not herds:
                raise CastFailed("meat")
            tx, ty = self.st.get(self.trouble.town, "x"), self.st.get(self.trouble.town, "y")
            herd = min(herds, key=lambda h: math.hypot(self.st.get(h, "x") - tx, self.st.get(h, "y") - ty))
            return self.hunt(herd, after, "meat")
        spot = self.plant_spot(str(thing))
        if spot is None:
            raise CastFailed(str(thing))
        return self.step("gather", {"plant": thing, "spot": spot, "amount": amount}, f"{thing}", after)

    def hunt(self, herd: str, after: Dnf, item: str, rule: str = "hunt") -> Dnf:
        first = self.learn("ground", herd, after)
        size = self.st.get(self.st.get(herd, "species"), "size")
        return self.step("hunt", {"herd": herd, "item": item}, herd, first, dc=D.HUNT_DC[size], rule=rule)

    def symbol(self, sym: str, done: Dnf) -> Dnf:
        """One symbol of a strategy: ``<learn F arg>``, ``<have T arg>``, ``<meet R>`` or a step ``verb object arg``."""
        verb, *args = sym.strip("<>").split()
        name = f"{verb} {args[0]}" if args and f"{verb} {args[0]}" in RULES else verb
        if name not in RULES:
            raise ValueError(f"no rule for {sym!r}")
        rest = args[1:] if name != verb else args
        return RULES[name].cast(self, rest, done)

    def strategy(self, name: str, symbols: tuple) -> None:
        self.way = name
        before = dict(self.q.steps)
        cast = dict(self.q.cast)
        try:
            done = TRUE
            for sym in symbols:
                if isinstance(sym, tuple):
                    done = and_(*(self.symbol(s, done) for s in sym))
                else:
                    done = self.symbol(sym, done)
                if not done:
                    raise CastFailed(str(sym))
            if done == TRUE or len(done) != 1 or len(done[0]) != 1:
                raise CastFailed("a way must end in one step")
            self.q.ways[name] = done[0][0]
        except CastFailed:
            self.q.steps, self.q.cast = before, cast


_REACH: dict[tuple[int, tuple[int, int]], np.ndarray] = {}


def reach_from(world) -> np.ndarray:
    """Hours from where you stand to every tile (kept: the land does not change)."""
    key = (id(world.land), world.you())
    if key not in _REACH:
        if len(_REACH) > 64:
            _REACH.clear()
        _REACH[key] = hours_from(world.land, world.you())
    return _REACH[key]


def build(world, known: Known, trouble: Trouble, qid: str, variant: int = 0) -> Quest | None:
    """The quest for a trouble, as you could take it on now; None if no way to mend it can be cast."""
    b = Builder(world, known, trouble, qid, variant)
    if not b.town_ok(trouble.town):
        return None             # a town you cannot walk to: nobody there can ask you anything
    for name, symbols in D.STRATEGIES[trouble.kind].items():  # data, by kind
        b.strategy(name, symbols)
    if not b.q.ways:
        return None
    _prune(b.q)
    return b.q


def _prune(q: Quest) -> None:
    """Steps cast for an alternative that came to nothing serve no way: they go."""
    keep, todo = set(), list(q.ways.values())
    while todo:
        sid = todo.pop()
        if sid in keep:
            continue
        keep.add(sid)
        todo += [n for alt in q.steps[sid].needs for n in alt]
    q.steps = {sid: s for sid, s in q.steps.items() if sid in keep}


def carried(world, thing: object) -> int:
    """How much of a thing you carry: helpings of a plant, meat of a beast, meals of any food."""
    st = world.store
    n = 0
    for item in st.where("holder", "you"):
        what = st.get(item, "of")
        if thing == "food":
            n += st.get(item, "meals", 0) if st.get(item, "food") else 0
        elif thing == "meat":
            n += st.get(item, "count", 0) if str(what).startswith("meat:") else 0
        elif what == thing:
            n += st.get(item, "count", 0)
    return n
