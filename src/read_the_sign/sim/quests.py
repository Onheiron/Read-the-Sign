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

from .. import features

_CACHE: dict = {}


def on() -> bool:
    return features.enabled("sim") and features.enabled("cycle")


def troubles(world, species, event_seed: int) -> dict[str, list]:
    """Town name -> [(kind, data)] as the living world has them at landing."""
    if not on() or world.planet is None or not world.cultures:
        return {}
    key = (world.seed, event_seed, getattr(world, "name", ""))
    if key not in _CACHE:
        from .. import clock
        from ..flora import generate_flora
        from .engine import Sim

        old = (clock._planet, clock._offset)
        clock.use_planet(world.planet, clock.year_offset(event_seed))
        try:
            sim = Sim(world, [s for s in species if s.id != "machine"], generate_flora(world), event_seed)
            out = {}
            for t in sim.towns.values():
                tr = [(k, d) for k, d in sim.troubles(t) if k in ("hunger", "fever", "beast")]
                if k_ := [(k, _facts(sim, t, k, d)) for k, d in tr]:
                    out[str(t.name)] = k_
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


def apply(world, probs: list, found: dict[str, list]) -> list:
    """Tell the planet's problems from the living world; the serious ones are returned (they come first)."""
    from .. import questgen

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
