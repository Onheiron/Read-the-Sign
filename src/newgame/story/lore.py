"""What people know, and what they tell when you ask: the truth of the world, as one person has it.

A healer knows the plants that ease a fever; a hunter or herder knows where the beasts of
the land round their town bed down; a trader, and an elder, know which towns have food to
spare; the two at odds each know their own side; a witness knows what they saw that night,
and the thief's own house knows where the food came from. Asking copies what they know into
Known, told by them.
"""

from __future__ import annotations

from ..core.known import Known, Source
from ..data import quests as D
from ..sim.engine import T
from . import tellings
from .quest import Quest
from .troubles import clue_look
from .truth import knows, where_known_by

PLANT_LOOKS = ("name", "form", "noun", "layer", "leaf", "colour", "bloom", "bears", "tall")
BEAST_LOOKS = ("name", "size", "legs", "cover", "feature", "active")


def topics(known: Known, q_id: str) -> list[str]:
    """What you could ask about, for a quest you know of."""
    kind = known.get(q_id, "trouble")
    base = {"hunger": ["plenty"], "fever": ["cure"], "beast": ["ground"],
            "theft": ["look", "house", "named"], "feud": ["side"], "relic": ["whereabouts"],
            "wrong": ["telling"]}.get(kind, [])
    steps = [known.get(s, "roles", {}).get("fact") for s in known.get(q_id, "steps", ()) if known.get(s, "verb") == "ask"]
    return list(dict.fromkeys(base + [f for f in steps if f]))


FACT_CAST = {"cure": ("cure",), "plenty": ("donor",), "ground": ("beast", "game", "prey")}


def answer(world, q: Quest, pid: str, fact: str) -> object | None:
    """What this person truly knows of it (None: nothing)."""
    st, sim = world.store, world.sim
    if fact in D.KNOWERS:
        asked = [s.roles["about"] for s in q.steps.values() if s.verb == "ask" and s.roles["fact"] == fact]
        for a in dict.fromkeys(asked + [q.cast.get(c) for c in FACT_CAST[fact] if q.cast.get(c)]):
            if knows(world, pid, fact, a):
                return a
        return None
    if fact == "whereabouts":
        return where_known_by(world, pid, q.trouble.roles["relic"]) or None
    if fact == "telling":
        d = q.trouble.roles["deed"]
        return d if tellings.knows(world, pid, d) else None
    if fact == "side":
        return q.trouble.roles["b" if pid == q.trouble.roles["a"] else "a"] if pid in (q.trouble.roles["a"],
                                                                                    q.trouble.roles["b"]) else None
    if fact in ("look", "house", "named"):
        cast = [s.roles["person"] for s in q.steps.values() if s.verb == "ask" and s.roles["fact"] == fact]
        if fact == "named":
            thief = q.trouble.roles["thief"]
            kin = st.get(thief, "house") == st.get(pid, "house") and pid != thief
            return thief if kin and sim.trade[sim.row[pid]] != T["child"] else None
        return q.trouble.roles["thief"] if pid in cast else None
    return None


def teach(world, known: Known, q: Quest, pid: str, fact: str, value: object) -> list[str]:
    """Copy what they told into Known. Returns the entities you learnt of."""
    st, hour = world.store, world.hour
    said = Source("told", hour, by=pid)
    out: list[str] = []
    if fact == "cure":
        for attr in PLANT_LOOKS:
            known.learn(value, attr, st.get(value, attr), said)
        known.learn(value, "heals", "fever", said)
        spot = q.cast.get("cure_spot") or _spot_of(q, value)
        if spot:
            out.append(_spot(known, f"spot:{value}", spot, "plant", value, said))
    elif fact == "plenty":
        for attr in ("name", "type", "x", "y", "size", "height", "seen_by"):
            known.learn(value, attr, st.get(value, attr), said)
        known.learn(value, "kind", "place", said)
        known.learn(value, "plenty", True, said)
        out.append(value)
    elif fact == "ground":
        sid = st.get(value, "species")
        for attr in BEAST_LOOKS:
            known.learn(sid, attr, st.get(sid, attr), said)
        known.learn(value, "species", sid, said)
        known.learn(sid, "diet", st.get(sid, "diet"), said)
        known.learn(sid, "eats", st.get(sid, "eats"), said)
        for prey in st.get(sid, "eats"):
            if str(prey).startswith("species:"):
                known.learn(prey, "name", st.get(prey, "name"), said)
        ground = (st.get(value, "home_x"), st.get(value, "home_y"))
        known.learn(value, "ground", ground, said)
        out.append(_spot(known, f"spot:{value}", ground, "herd", value, said))
    elif fact == "whereabouts":
        relic = q.trouble.roles["relic"]
        known.learn(relic, "where", value, said)
        for attr in ("name", "type", "x", "y", "size", "height", "seen_by"):
            known.learn(value, attr, st.get(value, attr), said)
        known.learn(value, "kind", "place", said)
        out.append(value)
    elif fact == "telling":
        tellings.learn(world, known, tellings.telling(world, pid, value), pid, said)
    elif fact == "side":
        theirs = [e for e in world.sim.log.events if e.verb in ("quarrel", "fight", "theft")
                  and {e.actor, e.roles.get("whom")} == {pid, value}]
        known.learn(pid, "side", theirs[-1].verb if theirs else "quarrel", said)
        known.learn(value, "name", st.get(value, "name"), said)
    elif fact == "look":
        known.learn(q.id, "look", clue_look(world, value), said)
    elif fact == "house":
        house = st.get(value, "house")
        known.learn(q.id, "house", house, said)
        known.learn(house, "name", st.get(house, "name"), said)
        sim = world.sim
        for p in st.get(house, "members", ()):
            if sim.alive[sim.row[p]]:
                for attr in ("name", "sex", "trade", "town", "house"):
                    known.learn(p, attr, st.get(p, attr), said)
                years = sim.age[sim.row[p]] / 8766.0
                known.learn(p, "age", "child" if years < 15 else "young" if years < 30 else "old" if years >= 60 else "grown", said)
                known.learn(p, "look", clue_look(world, p), said)
    elif fact == "named":
        known.learn(q.id, "named", value, said)
        for attr in ("name", "sex", "trade", "town", "house"):
            known.learn(value, attr, st.get(value, attr), said)
        known.learn(value, "look", clue_look(world, value), said)
    return out


def _spot_of(q: Quest, plant: str) -> tuple[int, int] | None:
    for s in q.steps.values():
        if s.verb == "gather" and s.roles.get("plant") == plant:
            return s.roles["spot"]
    return None


def _spot(known: Known, sid: str, xy: tuple[int, int], what: str, of: str, said: Source) -> str:
    known.learn(sid, "kind", "spot", said)
    known.learn(sid, "type", what, said)
    known.learn(sid, "of", of, said)
    known.learn(sid, "x", int(xy[0]), said)
    known.learn(sid, "y", int(xy[1]), said)
    return sid
