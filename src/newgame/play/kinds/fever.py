"""Fever in play: the plant that eases it given to the sick, or a healer asked to come."""

from __future__ import annotations

from ...core.actions import Choice
from ...core.events import Event
from ...data import quests as D
from ..deeds import AGREED, GIVING, Agreed, Giving
from ..steps import TOPICS, Play, playing, says


def _gifts(view, qid, tid, have) -> list[Choice]:
    k = view.known
    return [Choice(("give", of, k.get(qid, "sick"), qid), f"Give the {k.get(item, 'name')} to the sick (1h)", "quest", 1.0,
                   rank=0, glyph="♦") for of, item in have.items() if k.get(of, "heals") == "fever"]


playing(Play("fever", title="Fever in {town}", gifts=_gifts))
TOPICS["cure"] = lambda view, qid: "what would ease the fever"


def _data(world, of, to, tid) -> dict:
    """A cure given to the sick: it goes round the sick of the town, as far as it will."""
    if not (to.startswith("person:") and world.store.get(of, "heals") == "fever"):
        return {}
    sim = world.sim
    sick = [sim.ids[j] for j in range(len(sim.ids)) if sim.alive[j] and sim.at[j] == sim.town_of[tid] and sim.fever[j] > 0]
    return {"cure": True, "sick": sick[:D.HELPINGS * 2], "count": 1}


def _cured(world, e: Event) -> None:
    if e.data.get("cure"):
        sim = world.sim
        sim.cure([int(sim.row[p]) for p in e.data["sick"]], sim.town_of[e.roles["town"]])


GIVING["fever"] = Giving(data=_data, effect=_cured)


def _came(world, e: Event) -> None:
    sim = world.sim
    sim.call_healer(sim.row[e.roles["person"]], sim.town_of[e.roles["to"]])


AGREED["come"] = Agreed(effect=_came)


@says("ask cure")
def _ask(w) -> str:
    return f"ask {w.n('person', 'someone')} what would ease the fever"


@says("give cure")
def _give(w) -> str:
    return f"give {w.n('item', 'the cure')} to {w.n('to', 'the sick')}"


@says("persuade come")
def _come(w) -> str:
    return f"ask {w.n('person', 'someone')} to come and tend the sick of {w.n('to', 'the town')}"


@says("await healer")
def _await(w) -> str:
    return f"wait in {w.n('to', 'the town')} for the healer to come"
