"""The past as each side tells it: who knows a deed, and the version they give.

One truth (the deeds in the world store), many tellings. Whoever did a deed tells it with
their reason, their leader as a hero, their dead few; those it was done to tell it as a
wrong, with the others' reason as an excuse, their own dead many and the town by its old
name; a third people tells only that it happened, and that each side tells it its own way.
Folk know the deeds of their own people (the old ones all of them, the young only what is
in living memory), whatever happened at their own town, and the great wars of the land.
A carving is a telling too, by its makers, dated by their own count of years.
"""

from __future__ import annotations

from ..core.known import Known, Source
from ..data import peoples as D
from ..sim.engine import YEAR_H

GEN = 25                 # years in a generation, as folk reckon
LIVING = 70              # what the young still hear of: deeds this recent
OLD = 45                 # from this age folk know all the songs of their people
WARS = ("burned", "took", "repulsed")


def years_of(world, pid: str) -> float:
    sim = world.sim
    return float(sim.age[sim.row[pid]] / YEAR_H)


def side(world, pid: str, deed: str) -> str:
    st = world.store
    p = st.get(pid, "people")
    if p == st.get(deed, "a"):
        return "doer"
    if p == st.get(deed, "b"):
        return "done to"
    return "other"


def knows(world, pid: str, deed: str) -> bool:
    """Does this person know this deed (as their people tell it)?"""
    st = world.store
    if st.get(st.get(deed, "a"), "gone"):
        return False
    ago = st.get(deed, "ago")
    years = years_of(world, pid)
    own = side(world, pid, deed) != "other"
    town = st.get(pid, "town")
    old = years >= OLD or st.get(pid, "trade") == "elder"
    if own and (old or ago <= LIVING):
        return True
    if town and town in (st.get(deed, "at"), st.get(deed, "frm")) and (old or ago <= LIVING):
        return True
    return st.get(deed, "verb") in WARS and old and ago <= 150


def known_deeds(world, pid: str) -> list[str]:
    return [d for d in world.store.of_kind("past") if knows(world, pid, d)]


def next_for(world, known: Known, pid: str, here: str, carried_from: tuple[str, ...] = ()) -> str:
    """What this person would tell next: of a ruin whose things you show them, of this place, their own, wars first."""
    st = world.store
    told = set(known.get(pid, "told_past", ()))
    best, key = "", None
    for d in known_deeds(world, pid):
        if d in told:
            continue
        verb = st.get(d, "verb")
        k = (st.get(d, "at") in carried_from, st.get(d, "at") == here or st.get(d, "frm") == here,
             side(world, pid, d) != "other", verb in WARS, verb in ("made", "peace", "came"), -st.get(d, "ago"))
        if key is None or k > key:
            best, key = d, k
    return best


def when(ago: int, years: float) -> str:
    if ago <= years - 8:
        return "saw"
    g = ago / GEN
    if g < 1.5:
        return "parents"
    if g < 2.5:
        return "grandparents"
    if g < 5.5:
        return "generations"
    return "long"


def telling(world, pid: str, deed: str) -> dict[str, object]:
    """This person's version of the deed: their side, their names, their reasons, their numbers."""
    st = world.store
    s = side(world, pid, deed)
    a, b = st.get(deed, "a"), st.get(deed, "b")
    cause = st.get(deed, "cause")
    dead = int(st.get(deed, "dead") or 0)
    if s == "doer":
        dead = max(1, dead // 3) if dead else 0
        why = D.REASONS[cause][0] if cause in D.REASONS else ""
    elif s == "done to":
        dead = dead * 2
        why = D.REASONS[cause][1] if cause in D.REASONS else ""
    else:
        why = ""
    at = st.get(deed, "at")
    place = st.get(at, "name") if at else ""
    if s == "done to" and st.get(deed, "old_name"):
        place = st.get(deed, "old_name")
    leader = st.get(deed, "leader") if s == "doer" or st.get(deed, "verb") in ("came", "founded", "made", "learned") else ""
    whom = st.get(deed, "whom") if s == "done to" else ""
    if s == "doer" and st.get(deed, "verb") in ("peace", "wed", "refused"):
        whom = st.get(deed, "whom")
    return {"deed": deed, "verb": st.get(deed, "verb"), "side": s, "a": a, "b": b, "at": at, "place": place,
            "cause": cause or "", "why": why, "dead": dead, "leader": leader or "", "whom": whom or "",
            "relic": st.get(deed, "relic") or "", "level": st.get(deed, "level") or "",
            "when": when(int(st.get(deed, "ago")), years_of(world, pid)), "ago": int(st.get(deed, "ago")),
            "frm": st.get(deed, "frm") or ""}


def carving(world, deed: str, by: str) -> dict[str, object]:
    """What a carving says of a deed: its makers' telling, dated by their own count."""
    st = world.store
    t = {"deed": deed, "verb": st.get(deed, "verb"), "side": "doer" if by == st.get(deed, "a") else "done to",
         "a": st.get(deed, "a"), "b": st.get(deed, "b"), "at": st.get(deed, "at"), "place": st.get(st.get(deed, "at"), "name"),
         "cause": st.get(deed, "cause") or "", "why": "", "dead": 0, "leader": st.get(deed, "leader") or "",
         "whom": st.get(deed, "whom") or "", "relic": st.get(deed, "relic") or "", "level": "",
         "when": "year", "ago": int(st.get(deed, "ago")), "frm": ""}
    t["year"] = int(st.get(deed, "year")) - int(st.get(by, "first") or 0) + 1
    if t["cause"] in D.REASONS and t["side"] == "doer":
        t["why"] = D.REASONS[t["cause"]][0]
    return t


def founding(world, ruin: str) -> str:
    """The deed that founded a ruin's town (its founding stone over the gate), if it has one."""
    st = world.store
    for d in st.of_kind("past"):
        if st.get(d, "at") == ruin and st.get(d, "verb") in ("came", "founded", "rebuilt"):
            return d
    return ""


def learn(world, known: Known, t: dict[str, object], by: str, src: Source) -> str:
    """A telling into Known: the deed as an entity of what you were told, and the telling itself."""
    st = world.store
    deed = str(t["deed"])
    tid = f"telling:{deed}:{by}"
    for attr, value in t.items():
        known.learn(tid, attr, value, src)
    known.learn(tid, "by", by, src)
    known.learn(tid, "kind", "telling", src)
    known.learn(deed, "kind", "past", src)
    for attr in ("verb", "at", "a", "b"):
        known.learn(deed, attr, t[attr], src)
    known.learn(deed, "ago", t["ago"], src)
    for p in (t["a"], t["b"]):
        if p and not known.get(p, "name"):
            known.learn(p, "name", st.get(p, "name"), src)
    frm = t.get("frm")
    if frm and not known.get(frm, "name"):          # the town they came out of: by name, not where it lies
        known.learn(frm, "name", st.get(frm, "name"), src)
    at = t["at"]
    if at and st.get(at, "type") == "ruin":
        known.learn(at, "name", t["place"] if t["side"] != "done to" or not st.get(deed, "old_name") else st.get(at, "name"),
                    src)
        known.learn(at, "people", st.get(at, "people"), src)
    if t["relic"]:
        r = str(t["relic"])
        for attr in ("name", "gloss", "made_by", "what"):
            known.learn(r, attr, st.get(r, attr), src)
        known.learn(r, "kind", "relic", src)
        if t["verb"] in WARS:
            known.learn(r, "taken_in", deed, src)
    return tid


def tellings_of(known: Known, deed: str) -> list[str]:
    return [e for e in known.of_kind("telling") if known.get(e, "deed") == deed]


def both_sides(known: Known, deed: str) -> bool:
    sides = {known.get(e, "side") for e in tellings_of(known, deed)}
    return {"doer", "done to"} <= sides
