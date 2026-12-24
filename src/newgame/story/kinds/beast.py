"""A beast that struck near a town. Mended when it is gone from the town's land: faced and
slain, or led far away with meat it eats."""

from __future__ import annotations

import math

from ...data import quests as D
from ...sim.engine import T
from ..quest import Dnf, Step
from ..registry import Kind, Rule, deed, kind, rule
from ..troubles import Trouble, adults, hale, kin_of

BEAST_DAYS = 10         # a beast that struck this recently is still feared
GONE = 12               # a beast whose ground is this far from the town troubles it no more


@kind
class Beast(Kind):
    name = "beast"
    told = ("beast", "victim")
    topics = ("ground",)

    def find(self, sim, t: int) -> list[Trouble]:
        st = sim.world.store
        town = sim.towns[t]
        tx, ty = st.get(town, "x"), st.get(town, "y")
        for root in range(len(sim.log.events) - 1, -1, -1):
            e = sim.log.events[root]
            if sim.hour - e.hour > BEAST_DAYS * 24:
                break
            if e.verb != "beast struck" or e.roles.get("town") != town:
                continue
            sid = e.actor
            herds = [h for h in sim.herds if st.get(h, "species") == sid and st.get(h, "count") > 0]
            if not herds:
                return []
            herd = min(herds, key=lambda h: max(abs(st.get(h, "home_x") - tx), abs(st.get(h, "home_y") - ty)))
            if max(abs(st.get(herd, "home_x") - tx), abs(st.get(herd, "home_y") - ty)) > 9:
                return []
            whom = e.roles.get("whom", "")
            giver = ""
            if whom.startswith("person:"):
                i = sim.row[whom]
                giver = whom if hale(sim, i) else next((sim.ids[j] for j in kin_of(sim, i)
                                                         if sim.trade[j] != T["child"] and hale(sim, j)), "")
            if not giver:
                herders = [i for i in adults(sim, t) if sim.trade[i] == T["herder"] and hale(sim, i)]
                giver = sim.ids[herders[0]] if herders else st.get(town, "elder") or ""
            if not giver or not sim.alive[sim.row[giver]]:
                return []
            roles = {"beast": herd, "species": sid}
            if whom.startswith("person:"):
                roles["victim"] = whom
            return [Trouble(self.name, town, giver, "protection", roles, e.hour, root)]
        return []

    def goal(self, world, q) -> bool:
        st = world.store
        herd = q.trouble.roles["beast"]
        tx, ty = st.get(q.town, "x"), st.get(q.town, "y")
        far = max(abs(st.get(herd, "home_x") - tx), abs(st.get(herd, "home_y") - ty)) >= GONE
        return st.get(herd, "count") <= 0 or far

    def cast_beast(self, b) -> str:
        h = b.trouble.roles["beast"]
        return h if b.herd_ok(h) else ""

    def cast_prey(self, b) -> str:
        st = b.st
        beast = b.role("beast")
        eats = st.get(st.get(beast, "species"), "eats")
        bx, by = st.get(beast, "home_x"), st.get(beast, "home_y")
        herds = [h for h in b.sim.herds if st.get(h, "species") in eats and b.herd_ok(h)]
        return min(herds, key=lambda h: math.hypot(st.get(h, "x") - bx, st.get(h, "y") - by), default="")


@rule
class HaveMeat(Rule):
    """Meat of a herd: hunted, once you know where it grazes."""
    name = "have meat"

    def cast(self, b, args, after: Dnf) -> Dnf:
        from ..quest import carried
        herd = b.role(args[0])
        sid = b.st.get(herd, "species")
        if carried(b.world, f"meat:{sid}"):
            return after
        return b.hunt(herd, after, f"meat:{sid}")


@rule
class Face(Rule):
    name = "face beast"
    says = ("herd", "to")

    def cast(self, b, args, after: Dnf) -> Dnf:
        herd = b.role("beast")
        size = b.st.get(b.st.get(herd, "species"), "size")
        return b.step("face", {"herd": herd, "to": b.trouble.town}, herd, after, dc=D.BEAST_DC[size], rule=self.name)

    def done(self, world, known, q, s: Step) -> bool:
        return deed(world, "faced", herd=s.roles["herd"])


@rule
class Lure(Rule):
    name = "lure beast"
    says = ("herd", "to")

    def cast(self, b, args, after: Dnf) -> Dnf:
        herd = b.role("beast")
        return b.step("lure", {"herd": herd, "to": b.trouble.town}, herd, after, dc=D.STEPS["lure"][1], rule=self.name)

    def done(self, world, known, q, s: Step) -> bool:
        return deed(world, "lured", herd=s.roles["herd"])

    def problems(self, v, s: Step) -> list[str]:
        st, q = v.world.store, v.q
        prey = st.get(st.get(s.roles["herd"], "species"), "eats")
        if not any(str(q.cast.get("prey")) and st.get(q.cast["prey"], "species") == p for p in prey):
            return ["lured with meat it does not eat"]
        return []
