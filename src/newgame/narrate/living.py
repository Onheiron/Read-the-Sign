"""Moments of the living: plants and herds you see, the folk of a town, and what people tell you.

Everything is read from Known: a herd as you saw it, a tale in the words of who told it.
"""

from __future__ import annotations

import math
from typing import Any

from ..core.actions import View
from . import view as V

Moment = tuple[str, dict[str, Any]]
SIZE = {"small": "no bigger than a cat", "medium": "the size of a deer", "large": "as big as an ox"}


def count_word(n: int) -> str:
    if n <= 1:
        return "one"
    if n == 2:
        return "two"
    if n <= 5:
        return "a few"
    if n <= 14:
        return "some ten"
    if n <= 30:
        return "some twenty"
    return "a great many"


def plant(view: View, pid: str) -> Moment:
    k = view.known
    q = {a: str(k.get(pid, a) or "") for a in ("name", "form", "noun", "leaf", "colour", "bloom", "bears", "layer")}
    q["bloom"] = q["bloom"] or "none"
    q["key"] = pid
    return "plant", q


def herd(view: View, hid: str) -> Moment:
    k = view.known
    sid = k.get(hid, "species")
    x, y = view.here
    hx, hy = k.get(hid, "x"), k.get(hid, "y")
    d = math.hypot(hx - x, hy - y)
    where = "close by" if d < 1 else V.where([V.sector(x, y, hx, hy)])
    first = f"told:{sid}" not in k.told
    k.told[f"told:{sid}"] = view.hour
    n = int(k.get(hid, "count") or 1)
    return "herd", {"name": str(k.get(sid, "name")), "many": count_word(n), "lone": "yes" if n == 1 else "no",
                    "where": where, "size": SIZE[k.get(sid, "size")], "legs": str(k.get(sid, "legs")),
                    "cover": str(k.get(sid, "cover")), "feature": str(k.get(sid, "feature")),
                    "first": "yes" if first else "no", "band": V.band(d), "key": hid}


def folk(view: View, tid: str) -> Moment:
    busy = dict(view.known.get(tid, "busy", ()))
    words = {"children": "", "working": "", "about": "", "sick": "", "out": ""}
    if busy.get("children"):
        words["children"] = "yes"
    if busy.get("at work"):
        words["working"] = count_word(busy["at work"])
    if busy.get("about"):
        words["about"] = count_word(busy["about"])
    if busy.get("sick"):
        words["sick"] = count_word(busy["sick"])
    if busy.get("out"):
        words["out"] = "yes"
    quiet = "yes" if not busy.get("about") and not busy.get("at work") else "no"
    return "folk", {**{k: v or "no" for k, v in words.items()}, "quiet": quiet,
                    "period": str(view.known.get("sky", "period", "day")), "key": tid}


def name_of(view: View, eid: str, here: str = "") -> str:
    k = view.known
    if not eid or eid == "someone":
        return "someone"
    if eid == "you":
        return "a stranger"
    if eid == "flock":
        return "the flock"
    name = k.get(eid, "name")
    if eid.startswith("species:"):
        return (f"an {name}" if str(name)[0] in "aeiou" else f"a {name}") if name else "a beast"
    if eid.startswith("place:"):
        return "here" if eid == here else str(name or "a town nearby")
    return str(name or "someone")


def tale(view: View, tid: str, day: float, here: str) -> Moment:
    k = view.known
    when = ago(view.hour - float(k.get(tid, "hour")), day)
    town = k.get(tid, "town")
    n = int(k.get(tid, "count") or 0)
    return "tale", {"verb": str(k.get(tid, "verb")), "who": name_of(view, k.get(tid, "who"), here),
                    "whom": name_of(view, k.get(tid, "whom"), here),
                    "where": "here" if town == here else f"in {name_of(view, town, here)}",
                    "here": "yes" if town == here else "no", "when": when, "count": str(n), "many": count_word(n),
                    "you": "yes" if k.get(tid, "who") == "you" else "no",
                    "place": str(k.get(town, "name") or "a town nearby"),
                    "fromhere": "yes" if k.get(tid, "whom") == here else "no",
                    "teller": name_of(view, k.get(tid, "by")), "key": tid}


def differs(view: View, tid: str, other: str) -> Moment | None:
    """Where this version is not the one heard before."""
    k = view.known
    what = []
    if k.get(tid, "verb") != k.get(other, "verb"):
        what.append("verb")
    if k.get(tid, "who") != k.get(other, "who"):
        what.append("who")
    if k.get(tid, "count") != k.get(other, "count"):
        what.append("count")
    if abs(float(k.get(tid, "hour")) - float(k.get(other, "hour"))) >= 12:
        what.append("day")
    if not what:
        return "tale.same", {"other": name_of(view, k.get(other, "by")), "key": tid}
    return "tale.differs", {"other": name_of(view, k.get(other, "by")), "what": what[0], "key": tid}


def ago(hours: float, day: float) -> str:
    days = hours / day
    if days < 0.6:
        return "today"
    if days < 1.6:
        return "yesterday"
    if days < 2.6:
        return "two days ago"
    if days < 7:
        return "a few days ago"
    return "some days ago"
