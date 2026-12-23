"""M40 failing forward (Carlo, 2026-12-23, "Parti con M40"; `docs/gameplay-rehaul.md`, sections D and G): what a try
risks and what it can win are told before you roll, a failure changes the situation instead of only barring the way,
and every step done visibly makes the next one easier.

- **Position** (`position`): how much a failure costs. *Controlled* when you looked the step over first, or it is a
  small step far from the goal: an epic failure only bars the way, nobody is hurt. *Risky* as before. *Desperate* when
  it is your last way to the goal, or a bad failure would kill you as you stand: then even a plain failure hurts.
- **Effect** (`effect`): how much a success gets. *Limited* on a very hard way you did not prepare for: a bare
  success (degree 2) gets it half done (`half`), and the next try at that way is +3. *Great* when what you bring is far
  more than enough (+3 or more): a bare success counts as a clean one.
- **Failing forward** (`complication`): a plain failure on a quest step brings someone in. A real person of the
  nearest town who fits the step (a hunter for a lair, a smith for a thing to make, a keeper for a question, one of
  the people for their trust) saw how it went and will show you how it is done in their town (`helper:` knowledge,
  the way to their town told): asking them (`helpers`, offered in `cycle.place_encounter`) lifts the bar and is +3 on
  that way.
- **Warned, not ambushed** (`frail`, `spare`): at half health or less every roll says a bad failure could kill you;
  above it, one blow never kills (`cycle.wound`, an epic failure at a quest step): it leaves you on your last breath.
  Steep ground can always be gone round with no roll (`cycle.slope`).
- **Allies** (`ally`): a people whose trust you win sends one of theirs with you: +1 on every later step ("with X at
  your side", `bonus` in `saga.SagaPlay.ready`).
"""

from __future__ import annotations

import math

from . import features, folk, marks, prep

HALF, HELP, ALLY = 3, 3, 1  # bonus of a way half done, of a helper's showing, of an ally at your side
ROLE_FOR = {  # what kind of step -> who would know how it is done
    "lair": ("hunter", "herder"), "past": ("hunter", "herder"), "trust": ("elder",), "cause": ("keeper", "healer"),
    "cross": ("ferryman", "hunter"), "know": ("keeper", "healer"), "part": ("smith", "trader"),
}


def on() -> bool:
    return features.enabled("forward") and prep.on()


# --- position and effect --------------------------------------------------------------------------------
def position(scene, play, node, i: int) -> str:
    st = scene.state
    crit = play.critical(node, i)
    if crit or frail(st, scene.character.hp_max):
        return "desperate"
    if f"prep:{node.id}:study" in st.knowledge or (node.depth >= 2 and not crit):
        return "controlled"
    return "risky"


def effect(scene, play, node, i: int, fit: int = 0) -> str:
    st = scene.state
    if fit >= 3:
        return "great"
    if play.dc(node, node.ways[i]) >= 19 and not prep.bonus(st, node.id) and not is_half(st, node.id, i):
        return "limited"
    return "standard"


def words(pos: str, eff: str) -> str:
    """For the try's label: "controlled", "desperate, limited effect"."""
    return pos + ("" if eff == "standard" else f", {eff} effect")


def is_half(state, nid: int, i: int) -> bool:
    return f"half:{nid}:{i}" in state.knowledge


def half(scene, node, i: int) -> list[str]:
    scene.state.knowledge.append(f"half:{node.id}:{i}")
    return [(f"You get it half done: {marks.uncap(node.ways[i].text)} is not finished, but the next try at it will go "
             f"easier (+{HALF}).")]


def frail(state, hp_max: int) -> bool:
    """At half health or less a bad failure can kill you: every roll says so (`cycle.EncounterScene.actions`)."""
    return state.hp <= max(2, hp_max // 2)


def spare(scene, n: int) -> tuple[int, str]:
    """A blow that would kill a body above half its health leaves it standing on its last breath instead."""
    st = scene.state
    if not on() or n < st.hp or frail(st, scene.character.hp_max):
        return n, ""
    return st.hp - 1, "It should have killed you. You come out of it with your life, and nothing more."


def careful(scene) -> str:
    return "You had looked it over well: it goes wrong, but you come out of it whole."


def hurt(scene) -> list[str]:
    """A plain failure in a desperate spot."""
    from .cycle import wound

    n = max(1, scene.character.hp_max // 6)
    wound(scene, n, "Died in a desperate try.")
    return [f"There was no room for a mistake here, and it costs you ({n} health)."]


# --- someone saw how it went -----------------------------------------------------------------------------
def _helper(scene, node):
    w = scene.world
    roles = ROLE_FOR.get(str(node.key[0]), ())
    people = node.key[1] if node.key[0] == "trust" and isinstance(node.key[1], int) else None
    towns = [p for p in folk.everyone(w) if math.dist(p.pos, scene.pos) <= 14]
    if people is not None:
        towns = [p for p in towns if p.people == people and p.role != "elder"] or towns
    fit = [p for p in towns if p.role in roles and p.role != "elder"] or [p for p in towns if p.role != "elder"]
    fit.sort(key=lambda p: (math.dist(p.pos, scene.pos), p.id))
    return fit[0] if fit else None


def complication(scene, play, node, i: int) -> list[str]:
    """A plain failure brings someone in who can show you how it is done."""
    st = scene.state
    if any(k.startswith(f"helper:{node.id}:{i}:") for k in st.knowledge):
        return []
    p = _helper(scene, node)
    if p is None:
        return []
    st.knowledge.append(f"helper:{node.id}:{i}:{p.id}")
    key = f"gossip:{p.pos[0]},{p.pos[1]}"
    if key not in st.knowledge:
        st.knowledge.append(key)
    town = scene.world.landmarks.get(tuple(p.pos))
    where = town.name if town is not None else "their town"
    line = (f"{p.label()} saw how it went. \"Come and find me in {where},\" they say. \"I know how it is done.\"")
    st.quest_notes.append(marks.plain(f"{p.label()} in {where} can show you how to {marks.uncap(node.ways[i].text)}."))
    return [line]


def helpers(scene) -> list[tuple]:
    """(node, way, person) for everyone here who offered to show you how a step is done."""
    st, play = scene.state, scene.saga
    if play is None:
        return []
    out = []
    people = {p.id: p for p in folk.at(scene.world, tuple(scene.pos))}
    for k in st.knowledge:
        if not k.startswith("helper:"):
            continue
        _, nid, i, pid = k.split(":", 3)
        p = people.get(pid)
        node = play.saga.nodes.get(int(nid))
        if p is None or node is None or play.done(node) or play.way_closed(node, int(i)) or f"shown:{nid}:{i}" in st.knowledge:
            continue
        out.append((node, int(i), p))
    return out


def show(scene, node, i: int, p) -> list[str]:
    st = scene.state
    st.knowledge.append(f"shown:{node.id}:{i}")
    prep.unbar(st, node.id, i)
    return [(f"{p.name} shows you how it is done, and what you did wrong. You can try to {marks.uncap(node.ways[i].text)} "
             f"again, and it will go easier (+{HELP}).")]


# --- allies ----------------------------------------------------------------------------------------------
def ally(scene, node) -> list[str]:
    st = scene.state
    if node.key[0] != "trust" or not isinstance(node.key[1], int):
        return []
    if any(k.startswith(f"ally:{node.key[1]}:") for k in st.knowledge):
        return []
    near = sorted((p for p in folk.everyone(scene.world) if p.people == node.key[1] and p.role != "elder"),
                  key=lambda p: (math.dist(p.pos, scene.pos), p.id))
    if not near:
        return []
    p = near[0]
    st.knowledge.append(f"ally:{node.key[1]}:{p.id}")
    return [f"{p.label()} comes with you, to speak for you where you go: every step from now is easier (+{ALLY})."]


def allies(scene) -> list[str]:
    ids = {k.split(":", 2)[2] for k in scene.state.knowledge if k.startswith("ally:")}
    return [p.name for p in folk.everyone(scene.world) if p.id in ids]


def bonus(scene, play, node, i: int) -> tuple[int, list[str]]:
    """What helps a try: a way half done, a helper's showing, allies at your side."""
    if not on():
        return 0, []
    st, b, why = scene.state, 0, []
    if is_half(st, node.id, i):
        b += HALF
        why.append("half done already")
    if f"shown:{node.id}:{i}" in st.knowledge:
        b += HELP
        why.append("you were shown how")
    names = allies(scene)
    if names:
        b += ALLY
        why.append(f"with {names[0]} at your side")
    return b, why


def offers(scene) -> list[str]:
    """M41, for the side card and the journal: who offered to show you how a step is done and has not yet, and who walks
    with you."""
    st, play = scene.state, getattr(scene, "saga", None)
    if st is None or play is None:
        return []
    people = {p.id: p for p in folk.everyone(scene.world)}
    out = []
    for k in st.knowledge:
        if not k.startswith("helper:"):
            continue
        _, nid, i, pid = k.split(":", 3)
        p, node = people.get(pid), play.saga.nodes.get(int(nid))
        if p is None or node is None or play.done(node) or play.way_closed(node, int(i)) or f"shown:{nid}:{i}" in st.knowledge:
            continue
        town = scene.world.landmarks.get(tuple(p.pos))
        where = marks.plain(town.name) if town is not None else "their town"
        out.append(f"{marks.plain(p.name)} in {where} can show you how to {marks.plain(marks.uncap(node.ways[int(i)].text))} "
                   f"(+{HELP}).")
    out += [f"{marks.plain(n)} walks with you (+{ALLY} on every step)." for n in allies(scene)]
    return out
