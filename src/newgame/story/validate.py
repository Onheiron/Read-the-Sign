"""The validator: a quest is proven before it is given.

It checks the graph (every lock has a key, no step waits on itself, every step serves a way)
and what every step shares (the people are alive, grown and well, live where you can walk,
the herd is there, nothing asks for what is done already). What is particular to a rule (a
healer asked to heal, a relic in the ruin it is dug from) or to a kind (a donor that can spare
enough, clues that point to one person) each rule and kind checks itself, in story/kinds,
against the same truth the talk and the casting use. A quest that fails is not given.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from ..core.known import Known
from ..data import quests as D
from ..sim.engine import T
from .progress import alive_steps, step_done
from .quest import Quest, Step
from .registry import KINDS, RULES
from .troubles import hale

VERBS = tuple(D.STEPS)


@dataclass
class Check:
    """What a check sees: the world, what you know, the quest, and where you can walk."""
    world: object
    known: Known
    q: Quest
    reach: np.ndarray

    def walk(self, x: int, y: int) -> bool:
        return bool(np.isfinite(self.reach[y, x]))

    def person(self, pid: object, *, grown: bool = True, well: bool = True) -> list[str]:
        sim, st = self.world.sim, self.world.store
        if not isinstance(pid, str) or pid not in sim.row:
            return [f"{pid} is nobody"]
        i = sim.row[pid]
        out = []
        if not sim.alive[i]:
            out.append(f"{pid} is dead")
        elif well and not hale(sim, i):
            out.append(f"{pid} is sick or hurt")
        if grown and sim.trade[i] == T["child"]:
            out.append(f"{pid} is a child")
        town = sim.towns[int(sim.home[i])]
        if not self.walk(st.get(town, "x"), st.get(town, "y")):
            out.append(f"{pid} lives where you cannot walk")
        return out


def problems(world, known: Known, q: Quest, reach: np.ndarray) -> list[str]:
    if not q.ways:
        return ["no way to mend it"]
    v = Check(world, known, q, reach)
    out = _graph(q)
    for s in q.steps.values():
        if step_done(world, known, q, s):
            out.append(f"{s.id}: {s.verb} is done already")
        out += [f"{s.id}: {p}" for p in _step(v, s)]
    if q.giver in (val for k, val in q.trouble.roles.items() if k != "victim"):
        out.append("the giver is one of the trouble's own roles")
    return out + KINDS[q.kind].problems(v)


def _graph(q: Quest) -> list[str]:
    out = []
    for s in q.steps.values():
        if s.verb not in VERBS:
            out.append(f"{s.id}: unknown verb {s.verb}")
        if s.rule not in RULES:
            out.append(f"{s.id}: made by no rule ({s.rule})")
        if not s.needs:
            out.append(f"{s.id}: can never be opened")
        for alt in s.needs:
            for n in alt:
                if n not in q.steps:
                    out.append(f"{s.id}: needs {n}, which is not in the quest")
                elif n == s.id:
                    out.append(f"{s.id}: needs itself")
    if _order(q) is None:
        out.append("the steps wait on each other in a ring")
    alive = alive_steps(q, set())
    out += [f"{sid}: can never be reached" for sid in q.steps if sid not in alive]
    out += [f"way {way}: its last step can never be reached" for way, last in q.ways.items() if last not in alive]
    used = {n for s in q.steps.values() for alt in s.needs for n in alt} | set(q.ways.values())
    return out + [f"{sid}: leads nowhere" for sid in q.steps if sid not in used]


def _order(q: Quest) -> list[str] | None:
    deps = {sid: {n for alt in s.needs for n in alt} for sid, s in q.steps.items()}
    out, done = [], set()
    while len(out) < len(deps):
        free = [sid for sid, d in deps.items() if sid not in done and d <= done]
        if not free:
            return None
        for sid in free:
            done.add(sid)
            out.append(sid)
    return out


def _step(v: Check, s: Step) -> list[str]:
    """What every step shares, then what its rule checks."""
    st = v.world.store
    rule = RULES.get(s.rule)
    out: list[str] = []
    if "person" in s.roles:
        out += v.person(s.roles["person"], well=getattr(rule, "well", True))
    if s.at and s.at.startswith("place:") and not v.walk(st.get(s.at, "x"), st.get(s.at, "y")):
        out.append("its town cannot be walked to")
    if "herd" in s.roles:
        h = s.roles["herd"]
        if st.get(h, "count", 0) <= 0:
            out.append("the herd is gone")
        elif not v.walk(st.get(h, "x"), st.get(h, "y")):
            out.append("the herd cannot be walked to")
    return out + (rule.problems(v, s) if rule else [])
