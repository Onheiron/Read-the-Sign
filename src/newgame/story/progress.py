"""When a step is done, and when a trouble is mended: always in the world's own terms.

A step is done when what it asks is true, however you made it so: you know the fact (in
Known), you carry the thing, the deed is in the world's record of what you did, the healer
has come. The goal is the trouble gone from the living world. What "done" means for each
rule, and the goal of each kind, is declared with the kind (story/kinds).
"""

from __future__ import annotations

from ..core.known import Known
from .quest import Quest, Step
from .registry import KINDS, RULES


def step_done(world, known: Known, q: Quest, s: Step) -> bool:
    return RULES[s.rule].done(world, known, q, s)


def ready(world, known: Known, q: Quest, s: Step, closed: set[str]) -> bool:
    """Every step of one of its alternatives is done (and it is not closed)."""
    if s.id in closed:
        return False
    return any(all(step_done(world, known, q, q.steps[n]) for n in alt) for alt in s.needs)


def alive_steps(q: Quest, closed: set[str]) -> set[str]:
    """Steps that can still be done: not closed, and some alternative of theirs still alive."""
    ok: set[str] = set()
    changed = True
    while changed:
        changed = False
        for sid, s in q.steps.items():
            if sid in ok or sid in closed:
                continue
            if any(all(n in ok for n in alt) for alt in s.needs):
                ok.add(sid)
                changed = True
    return ok


def mended(world, q: Quest) -> bool:
    return KINDS[q.kind].goal(world, q)


def why_lost(world, q: Quest, closed: set[str]) -> str:
    why = KINDS[q.kind].lost(world, q)
    if why:
        return why
    alive = alive_steps(q, closed)
    return "" if any(last in alive for last in q.ways.values()) else "no way left"
