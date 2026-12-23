"""M16 a world that changes (Carlo, 2026-12-18).

Two sorts of change:

- What a site keeps of past landings, on its land (`record`, `apply`): a town left to famine or fever empties and falls
  to ruin, and its people go to a town of theirs nearby; a feud turned war burns a town; a marsh held back is drained
  into fields, a marsh let be swallows the low fields; a bridge nobody rebuilt stays down, and the road fords the
  river; a fallen town rebuilt is a village again; a beast stopped leaves its grounds to the grazers, a beast let be
  breeds. `PlanetRecord.changes` keeps them; `RunState.site_changes` brings them into a run, and `system.world_for`
  and the ship's worlds lay them on the generated land (`apply`), before anyone, any herd or any quest is drawn from it.
- What moves during a run (`pressure`, `grows`): the trouble you came for does not wait. Every `DAYS` days it gets
  worse (up to `STAGES`), its ways get harder (`SagaPlay.dc`), and word of it comes to you on the road (the journal).
"""

from __future__ import annotations

import math

from . import fluids, inquiry, marks, people, perils, rng, strange, timing, troubles, twists, works
from .sim import history as sim_history

DAYS = 8  # the trouble grows every so many days
STAGES = 3

# What a problem left to grow does, day by day: one line per stage ({place}, {P}, {thing}).
GROWS = {
    "well": ["Two more children of {place} have sickened from the well.", "The sick of {place} lie in every house now.",
             "Some of the {P} of {place} are packing to leave."],
    "fever": ["The elder of {place} no longer knows faces.", "The fever has taken the elder's household too.",
              "They say the elder of {place} will not see another week."],
    "beast": ["The {thing} came again to {place}: more pens torn open.", "The {thing} killed a herder of {place}.",
              "The {P} of {place} no longer go out after dark."],
    "nest": ["More {thing} have hatched under {place}.", "The {thing} of the nest raid by day now.", "The nest under {place} has split in two."],
    "famine": ["The stores of {place} are half gone.", "The {P} of {place} eat their seed grain.", "The old of {place} have stopped eating so the young can."],
    "swarm": ["The swarms have reached the far fields of {place}.", "The {P} of {place} burn their own fields to stop them.", "Nothing green is left round {place}."],
    "migration": ["The {P} of {place} wait on the hills for herds that do not come.", "The hunters of {place} come back with nothing.",
                  "The {P} of {place} have started on their breeding stock."],
    "cold": ["The first frost has come to {place}.", "Wood is short in {place}; they burn their fences.", "The old of {place} die in their beds."],
    "drought": ["The last spring by {place} runs thin.", "The {P} of {place} fight over the wells.", "The fields of {place} are dust."],
    "marsh": ["The marsh has taken another field of {place}.", "Mud stands in the low streets of {place}.", "Fever comes up out of the marsh at {place}."],
    "course": ["The old bed by {place} is cracking dry.", "The {P} of {place} carry water from far off.", "The fields of {place} are dying."],
    "herd": ["More of the herds of {place} are down.", "The {P} of {place} burn the dead beasts on the hill.", "Half the herds of {place} are gone."],
    "feud": ["A {P} herder was beaten on the road.", "Both peoples have closed the roads between them.", "They are sharpening blades in the towns of the {P}."],
    "bridge": ["{place} trades by ford now, and the ford is rising.", "A cart was lost in the ford by {place}.", "{place} eats what it has; nothing comes over the {thing}."],
    "slide": ["More of the slope has come down on the road to {place}.", "The road to {place} is buried twice as deep.", "{place} is cut off for good, they say."],
    "bell": ["{place} quarrels over whose fault the bell was.", "Without the bell nobody in {place} knows the hours of the rite.",
             "{place} looks for someone to blame."],
    "eclipse": ["The sky over {place} darkens at noon a little more each day.", "Some in {place} say the Ancients are angry.",
                "{place} is close to panic."],
    "machine": ["The hum under {thing} carries to the next valley now.", "The ground cracked by {thing}.", "Lights move under {thing} at night."],
    "flooded": ["The water in {thing} rises.", "Another hall of {thing} is drowned.", "Only the top stair of {thing} is dry."],
    "exile": ["The exile of {place} has fallen sick among strangers.", "The kin of the exile no longer say the name aloud.",
              "The exile has given up on {place}, they say."],
    "wedding": ["The families of the bride and groom have stopped speaking.", "One of the two has been promised elsewhere.",
                "The wedding is called off, they say, unless something changes."],
    "rebuild": ["Rain has brought down another wall of {place}.", "The {P} who meant to rebuild {place} are drifting away.",
                "Scavengers are carrying off the stones of {place}."],
    "tomb": ["Beasts have been at the bones of {place}.", "The {P} say the dead of {place} walk at night.", "Nobody goes near {place} any more."],
    "smog": ["The air over {place} is browner every morning.", "The children of {place} cough through the night.", "The fields round {place} come up grey."],
    "reactor": ["Dead swimmers float belly-up in the river below {place}.", "The ground round the power-house of {place} is warm to the touch.",
                "The {P} of {place} pack their carts."],
    "rogue": ["The engine of {place} has shut off the water.", "Lights in the walls of {place} follow anyone who moves.", "The engine of {place} has stopped answering."],
    "warmachine": ["The war engine fired on a cart outside {place}.", "The war engine walks closer to {place} each night.", "Nobody leaves {place} by day now."],
    "dark": ["The call from under {thing} is louder at night.", "Beasts keep away from {thing} now.", "The call from {thing} comes by day too."],
}
GROWS.update(troubles.GROWS)  # Carlo (2026-12-19): the troubles of troubles.py
GROWS.update(perils.GROWS)
GROWS.update(sim_history.GROWS)  # M46: the stories of the years
GROWS.update(twists.GROWS)  # M23
GROWS.update(inquiry.GROWS)  # M24
GROWS.update(works.GROWS)  # M25
GROWS.update(timing.GROWS)  # M26
GROWS.update(people.GROWS)  # M27
GROWS.update(strange.GROWS)  # M28
GROWS.update(fluids.GROWS)  # M29
GROW_ANY = ["Things are worse at {place}.", "They have stopped hoping at {place}.", "{place} cannot hold out much longer."]


# --- what the site keeps -----------------------------------------------------------------------------------------------
def _named(world, name: str):
    name = marks.plain(str(name))
    return next((lm for lm in world.landmarks.values() if lm.kind != "signpost" and marks.plain(str(lm.name)) == name), None)


def _settlement(world, pos):
    return next((s for s in world.settlements if tuple(s.pos) == tuple(pos)), None)


def _people_name(world, p) -> str:
    return str(world.cultures[p].name) if p is not None and world.cultures and 0 <= p < len(world.cultures) else "people"


def _species_name(sid: str) -> str:
    return sid.replace("_", " ")


def record(rec, state, world) -> list[str]:
    """After a run: what its outcome did to the land of the site, kept in `rec.changes`. Returns the news of it."""
    s = state.settled or {}
    key = s.get("key", "")
    if state.ending not in ("mended", "failed") or not key:
        return []
    kind, *rest = key.split("|")
    won = state.ending == "mended"
    town = _named(world, rest[-1]) if rest else None
    out: list[dict] = []
    if won and kind == "marsh" and town is not None:
        out.append({"kind": "drained", "pos": list(town.pos)})
    elif not won and kind == "marsh" and town is not None:
        out.append({"kind": "mired", "pos": list(town.pos)})
    elif won and kind in ("beast", "nest", "swarm") and town is not None:
        out.append({"kind": "cleared", "pos": list(town.pos), "species": rest[0]})
    elif not won and kind in ("beast", "nest") and town is not None:
        out.append({"kind": "grown", "pos": list(town.pos), "species": rest[0]})
    elif won and kind == "rebuild" and town is not None and town.kind == "ruin":
        out.append({"kind": "rebuilt", "pos": list(town.pos)})
    elif not won and kind in ("famine", "fever", "reactor") and town is not None and town.kind in ("village", "town"):
        out.append({"kind": "emptied", "pos": list(town.pos)})
    elif not won and kind == "bridge" and s.get("pos"):
        out.append({"kind": "unbridged", "pos": list(s["pos"]), "river": marks.plain(str(rest[0]))})
    elif not won and kind == "feud" and len(rest) >= 2:
        burned = _war(world, int(rest[0]), int(rest[1]))
        if burned is not None:
            out.append({"kind": "burned", "pos": list(burned[0].pos), "by": burned[1]})
    kept = s.get("strange") or {}  # M28: what was brought back walks there; the changed stay changed
    if s.get("pos") and (kept.get("kind") == "revived" and won or kept.get("kind") == "changed" and not won):
        out.append({"kind": kept["kind"], "pos": list(s["pos"]), "name": kept.get("name", "")})
    if won and s.get("built"):  # M25: a work finished stays on the land
        out.append({"kind": "built", "pos": list(s["built"]["pos"]), "what": s["built"]["what"]})
    news = []
    for ch in out:
        if not any(c["kind"] == ch["kind"] and c["pos"] == ch["pos"] for c in rec.changes):
            ch["visit"] = rec.visits
            rec.changes.append(ch)
            news.append(tell(world, ch))
    return [n for n in news if n]


def _war(world, a: int, b: int):
    """The town a war between two peoples burns: the one of either nearest the other's, the smaller first."""
    towns = [lm for lm in world.landmarks.values() if lm.kind in ("village", "town")]
    of = {p: [t for t in towns if (t.peoples[0] if t.peoples else t.culture) == p] for p in (a, b)}
    pairs = [(t, u, p, q) for p, q in ((a, b), (b, a)) for t in of[p] for u in of[q]]
    if not pairs:
        return None
    t, _u, _p, q = min(pairs, key=lambda x: (math.dist(x[0].pos, x[1].pos), x[0].kind == "town", x[0].pos))
    return t, q


def tell(world, ch: dict) -> str:
    """What the next landing hears of a change, in the words of the land as it is before the change."""
    pos = tuple(ch["pos"])
    lm = world.landmarks.get(pos)
    place = marks.plain(str(lm.name)) if lm is not None else "the land there"
    kind = ch["kind"]
    if kind in ("emptied", "burned") and lm is not None:
        p = lm.peoples[0] if lm.peoples else lm.culture
        dest = _refuge(world, pos, p)
        where = f" went to {marks.plain(str(dest.name))}" if dest is not None else " scattered"
        if kind == "emptied":
            return f"{place} stands empty now: the last of the {_people_name(world, p)}{where}."
        return f"The war burned {place}; the {_people_name(world, ch.get('by'))} did it, and those who lived there{where}."
    if kind == "rebuilt":
        s = _settlement(world, pos)
        return f"{place} is lived in again: the {_people_name(world, s.culture if s else None)} came back to it."
    if kind == "built":
        return f"{marks.cap(ch.get('what', 'a new work'))} stands {'at ' + place if lm is not None else 'where you raised it'} now, raised with your ship's help."
    if kind == "revived":
        return f"{marks.cap(ch.get('name') or 'What you brought back')} walks again near {place}, and the folk do not know what to make of it."
    if kind == "changed":
        return f"The changed of {place} are still changed, and the town is divided over them."
    if kind == "drained":
        return f"The marsh by {place} is drained: there are fields where the mud was."
    if kind == "mired":
        return f"The marsh has swallowed the low fields of {place}."
    if kind == "cleared":
        return f"No {_species_name(ch['species'])} hunts round {place} any more, and the grazers have come back."
    if kind == "grown":
        return f"There are more {_species_name(ch['species'])} round {place} now."
    if kind == "unbridged":
        return f"The bridge on the {ch.get('river', 'river')} is down for good: the road fords it now."
    return ""


def _refuge(world, pos, people):
    """Where the people of a fallen town go: the nearest town of theirs still standing, else the nearest of anyone."""
    alive = [lm for lm in world.landmarks.values() if lm.kind in ("village", "town") and lm.pos != tuple(pos)]
    own = [lm for lm in alive if people in (lm.peoples or (lm.culture,))]
    pool = own or alive
    return min(pool, key=lambda lm: (math.dist(lm.pos, pos), lm.pos)) if pool else None


def apply(world, changes: list[dict]):
    """Lay what earlier landings left on the generated land. Call it before anything is drawn from the world (folk,
    herds, quests): they then grow from the land as it is now."""
    from . import civ
    from .world import Landmark

    world.changes = [dict(c) for c in changes or []]
    for ch in world.changes:
        pos = tuple(ch["pos"])
        kind = ch["kind"]
        lm = world.landmarks.get(pos)
        if kind in ("emptied", "burned") and lm is not None and lm.kind in ("village", "town"):
            p = lm.peoples[0] if lm.peoples else lm.culture
            dest = _refuge(world, pos, p)
            if dest is not None and p is not None and p not in (dest.peoples or (dest.culture,)):
                dest.peoples = tuple(dest.peoples or ((dest.culture,) if dest.culture is not None else ())) + (p,)
                dest.story += f" The {_people_name(world, p)} of {lm.name!s} live there now."
            s = _settlement(world, pos)
            if s is not None:
                s.fallen, s.fallen_to = civ.YEARS, ch.get("by") if kind == "burned" else None
            name, culture = str(lm.name), lm.culture
            why = (f"burned by the {_people_name(world, ch.get('by'))} in the war" if kind == "burned"
                   else "left empty when hunger and fever came, a few years ago")
            world.landmarks[pos] = Landmark("ruin", name, pos, culture=culture, ancient=False,
                                            story=f"Once {name}, a {lm.kind} of the {_people_name(world, culture)}, {why}.")
        elif kind == "rebuilt" and lm is not None and lm.kind == "ruin" and not lm.ancient:
            s = _settlement(world, pos)
            culture = s.culture if s is not None else lm.culture
            if s is not None:
                s.fallen = s.fallen_to = None
            world.landmarks[pos] = Landmark("village", str(lm.name), pos, culture=culture, ancient=False, peoples=(culture,),
                                            story=f"A village of the {_people_name(world, culture)}, rebuilt on its ashes with help from the sky.")
        elif kind in ("drained", "mired"):
            r = 4 if kind == "drained" else 3
            for y in range(max(0, pos[1] - r), min(world.height, pos[1] + r + 1)):
                for x in range(max(0, pos[0] - r), min(world.width, pos[0] + r + 1)):
                    if math.dist((x, y), pos) > r:
                        continue
                    b = world.biome[y][x]
                    if kind == "drained" and b in ("swamp", "mangrove"):
                        world.biome[y][x] = "grassland"
                    elif kind == "mired" and b in ("grassland", "forest", "savanna") and (x, y) not in world.landmarks:
                        world.biome[y][x] = "swamp"
        elif kind in ("revived", "changed") and lm is not None:  # M28: strange.town grows a trouble from it
            lm.story += (f" {marks.cap(ch.get('name') or 'Something brought back from its bones')} walks near it." if kind == "revived"
                         else " Some of its folk are changed, and live apart.")
        elif kind == "built" and lm is not None:  # M25: the work stands, and the place says so
            lm.story += f" {marks.cap(ch.get('what', 'a new work'))} stands there, raised with help from the sky."
        elif kind == "unbridged":
            world.roads.discard(pos)
            world.camps.discard(pos)
    if world.village is not None and world.village.pos in world.landmarks and world.landmarks[world.village.pos].kind == "ruin":
        alive = [lm for lm in world.landmarks.values() if lm.kind in ("village", "town")]
        cx, cy = world.width / 2, world.height / 2
        world.village = min(alive, key=lambda lm: math.dist(lm.pos, (cx, cy)), default=None)
    for cache in ("_folk", "_ecology"):
        if hasattr(world, cache):
            delattr(world, cache)
    return world


def herds(world, species: list, out: list) -> list:
    """The herds as the changes left them (cycle.place_fauna): a beast stopped is gone from round its town and the
    grazers there are more; a beast let be has a new brood near it."""
    from .cycle import Herd

    by_id = {s.id: s for s in species}
    for ch in getattr(world, "changes", []):
        pos = tuple(ch["pos"])
        if ch["kind"] == "cleared":
            out = [h for h in out if not (h.species == ch["species"] and math.dist(h.home, pos) <= 8)]
            for h in out:
                sp = by_id.get(h.species)
                if sp is not None and sp.temperament != "aggressive" and sp.size != "large" and math.dist(h.home, pos) <= 8:
                    h.count += 2
        elif ch["kind"] == "grown" and ch["species"] in by_id:
            sp = by_id[ch["species"]]
            r = rng.stream(world.seed, "changes", "brood", ch["species"], f"{pos[0]},{pos[1]}")
            near = sorted((x, y) for y in range(pos[1] - 3, pos[1] + 4) for x in range(pos[0] - 3, pos[0] + 4)
                          if world.inside(x, y) and world.walkable(x, y) and (x, y) != pos and (x, y) not in world.landmarks)
            if near:
                n = {"small": r.randint(4, 8), "medium": r.randint(2, 4), "large": 1}[sp.size]
                out.append(Herd(f"{sp.id}-brood-{pos[0]}-{pos[1]}", sp.id, r.choice(near), n, None, ""))
    return out


# --- what moves during a run --------------------------------------------------------------------------------------------
def pressure(state, play=None) -> int:
    """How far the trouble you came for has grown since you landed: 0 .. STAGES. A trouble mended or lost stops. A trouble of
    the living world (M44, sim/quests.py) grows or shrinks as the world does, never by the calendar."""
    if state.over or state.ending:
        return 0
    if play is not None and getattr(play.saga.problem, "sim", False):
        return 0
    return min(STAGES, max(0, state.turn) // 24 // DAYS)


def grows(play, state) -> list[str]:
    """Word of the trouble getting worse, once per stage it reaches (state.pressure_told)."""
    pr = play.saga.problem
    if pr is None or play.won() or play.lost():
        return []
    now = pressure(state, play)
    out = []
    while state.pressure_told < now:
        state.pressure_told += 1
        kind = str(pr.key[0])
        lines = GROWS.get(kind, GROW_ANY)
        thing = marks.plain(str(pr.key[1])) if kind in ("bridge", "machine", "flooded", "dark") else ""
        if kind in ("beast", "nest", "swarm", "migration"):
            sp = play.species.get(str(pr.key[1]))
            thing = marks.plain(sp.short()) if sp is not None else "beast"
        P = _people_name(play.world, pr.people) if pr.people is not None and not isinstance(pr.people, list) else "people"
        if kind == "feud":
            P = _people_name(play.world, pr.key[1])
        place = marks.plain(str(getattr(pr, "place", "") or "the town"))
        line = lines[min(len(lines), state.pressure_told) - 1].format(place=place, P=P, thing=thing or "it")
        out.append(f"Word on the road (day {state.turn // 24 + 1}): {line} The trouble has grown: its ways are harder now.")
    return out
