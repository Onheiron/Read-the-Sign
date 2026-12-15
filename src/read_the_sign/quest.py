"""The story of a run: a graph of quest steps with tiers.

The graph is generated from the planet (build seed) and the run (event
seed), so it never needs saving: the run state only records which steps
are done. A step unlocks when all of its required steps are done, or when
enough of a set of alternatives are; game events (reaching a place,
searching a ruin, talking, winning a fight, deciphering a stone) complete
the unlocked steps they match.
"""

from __future__ import annotations

import math
from collections import deque
from dataclasses import dataclass, field

from . import rng
from .fauna import Species
from .state import RunState
from .world import World

Pos = tuple[int, int]


@dataclass
class Step:
    id: str
    tier: int
    objective: str  # shown in the journal while the step is open
    done_text: str  # said when it is completed
    trigger: str  # reach, talk, search, defeat, decipher, read
    target: str  # a position "x,y", a species id, or a creature id
    requires: list[str] = field(default_factory=list)  # all of these
    any_of: list[str] = field(default_factory=list)  # or at least `count` of these
    count: int = 0
    reward: str | None = None  # card reward source
    main: bool = True
    replay: bool = True  # whether an event from before the step opened counts


@dataclass
class Choice:
    key: str  # ending id
    label: str
    text: str
    needs: tuple[str, int] | None = None  # (stat, minimum)


@dataclass
class Story:
    arc: str
    steps: list[Step]
    spire: Pos
    intro: str
    finale: str
    choices: list[Choice]
    spawns: list[dict] = field(default_factory=list)  # {"id", "species", "pos", "hp", "after"}
    ruins: list[Pos] = field(default_factory=list)

    def by_id(self, sid: str) -> Step:
        return next(s for s in self.steps if s.id == sid)


def key(pos: Pos) -> str:
    return f"{pos[0]},{pos[1]}"


def reachable(world: World, start: Pos) -> set[Pos]:
    seen = {start}
    queue = deque([start])
    while queue:
        cur = queue.popleft()
        for n in world.neighbours(*cur):
            if n not in seen and world.walkable(*n):
                seen.add(n)
                queue.append(n)
    return seen


@dataclass
class Places:
    """Where the story can happen on this planet."""

    village: object | None
    hub: Pos
    ruins: list
    stones: list
    signs: list
    spire: Pos
    d_spire: str


def places(world: World) -> Places:
    reach = reachable(world, world.start)
    lms = [lm for lm in world.landmarks.values() if lm.pos in reach]
    village = world.village if world.village and world.village.pos in reach else None
    hub = village.pos if village else world.start
    ruins = sorted((lm for lm in lms if lm.kind == "ruin" and lm.ancient), key=lambda lm: math.dist(hub, lm.pos))
    stones = sorted((lm for lm in lms if lm.kind == "stone"), key=lambda lm: math.dist(hub, lm.pos))
    signs = sorted((lm for lm in lms if lm.kind == "signpost"), key=lambda lm: math.dist(world.start, lm.pos))
    peaks = [p for p in reach if world.biome_at(*p) in ("peak", "mountain")]
    spire = max(peaks or reach, key=lambda p: world.alt[p[1]][p[0]])
    return Places(village, hub, ruins, stones, signs, spire, world.direction_to(hub, spire) or "here")


def choose_arc(history: list[str], r) -> str:
    """Which story this visit tells, from the endings of earlier runs on the planet."""
    if not history:
        return "signal"
    last = history[-1]
    if last == "wake":
        return "hunters"
    if last == "silence":
        return "mourning"
    if last == "rewrite":
        return r.choice(["hunters", "mourning"])
    return r.choice(["signal", "hunters", "mourning"])


def _opening(world: World, pl: Places, ask: str, told: str) -> tuple[list[Step], str]:
    steps: list[Step] = []
    if pl.village:
        d = world.direction_to(world.start, pl.village.pos)
        steps.append(Step("arrive", 1, f"Your scans showed smoke to the {d}. Find the people of {world.name}.",
                          f"You have found {pl.village.name}, a {pl.village.kind} of {world.name}.", "reach", key(pl.village.pos)))
        steps.append(Step("elder", 1, ask.format(village=pl.village.name), told, "talk", key(pl.village.pos),
                          requires=["arrive"], reward="village"))
    else:
        sign = pl.signs[0]
        steps.append(Step("elder", 1, "Look for signs of the people of this planet.", told, "read", key(sign.pos),
                          reward="village"))
    return steps, "elder"


def _side_quests(world: World, pl: Places, species: list[Species], r, stone: bool = True) -> list[Step]:
    if not pl.village:
        return []
    out = []
    prey = [s for s in species if s.size == "medium" and s.id != "machine"] or species
    target = r.choice(prey)
    out.append(Step("bounty", 2, f"The hunters of {pl.village.name} want {'an' if target.short()[0] in 'aeiou' else 'a'} {target.short()} with {target.coat} brought down.",
                    f"You bring word to {pl.village.name} that the {target.short()} is dead.", "defeat", target.id,
                    requires=["elder"], reward="medium_creature", main=False))
    if stone and len(pl.stones) > 1:
        st = pl.stones[1]
        d = world.direction_to(pl.village.pos, st.pos)
        out.append(Step("old_stone", 2, f"A child in {pl.village.name} dares you to read the old stone to the {d}.",
                        "You read the old stone. The child will not believe you.", "decipher", key(st.pos),
                        requires=["elder"], reward="village", main=False))
    return out


def _signal(world: World, pl: Places, species: list[Species], r) -> Story:
    steps, opener = _opening(
        world, pl, "Ask the people of {village} about the signal your ship picked up.",
        "The elder speaks of the Ancients, of the ruins they left, and of the fragments of a key.")
    fragments, spawns = [], []
    where = "the village" if pl.village else "your landing site"
    for i, lm in enumerate(pl.ruins[:3]):
        d = world.direction_to(pl.hub, lm.pos)
        fragments.append(f"fragment{i}")
        steps.append(Step(f"fragment{i}", 2, f"Search the ruin of {lm.name}, to the {d} of {where}, for a fragment of the key.",
                          f"Among the stones of {lm.name} you find a fragment of the key.", "search", key(lm.pos),
                          requires=[opener], reward="ruin"))
    aggressive = [s for s in species if s.temperament == "aggressive"] or species
    if pl.ruins:
        lm = pl.ruins[-1]
        guardian = max(aggressive, key=lambda s: ["small", "medium", "large"].index(s.size))
        fragments.append("guardian")
        spawns.append({"id": "guardian", "species": guardian.id, "pos": lm.pos, "hp": 30, "after": opener})
        steps.append(Step("guardian", 2, f"Something guards the ruin of {lm.name}. Defeat it: it carries a fragment.",
                          "The guardian falls, and a fragment of the key glitters in its hide.", "defeat", "guardian",
                          requires=[opener], reward="large_creature"))
    need = min(2, len(fragments))
    if pl.stones:
        stone = pl.stones[0]
        d = world.direction_to(pl.hub, stone.pos)
        steps.append(Step("decipher", 3, f"With two fragments, read the standing stone to the {d}: it should show the way.",
                          f"The fragments fit the marks on the stone. They point to the highest place on {world.name}, to the {pl.d_spire}.",
                          "decipher", key(stone.pos), any_of=fragments, count=need, reward="ruin", replay=False))
    else:
        steps.append(Step("decipher", 3, "Gather two fragments of the key.", "The fragments hum and point the way.",
                          "auto", "", any_of=fragments, count=need, reward="ruin"))
    steps.append(Step("spire", 4, f"Climb to the highest place on {world.name}, to the {pl.d_spire}, where the signal comes from.",
                      "", "reach", key(pl.spire), requires=["decipher"]))
    steps += _side_quests(world, pl, species, r)
    return Story(
        "signal", steps, pl.spire,
        f"Your ship picked up a faint, patterned signal from the surface of {world.name}.",
        f"At the highest point of {world.name}, half buried in ice, a spire of black glass hums under your hand. "
        "The fragments of the key click into place. The signal is yours to decide.",
        [
            Choice("wake", "Wake the signal", "You wake the signal. Light pours from the spire into the sky, and far above, your ship answers."),
            Choice("silence", "Silence the signal", "You silence the signal. The spire goes dark, and the planet keeps its secret a while longer."),
            Choice("rewrite", "Rewrite the signal (you understand enough of their language)",
                   "You rewrite the signal. It will tell the stars the story of this people, not of the Ancients.", ("Intellect", 6)),
        ],
        spawns, [lm.pos for lm in pl.ruins[:3]],
    )


def _hunters(world: World, pl: Places, species: list[Species], r) -> Story:
    steps, opener = _opening(
        world, pl, "Ask the people of {village} what the woken signal has brought.",
        "The elder's voice shakes: since the signal woke, silver hunters walk out of the old ruins at night.")
    hunts, spawns = [], []
    for i, lm in enumerate(pl.ruins[:3]):
        d = world.direction_to(pl.hub, lm.pos)
        hunts.append(f"hunter{i}")
        spawns.append({"id": f"hunter{i}", "species": "machine", "pos": lm.pos, "hp": 16, "after": opener})
        steps.append(Step(f"hunter{i}", 2, f"Destroy the silver hunter that walks out of the ruin of {lm.name}, to the {d}.",
                          f"The silver hunter of {lm.name} collapses in a shower of sparks.", "defeat", f"hunter{i}",
                          requires=[opener], reward="medium_creature"))
    steps.append(Step("spire", 3, f"With the hunters broken, climb to the spire to the {pl.d_spire} and face what controls them.",
                      "", "reach", key(pl.spire), any_of=hunts, count=min(2, len(hunts))))
    steps += _side_quests(world, pl, species, r)
    return Story(
        "hunters", steps, pl.spire,
        f"Since the signal woke, the surface of {world.name} glints with moving silver.",
        "The spire is awake and singing. Its light runs down the mountain like water, and somewhere inside it "
        "the hunters are being made.",
        [
            Choice("shatter", "Shatter the spire", "You drive the key into the spire until it cracks. The singing stops, and the hunters with it."),
            Choice("command", "Command the hunters to guard the village (you speak their tongue well enough)",
                   "You speak to the spire in the old tongue. The hunters turn and walk down to guard the village.", ("Presence", 6)),
        ],
        spawns, [lm.pos for lm in pl.ruins[:3]],
    )


def _mourning(world: World, pl: Places, species: list[Species], r) -> Story:
    steps, opener = _opening(
        world, pl, "The people of {village} have gone quiet since the signal fell silent. Find out why.",
        "The elder will not look at you: without the signal their crops fail, and some blame the sky-folk.")
    reads = []
    for i, st in enumerate(pl.stones[:3]):
        d = world.direction_to(pl.hub, st.pos)
        reads.append(f"verse{i}")
        steps.append(Step(f"verse{i}", 2, f"Read the verse carved on the standing stone to the {d}: the old songs may hold an answer.",
                          "You copy the verse. It is part of a song for the spire.", "decipher", key(st.pos),
                          requires=[opener], reward="ruin"))
    if not reads:
        reads = ["arrive"] if pl.village else ["elder"]
    steps.append(Step("spire", 3, f"Climb to the silent spire to the {pl.d_spire} and sing it the verses.",
                      "", "reach", key(pl.spire), any_of=reads, count=min(2, len(reads))))
    steps += _side_quests(world, pl, species, r, stone=False)  # the stones are the main story here
    return Story(
        "mourning", steps, pl.spire,
        f"Since the signal fell silent, the fields of {world.name} have turned grey.",
        "The spire is cold and dark. When you sing the verses, a faint warmth stirs inside the glass.",
        [
            Choice("restore", "Sing it back to life, gently", "The spire hums again, softly, only for the fields. The village will eat this winter."),
            Choice("keep", "Leave it silent", "You let the spire sleep. Whatever it fed, it fed it to the Ancients first."),
        ],
        [], [lm.pos for lm in pl.ruins[:3]],
    )


ARCS = {"signal": _signal, "hunters": _hunters, "mourning": _mourning}


def generate(world: World, species: list[Species], event_seed: int, history: list[str] | None = None) -> Story:
    r = rng.stream(event_seed, "story")
    arc = choose_arc(history or [], r)
    return ARCS[arc](world, places(world), species, r)


def unlocked(story: Story, done: set[str], step: Step) -> bool:
    if step.id in done:
        return False
    if any(req not in done for req in step.requires):
        return False
    return not (step.any_of and sum(a in done for a in step.any_of) < step.count)


def open_steps(story: Story, state: RunState) -> list[Step]:
    done = set(state.quest_done)
    return [s for s in story.steps if unlocked(story, done, s)]


def on_event(story: Story, state: RunState, trigger: str, target: str) -> list[Step]:
    """Complete the open steps this event matches. Returns them, in order.

    Every event is remembered, so a step unlocked later is completed by
    something the player already did (a ruin searched before anyone asked).
    """
    event = f"{trigger}|{target}"
    if trigger != "landed" and event not in state.quest_events:
        state.quest_events.append(event)
    seen = set(state.quest_events)
    completed: list[Step] = []
    changed = True
    while changed:
        changed = False
        for step in open_steps(story, state):
            now = step.trigger == trigger and step.target == target
            if step.trigger == "auto" or now or (step.replay and f"{step.trigger}|{step.target}" in seen):
                state.quest_done.append(step.id)
                completed.append(step)
                if step.reward:
                    state.pending_rewards.append([step.reward, f"quest:{step.id}"])
                changed = True
    return completed
