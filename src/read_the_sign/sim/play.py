"""M42 the living world in the game (flag `sim`): the run's world goes on hour by hour (engine.py) and what you see,
hear and are told comes from it (tell.py).

- `of(scene)`: the run's `Sim`, made from the event seed and run up to the hour you are at; nothing of it is saved but
  the narrator's memory (`state.sim`): the same seed and hour give the same world, so a saved run comes back as it was.
- `view(scene)`: what is happening around you now, added to every view, also when the land itself has not changed.
- `news(scene, folk)`: what someone you talk to has heard; `square(scene)`: what is said in the square.
- `arrive(scene)`: a stranger in town is news too, and it travels.
- `protect`: the persons a quest needs (who knows its causes, who asked you) do not die before you reach them.
"""

from __future__ import annotations

import math

from .. import clock, features, marks

TOLD = 800  # sentences remembered (the oldest are let go)


def on() -> bool:
    return features.enabled("sim") and features.enabled("cycle")


def of(scene):
    sim = getattr(scene, "_sim", None)
    if sim is None:
        from .engine import Sim
        from .names import Names
        from .tell import Teller

        species = list(scene.species.values()) if isinstance(scene.species, dict) else list(scene.species)
        sim = Sim(scene.world, species, scene.flora, scene.state.event_seed)
        sim.protected = protect(scene)
        teller = Teller(sim, Names(sim, scene.codex))
        mem = scene.state.sim
        sim.acts = [list(a) for a in mem.get("acts", [])]  # M43: what you did, done again at its hour
        teller.told = set(mem.get("told", []))
        teller.seen = dict(mem.get("seen", {}))
        teller.last = dict(mem.get("last", {}))
        teller.heard_events = set(mem.get("heard", []))
        sim.teller = teller
        scene._sim = sim
    sim.run(scene.state.turn)
    _known(scene, sim)
    return sim


def protect(scene) -> set[str]:
    play = getattr(scene, "saga", None)
    out = set()
    if play is not None:
        for lk in play.links():
            if lk.knower is not None:
                out.add(lk.knower.id)
        asker = getattr(play, "asker", None)
        p = asker() if callable(asker) else asker
        if p is not None and hasattr(p, "id"):
            out.add(p.id)
    return out


def _known(scene, sim) -> None:
    talked = {d.rsplit(":", 1)[-1] for d in scene.state.deeds if d.startswith("talked:")}
    for p in sim.people.values():
        if p.folk_id and p.folk_id in talked:
            sim.teller.known.add(p.id)


def _save(scene, sim) -> None:
    t = sim.teller
    told = list(t.told)[-TOLD:]
    scene.state.sim = {"told": told, "seen": t.seen, "last": t.last, "heard": list(t.heard_events)[-TOLD:], "acts": sim.acts}


def sight(scene) -> list[tuple[int, int]]:
    w, (x, y) = scene.world, scene.pos
    reach = 2 if clock.moment(scene.state.turn).period == "night" else 4
    return [(x + dx, y + dy) for dx in range(-reach, reach + 1) for dy in range(-reach, reach + 1)
            if w.inside(x + dx, y + dy) and math.hypot(dx, dy) <= reach + 0.5]


def view(scene) -> str:
    if not on() or scene.world.planet is None:
        return ""
    sim = of(scene)
    lines = sim.teller.here(tuple(scene.pos), sight(scene))
    _save(scene, sim)
    return " ".join(lines)


def arrive(scene) -> None:
    """You walk into a town: they will talk of you."""
    if not on():
        return
    sim = of(scene)
    town = sim._town_at(scene.pos)
    if town is None:
        return
    key = f"stranger:{town.key}:{scene.state.turn // 24}"
    if key in sim.teller.heard_events:
        return
    sim.teller.heard_events.add(key)
    sim.event("stranger", town.pos, [], {"town": town.key}, 2)


def person(scene, folk_person):
    if not on():
        return None
    sim = of(scene)
    return next((p for p in sim.people.values() if p.folk_id == folk_person.id), None)


def alive(scene, folk_person) -> bool:
    p = person(scene, folk_person)
    return p is None or p.alive


def news(scene, folk_person, n: int = 2) -> list[str]:
    p = person(scene, folk_person)
    if p is None or not p.alive:
        return []
    sim = scene._sim
    sim.teller.known.add(p.id)
    said = sim.teller.news(p, sim._town_at(scene.pos), n)
    _save(scene, sim)
    return [f"{folk_person.name} tells you: \"{marks.cap(line)}\"" for line in said if line]


def square(scene, n: int = 3) -> list[str]:
    """What is said in the square: the freshest of what those here have heard."""
    if not on():
        return []
    sim = of(scene)
    town = sim._town_at(scene.pos)
    if town is None:
        return []
    folk = [p for p in sim._townsfolk(town) if tuple(p.pos) == tuple(town.pos) and p.age > 12]
    out, keys = [], set()
    for p in sorted(folk, key=lambda q: (-len(q.beliefs), q.id)):
        for b in sorted(p.beliefs.values(), key=lambda b: (-b["data"].get("weight", 1), -b["heard"])):
            if b["key"] in keys or b["key"] in sim.teller.heard_events or b["data"].get("kind") == "stranger":
                continue
            line = sim.teller.gossip(b, p, town)
            if line:
                keys.add(b["key"])
                sim.teller.heard_events.add(b["key"])
                out.append(f"{marks.cap(sim.teller.who(p))} says: \"{line}\"")
                break
        if len(out) >= n:
            break
    troubles = sim.troubles(town)
    if troubles:
        out.append(_trouble_line(sim, town, troubles[0]))
    _save(scene, sim)
    return [x for x in out if x]


def _trouble_line(sim, town, trouble) -> str:
    kind, d = trouble
    name = sim.teller.names.place(town.key)
    if kind == "hunger":
        return f"Everyone you speak to comes back to the same thing: the granary of {name} will not last the season."
    if kind == "fever":
        return f"Half the talk is of the sick: {count(len(d['sick']))} of them have the fever."
    if kind == "beast":
        return f"Nobody goes out after dusk: {sim.teller.names.beast(d['species'], 1)} has struck near {name} {d['times']} times."
    if kind == "game":
        return f"The hunters grumble: the {sim.teller.names.beast(d['species'], 2)} they lived on are nearly all gone."
    if kind == "outlaw":
        return "Travellers are warned: there are outlaws on the roads, folk cast out for thieving."
    if kind == "feud":
        a, b = (sim.people[x] for x in d["pair"])
        return f"Two houses here no longer speak: {sim.teller.who(a)} and {sim.teller.who(b)}, and the town takes sides."
    return ""


def count(n: int) -> str:
    from .tell import count as c

    return c(n)


# --- M43: what you do changes the world -------------------------------------------------------------------------------
def act(scene, kind: str, **data) -> str:
    """Tell the living world what you did (a hunt, food given, the sick tended, food sold or bought)."""
    if not on() or scene.world.planet is None:
        return ""
    sim = of(scene)
    got = sim.act(kind, data)
    _save(scene, sim)
    return got


def town_key(scene) -> str:
    if not on():
        return ""
    t = of(scene)._town_at(scene.pos)
    return t.key if t is not None else ""


def need(scene) -> dict:
    """What the town you stand in is short of, as the living world has it: {"hunger": days, "fever": sick}."""
    if not on() or scene.world.planet is None:
        return {}
    sim = of(scene)
    town = sim._town_at(scene.pos)
    if town is None:
        return {}
    out = {}
    for kind, d in sim.troubles(town):
        if kind == "hunger":
            out["hunger"] = d["days"]
        elif kind == "fever":
            out["fever"] = len(d["sick"])
    return out
