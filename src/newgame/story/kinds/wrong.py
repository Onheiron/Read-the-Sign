"""An old wrong between peoples, still felt: a town burned or taken within memory. Told by an old
one of the wronged; mended when the two peoples feel better of each other: both sides' tellings
heard, then the doers' elder owns it, or you cut a stone of mourning where it was done."""

from __future__ import annotations

import numpy as np

from ...data import quests as D
from ...sim.engine import T
from .. import tellings
from ..quest import FALSE, Dnf, Step, or_
from ..registry import Fact, Kind, Rule, deed, fact, kind, rule
from ..troubles import Trouble, adults, eldest, speaker
from .common import Persuade


@kind
class Wrong(Kind):
    name = "wrong"
    told = ("deed",)
    topics = ("telling",)

    def find(self, sim, t: int) -> list[Trouble]:
        st = sim.world.store
        town = sim.towns[t]
        folk_here = {st.get(sim.ids[i], "people") for i in adults(sim, t)}
        deeds = sorted((d for d in st.of_kind("past") if st.get(d, "verb") in ("burned", "took")
                        and st.get(d, "ago") <= D.WRONG_YEARS), key=lambda d: st.get(d, "ago"))
        for d in deeds:
            a, b = st.get(d, "a"), st.get(d, "b")
            if b not in folk_here or st.get(b, f"feels:{a}", 0.0) > D.WRONG_FEEL:
                continue
            at = st.get(d, "at")
            # the town that carries the wrong: the taken town itself, or the wronged people's town nearest the ruin
            theirs = [x for x in sim.towns if any(st.get(sim.ids[i], "people") == b for i in adults(sim, sim.town_of[x]))]
            if not theirs:
                continue
            home = at if at in theirs else min(theirs, key=lambda x: (st.get(x, "x") - st.get(at, "x")) ** 2
                                               + (st.get(x, "y") - st.get(at, "y")) ** 2)
            if home != town:
                continue
            giver = eldest(sim, t, b, least=35)
            doers = [x for x in sim.towns if st.get(x, "people") == a]
            if not giver or not doers:
                continue
            near = min(doers, key=lambda x: (st.get(x, "x") - st.get(town, "x")) ** 2
                       + (st.get(x, "y") - st.get(town, "y")) ** 2)
            elder = speaker(sim, sim.town_of[near])
            if not elder or elder == giver:
                continue
            return [Trouble(self.name, town, giver, "serenity", {"deed": d, "doer_elder": elder}, 0.0)]
        return []

    def goal(self, world, q) -> bool:
        st = world.store
        d = q.trouble.roles["deed"]
        return st.get(st.get(d, "b"), f"feels:{st.get(d, 'a')}", 0.0) > D.WRONG_FEEL

    def lost(self, world, q) -> str:
        sim = world.sim
        return "died" if not sim.alive[sim.row[q.giver]] else ""

    def problems(self, v) -> list[str]:
        st, q = v.world.store, v.q
        d = q.trouble.roles["deed"]
        out = []
        if st.get(q.giver, "people") != st.get(d, "b"):
            out.append("a wrong told by someone it was not done to")
        if st.get(q.trouble.roles["doer_elder"], "people") != st.get(d, "a"):
            out.append("amends asked of a people that did not do it")
        return out

    def cast_doer_elder(self, b) -> str:
        e = b.trouble.roles["doer_elder"]
        return e if b.person_ok(e) else ""

    def cast_site(self, b) -> str:
        """Where the deed was done (a ruin, or a town taken), if you can walk there."""
        at = b.st.get(b.role("deed"), "at")
        return at if at and b.town_ok(at) else ""


SIDES = {"doer": ("doer", "a"), "wronged": ("done to", "b")}


@fact
class Telling(Fact):
    """How a deed of the past went, as one side tells it."""
    name = "telling"

    def learn(self, b, args, after: Dnf) -> Dnf:
        deed_ = b.role(args[0])
        side, who = SIDES.get(args[1], SIDES["wronged"])
        if self.known(b.world, b.known, b.q, deed_, {"side": side}):
            return after
        people = b.st.get(deed_, who)
        sim = b.sim
        rows = [int(i) for i in np.nonzero(sim.alive & np.isin(sim.trade, [T[t] for t in D.KNOWERS["telling"]]))[0]
                if b.st.get(sim.ids[int(i)], "people") == people]
        pids = [sim.ids[i] for i in b.near(rows) if sim.ids[i] != b.trouble.giver
                and b.person_ok(sim.ids[i]) and self.knows(b.world, sim.ids[i], deed_)][:2]
        return or_(*(b.ask(p, self.name, deed_, after, side=side) for p in pids)) if pids else FALSE

    def knows(self, world, pid: str, about) -> bool:
        return world.store.get(pid, "trade") != "child" and tellings.knows(world, pid, about)

    def known(self, world, known, q, about, roles) -> bool:
        return any(known.get(t, "side") == roles["side"] for t in tellings.tellings_of(known, about))

    def answer(self, world, q, pid: str):
        d = q.trouble.roles["deed"]
        return d if tellings.knows(world, pid, d) else None

    def teach(self, world, known, q, pid, value, said) -> list[str]:
        tellings.learn(world, known, tellings.telling(world, pid, value), pid, said)
        return []

    def problems(self, v, s: Step) -> list[str]:
        st = v.world.store
        side, about = s.roles.get("side"), s.roles["about"]
        if st.get(s.roles["person"], "people") != st.get(about, "a" if side == "doer" else "b"):
            return ["a side's telling asked of someone not of that side"]
        return []

    def worth(self, known, qid, pid) -> bool:
        deed_ = known.get(qid, "deed")
        people = known.get(pid, "people")
        if people not in (known.get(deed_, "a"), known.get(deed_, "b")):
            return False
        side = "doer" if people == known.get(deed_, "a") else "done to"
        return not any(known.get(t, "side") == side for t in tellings.tellings_of(known, deed_))


class DeedRule(Rule):
    def shown(self, world, known, s: Step, role: str, value) -> bool | None:
        return True if role == "deed" else None


@rule
class Amends(Persuade):
    name = "persuade amends"
    what = "amends"

    def roles(self, b) -> dict[str, object]:
        return {"deed": b.role("deed")}

    def shown(self, world, known, s: Step, role: str, value) -> bool | None:
        return True if role == "deed" else super().shown(world, known, s, role, value)

    def problems(self, v, s: Step) -> list[str]:
        st = v.world.store
        return [] if st.get(s.roles["person"], "people") == st.get(s.roles["deed"], "a") else \
            ["amends asked of someone whose people did not do it"]


@rule
class Carve(DeedRule):
    """A stone of mourning cut where the wrong was done, telling it as both sides tell it."""
    name = "carve deed"
    says = ("deed", "at")

    def cast(self, b, args, after: Dnf) -> Dnf:
        site = b.role("site")
        return b.step("carve", {"deed": b.role("deed"), "at": site}, site, after, rule=self.name)

    def done(self, world, known, q, s: Step) -> bool:
        return deed(world, "carved", deed=s.roles["deed"])

    def problems(self, v, s: Step) -> list[str]:
        st = v.world.store
        return [] if v.walk(st.get(s.roles["at"], "x"), st.get(s.roles["at"], "y")) else \
            ["the place of the wrong cannot be walked to"]
