"""M47 the people you know (Carlo, 2026-12-23, "Parti con M47"): what you have seen and been told of the folk and towns of
the living world, kept as you learnt it and dated, never read off the world as it is now.

`state.folk_known` = {"people": {sim id: {...}}, "towns": {town key: {...}}}. Filled by `town` (you walk into a town: who
leads it, how many mouths, the granary's days, who is sick, how they take you; and the dead of it you knew), `person` (you
talk to someone, they walk with you or they know your face: their trade, age, family, what they think of you), `heard`
(someone tells you of another town they have news of: dated by when they heard it). Kept per body beside the site's world
(sim/store.keep_site) and given back at the next landing there (`carried`: marked as what you knew last time).
`rows(ws, width)` is the journal's People tab, `lines(st)` the same in plain text.
"""

from __future__ import annotations

from .. import marks

FEEL = [(40, "fond of you"), (15, "warm to you"), (-15, "neither warm nor cold"), (-40, "cool to you"), (-999, "against you")]


def _book(st) -> dict:
    book = st.folk_known
    book.setdefault("people", {})
    book.setdefault("towns", {})
    return book


def feel(n: float) -> str:
    return next(w for top, w in FEEL if n >= top)


def day(turn: int) -> int:
    return turn // 24 + 1


def person(scene, sim, p, how: str) -> None:
    """What you learn of someone by meeting them."""
    if p is None:
        return
    st = scene.state
    book = _book(st)
    town = sim.towns.get(p.town)
    kin = []
    for kid, rel in sorted(p.kin.items()):
        k = sim.people.get(kid)
        if k is not None:
            kin.append([rel, k.name, k.alive, kid])
    from . import years

    old = book["people"].get(p.id, {})
    book["people"][p.id] = {
        "name": p.name, "town": town.key if town else p.town, "town_name": str(town.name) if town else "", "job": p.job,
        "age": p.age, "alive": p.alive, "cause": p.cause, "met": old.get("met", st.turn), "seen": st.turn, "how": how,
        "feel": round(sim.regard(p)), "kin": kin, "walked": years.walked_before(sim, p) or bool(old.get("walked")),
        "old": False,
    }


def town(scene, sim, t, how: str = "seen", by: str = "", when: int | None = None) -> None:
    """What you see of a town walking into it, or what someone who has news of it tells you."""
    if t is None:
        return
    st = scene.state
    book = _book(st)
    folk = sim._townsfolk(t)
    leader = next((p for p in folk if p.job == "elder"), None)
    sick = sum(1 for p in folk if p.sick > 0)
    days = round(t.granary / max(1.0, len(folk) * 0.9), 1)
    trouble = [k for k, _d in sim.troubles(t)]
    when = st.turn if when is None else when
    old = book["towns"].get(t.key, {})
    if how != "seen" and old.get("when", -1) >= when:
        return  # what you saw yourself, or heard later, stands
    book["towns"][t.key] = {"name": str(t.name), "when": when, "how": how, "by": by, "leader": leader.name if leader else "",
                            "folk": len(folk), "days": days, "sick": sick, "feel": round(sim.fondness(t)),
                            "trouble": trouble, "old": False}
    if how == "seen":  # in its square you hear who of the folk you knew has died
        for pid, rec in book["people"].items():
            q = sim.people.get(pid)
            if rec.get("town") == t.key and q is not None and rec.get("alive") and not q.alive:
                rec.update(alive=False, cause=q.cause, seen=st.turn)


def heard(scene, sim, p) -> str:
    """Someone you talk to tells you of another town they have news of (the freshest): dated by when they heard it."""
    here = sim._town_at(scene.pos)
    news = sorted((b for b in p.beliefs.values() if b.get("data", {}).get("town") and (here is None or b["data"]["town"] != here.key)
                   and b["data"]["town"] in sim.towns), key=lambda b: -b["heard"])
    if not news:
        return ""
    t = sim.towns[news[0]["data"]["town"]]
    town(scene, sim, t, "heard", p.name, scene.state.turn - max(0, sim.t - news[0]["heard"]))
    return str(t.name)


def carried(st, kept: dict) -> None:
    """What this body knew of the site's folk on an earlier landing: kept, marked as old."""
    if not kept:
        return
    book = {"people": {}, "towns": {}}
    for k in ("people", "towns"):
        for key, rec in kept.get(k, {}).items():
            book[k][key] = dict(rec, old=True, seen=-1 if k == "people" else rec.get("seen", -1), when=-1)
    st.folk_known = book


# ---------------------------------------------------------------------------------------------------- telling
def _when(rec: dict, key: str = "when") -> str:
    if rec.get("old"):
        return "on your last landing"
    return f"day {day(rec.get(key, 0))}"


def _town_text(rec: dict) -> list[str]:
    if rec.get("how") == "seen":
        out = [f"you saw it, {_when(rec)}"]
    else:
        out = [f"word from {rec.get('by', 'someone')}, as it was {_when(rec)}"]
    bits = []
    if rec.get("leader"):
        bits.append(f"led by {rec['leader']}")
    bits.append(f"{rec.get('folk', 0)} mouths")
    d = rec.get("days", 0)
    bits.append("the granary empty" if d < 0.5 else f"food for about {d:g} days")
    if rec.get("sick"):
        bits.append(f"{rec['sick']} sick")
    out.append(", ".join(bits))
    if rec.get("how") == "seen":
        n = rec.get("feel", 0)
        out.append("the town is " + (feel(n) if abs(n) >= 15 else "neither warm nor cold to you"))
    return out


def lines(st) -> list[str]:
    """The People tab in plain words (the text loop, tests)."""
    book = _book(st)
    out = []
    for key, rec in sorted(book["towns"].items(), key=lambda kv: kv[1]["name"]):
        out.append(f"{rec['name']}: " + "; ".join(_town_text(rec)) + ".")
        for pid, p in sorted(book["people"].items(), key=lambda kv: (not kv[1].get("alive", True), kv[1]["name"])):
            if p.get("town") == key:
                out.append("  " + _person_text(p))
    for pid, p in sorted(book["people"].items(), key=lambda kv: kv[1]["name"]):
        if p.get("town") not in book["towns"]:
            out.append(_person_text(p))
    return out


def _person_text(p: dict) -> str:
    if not p.get("alive", True):
        return f"{p['name']}, once {p['job']}: dead ({p.get('cause') or 'you do not know of what'})."
    bits = [f"{p['job']}, {p['age']}", feel(p.get("feel", 0))]
    if p.get("walked"):
        bits.append("walked with you")
    fam = [f"{rel} {name}" + ("" if alive else " (dead)") for rel, name, alive, _k in p.get("kin", [])][:4]
    if fam:
        bits.append("family: " + ", ".join(fam))
    return f"{p['name']}: " + "; ".join(bits) + f" (last seen {_when(p, 'seen')})."


def rows(ws, width: int) -> list:
    """The journal's People tab: every town you know of, with what you last saw or heard of it, and its folk you met."""
    from ..hud_panels import _rule
    from ..ui.frame import wrap

    if ws is None:
        return [[("Nobody yet.", "d")]]
    book = _book(ws.state)
    if not book["people"] and not book["towns"]:
        return [[("You have not met anyone yet. Walk into a town and talk to its folk.", "d")]]
    out: list = []
    for key, rec in sorted(book["towns"].items(), key=lambda kv: (kv[1].get("how") != "seen", kv[1]["name"])):
        out.append(_rule(rec["name"], width))
        how, *facts = _town_text(rec)
        out.append([("◷ ", "k"), (how, "d")])
        for f in facts:
            out += [[("  ", ""), (w.text, "")] for w in wrap(f, width - 2)]
        for t in rec.get("trouble", [])[:3]:
            out.append([("▲ ", "a"), (TROUBLE.get(t, t), "a")])
        folk = [(pid, p) for pid, p in book["people"].items() if p.get("town") == key]
        for _pid, p in sorted(folk, key=lambda kv: (not kv[1].get("alive", True), kv[1]["name"])):
            out += _person_rows(p, width)
        out.append([])
    stray = [p for p in book["people"].values() if p.get("town") not in book["towns"]]
    if stray:
        out.append(_rule("Elsewhere", width))
        for p in sorted(stray, key=lambda p: p["name"]):
            out += _person_rows(p, width)
    return out


TROUBLE = {"hunger": "short of food", "fever": "a fever in the houses", "beast": "a beast has struck", "game": "the game is gone",
           "outlaw": "outlaws on the roads", "feud": "two houses at odds"}


def _person_rows(p: dict, width: int) -> list:
    from ..ui.frame import wrap

    if not p.get("alive", True):
        return [[("✝ ", "k"), (marks.plain(p["name"]), "k"), (f"  once {p['job']}, dead of {p.get('cause') or 'what you do not know'}", "k")]]
    n = p.get("feel", 0)
    style = "g" if n >= 15 else "Mk" if n <= -40 else "a" if n <= -15 else ""
    icon = "♥ " if n >= 40 else "☻ " if n > -15 else "✗ "
    head = [(icon, style or "U"), (marks.plain(p["name"]), "b"), (f"  {p['job']}, {p['age']}", "d"), (f"  · {feel(n)}", style or "d")]
    out = [head]
    extra = []
    if p.get("walked"):
        extra.append("walked with you")
    fam = [f"{rel} {name}" + ("" if alive else " ✝") for rel, name, alive, _k in p.get("kin", [])][:4]
    if fam:
        extra.append("family: " + ", ".join(fam))
    extra.append(f"last seen {_when(p, 'seen')}")
    out += [[("    ", ""), (w.text, "d")] for w in wrap("; ".join(extra), width - 4)]
    return out
