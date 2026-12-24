"""The words of the steps every kind shares, and of the fact many share (where a herd beds)."""

from __future__ import annotations

from ..steps import TOPICS, says


@says("meet")
def _meet(w) -> str:
    return f"find {w.n('person', 'someone')}"


@says("gather", "gather food")
def _gather(w) -> str:
    return f"gather {w.n('plant', 'what is wanted')}"


@says("hunt", "hunt food")
def _hunt(w) -> str:
    return f"hunt {w.n('herd', 'game')}"


@says("give want")
def _give_want(w) -> str:
    if w.r.get("favour"):
        what = "fresh meat" if w.r.get("item") == "meat" else f"some {w.n('item', 'of what they want')}"
        return f"bring {w.n('to', 'them')} {what}"
    if "item" not in w.r:
        return f"give {w.n('to', 'them')} something they value"
    return f"give {w.n('item', 'the gift')} to {w.n('to', 'them')}"


@says("ask ground")
def _ask_ground(w) -> str:
    return f"ask {w.n('person', 'someone')} where {w.n('about', 'the beasts')} bed down"


def _ground(view, qid) -> str:
    k = view.known
    beast = k.get(qid, "beast")
    return f"where the {k.get(k.get(beast, 'species'), 'name')} beds down" if beast else "where the beasts bed down"


TOPICS["ground"] = _ground
