"""A relic far from home: a people's great thing lost under a ruin or kept by another people,
asked home by their first town. Mended when it lies in that town again: dug out of the ruin,
asked back from the elder who keeps it, or taken back unseen."""

from __future__ import annotations

from ..quest import Dnf, Step
from ..registry import Fact, Kind, Rule, fact, kind, rule
from ..troubles import Trouble, speaker
from .common import Give, Persuade, learn_place


def relic_place(world, relic: str) -> str:
    """Where a relic is now: "you" if you carry it, else the town or ruin it lies in."""
    st = world.store
    if any(st.get(i, "of") == relic and st.get(i, "count", 0) > 0 for i in st.where("holder", "you")):
        return "you"
    return st.get(relic, "at")


def where_known_by(world, pid: str, relic: str) -> str:
    """Where this person would say a relic is ("" if they do not know): the holders see it in their hall;
    the makers' old ones know the deed that carried it off or lost it."""
    from ..tellings import knows
    st = world.store
    at = st.get(relic, "at")
    if st.get(at, "type") in ("village", "town") and st.get(pid, "town") == at:
        return at
    taken = st.get(relic, "taken")
    if taken and st.get(pid, "people") in (st.get(relic, "made_by"), st.get(taken, "a")) and knows(world, pid, taken):
        return at
    return ""


def _had(world, q, relic: str) -> bool:
    return relic_place(world, relic) in ("you", q.town)


@kind
class Relic(Kind):
    name = "relic"
    told = ("relic",)
    topics = ("whereabouts",)

    def find(self, sim, t: int) -> list[Trouble]:
        st = sim.world.store
        town = sim.towns[t]
        people = st.get(town, "people")
        own = [x for x in sim.towns if st.get(x, "people") == people]
        if town != max(own, key=lambda x: (st.get(x, "pop"), x)):
            return []
        for r in st.of_kind("relic"):
            if st.get(r, "made_by") != people or st.get(r, "at") in own and not st.get(r, "lost"):
                continue
            at = st.get(r, "at")
            if st.get(at, "type") in ("village", "town") and st.get(at, "people") == people:
                continue
            giver = speaker(sim, t)
            if not giver:
                return []
            return [Trouble(self.name, town, giver, "reputation", {"relic": r}, 0.0)]
        return []

    def goal(self, world, q) -> bool:
        return relic_place(world, q.trouble.roles["relic"]) == q.town

    def lost(self, world, q) -> str:
        sim = world.sim
        return "died" if not sim.alive[sim.row[q.giver]] else ""

    def tell(self, world, known, q, said) -> None:
        relic = q.trouble.roles["relic"]
        for attr in ("gloss", "made_by", "what"):
            known.learn(relic, attr, world.store.get(relic, attr), said)
        known.learn(relic, "kind", "relic", said)

    def problems(self, v) -> list[str]:
        st, q = v.world.store, v.q
        relic = q.trouble.roles["relic"]
        out = []
        if st.get(relic, "made_by") != st.get(q.giver, "people"):
            out.append("a relic asked home by someone not of its makers")
        if relic_place(v.world, relic) == q.town:
            out.append("the relic is home already")
        return out

    def cast_holder(self, b) -> str:
        """The town of another people that keeps the relic ("" if it lies in a ruin or you carry it)."""
        at = relic_place(b.world, b.role("relic"))
        st = b.st
        ok = st.get(at, "type") in ("village", "town") and st.get(at, "people") != st.get(b.trouble.town, "people")
        return at if ok and b.town_ok(at) else ""

    def cast_holder_elder(self, b) -> str:
        e = speaker(b.sim, b.sim.town_of[b.role("holder")])
        return e if e and e != b.trouble.giver and b.person_ok(e) else ""


class RelicRule(Rule):
    def shown(self, world, known, s: Step, role: str, value) -> bool | None:
        return True if role == "relic" else None


@fact
class Whereabouts(Fact):
    """Where a relic lies now."""
    name = "whereabouts"

    def about(self, b, arg, more):
        return b.role(arg)

    def knows(self, world, pid: str, about) -> bool:
        return world.store.get(pid, "trade") != "child" and bool(where_known_by(world, pid, about))

    def known(self, world, known, q, about, roles) -> bool:
        return bool(known.get(about, "where")) or _had(world, q, about)

    def answer(self, world, q, pid: str):
        return where_known_by(world, pid, q.trouble.roles["relic"]) or None

    def teach(self, world, known, q, pid, value, said) -> list[str]:
        known.learn(q.trouble.roles["relic"], "where", value, said)
        learn_place(world, known, value, said)
        return [value]

    def worth(self, known, qid, pid) -> bool:
        return not known.get(known.get(qid, "relic"), "where") and pid != known.get(qid, "giver")


@rule
class Dig(RelicRule):
    """``<have relic>``: dug out of the ruin it was lost in."""
    name = "have relic"
    says = ("relic",)

    def cast(self, b, args, after: Dnf) -> Dnf:
        from ..quest import CastFailed
        relic = b.role("relic")
        if relic_place(b.world, relic) == "you":
            return after
        at = b.st.get(relic, "at")
        if not b.st.get(relic, "lost") or b.st.get(at, "type") != "ruin" or not b.town_ok(at):
            raise CastFailed("relic")
        return b.step("search", {"relic": relic, "ruin": at}, at, after, rule=self.name)

    def done(self, world, known, q, s: Step) -> bool:
        return _had(world, q, s.roles["relic"])

    def shown(self, world, known, s: Step, role: str, value) -> bool | None:
        return bool(known.get(s.roles["relic"], "where")) if role == "ruin" else super().shown(world, known, s, role, value)

    def problems(self, v, s: Step) -> list[str]:
        st = v.world.store
        relic, ruin = s.roles["relic"], s.roles["ruin"]
        out = []
        if st.get(ruin, "type") != "ruin":
            out.append("searching a place that is no ruin")
        if not any(st.get(f, "of") == relic and not st.get(f, "taken") for f in st.where("at", ruin)):
            out.append("the relic does not lie in that ruin")
        if not v.walk(st.get(ruin, "x"), st.get(ruin, "y")):
            out.append("the ruin cannot be walked to")
        return out


@rule
class Return(Persuade):
    name = "persuade return"
    what = "return"

    def roles(self, b) -> dict[str, object]:
        return {"relic": b.role("relic"), "from": b.role("holder")}

    def shown(self, world, known, s: Step, role: str, value) -> bool | None:
        return True if role == "relic" else super().shown(world, known, s, role, value)

    def problems(self, v, s: Step) -> list[str]:
        return [] if relic_place(v.world, s.roles["relic"]) == s.roles["from"] else ["asked to give back what they do not keep"]


@rule
class Take(RelicRule):
    name = "take relic"
    says = ("relic", "from")

    def cast(self, b, args, after: Dnf) -> Dnf:
        holder = b.role("holder")
        return b.step("take", {"relic": b.role("relic"), "from": holder}, holder, after, rule=self.name)

    def done(self, world, known, q, s: Step) -> bool:
        return _had(world, q, s.roles["relic"])

    def problems(self, v, s: Step) -> list[str]:
        return [] if relic_place(v.world, s.roles["relic"]) == s.roles["from"] else \
            ["the relic is not kept where it would be taken from"]


@rule
class GiveRelic(Give):
    name = "give relic"

    def cast(self, b, args, after: Dnf) -> Dnf:
        return b.step("give", {"item": b.role("relic"), "to": b.role("giver")}, b.trouble.town, after, rule=self.name)

    def problems(self, v, s: Step) -> list[str]:
        out = super().problems(v, s)
        return out + ([] if s.roles["to"] == v.q.giver else ["the relic given to someone other than its keeper"])


