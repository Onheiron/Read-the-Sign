"""Hunger: a granary near empty. Mended when it holds again: food sent from a town with plenty,
or the town's hunters told where game grazes."""

from __future__ import annotations

from ...data import quests as D
from ...sim.engine import MEAT, NEED, T, road_hours
from ..quest import Dnf, Step
from ..registry import Fact, Kind, Rule, deed, fact, kind, rule
from ..troubles import Trouble, adults, hale
from .common import Persuade, learn_place

HUNGRY_DAYS = 4.0       # a granary that holds less is a hunger


def need_meals(b) -> float:
    """What the troubled town needs to hold again, and a little over."""
    pop = int((b.sim.alive & (b.sim.home == b.t)).sum())
    return pop * NEED * (D.GOAL_DAYS - b.sim.granary_days(b.t)) + pop * NEED * 1.5


@kind
class Hunger(Kind):
    name = "hunger"
    topics = ("plenty",)

    def find(self, sim, t: int) -> list[Trouble]:
        if sim.granary_days(t) >= HUNGRY_DAYS:
            return []
        st = sim.world.store
        elder = st.get(sim.towns[t], "elder")
        if not elder or not hale(sim, sim.row[elder]):
            hands = [i for i in adults(sim, t) if hale(sim, i)]
            if not hands:
                return []
            elder = sim.ids[max(hands, key=lambda i: sim.age[i])]
        since = next((e.hour for e in reversed(sim.log.events) if e.verb == "short of food"
                      and e.roles.get("town") == sim.towns[t]), sim.hour)
        return [Trouble(self.name, sim.towns[t], elder, "protection", {}, since)]

    def goal(self, world, q) -> bool:
        return world.sim.granary_days(world.sim.town_of[q.town]) >= D.GOAL_DAYS

    # casting
    def cast_donor(self, b) -> str:
        sim, need = b.sim, need_meals(b)
        options = []
        for d, tid in enumerate(sim.towns):
            if d == b.t or not b.town_ok(tid):
                continue
            pop = int((sim.alive & (sim.home == d)).sum())
            spare = sim.granary[d] - pop * NEED * 8
            elder = b.st.get(tid, "elder")
            if sim.granary_days(d) >= D.PLENTY_DAYS and spare >= need and elder and b.person_ok(elder):
                options.append((road_hours(sim, d, b.t), tid))
        return min(options)[1] if options else ""

    def cast_donor_elder(self, b) -> str:
        return b.st.get(b.role("donor"), "elder")

    def cast_game(self, b) -> str:
        sim, st, need = b.sim, b.st, need_meals(b)
        if not any(sim.trade[i] == T["hunter"] and hale(sim, i) for i in adults(sim, b.t)):
            return ""
        tx, ty = st.get(b.trouble.town, "x"), st.get(b.trouble.town, "y")
        options = []
        for h in sim.herds:
            sid = st.get(h, "species")
            if st.get(sid, "diet") not in ("grazer", "browser") or not b.herd_ok(h):
                continue
            d = max(abs(st.get(h, "home_x") - tx), abs(st.get(h, "home_y") - ty))
            if d <= 14 and st.get(h, "count") * MEAT[st.get(sid, "size")] * 0.75 >= need:
                options.append((d, h))
        return min(options)[1] if options else ""

    def problems(self, v) -> list[str]:
        world, q = v.world, v.q
        sim, st = world.sim, world.store
        out = []
        if "donor" in q.cast:
            d = sim.town_of[q.cast["donor"]]
            pop = int((sim.alive & (sim.home == d)).sum())
            meals = next(s.roles["meals"] for s in q.steps.values() if s.rule == "persuade send")
            if sim.granary[d] - pop * NEED * 8 < meals:
                out.append("the donor cannot spare enough")
        if "game" in q.cast:
            h = q.cast["game"]
            meat = st.get(h, "count") * MEAT[st.get(st.get(h, "species"), "size")] * 0.75
            t = sim.town_of[q.town]
            need = int((sim.alive & (sim.home == t)).sum()) * NEED * (D.GOAL_DAYS - sim.granary_days(t))
            if meat < need:
                out.append("the herd has too little meat for the town")
        return out


@fact
class Plenty(Fact):
    """Which towns have food to spare: a trader or an elder knows."""
    name = "plenty"
    cast_roles = ("donor",)

    def about(self, b, arg, more):
        return b.role("donor")

    def knows(self, world, pid: str, about) -> bool:
        sim = world.sim
        return world.store.get(pid, "trade") in D.KNOWERS["plenty"] and sim.granary_days(sim.town_of[about]) >= D.PLENTY_DAYS

    def known(self, world, known, q, about, roles) -> bool:
        return bool(known.get(about, "plenty"))

    def teach(self, world, known, q, pid, value, said) -> list[str]:
        learn_place(world, known, value, said)
        known.learn(value, "plenty", True, said)
        return [value]

    def worth(self, known, qid, pid) -> bool:
        return not any(known.get(t, "plenty") for t in known.of_kind("place"))


@rule
class Send(Persuade):
    name = "persuade send"
    what = "send"

    def roles(self, b) -> dict[str, object]:
        return {"from": b.role("donor"), "meals": round(need_meals(b))}


@rule
class AwaitFood(Rule):
    name = "await food"
    says = ("what", "to")

    def cast(self, b, args, after: Dnf) -> Dnf:
        return b.step("await", {"what": "food", "from": b.role("donor"), "to": b.trouble.town}, "", after, rule=self.name)

    def done(self, world, known, q, s: Step) -> bool:
        return any(e.hour >= q.hour and e.roles.get("town") == s.roles["to"] and e.verb == "sent food"
                   and e.roles.get("whom") == s.roles["from"] for e in world.sim.log.events)

    def shown(self, world, known, s: Step, role: str, value) -> bool | None:
        return bool(known.get(value, "plenty") or known.get(value, "met")) if role in ("from", "person") else None


@rule
class ShowGame(Rule):
    """Tell the town's hunters where game grazes."""
    name = "show game"
    says = ("herd", "to")

    def cast(self, b, args, after: Dnf) -> Dnf:
        town = b.trouble.town
        return b.step("show", {"herd": b.role("game"), "to": town}, town, after, rule=self.name)

    def done(self, world, known, q, s: Step) -> bool:
        return deed(world, "showed", herd=s.roles["herd"], to=s.roles["to"])
