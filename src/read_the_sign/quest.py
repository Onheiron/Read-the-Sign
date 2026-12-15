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
class Story:
    steps: list[Step]
    spire: Pos
    guardian_ruin: Pos | None
    guardian_species: str | None
    ruins: list[Pos]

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


def generate(world: World, species: list[Species], event_seed: int) -> Story:
    r = rng.stream(event_seed, "story")
    reach = reachable(world, world.start)
    lms = [lm for lm in world.landmarks.values() if lm.pos in reach]
    village = world.village if world.village and world.village.pos in reach else None
    hub = village.pos if village else world.start
    ruins = sorted((lm for lm in lms if lm.kind == "ruin"), key=lambda lm: math.dist(hub, lm.pos))
    stones = sorted((lm for lm in lms if lm.kind == "stone"), key=lambda lm: math.dist(hub, lm.pos))
    peaks = [p for p in reach if world.biome_at(*p) in ("peak", "mountain")]
    spire = max(peaks or reach, key=lambda p: world.alt[p[1]][p[0]])
    d_spire = world.direction_to(hub, spire) or "here"

    steps: list[Step] = []
    if village:
        d = world.direction_to(world.start, village.pos)
        steps.append(Step("arrive", 1, f"Your scans showed smoke to the {d}. Find the people of {world.name}.",
                          f"You have found {village.name}, a village of {world.name}.", "reach", key(village.pos),
                          reward=None))
        steps.append(Step("elder", 1, f"Ask the people of {village.name} about the signal your ship picked up.",
                          "The elder speaks of the Ancients, of the ruins they left, and of the fragments of a key.",
                          "talk", key(village.pos), requires=["arrive"], reward="village"))
        opener = "elder"
    else:
        sign = min((lm for lm in lms if lm.kind == "signpost"), key=lambda lm: math.dist(world.start, lm.pos))
        steps.append(Step("elder", 1, "Your ship picked up a signal. Look for signs of who sent it.",
                          "The signpost speaks of the Ancients and their ruins.", "read", key(sign.pos), reward="village"))
        opener = "elder"

    fragments = []
    for i, lm in enumerate(ruins[:3]):
        d = world.direction_to(hub, lm.pos)
        sid = f"fragment{i}"
        fragments.append(sid)
        steps.append(Step(sid, 2, f"Search the ruin of {lm.name}, to the {d} of {'the village' if village else 'your landing site'}, for a fragment of the key.",
                          f"Among the stones of {lm.name} you find a fragment of the key.", "search", key(lm.pos),
                          requires=[opener], reward="ruin"))

    guardian_ruin = ruins[-1].pos if ruins else None
    aggressive = [s for s in species if s.temperament == "aggressive"] or species
    guardian = max(aggressive, key=lambda s: ["small", "medium", "large"].index(s.size)) if guardian_ruin else None
    if guardian_ruin and guardian:
        lm = world.landmarks[guardian_ruin]
        fragments.append("guardian")
        steps.append(Step("guardian", 2, f"Something guards the ruin of {lm.name}. Defeat it: it carries a fragment.",
                          "The guardian falls, and a fragment of the key glitters in its hide.", "defeat", "guardian",
                          requires=[opener], reward="large_creature"))

    if stones:
        stone = stones[0]
        d = world.direction_to(hub, stone.pos)
        steps.append(Step("decipher", 3, f"With two fragments, read the standing stone to the {d}: it should show the way.",
                          f"The fragments fit the marks on the stone. They point to the highest place on {world.name}, to the {d_spire}.",
                          "decipher", key(stone.pos), any_of=fragments, count=min(2, len(fragments)), reward="ruin",
                          replay=False))
        before_spire = ["decipher"]
    else:
        before_spire = []
        steps.append(Step("decipher", 3, "Gather two fragments of the key.", "The fragments hum and point the way.",
                          "auto", "", any_of=fragments, count=min(2, len(fragments)), reward="ruin"))
        before_spire = ["decipher"]
    steps.append(Step("spire", 4, f"Climb to the highest place on {world.name}, to the {d_spire}, where the signal comes from.",
                      "", "reach", key(spire), requires=before_spire))

    # Side quests from the village
    if village:
        prey = [s for s in species if s.size == "medium"] or species
        target = r.choice(prey)
        steps.append(Step("bounty", 2, f"The hunters of {village.name} want a {target.short()} with {target.coat} brought down.",
                          f"You bring word to {village.name} that the {target.short()} is dead.", "defeat", target.id,
                          requires=["elder"], reward="medium_creature", main=False))
        if len(stones) > 1:
            st = stones[1]
            d = world.direction_to(village.pos, st.pos)
            steps.append(Step("old_stone", 2, f"A child in {village.name} dares you to read the old stone to the {d}.",
                              "You read the old stone. The child will not believe you.", "decipher", key(st.pos),
                              requires=["elder"], reward="village", main=False))
    return Story(steps, spire, guardian_ruin, guardian.id if guardian else None, [lm.pos for lm in ruins[:3]])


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
