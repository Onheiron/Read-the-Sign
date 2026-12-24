"""A telling you have heard, as moments for the narrator: the deed, its side's words, its numbers, its time.

Used by the old ones' stories, by asking for a side's telling in a quest, and by carvings read.
"""

from __future__ import annotations

from ..core.actions import Beat, View
from ..data.lines import LEFT_FOR
from ..story import tellings as T


def telling_beats(view: View, tid: str, teller: str) -> list[Beat]:
    """A telling in Known as moments for the narrator."""
    k = view.known
    q = {a: str(k.get(tid, a) or "") for a in ("verb", "side", "why", "leader", "whom", "level")}
    q["cause"] = LEFT_FOR.get(str(k.get(tid, "cause")), "hard years")
    q["a"] = str(k.get(k.get(tid, "a"), "name") or "")
    q["b"] = str(k.get(k.get(tid, "b"), "name") or "the ones before")
    q["place"] = str(k.get(tid, "place") or "a town")
    q["frm"] = str(k.get(k.get(tid, "frm"), "name") or "another town")
    q["dead"] = _many(int(k.get(tid, "dead") or 0))
    q["ago"] = _ago(k, tid)
    q["teller"] = teller
    q["relic"] = str(k.get(k.get(tid, "relic"), "gloss") or "a great thing")
    q["key"] = tid
    beats = [Beat("telling", q)]
    relic = k.get(tid, "relic")
    if relic and q["verb"] in T.WARS:
        beats.append(Beat("telling.relic", {"relic": str(k.get(relic, "gloss")), "side": q["side"], "verb": q["verb"],
                                            "key": f"{tid}:relic"}))
    return beats


def _many(n: int) -> str:
    if n <= 0:
        return "none"
    if n < 5:
        return "a few"
    if n < 15:
        return "some ten"
    if n < 35:
        return "some twenty"
    if n < 70:
        return "some fifty"
    return "a hundred and more"


def _ago(k, tid: str) -> str:
    w = k.get(tid, "when")
    if w == "year":
        people = k.get(k.get(tid, "by"), "by") if str(k.get(tid, "by")).startswith("place:") else ""
        name = k.get(people, "name") or "its makers"
        return f"in the {_nth(int(k.get(tid, 'year') or 1))} year of the {name}"
    g = round(int(k.get(tid, "ago") or 0) / T.GEN)
    return {"saw": "in their own youth", "parents": "when their parents were young", "grandparents": "in their grandparents' day",
            "generations": f"{_count(g)} generations ago",
            "long": f"{_count(g)} generations ago" if g <= 10 else "long ago, in the first days"}[str(w)]


def _count(n: int) -> str:
    return ("one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten")[min(max(n, 1), 10) - 1]


def _nth(n: int) -> str:
    suffix = "th" if 10 <= n % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{n}{suffix}"
