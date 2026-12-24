"""The journal: your troubles taken on, drawn from what you know of them and nothing else.

For each: who asked and what is wrong, what you have done, what you can do now and where,
and what each step still waits on. Closed ways are told as closed; what you never learnt of
is not there.
"""

from __future__ import annotations

import math

from ..core.actions import View
from ..play import quest as Q

TROUBLE = {"hunger": "Hunger in {town}", "fever": "Fever in {town}", "beast": "A beast near {town}",
           "theft": "A theft in {town}", "feud": "A feud in {town}"}
ENDED = {"mended": "mended", "passed": "came right by itself", "lost": "lost"}


def render(view: View) -> list[str]:
    k = view.known
    quests = list(k.of_kind("quest"))
    if not quests:
        return ["JOURNAL", "", "You have taken on nothing yet. Ask the folk of a town what troubles them."]
    out = ["JOURNAL", ""]
    for qid in sorted(quests, key=lambda q: (k.get(q, "status") != "open", -(k.get(q, "given") or 0))):
        town = Q.name_of(view, k.get(qid, "town"))
        title = TROUBLE[k.get(qid, "trouble")].format(town=town)
        status = k.get(qid, "status")
        if status != "open":
            out.append(f"  {title}: {ENDED[status]}.")
            continue
        out.append(f"● {title}, asked by {Q.name_of(view, k.get(qid, 'giver'))}")
        done = [s for s in k.get(qid, "steps", ()) if k.get(s, "done")]
        closed = [s for s in k.get(qid, "steps", ()) if k.get(s, "closed")]
        for s in done:
            out.append(f"    ✓ {Q.words(view, s)}")
        for s in closed:
            out.append(f"    ✗ {Q.words(view, s)} (no longer)")
        now, later = [], []
        for sid, wait in Q.blocked(view, qid):
            (later if wait else now).append((sid, wait))
        for sid, _ in now:
            out.append(f"    ○ {Q.words(view, sid)}{_where(view, sid)}")
        for sid, wait in reversed(later):
            told = [w for w in wait if k.get(w, "verb")]
            if len(told) < len(wait):
                out.append(f"    ◌ {Q.words(view, sid)}: you do not know yet what it takes. Ask about.")
            else:
                out.append(f"    ◌ {Q.words(view, sid)}, once you {Q._and([Q.words(view, w) for w in told[:3]])}")
        if not now and not later:
            out.append("    Nothing you know of is left to try.")
        out.append("")
    return out


COMPASS = ("north", "northeast", "east", "southeast", "south", "southwest", "west", "northwest")


def _where(view: View, sid: str) -> str:
    k = view.known
    at = k.get(sid, "at") or ""
    r = k.get(sid, "roles") or {}
    for key in ("plant", "herd"):
        spot = f"spot:{r.get(key)}"
        if r.get(key) and k.knows(spot, "x"):
            return f" ({_bearing(view, k.get(spot, 'x'), k.get(spot, 'y'))})"
    if k.get(sid, "verb") == "await":
        town = r.get("to", "")
    else:
        town = k.get(r["person"], "town") if r.get("person") else at if at.startswith("place:") else ""
    if not town or not k.knows(town, "x"):
        return ""
    if (k.get(town, "x"), k.get(town, "y")) == view.here:
        return " (here)"
    return f" (in {Q.name_of(view, town)}, {_bearing(view, k.get(town, 'x'), k.get(town, 'y'))})"


def _bearing(view: View, x: int, y: int) -> str:
    hx, hy = view.here
    dx, dy = x - hx, y - hy
    if abs(dx) + abs(dy) <= 1:
        return "close by"
    i = round((math.degrees(math.atan2(dx, -dy)) % 360) / 45) % 8
    return f"to the {COMPASS[i]}"
