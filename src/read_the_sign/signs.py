"""M39 reading the signs (Carlo, 2026-12-23, "Vai di M39"; `docs/gameplay-rehaul.md`, section F): what you read, ask
and watch for is precise, and each thing known is a concrete edge.

- **Watched roads.** Robbers keep to a few stretches of road (`watched`, from the adventure's seed, never right by a
  town): there they are out often, elsewhere seldom (`robbers`). Folk who know the roads tell you where (`tell_roads`),
  travellers on the way too, and you can spot the robbers' marks as you pass (`spot`). A stretch you know is a danger
  of the way (`plan.risks`) that the safer way goes round (`plan.DANGER["watched"]`).
- **What they really want.** Everyone has a want (`folk.Person.want`). Talking with someone you learn theirs; in a town
  they tell you what their elder values (`learn_want`, knowledge `want:<id>`). Win a people's trust bringing what its
  elder values and it counts: +3 on the trust step's ways (`gift_bonus` in `saga.SagaPlay.ready`), and the gift is given
  when it works (`give`).
- **The beast's signs** were already read (ecology.py: tracks and grounds, the den on the map, +2 on lair steps).

"Ask about the roads and the folk" in every town (`ask`) is the SOLVE that reads both: how well you do says how much.
"""

from __future__ import annotations

import math

from . import features, marks, rng

STRETCHES = 3  # watched stretches of road on a site
REACH = 2  # how far along the road a watched stretch runs
NEAR = 16  # how far off the folk of a town know the roads
WATCHED, ELSEWHERE = 3.0, 0.3  # robbers on a watched stretch and elsewhere, against the old chance
QUIET = 3  # days they lie low on a stretch after a hold-up


def on() -> bool:
    return features.enabled("signs")


_CACHE: dict = {}


def watched(world, seed: int) -> dict[tuple[int, int], tuple[int, int]]:
    """Road tile -> the centre of the watched stretch it belongs to."""
    key = (world.seed, seed, len(world.roads))
    if key in _CACHE:
        return _CACHE[key]
    towns = [lm.pos for lm in world.landmarks.values() if lm.kind in ("village", "town")]
    roads = sorted(t for t in world.roads if all(math.dist(t, p) >= 4 for p in towns))
    r = rng.stream(seed, "watched-roads")
    out: dict = {}
    centres: list = []
    for t in r.sample(roads, min(len(roads), 40)):
        if len(centres) >= STRETCHES:
            break
        if any(math.dist(t, c) < 10 for c in centres):
            continue
        centres.append(t)
        for u in world.roads:
            if math.dist(u, t) <= REACH:
                out[u] = t
    _CACHE[key] = out
    return out


def known(state, centre) -> bool:
    return f"watched:{centre[0]},{centre[1]}" in state.knowledge


def learn(state, centre) -> bool:
    k = f"watched:{centre[0]},{centre[1]}"
    if k in state.knowledge:
        return False
    state.knowledge.append(k)
    return True


def robbers(scene, tile, chance: float) -> float:
    """The robbers' chance on this tile."""
    if not on() or chance <= 0:
        return chance
    c = watched(scene.world, scene.state.event_seed).get(tuple(tile))
    if c is None:
        return chance * ELSEWHERE
    if f"robbed:{c[0]},{c[1]}:{scene.state.turn // 24 // QUIET}" in scene.state.claimed:
        return chance * ELSEWHERE  # they lie low after a hold-up
    return chance * WATCHED


def ambushed(scene, tile) -> None:
    """Robbers met on a watched stretch: you know it now, and they keep off it a few days."""
    c = watched(scene.world, scene.state.event_seed).get(tuple(tile)) if on() else None
    if c is not None:
        learn(scene.state, c)
        scene.state.claimed.append(f"robbed:{c[0]},{c[1]}:{scene.state.turn // 24 // QUIET}")


def where(scene, centre) -> str:
    """'the road two hours north of Ludid' as near as words go: the nearest place you know, and which way."""
    w = scene.world
    places = [lm for lm in w.landmarks.values() if lm.kind in ("village", "town", "ruin", "stone")]
    if not places:
        return "a stretch of road"
    lm = min(places, key=lambda p: math.dist(p.pos, centre))
    d = w.bearing(lm.pos, centre)
    from .scenes import named

    return f"the road {('to the ' + d + ' of ') if d else 'by '}{named(lm)}"


def tell_roads(scene, pos, many: int) -> list[str]:
    """What folk at pos know of the watched roads near them: the nearest `many` stretches."""
    st = scene.state
    centres = sorted(set(watched(scene.world, st.event_seed).values()), key=lambda c: math.dist(c, pos))
    lines = []
    for c in [c for c in centres if math.dist(c, pos) <= NEAR][:many]:
        if learn(st, c):
            lines.append(f"Robbers watch {where(scene, c)}: they say it is better to go round it.")
            st.quest_notes.append(marks.plain(lines[-1]))
    return lines


def spot(scene, tile) -> str:
    """Passing a watched stretch you may see the robbers' marks (Perception): then you know it."""
    if not on():
        return ""
    st = scene.state
    c = watched(scene.world, st.event_seed).get(tuple(tile))
    if c is None or known(st, c):
        return ""
    r = rng.stream(st.event_seed, "spot", f"{tile}", str(st.turn))
    if r.random() < 0.15 + 0.08 * scene.character.mod("Perception"):
        learn(st, c)
        return "Stones stacked by the road, a rag tied high on a stem: robbers' marks. This stretch is watched."
    return ""


# --- wants --------------------------------------------------------------------------------------------------------
def learn_want(state, person) -> bool:
    k = f"want:{person.id}"
    if k in state.knowledge:
        return False
    state.knowledge.append(k)
    return True


def gift(state, person, need: int = 4) -> dict | None:
    """The best thing you carry that the person values, if you know what they value."""
    if f"want:{person.id}" not in state.knowledge:
        return None
    mats = [i for i in state.inventory if i.get("id") == "material" and i.get("props", {}).get(person.want, 0) >= need]
    return max(mats, key=lambda m: m["props"][person.want], default=None)


def elder_of(world, people: int):
    from . import folk

    return next((p for p in folk.everyone(world) if p.people == people and p.role == "elder"), None)


def gift_bonus(scene, node) -> tuple[int, str, dict | None]:
    """+3 on a trust step when you bring what its elder values."""
    if not on() or node.key[0] != "trust":
        return 0, "", None
    elder = elder_of(scene.world, node.key[1])
    if elder is None:
        return 0, "", None
    g = gift(scene.state, elder)
    if g is None:
        return 0, "", None
    return 3, f"you bring {elder.name} what they value", g


def give(scene, node) -> str:
    _b, _why, g = gift_bonus(scene, node)
    if g is None:
        return ""
    scene.state.inventory.remove(g)
    from . import items

    elder = elder_of(scene.world, node.key[1])
    return f"You give {elder.name} the {items.name(g)}: something {elder.want}, as they like."


# --- the SOLVE in a town ----------------------------------------------------------------------------------------------
def ask(scene, lm, people):
    """'Ask about the roads and the folk': the watched roads near, and what the folk here and their elder value."""
    from . import folk
    from .cycle import ACT_HOURS, Encounter, Option

    st = scene.state

    def go(d: int):
        st.turn += 2
        st.claimed.append(f"asked:{lm.name!s}:{st.turn // 24}")
        if d <= 1:
            scene.write("They shrug at a stranger's questions." if d else "They take you for a spy and tell you nothing.")
            return
        out = tell_roads(scene, lm.pos, {2: 1, 3: 2, 4: 3}[d])
        here = [p for p in folk.at(scene.world, lm.pos)] if hasattr(folk, "at") else []
        elder = elder_of(scene.world, people) if people is not None else None
        told = [p for p in ([elder] if elder else []) + here if p is not None][: d - 1]
        for p in {p.id: p for p in told}.values():
            if learn_want(st, p):
                out.append(f"{p.label()} values anything {p.want}.")
                st.quest_notes.append(marks.plain(out[-1]))
        for line in out or ["Nothing they tell you is new."]:
            scene.write(line)

    enc = Encounter(lm.name, f"In {lm.name} people know the roads, and each other.",
                    [Option("Ask the carters and the old ones (2h)", "Empathy", go),
                     Option("Buy a round and listen (2h)", "Hearing", go)], kind="people", people=people, yields=True)
    _ = ACT_HOURS
    return enc
