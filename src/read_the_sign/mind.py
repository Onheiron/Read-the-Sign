"""The mental map (M9, flag "mind"): what the explorer believes about distances and where they are.

Carlo: the game always knows the truth; the character only knows what they built.
- Times are *guesses* until you walk a way: ground you walked you know exactly; ground you can see you
  judge by eye (off by a share that shrinks with Perception); ground you never saw you take for open land.
  Signs and locals give a road's usual time.
- Each trip measures a leg ("from X to Y: 7h 40m"), kept in `state.legs` and shown in the journal.
- Under trees, at night and in fog you can lose track of where you are (`state.unsure`, in tiles, against
  Instinct). While unsure, the ground you cross is not learnt as a way you know, the leg is rough, and every
  guess is worse; you know where you are again when you reach a road, a place you know or a way you walked.
- Places come to you only by sight, by signs or by word of mouth: on the way you note what you pass.
"""

from __future__ import annotations

import math

from . import clock, cycle, features, marks, rng

DARK = ("fog", "mist", "sandstorm", "snow", "ash")
CANOPY = ("forest", "jungle", "taiga", "swamp", "mangrove")
OPEN_GUESS = 2.0  # hours a tile of ground you never saw is taken to cost


def on() -> bool:
    return features.enabled("mind")


def knows_place(state, pos) -> bool:
    x, y = pos
    return (f"place:{x},{y}" in state.codex or f"gossip:{x},{y}" in state.knowledge
            or f"noted:{x},{y}" in state.knowledge)


def heard_from(state, pos) -> tuple[int, int] | None:
    """Where you stood when you were told which way a place lies (you know it exists, not where it is), or None."""
    head = f"heard:{pos[0]},{pos[1]}:"
    for k in state.knowledge:
        if k.startswith(head):
            ox, oy = k[len(head):].split(",")
            return int(ox), int(oy)
    return None


def hear(state, pos, origin) -> bool:
    """Be told that a place exists and which way it lies from here (Carlo: that is not knowing where it is)."""
    if knows_place(state, pos) or heard_from(state, pos) is not None:
        return False
    state.knowledge.append(f"heard:{pos[0]},{pos[1]}:{origin[0]},{origin[1]}")
    return True


def error(scene) -> float:
    """How far off a guess by eye can be (a share of the time): Perception sharpens it, being lost blurs it."""
    off = max(0.08, 0.3 - 0.06 * scene.character.mod("Perception")) + 0.06 * scene.state.unsure
    return off * (0.5 if _charted(scene) else 1.0)  # M36: the scan's map makes a guess by eye much better


def guess(scene, path, slow: float = 1.0) -> tuple[float, bool]:
    """What you think the way will take, and whether you know it (every tile walked, and you know where you are)."""
    world = scene.world
    known, judged, prev = 0.0, 0.0, scene.pos
    exact = scene.state.unsure == 0
    for t in path:
        step = math.dist(prev, t) if prev != t else 1.0
        how = scene.knows_tile(t)
        if not how and _charted(scene):  # M36: the land charted from orbit is judged as land seen
            how = "seen"
        if how == "walked":
            known += cycle.tile_hours(world, t) * scene.walk_factor(t) * step
        elif how == "seen":
            judged += cycle.tile_hours(world, t) * scene.walk_factor(t) * step
            exact = False
        else:
            judged += OPEN_GUESS * scene.walk_factor(t) * step
            exact = False
        prev = t
    if judged:
        end = path[-1] if path else scene.pos
        r = rng.stream(scene.state.event_seed, "guess", f"{end}", f"{scene.pos}", str(clock.moment(scene.state.turn).day))
        judged *= math.exp(r.gauss(0, error(scene)))
    return (known + judged) * slow, exact


def _charted(scene) -> bool:
    from . import plan

    return plan.charted(scene.state)


def say(hours: float, exact: bool) -> str:
    """A time as you would say it: "9h" when you know it, "about 6h", "about 2 days" when you guess (marked as a time)."""
    text = _say(hours, exact)
    return marks.tag("time", text, text)


def _say(hours: float, exact: bool) -> str:
    if exact:
        return f"{max(1, round(hours))}h"
    day = clock.day_length()
    if hours >= 2 * day:
        return f"about {round(hours / day)} days"
    if hours >= 12:
        return f"about {max(2, round(hours / 2) * 2)}h"
    if hours >= 4:
        return f"about {round(hours)}h"
    return f"about {max(0.5, round(hours * 2) / 2):g}h"


def label(scene, path, slow: float = 1.0) -> str:
    hours, exact = guess(scene, path, slow)
    return f" ({say(hours, exact)})"


def recognised(scene, tile, before: set[int]) -> str:
    """Something that tells you where you are: a road, a place you know, a way you walked before ("" if none)."""
    lm = scene.world.landmarks.get(tile)
    if lm is not None and lm.kind != "signpost" and knows_place(scene.state, tile):
        return lm.name
    if scene._tid(tile) in before:
        return "a way you walked before"
    if tile in scene.world.roads:
        return "the road"
    return ""


def confusing(scene, tile) -> bool:
    """Ground where you cannot see far enough to keep your bearings."""
    if scene.world.biome_at(*tile) in CANOPY:
        return True
    planet = scene.world.planet
    period = clock.moment(scene.state.turn).period
    if period == "night" and not (planet and planet.second_light(scene.state.turn, clock._offset)):
        return True
    return scene._weather() in DARK


def drift(scene, tile, i: int) -> bool:
    """One step on confusing ground: do you lose track a little more? (Instinct keeps your bearings)"""
    r = rng.stream(scene.state.event_seed, "drift", f"{tile}", str(scene.state.turn), str(i))
    from . import items

    return r.random() < 0.5 - 0.1 * scene.character.mod("Instinct") - items.bonus(scene.state.inventory, "compass") / 100


def where(scene, here: str) -> str:
    """Where you think you are, when you are not sure."""
    st = scene.state
    if not st.unsure:
        return ""
    hours = st.unsure * cycle.OPEN_HOURS
    within = _say(hours, False).removeprefix("about ")
    since = f", somewhere within {marks.tag('time', within, within)} of where you think" if hours >= 1 else ""
    last = f" The last place you were sure of was {st.last_sure}." if st.last_sure else ""
    return f"You are not sure where you are: {here}{since}.{last}"


def note_leg(state, a: str, b: str, hours: float, sure: bool, how: str = "walked") -> None:
    """A way you measured (or were told of): kept, newest first, one per pair of places (names kept plain: data)."""
    a, b = marks.plain(a), marks.plain(b)
    if not a or not b or a == b:
        return
    state.legs = [g for g in state.legs if {g["a"], g["b"]} != {a, b}]
    state.legs.insert(0, {"a": a, "b": b, "hours": round(hours, 1), "how": how if sure else "rough"})
    del state.legs[40:]


def legs_text(state) -> list[str]:
    out = []
    for g in state.legs[:12]:
        h = say(g["hours"], g["how"] in ("walked", "sign"))
        how = {"walked": "walked", "rough": "walked, but you lost your bearings", "sign": "on a sign", "told": "you were told"}[g["how"]]
        out.append(f"{g['a']} to {g['b']}: {h} ({how})")
    return out
