"""A feud in play: both sides heard, then peace asked of one of the two, or the elder asked to judge."""

from __future__ import annotations

from ...core.events import Event
from ..deeds import AGREED, Agreed
from ..steps import TOPICS, Play, playing, says

playing(Play("feud", title="A feud in {town}"))
TOPICS["side"] = lambda view, qid: "for their side of the quarrel"


@says("ask side")
def _ask(w) -> str:
    return f"hear {w.n('person', 'someone')}'s side of the quarrel"


@says("persuade peace")
def _peace(w) -> str:
    return f"ask {w.n('person', 'someone')} to make peace with {w.n('b', 'the other')}"


@says("persuade judge")
def _judge(w) -> str:
    return f"ask {w.n('person', 'someone')} to hear {w.n('a', 'the one')} and {w.n('b', 'the other')} and judge between them"


def _reconciled(world, e: Event) -> None:
    sim = world.sim
    by = "you" if e.roles["what"] == "peace" else e.roles["person"]
    sim.reconcile(e.roles["a"], e.roles["b"], sim.town_of[e.roles["to"]], by=by)


AGREED["peace"] = AGREED["judge"] = Agreed(effect=_reconciled)
