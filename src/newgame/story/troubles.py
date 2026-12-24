"""Troubles: what is wrong in a town, recognised in the living world, never written by hand.

Each pattern reads the sim (its state and its log of events) the way Felt's sifting
patterns read a story database: it looks for a shape (a granary near empty, a house with
a fever, a beast that came back, a theft nobody saw, two neighbours who will not speak)
and casts the people in it. Every Trouble names its roles with real entities, and who of
them would ask for help (the giver) and why (the motive, after Doran and Parberry).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

import numpy as np

from ..sim.engine import Sim, T

HUNGRY_DAYS = 4.0       # a granary that holds less is a hunger
FEVER_SICK = 1          # this many sick in a town is a trouble
BEAST_DAYS = 10         # a beast that struck this recently is still feared
THEFT_DAYS = 15
FEUD = -30.0            # two who think this ill of each other are at odds


@dataclass(frozen=True)
class Trouble:
    kind: str
    town: str
    giver: str                          # who asks for help
    motive: str                         # what they want (protection, wealth, serenity...)
    roles: dict[str, str] = field(default_factory=dict)
    since: float = 0.0                  # the hour it began, as far as the log tells
    event: int = -1                     # the sim event it grew from, if one

    @property
    def key(self) -> str:
        """The same trouble keeps its key while it lasts (one quest per trouble)."""
        return ":".join((self.kind, self.town, *(self.roles[k] for k in sorted(self.roles))))


PATTERNS: dict[str, Callable[[Sim, int], list[Trouble]]] = {}


def pattern(kind: str):
    def register(fn):
        if kind in PATTERNS:
            raise ValueError(f"two patterns for {kind!r}")
        PATTERNS[kind] = fn
        return fn
    return register


def find(sim: Sim) -> list[Trouble]:
    """Every trouble on the site now, town by town, in a steady order."""
    out = []
    for t in range(len(sim.towns)):
        for fn in PATTERNS.values():
            out += fn(sim, t)
    return out


def adults(sim: Sim, t: int, *, home: bool = True) -> list[int]:
    rows = np.nonzero(sim.alive & ((sim.home if home else sim.at) == t)
                      & ~np.isin(sim.trade, (T["child"],)))[0]
    return [int(i) for i in rows]


def hale(sim: Sim, i: int) -> bool:
    return bool(sim.alive[i] and sim.fever[i] <= 0 and sim.health[i] > 40)


def kin_of(sim: Sim, i: int) -> list[int]:
    return [int(j) for j in np.nonzero((sim.house == sim.house[i]) & sim.alive)[0] if j != i]


# -------------------------------------------------------------------------------------------- patterns
@pattern("hunger")
def _hunger(sim: Sim, t: int) -> list[Trouble]:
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
    return [Trouble("hunger", sim.towns[t], elder, "protection", {}, since)]


@pattern("fever")
def _fever(sim: Sim, t: int) -> list[Trouble]:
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
            return [Trouble("fever", sim.towns[t], giver, "protection", {"sick": sim.ids[i]}, since)]
    return []


@pattern("beast")
def _beast(sim: Sim, t: int) -> list[Trouble]:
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
        return [Trouble("beast", town, giver, "protection", roles, e.hour, root)]
    return []


@pattern("theft")
def _theft(sim: Sim, t: int) -> list[Trouble]:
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
        return [Trouble("theft", town, giver, "wealth", {"thief": thief, "house": house}, e.hour, root)]
    return []


@pattern("feud")
def _feud(sim: Sim, t: int) -> list[Trouble]:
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
    return [Trouble("feud", sim.towns[t], giver, "serenity", {"a": sim.ids[a], "b": sim.ids[b]}, since)]


def clue_look(world, pid: str) -> tuple[str, str, str]:
    """What a witness in the dark could tell of someone: man or woman, young or old, and their trade."""
    sim, st = world.sim, world.store
    years = sim.age[sim.row[pid]] / 8766.0
    age = "young" if years < 30 else "old" if years >= 55 else "grown"
    return st.get(pid, "sex"), age, st.get(pid, "trade")
