"""Fever: someone sick in a house. Mended when they are up: the plant that eases it gathered
and given them, or a healer of another town asked to come."""

from __future__ import annotations

import math

import numpy as np

from ...data import quests as D
from ...sim.engine import T
from ..quest import Dnf, Step
from ..registry import Fact, Kind, Rule, fact, kind, rule
from ..troubles import Trouble, adults, hale, kin_of
from .common import Give, Persuade, spot

FEVER_SICK = 1          # this many sick in a town is a trouble
PLANT_LOOKS = ("name", "form", "noun", "layer", "leaf", "colour", "bloom", "bears", "tall")


@kind
class Fever(Kind):
    name = "fever"
    told = ("sick",)
    topics = ("cure",)

    def find(self, sim, t: int) -> list[Trouble]:
        sick = [i for i in adults(sim, t) if sim.fever[i] > 0] + \
            [int(i) for i in np.nonzero(sim.alive & (sim.home == t) & (sim.fever > 0) & (sim.trade == T["child"]))[0]]
        if len(sick) < FEVER_SICK:
            return []
        for i in sorted(sick, key=lambda i: (sim.health[i], i)):
            carers = [j for j in kin_of(sim, i) if sim.trade[j] != T["child"] and hale(sim, j)]
            if carers:
                giver = sim.ids[carers[0]]
                since = next((e.hour for e in reversed(sim.log.events) if e.verb == "fell ill" and e.actor == sim.ids[i]),
                             sim.hour)
                return [Trouble(self.name, sim.towns[t], giver, "protection", {"sick": sim.ids[i]}, since)]
        return []

    def goal(self, world, q) -> bool:
        sim = world.sim
        i = sim.row[q.cast.get("sick") or q.trouble.roles["sick"]]
        return bool(sim.alive[i] and sim.fever[i] <= 0)

    def lost(self, world, q) -> str:
        sim = world.sim
        return "died" if not sim.alive[sim.row[q.trouble.roles["sick"]]] else ""

    def tell(self, world, known, q, said) -> None:
        known.learn(q.trouble.roles["sick"], "sick", True, said)

    def cast_cure(self, b) -> str:
        st = b.st
        plants = [p for p in b.world.life.plants if st.get(p, "heals") == "fever" and b.plant_spot(p)]
        if not plants:
            return ""
        town = (st.get(b.trouble.town, "x"), st.get(b.trouble.town, "y"))
        return min(plants, key=lambda p: math.dist(b.plant_spot(p), town))

    def cast_healer(self, b) -> str:
        sim = b.sim
        rows = [int(i) for i in np.nonzero(sim.alive & (sim.trade == T["healer"]) & (sim.home != b.t))[0]]
        rows = [i for i in b.near(rows) if b.person_ok(sim.ids[i])]
        return sim.ids[rows[0]] if rows else ""


@fact
class Cure(Fact):
    """Which plants ease a fever: a healer knows."""
    name = "cure"
    cast_roles = ("cure",)

    def about(self, b, arg, more):
        return b.role("cure")

    def knows(self, world, pid: str, about) -> bool:
        return world.store.get(pid, "trade") in D.KNOWERS["cure"] and world.store.get(about, "heals") == "fever"

    def known(self, world, known, q, about, roles) -> bool:
        return bool(known.get(about, "heals"))

    def teach(self, world, known, q, pid, value, said) -> list[str]:
        st = world.store
        for attr in PLANT_LOOKS:
            known.learn(value, attr, st.get(value, attr), said)
        known.learn(value, "heals", "fever", said)
        where = q.cast.get("cure_spot") or next((s.roles["spot"] for s in q.steps.values()
                                                 if s.verb == "gather" and s.roles.get("plant") == value), None)
        return [spot(known, f"spot:{value}", where, "plant", value, said)] if where else []

    def worth(self, known, qid, pid) -> bool:
        return not any(known.get(p, "heals") for p in known.of_kind("plant"))


@rule
class HaveCure(Rule):
    name = "have cure"

    def cast(self, b, args, after: Dnf) -> Dnf:
        return b.have_thing(b.role("cure"), after)


@rule
class GiveCure(Give):
    name = "give cure"
    well_to = False                 # it is the sick you give it to

    def cast(self, b, args, after: Dnf) -> Dnf:
        return b.step("give", {"item": b.role("cure"), "to": b.role("sick")}, b.trouble.town, after, rule=self.name)

    def shown(self, world, known, s: Step, role: str, value) -> bool | None:
        return bool(known.get(value, "heals")) if role == "item" else False


@rule
class Come(Persuade):
    name = "persuade come"
    what = "come"

    def problems(self, v, s: Step) -> list[str]:
        sim = v.world.sim
        return [] if sim.trade[sim.row[s.roles["person"]]] == T["healer"] else ["asked to come and heal, but no healer"]


@rule
class AwaitHealer(Rule):
    name = "await healer"
    says = ("what", "to")

    def cast(self, b, args, after: Dnf) -> Dnf:
        return b.step("await", {"what": "healer", "person": b.role("healer"), "to": b.trouble.town}, "", after,
                      rule=self.name)

    def done(self, world, known, q, s: Step) -> bool:
        return any(e.hour >= q.hour and e.roles.get("town") == s.roles["to"] and e.verb == "healer came"
                   and e.actor == s.roles["person"] for e in world.sim.log.events)

    def shown(self, world, known, s: Step, role: str, value) -> bool | None:
        return bool(known.get(value, "plenty") or known.get(value, "met")) if role in ("from", "person") else None
