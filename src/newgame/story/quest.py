"""A quest: a real person's trouble, the ways to mend it, and the steps of each way as a graph.

Built in three passes, after Doran & Parberry and Dormans:
1. the trouble (story.troubles) names the giver and why they ask;
2. each strategy of that trouble (data.quests) is expanded by a small grammar against what
   you already know and carry: ``<learn F>`` is nothing if you know F, else asking someone
   who truly knows it (one of two, when two do: two routes); ``<have I>`` is nothing if you
   carry it, else gathering or hunting it where it really is; a knower may want a favour first;
3. the steps are cast onto real people, herds, plants and towns, with thresholds (alive,
   grown, well, reachable, really able); a strategy that cannot be cast is left out.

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
from ..sim.engine import MEAT, NEED, T, road_hours
from . import tellings
from .troubles import Trouble, _speaker, adults, clue_look, hale, kin_of
from .truth import knows, relic_place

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
                and (not fact or knows(self.world, sim.ids[i], fact, about))]
        return [sim.ids[i] for i in rows[:k]]

    def need_meals(self) -> float:
        pop = int((self.sim.alive & (self.sim.home == self.t)).sum())
        return pop * NEED * (D.GOAL_DAYS - self.sim.granary_days(self.t)) + pop * NEED * 1.5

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
        value = getattr(self, f"cast_{name}")()
        if value in (None, "", ()):
            raise CastFailed(name)
        self.q.cast[name] = value
        return value

    def cast_town(self) -> str:
        return self.trouble.town

    def cast_elder(self) -> str:
        e = self.st.get(self.trouble.town, "elder")
        busy = (self.trouble.giver, *(v for k, v in self.trouble.roles.items() if k in ("a", "b")))
        return e if e and e not in busy and self.person_ok(e) else ""

    def cast_donor(self) -> str:
        sim, need = self.sim, self.need_meals()
        options = []
        for d, tid in enumerate(sim.towns):
            if d == self.t or not self.town_ok(tid):
                continue
            pop = int((sim.alive & (sim.home == d)).sum())
            spare = sim.granary[d] - pop * NEED * 8
            elder = self.st.get(tid, "elder")
            if sim.granary_days(d) >= D.PLENTY_DAYS and spare >= need and elder and self.person_ok(elder):
                options.append((road_hours(sim, d, self.t), tid))
        return min(options)[1] if options else ""

    def cast_donor_elder(self) -> str:
        return self.st.get(self.role("donor"), "elder")

    def cast_game(self) -> str:
        sim, st, need = self.sim, self.st, self.need_meals()
        if not any(sim.trade[i] == T["hunter"] and hale(sim, i) for i in adults(sim, self.t)):
            return ""
        tx, ty = st.get(self.trouble.town, "x"), st.get(self.trouble.town, "y")
        options = []
        for h in sim.herds:
            sid = st.get(h, "species")
            if st.get(sid, "diet") not in ("grazer", "browser") or not self.herd_ok(h):
                continue
            d = max(abs(st.get(h, "home_x") - tx), abs(st.get(h, "home_y") - ty))
            if d <= 14 and st.get(h, "count") * MEAT[st.get(sid, "size")] * 0.75 >= need:
                options.append((d, h))
        return min(options)[1] if options else ""

    def cast_cure(self) -> str:
        plants = [p for p in self.world.life.plants if self.st.get(p, "heals") == "fever" and self.plant_spot(p)]
        if not plants:
            return ""
        return min(plants, key=lambda p: math.dist(self.plant_spot(p), (self.st.get(self.trouble.town, "x"),
                                                                          self.st.get(self.trouble.town, "y"))))

    def cast_sick(self) -> str:
        return self.trouble.roles["sick"]

    def cast_healer(self) -> str:
        sim = self.sim
        rows = [int(i) for i in np.nonzero(sim.alive & (sim.trade == T["healer"]) & (sim.home != self.t))[0]]
        rows = [i for i in self.near(rows) if self.person_ok(sim.ids[i])]
        return sim.ids[rows[0]] if rows else ""

    def cast_beast(self) -> str:
        h = self.trouble.roles["beast"]
        return h if self.herd_ok(h) else ""

    def cast_prey(self) -> str:
        st = self.st
        beast = self.role("beast")
        eats = st.get(st.get(beast, "species"), "eats")
        bx, by = st.get(beast, "home_x"), st.get(beast, "home_y")
        herds = [h for h in self.sim.herds if st.get(h, "species") in eats and self.herd_ok(h)]
        return min(herds, key=lambda h: math.hypot(st.get(h, "x") - bx, st.get(h, "y") - by), default="")

    def cast_thief(self) -> str:
        return self.trouble.roles["thief"]

    def cast_house(self) -> str:
        return self.trouble.roles["house"]

    def cast_loss(self) -> int:
        e = self.sim.log.events[self.trouble.event]
        return max(1, int(e.data["count"]))

    def cast_a(self) -> str:
        return self.trouble.roles["a"]

    def cast_b(self) -> str:
        return self.trouble.roles["b"]

    def cast_want_b(self) -> object:
        return self.st.get(self.role("b"), "want")

    def cast_relic(self) -> str:
        return self.trouble.roles["relic"]

    def cast_holder(self) -> str:
        """The town of another people that keeps the relic ("" if it lies in a ruin or you carry it)."""
        at = relic_place(self.world, self.role("relic"))
        st = self.st
        ok = st.get(at, "type") in ("village", "town") and st.get(at, "people") != st.get(self.trouble.town, "people")
        return at if ok and self.town_ok(at) else ""

    def cast_holder_elder(self) -> str:
        e = _speaker(self.sim, self.sim.town_of[self.role("holder")])
        return e if e and e != self.trouble.giver and self.person_ok(e) else ""

    def cast_giver(self) -> str:
        return self.trouble.giver

    def cast_deed(self) -> str:
        return self.trouble.roles["deed"]

    def cast_doer_elder(self) -> str:
        e = self.trouble.roles["doer_elder"]
        return e if self.person_ok(e) else ""

    def cast_site(self) -> str:
        """Where the deed was done (a ruin, or a town taken), if you can walk there."""
        at = self.st.get(self.role("deed"), "at")
        return at if at and self.town_ok(at) else ""

    # the grammar ----------------------------------------------------------------------------
    def step(self, verb: str, roles: dict[str, object], at: str, needs: Dnf, stat: str | None = None,
             dc: int | None = None) -> Dnf:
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
                                 base_dc if dc is None else dc, hours, self.way)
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
        return self.step("give", {"item": want, "to": pid, "favour": True}, self.town_of(pid), got)

    def ask(self, pid: str, fact: str, about: object, after: Dnf, **more: object) -> Dnf:
        first = and_(self.meet(pid, TRUE), after)    # finding them waits on nothing; asking waits on both
        if fact in D.KNOWERS:
            first = self.favour(pid, first)
        return self.step("ask", {"person": pid, "fact": fact, "about": about, **more}, self.town_of(pid), first)

    def learn(self, what: str, arg: str, after: Dnf, *more: str) -> Dnf:
        k = self.known
        if what == "plenty":
            donor = self.role("donor")
            if k.get(donor, "plenty"):
                return after
            people = self.knowers(D.KNOWERS["plenty"], fact="plenty", about=donor)
            return or_(*(self.ask(p, "plenty", donor, after) for p in people)) if people else FALSE
        if what == "cure":
            cure = self.role("cure")
            if k.get(cure, "heals"):
                return after
            people = self.knowers(D.KNOWERS["cure"], fact="cure", about=cure)
            return or_(*(self.ask(p, "cure", cure, after) for p in people)) if people else FALSE
        if what == "ground":
            herd = self.role(arg)
            if k.knows(herd, "ground"):
                return after
            people = self.knowers(D.KNOWERS["ground"], exclude=tuple(self.trouble.roles.values()),
                                  fact="ground", about=herd)
            return or_(*(self.ask(p, "ground", herd, after) for p in people)) if people else FALSE
        if what == "side":
            p = self.role(arg)
            if k.get(p, "side"):
                return after
            return self.ask(p, "side", self.role("b" if arg == "a" else "a"), after)
        if what == "thief":
            return self.learn_thief(after)
        if what == "whereabouts":
            relic = self.role(arg)
            if k.get(relic, "where") or relic_place(self.world, relic) == "you":
                return after
            people = self.knowers(D.KNOWERS["whereabouts"], fact="whereabouts", about=relic)
            return or_(*(self.ask(p, "whereabouts", relic, after) for p in people)) if people else FALSE
        if what == "telling":
            deed = self.role(arg)
            side = "doer" if more[0] == "doer" else "done to"
            if any(k.get(t, "side") == side for t in tellings.tellings_of(k, deed)):
                return after
            people = self.st.get(deed, "a" if side == "doer" else "b")
            sim = self.sim
            rows = [int(i) for i in np.nonzero(sim.alive & np.isin(sim.trade, [T[t] for t in D.KNOWERS["telling"]]))[0]
                    if self.st.get(sim.ids[int(i)], "people") == people]
            pids = [sim.ids[i] for i in self.near(rows) if sim.ids[i] not in (self.trouble.giver,)
                    and self.person_ok(sim.ids[i]) and knows(self.world, sim.ids[i], "telling", deed)][:2]
            return or_(*(self.ask(p, "telling", deed, after, side=side) for p in pids)) if pids else FALSE
        raise ValueError(f"nothing to learn called {what!r}")

    def learn_thief(self, after: Dnf) -> Dnf:
        """Two routes: a witness's look and a neighbour who saw where the food went, or the thief's own kin."""
        sim = self.sim
        thief, house = self.role("thief"), self.role("house")
        ti = sim.row[thief]
        theirs = {sim.ids[j] for j in kin_of(sim, ti)} | {thief}
        robbed = set(self.st.get(house, "members", ()))
        others = [sim.ids[i] for i in self.near(adults(sim, self.t))
                  if sim.ids[i] not in theirs | robbed and self.person_ok(sim.ids[i])
                  and sim.ids[i] != self.trouble.giver]
        routes = []
        mates = [p for p in self.st.get(self.st.get(thief, "house"), "members", ()) if sim.alive[sim.row[p]]]
        unique = [p for p in mates if clue_look(self.world, p) == clue_look(self.world, thief)] == [thief]
        if len(others) >= 2 and unique:
            look = self.ask(others[0], "look", thief, after, theft=self.trouble.event)
            seen = self.ask(others[1], "house", thief, after, theft=self.trouble.event)
            routes.append(and_(look, seen))
        kin = [p for p in theirs - {thief} if self.person_ok(p) and sim.trade[sim.row[p]] != T["child"]]
        if kin:
            kin.sort()
            first = self.meet(kin[0], after)
            routes.append(self.step("ask", {"person": kin[0], "fact": "named", "about": thief,
                                            "theft": self.trouble.event}, self.town_of(kin[0]), first, "Empathy", 13))
        return or_(*routes) if routes else FALSE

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

    def hunt(self, herd: str, after: Dnf, item: str) -> Dnf:
        first = self.learn_ground(herd, after)
        size = self.st.get(self.st.get(herd, "species"), "size")
        return self.step("hunt", {"herd": herd, "item": item}, herd, first, dc=D.HUNT_DC[size])

    def learn_ground(self, herd: str, after: Dnf) -> Dnf:
        if self.known.knows(herd, "ground"):
            return after
        people = self.knowers(D.KNOWERS["ground"], exclude=tuple(self.trouble.roles.values()), fact="ground",
                              about=herd)
        return or_(*(self.ask(p, "ground", herd, after) for p in people)) if people else FALSE

    def have(self, what: str, arg: str, after: Dnf) -> Dnf:
        if what == "cure":
            return self.have_thing(self.role("cure"), after)
        if what == "meat":
            herd = self.role(arg)
            sid = self.st.get(herd, "species")
            if carried(self.world, f"meat:{sid}"):
                return after
            return self.hunt(herd, after, f"meat:{sid}")
        if what == "food":
            loss = int(self.role("loss"))
            if carried(self.world, "food") >= loss:
                return after
            return self.have_food(loss, after)
        if what == "want":
            return self.have_thing(self.role(f"want_{arg}"), after)
        if what == "relic":
            relic = self.role("relic")
            if relic_place(self.world, relic) == "you":
                return after
            at = self.st.get(relic, "at")
            if not self.st.get(relic, "lost") or self.st.get(at, "type") != "ruin" or not self.town_ok(at):
                raise CastFailed("relic")
            return self.step("search", {"relic": relic, "ruin": at}, at, after)
        raise ValueError(f"nothing to have called {what!r}")

    def have_food(self, meals: int, after: Dnf) -> Dnf:
        """Enough to eat to make good a loss: game hunted, or a food plant gathered."""
        st = self.st
        tx, ty = st.get(self.trouble.town, "x"), st.get(self.trouble.town, "y")
        routes = []
        herds = [h for h in self.sim.herds if st.get(st.get(h, "species"), "diet") in ("grazer", "browser")
                 and self.herd_ok(h) and MEAT[st.get(st.get(h, "species"), "size")] >= meals]
        if herds:
            herd = min(herds, key=lambda h: math.hypot(st.get(h, "x") - tx, st.get(h, "y") - ty))
            routes.append(self.hunt(herd, after, "food"))
        food = [p for p in self.world.life.plants if st.get(p, "food") == "good" and self.plant_spot(p)]
        if food:
            plant = min(food, key=lambda p: math.dist(self.plant_spot(p), (tx, ty)))
            routes.append(self.step("gather", {"plant": plant, "spot": self.plant_spot(plant), "amount": meals,
                                               "item": "food"}, plant, after))
        if not routes:
            raise CastFailed("food")
        return or_(*routes)

    def plain(self, verb: str, args: list[str], after: Dnf) -> Dnf:
        r = self.role
        town = self.trouble.town
        if verb == "persuade":
            who, what = args
            stat, dc = D.PERSUADE[what]
            pid = r(who)
            roles: dict[str, object] = {"person": pid, "what": what, "to": town}
            if what == "send":
                roles["from"] = r("donor")
                roles["meals"] = round(self.need_meals())
            if what in ("peace", "judge"):
                roles["a"], roles["b"] = r("a"), r("b")
            if what == "return":
                roles["relic"], roles["from"] = r("relic"), r("holder")
            if what == "amends":
                roles["deed"] = r("deed")
            first = and_(self.meet(pid, TRUE), after) if what != "peace" else after
            return self.step("persuade", roles, self.town_of(pid), first, stat, dc)
        if verb == "await":
            what = args[0]
            if what == "food":
                return self.step("await", {"what": "food", "from": r("donor"), "to": town}, "", after)
            return self.step("await", {"what": "healer", "person": r("healer"), "to": town}, "", after)
        if verb == "show":
            return self.step("show", {"herd": r(args[0]), "to": town}, town, after)
        if verb == "give":
            item, to = args
            if item == "cure":
                return self.step("give", {"item": r("cure"), "to": r("sick")}, town, after)
            if item == "food":
                return self.step("give", {"item": "food", "amount": r("loss"), "to": r("house")}, town, after)
            if item == "want":
                p = r(to)
                return self.step("give", {"item": r(f"want_{to}"), "to": p}, self.town_of(p), after)
            if item == "relic":
                return self.step("give", {"item": r("relic"), "to": r("giver")}, town, after)
        if verb == "take":
            holder = r("holder")
            return self.step("take", {"relic": r("relic"), "from": holder}, holder, after)
        if verb == "carve":
            site = r("site")
            return self.step("carve", {"deed": r("deed"), "at": site}, site, after)
        if verb in ("face", "lure"):
            herd = r(args[0])
            size = self.st.get(self.st.get(herd, "species"), "size")
            dc = D.BEAST_DC[size] if verb == "face" else D.STEPS["lure"][1]
            return self.step(verb, {"herd": herd, "to": town}, herd, after, dc=dc)
        if verb == "accuse":
            return self.step("accuse", {"person": r("thief"), "theft": self.trouble.event, "to": town}, town, after)
        raise ValueError(f"no step {verb} {args}")

    def symbol(self, sym: str, done: Dnf) -> Dnf:
        if sym.startswith("<"):
            verb, *args = sym.strip("<>").split()
            arg = args[1] if len(args) > 1 else ""
            if verb == "learn":
                return self.learn(args[0], arg, done, *args[2:])
            if verb == "have":
                return self.have(args[0], arg, done)
            if verb == "meet":
                return self.meet(str(self.role(args[0])), done)
            raise ValueError(sym)
        verb, *args = sym.split()
        return self.plain(verb, args, done)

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
    for name, symbols in D.STRATEGIES[trouble.kind].items():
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
