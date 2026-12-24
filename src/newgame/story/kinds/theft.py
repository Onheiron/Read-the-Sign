"""A theft nobody saw, the thief alive. Mended when it is made good: the thief found out and named
before the elder (from a witness's look and where the food went, or the thief's own kin), or the
robbed house given food for what it lost."""

from __future__ import annotations

import math

import numpy as np

from ...sim.engine import MEAT, T
from ..quest import FALSE, Dnf, Step, and_, carried, or_
from ..registry import Fact, Kind, Rule, deed, fact, kind, rule
from ..troubles import Trouble, adults, clue_look, hale, kin_of
from .common import Gather, Give, Hunt

THEFT_DAYS = 15


@kind
class Theft(Kind):
    name = "theft"
    anywhere = True
    topics = ("glimpse", "house", "named")

    def find(self, sim, t: int) -> list[Trouble]:
        town = sim.towns[t]
        for root in range(len(sim.log.events) - 1, -1, -1):
            e = sim.log.events[root]
            if sim.hour - e.hour > THEFT_DAYS * 24:
                break
            if e.verb != "theft" or e.roles.get("town") != town or e.actor != "someone":
                continue
            thief = e.data["thief"]
            house = e.data["house"]
            if not sim.alive[sim.row[thief]]:
                continue
            robbed = [i for i in np.nonzero((sim.house == sim.house_of[house]) & sim.alive)[0]
                      if sim.trade[i] != T["child"] and hale(sim, int(i))]
            if not robbed:
                continue
            giver = sim.ids[int(robbed[0])]
            return [Trouble(self.name, town, giver, "wealth", {"thief": thief, "house": house}, e.hour, root)]
        return []

    def goal(self, world, q) -> bool:
        return deed(world, "accused", person=q.trouble.roles["thief"]) or deed(world, "gave", to=q.trouble.roles["house"])

    def cast_loss(self, b) -> int:
        e = b.sim.log.events[b.trouble.event]
        return max(1, int(e.data["count"]))

    def problems(self, v) -> list[str]:
        """The witness's look and the house, together, point to the thief and no one else."""
        world, q = v.world, v.q
        st, sim = world.store, world.sim
        thief = q.trouble.roles["thief"]
        if not any(s.rule == "ask glimpse" for s in q.steps.values()):
            return []
        look = clue_look(world, thief)
        house = st.get(thief, "house")
        fits = [p for p in st.get(house, "members", ()) if sim.alive[sim.row[p]] and clue_look(world, p) == look]
        return [] if fits == [thief] else ["the look and the house fit more than the thief"]


class Clue(Fact):
    """What one who was about that night can tell: it points to the thief."""
    favour = False
    learnable = False

    def knows(self, world, pid: str, about) -> bool:
        return pid != about

    def known(self, world, known, q, about, roles) -> bool:
        return bool(known.get(q.id, self.name))

    def answer(self, world, q, pid: str):
        cast = [s.roles["person"] for s in q.steps.values() if s.rule == f"ask {self.name}"]
        return q.trouble.roles["thief"] if pid in cast else None

    def problems(self, v, s: Step) -> list[str]:
        out = [] if s.roles["about"] == v.q.trouble.roles["thief"] else ["a clue to someone who did not do it"]
        return out + (["the thief as their own witness"] if s.roles["person"] == s.roles["about"] else [])

    def worth(self, known, qid, pid) -> bool:
        return not known.get(qid, self.name) and pid != known.get(qid, "giver")


def learn_suspect(world, known, pid: str, said) -> None:
    for attr in ("name", "sex", "trade", "town", "house"):
        known.learn(pid, attr, world.store.get(pid, attr), said)
    known.learn(pid, "look", clue_look(world, pid), said)


@fact
class Glimpse(Clue):
    """What a witness saw in the dark: man or woman, young or old, and their trade."""
    name = "glimpse"

    def teach(self, world, known, q, pid, value, said) -> list[str]:
        known.learn(q.id, "glimpse", clue_look(world, value), said)
        return []


@fact
class House(Clue):
    """Where the stolen food was carried: which house."""
    name = "house"

    def teach(self, world, known, q, pid, value, said) -> list[str]:
        st, sim = world.store, world.sim
        house = st.get(value, "house")
        known.learn(q.id, "house", house, said)
        known.learn(house, "name", st.get(house, "name"), said)
        for p in st.get(house, "members", ()):
            if sim.alive[sim.row[p]]:
                learn_suspect(world, known, p, said)
                years = sim.age[sim.row[p]] / 8766.0
                known.learn(p, "age", "child" if years < 15 else "young" if years < 30 else "old" if years >= 60 else "grown",
                            said)
        return []


@fact
class Named(Clue):
    """The thief's own kin know what came into their house that night."""
    name = "named"

    def knows(self, world, pid: str, about) -> bool:
        return pid != about and world.store.get(pid, "house") == world.store.get(about, "house")

    def answer(self, world, q, pid: str):
        sim, st = world.sim, world.store
        thief = q.trouble.roles["thief"]
        kin = st.get(thief, "house") == st.get(pid, "house") and pid != thief
        return thief if kin and sim.trade[sim.row[pid]] != T["child"] else None

    def teach(self, world, known, q, pid, value, said) -> list[str]:
        known.learn(q.id, "named", value, said)
        learn_suspect(world, known, value, said)
        return []

    def problems(self, v, s: Step) -> list[str]:
        out = [] if s.roles["about"] == v.q.trouble.roles["thief"] else ["a clue to someone who did not do it"]
        return out + ([] if self.knows(v.world, s.roles["person"], s.roles["about"])
                      else ["named by someone not of the thief's house"])


@rule
class LearnThief(Rule):
    """Two routes: a witness's look and a neighbour who saw where the food went, or the thief's own kin."""
    name = "learn thief"

    def cast(self, b, args, after: Dnf) -> Dnf:
        sim = b.sim
        thief, house = b.role("thief"), b.role("house")
        ti = sim.row[thief]
        theirs = {sim.ids[j] for j in kin_of(sim, ti)} | {thief}
        robbed = set(b.st.get(house, "members", ()))
        others = [sim.ids[i] for i in b.near(adults(sim, b.t))
                  if sim.ids[i] not in theirs | robbed and b.person_ok(sim.ids[i]) and sim.ids[i] != b.trouble.giver]
        routes = []
        mates = [p for p in b.st.get(b.st.get(thief, "house"), "members", ()) if sim.alive[sim.row[p]]]
        unique = [p for p in mates if clue_look(b.world, p) == clue_look(b.world, thief)] == [thief]
        if len(others) >= 2 and unique:
            look = b.ask(others[0], "glimpse", thief, after, theft=b.trouble.event)
            seen = b.ask(others[1], "house", thief, after, theft=b.trouble.event)
            routes.append(and_(look, seen))
        kin = [p for p in theirs - {thief} if b.person_ok(p) and sim.trade[sim.row[p]] != T["child"]]
        if kin:
            kin.sort()
            first = b.meet(kin[0], after)       # their own kin: found, then asked gently
            routes.append(b.step("ask", {"person": kin[0], "fact": "named", "about": thief, "theft": b.trouble.event},
                                 b.town_of(kin[0]), first, "Empathy", 13, rule="ask named"))
        return or_(*routes) if routes else FALSE


@rule
class Accuse(Rule):
    name = "accuse thief"
    says = ("to",)
    well = False            # a thief is named, sick or not

    def cast(self, b, args, after: Dnf) -> Dnf:
        town = b.trouble.town
        return b.step("accuse", {"person": b.role("thief"), "theft": b.trouble.event, "to": town}, town, after,
                      rule=self.name)

    def done(self, world, known, q, s: Step) -> bool:
        return deed(world, "accused", person=s.roles["person"])

    def shown(self, world, known, s: Step, role: str, value) -> bool | None:
        return False            # whom you will name is yours to find out


def _made_good(world, q, meals: int) -> bool:
    return carried(world, "food") >= meals or deed(world, "gave", to=q.cast.get("house"))


@rule
class HaveFood(Rule):
    """Enough to eat to make good a loss: game hunted, or a food plant gathered."""
    name = "have food"

    def cast(self, b, args, after: Dnf) -> Dnf:
        from ..quest import CastFailed
        meals = int(b.role("loss"))
        if carried(b.world, "food") >= meals:
            return after
        st = b.st
        tx, ty = st.get(b.trouble.town, "x"), st.get(b.trouble.town, "y")
        routes = []
        herds = [h for h in b.sim.herds if st.get(st.get(h, "species"), "diet") in ("grazer", "browser")
                 and b.herd_ok(h) and MEAT[st.get(st.get(h, "species"), "size")] >= meals]
        if herds:
            herd = min(herds, key=lambda h: math.hypot(st.get(h, "x") - tx, st.get(h, "y") - ty))
            routes.append(b.hunt(herd, after, "food", rule="hunt food"))
        food = [p for p in b.world.life.plants if st.get(p, "food") == "good" and b.plant_spot(p)]
        if food:
            plant = min(food, key=lambda p: math.dist(b.plant_spot(p), (tx, ty)))
            routes.append(b.step("gather", {"plant": plant, "spot": b.plant_spot(plant), "amount": meals, "item": "food"},
                                 plant, after, rule="gather food"))
        if not routes:
            raise CastFailed("food")
        return or_(*routes)


@rule
class GatherFood(Gather):
    name = "gather food"

    def done(self, world, known, q, s: Step) -> bool:
        return _made_good(world, q, int(s.roles["amount"]))

    def problems(self, v, s: Step) -> list[str]:
        from .common import grows_at
        return grows_at(v, s)


@rule
class HuntFood(Hunt):
    name = "hunt food"

    def done(self, world, known, q, s: Step) -> bool:
        return _made_good(world, q, int(q.cast.get("loss", 1)))


@rule
class GiveFood(Give):
    name = "give food"

    def cast(self, b, args, after: Dnf) -> Dnf:
        return b.step("give", {"item": "food", "amount": b.role("loss"), "to": b.role("house")}, b.trouble.town, after,
                      rule=self.name)
