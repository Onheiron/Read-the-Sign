"""Troubles: what is wrong in a town, recognised in the living world, never written by hand.

Each kind of trouble (story/kinds) reads the sim (its state and its log of events) the way
Felt's sifting patterns read a story database: it looks for a shape (a granary near empty, a
house with a fever, a beast that came back, a theft nobody saw, two neighbours who will not
speak, a relic far from home, an old wrong) and casts the people in it. Every Trouble names its
roles with real entities, and who of them would ask for help (the giver) and why (the motive,
after Doran and Parberry). Here: the Trouble itself, the search, and what the kinds share.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from ..sim.engine import Sim, T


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


def find(sim: Sim) -> list[Trouble]:
    """Every trouble on the site now, town by town, kind by kind, in a steady order."""
    from ..data.quests import STRATEGIES
    from .registry import KINDS
    out = []
    for t in range(len(sim.towns)):
        for name in STRATEGIES:           # the order troubles are looked for in a town
            out += KINDS[name].find(sim, t)
    return out


def adults(sim: Sim, t: int, *, home: bool = True) -> list[int]:
    rows = np.nonzero(sim.alive & ((sim.home if home else sim.at) == t)
                      & ~np.isin(sim.trade, (T["child"],)))[0]
    return [int(i) for i in rows]


def hale(sim: Sim, i: int) -> bool:
    return bool(sim.alive[i] and sim.fever[i] <= 0 and sim.health[i] > 40)


def kin_of(sim: Sim, i: int) -> list[int]:
    return [int(j) for j in np.nonzero((sim.house == sim.house[i]) & sim.alive)[0] if j != i]


def clue_look(world, pid: str) -> tuple[str, str, str]:
    """What a witness in the dark could tell of someone: man or woman, young or old, and their trade."""
    sim, st = world.sim, world.store
    years = sim.age[sim.row[pid]] / 8766.0
    age = "young" if years < 30 else "old" if years >= 55 else "grown"
    return st.get(pid, "sex"), age, st.get(pid, "trade")


def eldest(sim: Sim, t: int, people: str = "", least: float = 0.0) -> str:
    """The eldest hale grown person of a town (of a people, at least so old), "" if none."""
    st = sim.world.store
    rows = [i for i in adults(sim, t) if hale(sim, i) and (not people or st.get(sim.ids[i], "people") == people)
            and sim.age[i] / 8766.0 >= least]
    return sim.ids[max(rows, key=lambda i: sim.age[i])] if rows else ""


def speaker(sim: Sim, t: int) -> str:
    """Who speaks for a town: its elder if hale, else its eldest hale grown person of its people."""
    st = sim.world.store
    town = sim.towns[t]
    e = st.get(town, "elder")
    if e and hale(sim, sim.row[e]):
        return e
    return eldest(sim, t, st.get(town, "people"))
