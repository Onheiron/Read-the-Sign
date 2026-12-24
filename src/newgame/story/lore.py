"""What people know, and what they tell when you ask: the truth of the world, as one person has it.

Who knows what, and what they say, is each fact's own (story.registry, story/kinds): a healer
the plants that ease a fever, a hunter the grounds near their town, an old one the deeds of
their people. Asking copies what they know into Known, told by them.
"""

from __future__ import annotations

from ..core.known import Known, Source
from .quest import Quest
from .registry import FACTS, KINDS


def topics(known: Known, q_id: str) -> list[str]:
    """What you could ask about, for a quest you know of."""
    base = list(KINDS[known.get(q_id, "trouble")].topics) if known.get(q_id, "trouble") in KINDS else []
    steps = [known.get(s, "roles", {}).get("fact") for s in known.get(q_id, "steps", ()) if known.get(s, "verb") == "ask"]
    return list(dict.fromkeys(base + [f for f in steps if f]))


def answer(world, q: Quest, pid: str, fact: str) -> object | None:
    """What this person truly knows of it (None: nothing)."""
    return FACTS[fact].answer(world, q, pid)


def teach(world, known: Known, q: Quest, pid: str, fact: str, value: object) -> list[str]:
    """Copy what they told into Known. Returns the entities you learnt of."""
    return FACTS[fact].teach(world, known, q, pid, value, Source("told", world.hour, by=pid))
