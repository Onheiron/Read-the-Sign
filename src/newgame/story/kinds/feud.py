"""A feud: two of different houses who hate each other. Mended when neither thinks ill of the other:
both sides heard and one softened with a gift, or the elder asked to judge."""

from __future__ import annotations

from ...sim.engine import T
from ..quest import Dnf
from ..registry import Fact, Kind, fact, kind, rule
from ..troubles import Trouble, adults, hale, kin_of
from .common import Persuade

FEUD = -30.0            # two who think this ill of each other are at odds


@kind
class Feud(Kind):
    name = "feud"
    told = ("a", "b")
    topics = ("side",)

    def find(self, sim, t: int) -> list[Trouble]:
        folk = [i for i in adults(sim, t) if hale(sim, i)]
        pairs = []
        for a in folk:
            for p, v in sim.opinion[a].items():
                if v > FEUD:
                    continue
                b = sim.row[p]
                if b <= a or b not in folk or sim.house[a] == sim.house[b] or sim.opinion[b].get(sim.ids[a], 0) > FEUD:
                    continue
                pairs.append((v + sim.opinion[b][sim.ids[a]], a, b))
        if not pairs:
            return []
        _, a, b = min(pairs)
        carers = [j for j in kin_of(sim, a) if sim.trade[j] != T["child"] and hale(sim, j)]
        giver = sim.ids[carers[0]] if carers else sim.world.store.get(sim.towns[t], "elder") or ""
        if not giver or giver in (sim.ids[a], sim.ids[b]) or not hale(sim, sim.row[giver]):
            return []
        since = next((e.hour for e in reversed(sim.log.events) if e.verb in ("quarrel", "fight", "theft")
                      and {e.actor, e.roles.get("whom")} == {sim.ids[a], sim.ids[b]}), sim.hour)
        return [Trouble(self.name, sim.towns[t], giver, "serenity", {"a": sim.ids[a], "b": sim.ids[b]}, since)]

    def goal(self, world, q) -> bool:
        sim = world.sim
        a, b = q.trouble.roles["a"], q.trouble.roles["b"]
        return sim.opinion[sim.row[a]].get(b, 0) >= 0 and sim.opinion[sim.row[b]].get(a, 0) >= 0

    def lost(self, world, q) -> str:
        sim = world.sim
        return "died" if not all(sim.alive[sim.row[q.trouble.roles[r]]] for r in ("a", "b")) else ""

    def problems(self, v) -> list[str]:
        roles = v.q.trouble.roles
        return ["a feud of one"] if roles["a"] == roles["b"] else []


@fact
class Side(Fact):
    """One's own side of a quarrel: each of the two knows theirs."""
    name = "side"
    favour = False

    def learn(self, b, args, after: Dnf) -> Dnf:
        p = b.role(args[0])
        if b.known.get(p, "side"):
            return after
        return b.ask(p, self.name, b.role("b" if args[0] == "a" else "a"), after)

    def knows(self, world, pid: str, about) -> bool:
        return pid != about

    def known(self, world, known, q, about, roles) -> bool:
        return bool(known.get(roles["person"], "side"))

    def answer(self, world, q, pid: str):
        a, b = q.trouble.roles["a"], q.trouble.roles["b"]
        return (b if pid == a else a) if pid in (a, b) else None

    def teach(self, world, known, q, pid, value, said) -> list[str]:
        theirs = [e for e in world.sim.log.events if e.verb in ("quarrel", "fight", "theft")
                  and {e.actor, e.roles.get("whom")} == {pid, value}]
        known.learn(pid, "side", theirs[-1].verb if theirs else "quarrel", said)
        known.learn(value, "name", world.store.get(value, "name"), said)
        return []

    def problems(self, v, s) -> list[str]:
        roles = v.q.trouble.roles
        return [] if s.roles["person"] in (roles["a"], roles["b"]) else ["a side told by someone not in the quarrel"]

    def worth(self, known, qid, pid) -> bool:
        return pid in (known.get(qid, "a"), known.get(qid, "b")) and not known.get(pid, "side")


@rule
class Peace(Persuade):
    """Ask one of the two to make peace with the other (once they have their gift)."""
    name = "persuade peace"
    what = "peace"

    def roles(self, b) -> dict[str, object]:
        return {"a": b.role("a"), "b": b.role("b")}

    def first(self, b, pid: str, after: Dnf) -> Dnf:
        return after


@rule
class Judge(Persuade):
    name = "persuade judge"
    what = "judge"

    def roles(self, b) -> dict[str, object]:
        return {"a": b.role("a"), "b": b.role("b")}


