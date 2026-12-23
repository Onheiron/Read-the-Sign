"""M43 the quest comes from what is really wrong (Carlo, 2026-12-23: "missions from the real troubles of the towns").

At landing the living world (engine.py) has already run its first days; `troubles(world, species, event_seed)` reads what is
wrong in each town *now* (a granary that will not last, fever in several houses, a beast that has struck), the same run the
game plays (play.of uses the same seed), so what the scan from orbit and the asker say is what you will find down there.

`apply(problems, troubles)` (in questgen.generate): a trouble the planet already has a problem for (famine, fever, beast of
that town) is told from the sim (how many days the granary holds, who is sick, how many times the beast struck) and comes
first when it is serious (`serious`); a famine the land alone would not have made (a town short after a blight, or too many
mouths) is made here (`_famine`).
"""

from __future__ import annotations

import math

from .. import features

_CACHE: dict = {}


def on() -> bool:
    return features.enabled("sim") and features.enabled("cycle")


def troubles(world, species, event_seed: int) -> dict[str, list]:
    """Town name -> [(kind, data)] as the living world has them at landing."""
    if not on() or world.planet is None or not world.cultures:
        return {}
    from . import store as _store

    key = (world.seed, event_seed, getattr(world, "name", ""), str(_store._BASE.get(event_seed, "")))  # M45: a kept world is another
    if key not in _CACHE:
        from .. import clock
        from ..flora import generate_flora
        from .store import start

        old = (clock._planet, clock._offset)
        clock.use_planet(world.planet, clock.year_offset(event_seed))
        try:
            sim = start(world, [s for s in species if s.id != "machine"], generate_flora(world), event_seed)  # M45
            out = {}
            for t in sim.towns.values():
                tr = [(k, d) for k, d in sim.troubles(t) if k in ("hunger", "fever", "beast")]
                if k_ := [(k, _facts(sim, t, k, d)) for k, d in tr]:
                    out[str(t.name)] = k_
            from . import history

            for town, told in history.read(sim).items():  # M46: what the years and your deeds left
                out.setdefault(town, []).extend(told)
        finally:
            clock._planet, clock._offset = old
        if len(_CACHE) > 16:
            _CACHE.clear()
        _CACHE[key] = out
    return _CACHE[key]


def _facts(sim, town, kind, d) -> dict:
    folk = sim._townsfolk(town)
    out = dict(d)
    out["folk"] = len(folk)
    if kind == "hunger":
        out["days"] = round(town.granary / max(1.0, len(folk) * 0.9), 1)
        out["blight"] = any(e.kind == "blight" and e.pos == tuple(town.pos) for e in sim.events)
    if kind == "fever":
        out["houses"] = len({sim.people[p].house for p in d["sick"]})
        out["dead"] = sum(1 for p in folk if False) + sum(1 for pid, _t in sim.graves.get(town.key, []) if sim.people[pid].cause == "fever")
    return out


def serious(kind: str, d: dict) -> bool:
    if kind == "hunger":
        return d.get("days", 9) < 3
    if kind == "fever":
        return d.get("houses", 0) >= 2
    if kind == "beast":
        return d.get("times", 0) >= 2
    return False


YEARS_FIRST = 0.35  # M46: how often a story of the years is the quest when it is there (it must not be every landing)


def apply(world, probs: list, found: dict[str, list], done: frozenset = frozenset(), event_seed: int = 0) -> list:
    """Tell the planet's problems from the living world; the serious ones are returned (they come first)."""
    from .. import questgen, rng

    first = []
    by_key = {pr.key: pr for pr in probs}
    for town, trs in found.items():
        for kind, d in trs:
            if kind == "hunger":
                pr = by_key.get(("famine", town))
                if pr is None:
                    pr = _famine(questgen, world, probs, town, d)
                    if pr is None:
                        continue
                    probs.append(pr)
                days = d["days"]
                left = "nothing left in it" if days < 0.5 else f"food for about {days:g} days"
                pr.why = (f"The granary of {town} has {left}, for {d['folk']} mouths"
                          + (", and the blight took this year's fields" if d.get("blight") else "") + ". They are eating half bowls.")
            elif kind == "fever":
                pr = by_key.get(("fever", town))
                if pr is None:
                    continue
                pr.text = f"Stop the fever in {town}"
                dead = f"; it has already killed {d['dead']}" if d.get("dead") else ""
                pr.why = f"The fever is in {d['houses']} houses of {town}{dead}, and it is spreading."
            elif kind in ("heir", "outlaw", "grudge", "houses"):  # M46, M47: a story of the years and the houses (history.py)
                from . import history

                made = history.apply(questgen, world, probs, town, kind, d)
                if made is None or "|".join(map(str, made.key)) in done:  # settled on an earlier landing: it stays settled
                    continue
                probs[:] = [p for p in probs if p.key != made.key] + [made]
                by_key[made.key] = made
                if rng.stream(event_seed, "years-first", "|".join(map(str, made.key))).random() < YEARS_FIRST:
                    first.append(made)
                continue
            elif kind == "beast":
                pr = next((p for k, p in by_key.items() if k[0] == "beast" and k[1] == d["species"] and k[-1] == town), None)
                if pr is None:
                    continue
                times = d["times"]
                pr.why += f" It has struck {'once' if times == 1 else f'{times} times'} in the last days."
            else:
                continue
            pr.sim = True
            if serious(kind, d):
                first.append(pr)
    return first


def _famine(questgen, world, probs, town_name: str, d: dict):
    """A famine where the land alone would not have made one: the same ways as questgen's."""
    like = next((p for p in probs if p.key[0] == "famine"), None)
    town = next((p for p in probs if p.key[-1] == town_name and p.people is not None), None)
    if town is None:
        return None
    Fix, Act, Need, have = questgen.Fix, questgen.Act, questgen.Need, questgen.have
    lm = next((x for x in world.landmarks.values() if str(x.name) == town_name), None)
    if lm is None:
        return None
    pos = lm.pos
    if like is not None:
        fixes = like.fixes
    else:
        fixes = [Fix("Bring in food", "Smell", Act("bring", "food", pos), [Need("Food must be filling.", have(("nutritious", 7)))]),
                 Fix("Teach them to keep what they have: brew it", "Intellect", Act("teach", "brewing", pos),
                     [Need("You need something that ferments.", have(("fermentable", 5)))]),
                 Fix("Hunt for the town", "Instinct", Act("bring", "meat", pos), [Need("Meat must be filling.", have(("nutritious", 6)))])]
    pr = questgen.Problem(("famine", town_name), f"Feed {town_name} until the harvest", "", 1.0, fixes)
    return questgen._tell(pr, "famine", town.people, place=town_name, P=str(world.cultures[town.people].name))


# --- M44: a quest of the living world is done when the world says so ----------------------------------------------------
GOAL_DAYS = 6  # a granary that holds this many days is a town that will see the harvest


def aim(play) -> tuple[str, str, str] | None:
    """(kind, town name, species) of a quest that grew from the living world, or None."""
    pr = play.saga.problem
    if pr is None or not getattr(pr, "sim", False) or pr.key[0] not in ("famine", "fever", "beast"):
        return None
    return pr.key[0], str(pr.key[-1]), str(pr.key[1]) if pr.key[0] == "beast" else ""


def _town(sim, name: str):
    return next((t for t in sim.towns.values() if str(t.name) == name), None)


def _helped(sim, town, kind: str, species: str) -> bool:
    """Did you have a hand in it? (a world that mends itself while you look elsewhere wins you nothing)"""
    want = {"famine": ("give", "hunt", "market"), "fever": ("heal",), "beast": ("hunt",)}[kind]
    for _t, k, d in sim.acts:
        if k not in want:
            continue
        if kind == "beast" and d.get("species") == species:
            return True
        if kind != "beast" and (d.get("town") == town.key or d.get("feed") == town.key):
            return True
    return False


def state_of(scene, play) -> dict:
    """Where the living world stands on the quest's trouble now."""
    from . import play as sim_play

    a = aim(play)
    if a is None or not sim_play.on():
        return {}
    kind, name, species = a
    sim = sim_play.of(scene)
    town = _town(sim, name)
    if town is None:
        return {}
    folk = sim._townsfolk(town)
    out = {"kind": kind, "town": town, "helped": _helped(sim, town, kind, species)}
    if kind == "famine":
        out["days"] = round(town.granary / max(1.0, len(folk) * 0.9), 1)
        out["done"] = out["days"] >= GOAL_DAYS
    elif kind == "fever":
        out["sick"] = sum(1 for p in folk if p.sick > 0)
        out["done"] = out["sick"] == 0
    else:
        last = max((e.t for e in sim.events if e.kind in ("attacked", "kill") and e.data.get("species") == species
                    and math.dist(e.pos, town.pos) <= 5), default=None)
        out["since"] = None if last is None else (sim.t - last) // 24
        left = sum(h.count for h in sim.herds.values() if h.wild and h.species == species and math.dist(h.home, town.pos) <= 10)
        out["left"] = left
        out["done"] = left == 0 or (out["since"] is None or out["since"] >= 6) and out["helped"]
    return out


def status(scene, play) -> list[str]:
    """The quest sheet's line of where things stand, as the living world has it."""
    s = state_of(scene, play) if scene is not None else {}
    if not s:
        return []
    name = s["town"].name
    if s["kind"] == "famine":
        return [(f"The granary of {name}: food for about {s['days']:g} days; {GOAL_DAYS} will see them to the harvest. "
                 "Food given, meat from your hunts, food sold in their market: all of it counts.")]
    if s["kind"] == "fever":
        return [f"The fever in {name}: {s['sick']} sick now. Every one you get back on their feet counts."
                if s["sick"] else f"Nobody in {name} has the fever now."]
    since = "it has not struck lately" if s["since"] is None else f"it last struck {s['since']} days ago"
    return [f"The hunter of {name}: {since}; about {s['left']} of its kind left round the town."]


def settled(scene, play) -> str:
    """A line when the living world says the trouble is over and you had a hand in it (then the goal is done)."""
    s = state_of(scene, play)
    if not s or not s.get("done") or not s.get("helped"):
        return ""
    name = s["town"].name
    return {"famine": f"The granary of {name} will hold until the harvest now. Nobody there will go hungry this year.",
            "fever": f"The last of the sick of {name} is up again. The fever has gone out of the town.",
            "beast": f"Nothing has come for the herds of {name} since you went after it. They let the young out again."}[s["kind"]]
