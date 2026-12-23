"""M36 the map and the trip (Carlo, 2026-12-23: "it wanders at random; no intent, no strategy, no challenge"; the plan in
`docs/gameplay-rehaul.md`, sections A and B).

**The map from orbit.** The ship scanned the site before you went down: its land is known from the first hour (heights,
coasts, rivers, roads, the kind of ground: `charted`), and where people live or lived shows as a mark you do not know
yet (`orbit:x,y`: a settlement, a town's lights, old stones). What lives there, what grows there and what anything is
called you learn on the ground. A place known only from orbit is somewhere you can head for (`located`), not somewhere
you know (`orbit_only`).

**The trip as a plan.** For a way you choose, `card` tells what it will take before you go: the hours, the food it eats,
where you can rest on it, and the dangers you know of on it (`risks`: a ford, woods where you could lose your way, the
grounds of a beast you know is dangerous, roads walked by night, fever country, steep climbs). `safer` finds a way round
the dangers you know of and `by_rest` one through a place to eat and sleep: `scenes.PaceScene` offers them beside the
quickest. Where a quest step needs a thing, the places word says it can be had are moves of their own (`leads`).
"""

from __future__ import annotations

import math

from . import clock, cycle, features, marks, mind

DANGER = {"ford": 4.0, "woods": 1.4, "beast": 6.0, "fever": 1.6, "steep": 1.5, "watched": 6.0}  # how much the safer way shuns each


def on() -> bool:
    return features.enabled("plan")


def chart(state, world) -> list[str]:
    """At landing: the scan's map of the site. Returns what the scanner says of it."""
    if not on() or "charted" in state.claimed:
        return []
    state.claimed.append("charted")
    seen = []
    for lm in world.landmarks.values():
        if lm.kind in ("village", "town", "ruin") and f"orbit:{lm.pos[0]},{lm.pos[1]}" not in state.knowledge:
            state.knowledge.append(f"orbit:{lm.pos[0]},{lm.pos[1]}")
            seen.append(lm.kind)
    towns = seen.count("village") + seen.count("town")
    ruins = seen.count("ruin")
    bits = [f"{towns} place{'s' * (towns != 1)} where people live" if towns else "",
            f"{ruins} ruin{'s' * (ruins != 1)}" if ruins else ""]
    said = " and ".join(b for b in bits if b)
    return [f"The scan has charted the land: every height, coast, river and road. It marks {said}, "
            "but not who lives there or what grows round them." if said else
            "The scan has charted the land: every height, coast, river and road. Nobody seems to live down there."]


def charted(state) -> bool:
    return on() and "charted" in state.claimed


def orbit_known(state, pos) -> bool:
    return charted(state) and f"orbit:{pos[0]},{pos[1]}" in state.knowledge


def orbit_only(state, pos) -> bool:
    """A place you know only as a mark on the scan: you can head for it, you do not know it."""
    return orbit_known(state, pos) and not mind.knows_place(state, pos)


# --- the trip ------------------------------------------------------------------------------------
def _beast_tiles(scene) -> dict[tuple[int, int], str]:
    """Tiles within reach of a beast you know is dangerous, and what it is."""
    out: dict[tuple[int, int], str] = {}
    known = set(scene.state.known_species)
    season = scene.season()
    for h in scene.herds:
        sp = scene.species.get(h.species) if isinstance(scene.species, dict) else None
        if sp is None or sp.temperament != "aggressive" or sp.id not in known or f"killed:{h.id}" in scene.state.claimed:
            continue
        x, y = cycle.herd_ground(h, season)
        for dx in range(-2, 3):
            for dy in range(-2, 3):
                out.setdefault((x + dx, y + dy), sp.id)
    return out


def _danger(scene, t, prev, beasts) -> list[str]:
    w = scene.world
    road = t in w.roads
    biome = w.biome_at(*t)
    out = []
    if t in w.river_at and prev not in w.river_at and not road:
        out.append("ford")
    if biome in cycle.WOODS and not road:
        out.append("woods")
    if t in beasts:
        out.append("beast")
    if biome in ("swamp", "mangrove"):
        out.append("fever")
    if biome == "mountain":
        out.append("steep")
    from . import signs

    c = signs.watched(w, scene.state.event_seed).get(tuple(t)) if signs.on() else None
    if c is not None and signs.known(scene.state, c):  # M39: a stretch you know the robbers watch
        out.append("watched")
    return out


def risks(scene, path) -> list[str]:
    """The dangers you know of on a way, in words."""
    if not path:
        return []
    w, st = scene.world, scene.state
    beasts = _beast_tiles(scene)
    fords, woods, fever, steep, night_road = [], 0.0, 0.0, 0, 0.0
    met: list[str] = []
    prev, hour = scene.pos, float(st.turn)
    for t in path:
        h = cycle.tile_hours(w, t) * scene.walk_factor(t) * (math.dist(prev, t) or 1.0)
        for d in _danger(scene, t, prev, beasts):
            if d == "ford":
                river = w.river_at[t]
                fords.append(str(getattr(river, "name", "a river")))
            elif d == "woods":
                woods += h
            elif d == "beast" and beasts[t] not in met:
                met.append(beasts[t])
            elif d == "fever":
                fever += h
            elif d == "steep":
                steep += 1
            elif d == "watched" and "watched" not in met:
                met.append("watched")
        if t in w.roads and clock.moment(int(hour)).period in ("night", "dusk"):
            night_road += h
        hour += h
        prev = t
    out = []
    for name in dict.fromkeys(fords):
        out.append(f"a ford across the {name}")
    if woods >= 2:
        out.append(f"about {round(woods)}h of woods off the road, where you can lose your way")
    if "watched" in met:
        met.remove("watched")
        out.append("a stretch of road the robbers watch")
    for sid in met:
        out.append(f"the grounds of the {marks.plain(scene._creature_name(scene.species[sid]))}, which you know attacks")
    if fever >= 2:
        out.append(f"about {round(fever)}h of marsh, where fever waits")
    if steep:
        out.append("steep climbs")
    if night_road >= 2:
        out.append(f"about {round(night_road)}h on the road by night, when robbers are out")
    return out


def rests(scene, path) -> list[str]:
    """Places to eat and sleep on a way, as far as you know them."""
    out = []
    for t in path:
        name = scene._rest_spot(t, known_only=True)
        if name and (mind.knows_place(scene.state, t) or scene.knows_tile(t) or name == "your lander"):
            out.append(str(name))
    return list(dict.fromkeys(out))


def food_line(scene, hours: float) -> str:
    st = scene.state
    per = st.food_hours or 4
    need = max(1, round(hours / per))
    bag = sum(1 for i in st.inventory if i.get("id") in ("food", "rations"))
    have = f"you have {st.food} in you" + (f" and {bag} thing{'s' * (bag != 1)} to eat in your bag" if bag else ", and nothing in your bag")
    short = " Not enough: plan to eat on the way." if need > st.food + 3 * bag else ""
    return f"Food: about {need} for the way; {have}.{short}"


def card(scene, path, slow: float = 1.0) -> list[str]:
    """What a way will take, told before you set out."""
    hours, exact = mind.guess(scene, path, slow)
    out = [f"The way: {marks.plain(mind.say(hours, exact))} at a walk, {len(path)} stretches.", food_line(scene, hours)]
    r = rests(scene, path)
    out.append("Rest on the way: " + ", ".join(r) + "." if r else "No place you know to rest on the way.")
    d = risks(scene, path)
    out.append("Dangers you know of: " + "; ".join(d) + "." if d else "No danger you know of on the way.")
    from . import forward

    if forward.on() and forward.frail(scene.state, scene.character.hp_max):  # M40: told before, not after
        out.append("You are badly hurt: a bad step or a night in the open could kill you" +
                   ("; a bed on the way would mend you." if r else ", and there is no bed you know of on this way."))
    return out


def safer(scene, target, quick) -> list[tuple[int, int]] | None:
    """A way round the dangers you know of, if there is one that is not much longer and really avoids something."""
    if not quick:
        return None
    beasts = _beast_tiles(scene)
    w = scene.world

    def weigh(t):
        f = scene.tile_factor(t)
        biome = w.biome_at(*t)
        if t in w.river_at and t not in w.roads:
            f *= DANGER["ford"]
        if biome in cycle.WOODS and t not in w.roads:
            f *= DANGER["woods"]
        if t in beasts:
            f *= DANGER["beast"]
        if biome in ("swamp", "mangrove"):
            f *= DANGER["fever"]
        if biome == "mountain":
            f *= DANGER["steep"]
        if "watched" in _danger(scene, t, None, ()):
            f *= DANGER["watched"]
        return f

    path = cycle.route(w, scene.pos, target, weigh)
    if not path or path == quick:
        return None
    if len(risks(scene, path)) >= len(risks(scene, quick)):
        return None
    if scene._hours(path) > 1.6 * scene._hours(quick) + 2:
        return None
    return path


def by_rest(scene, target, quick) -> tuple[str, list[tuple[int, int]]] | None:
    """A way through a place to eat and sleep, if the quickest has none and one lies not far off it."""
    if not quick or rests(scene, quick):
        return None
    w = scene.world
    base = scene._hours(quick)
    best = None
    spots = [lm.pos for lm in w.landmarks.values() if lm.kind in ("village", "town")
             and (mind.knows_place(scene.state, lm.pos) or orbit_known(scene.state, lm.pos))]
    spots += [c for c in w.camps if scene.knows_tile(c)]
    for p in spots:
        if p == tuple(scene.pos) or p == tuple(target) or math.dist(p, scene.pos) + math.dist(p, target) > 1.5 * math.dist(scene.pos, target) + 4:
            continue
        a = cycle.route(w, scene.pos, p, scene.tile_factor)
        if not a:
            continue
        b = _route_from(scene, p, target)
        if not b:
            continue
        h = scene._hours(a) + scene._hours(b)
        if h <= 1.5 * base + 3 and (best is None or h < best[0]):
            best = (h, p, a + b)
    if best is None:
        return None
    return scene.place_label(best[1]), best[2]


def _route_from(scene, start, target):
    return cycle.route(scene.world, start, target, scene.tile_factor)


def leads(scene) -> list[tuple[str, tuple[int, int]]]:
    """Where word says a thing your quest needs can be had: (what you would do there, where), nearest first."""
    from .questplay import Play

    play = getattr(scene, "saga", None)
    if play is None:
        return []
    out = []
    for n in play.open_next():
        if not n.material or Play.covers(scene.state.inventory, n.key[1:]):
            continue
        for text, pos in n.leads:
            if tuple(pos) != tuple(scene.pos):
                out.append((f"{marks.uncap(text)}, {n.purpose}" if n.purpose else marks.uncap(text), tuple(pos)))
    out.sort(key=lambda x: math.dist(x[1], scene.pos))
    return out[:2]
