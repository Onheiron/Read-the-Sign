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

from . import features, rng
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
    stage: str = "The spire"  # where the ending is played, for the ending's header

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


FIRST_VISIT = ("signal", "feud", "beast")


def choose_arc(history: list[str], r) -> str:
    """Which story this visit tells, from the endings of earlier runs on the planet."""
    arcs = features.enabled("arcs")
    if not history:
        return r.choice(FIRST_VISIT) if arcs else "signal"
    last = history[-1]
    if last == "wake":
        return "hunters"
    if last == "silence":
        return "mourning"
    if last == "rewrite":
        return r.choice(["hunters", "mourning"])
    if arcs:
        return r.choice(FIRST_VISIT)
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


def _settlements(world: World, reach: set[Pos]) -> list:
    return [lm for lm in world.landmarks.values() if lm.kind in ("village", "town") and lm.pos in reach]


def _people(world: World, lm) -> int | None:
    if lm.peoples:
        return lm.peoples[0]
    return lm.culture


def _feud(world: World, pl: Places, species: list[Species], r) -> Story | None:
    """Two peoples, one old fire: find out who burned the town, hear both sides, then speak."""
    if not pl.village or not world.cultures:
        return None
    reach = reachable(world, world.start)
    home = pl.village
    ours = _people(world, home)
    rivals = [lm for lm in _settlements(world, reach) if _people(world, lm) not in (ours, None)]
    scars = [lm for lm in world.landmarks.values() if lm.kind == "ruin" and not lm.ancient and lm.pos in reach]
    if not rivals or not scars:
        return None
    rival = min(rivals, key=lambda lm: math.dist(home.pos, lm.pos))
    scar = min(scars, key=lambda lm: math.dist(home.pos, lm.pos) + math.dist(rival.pos, lm.pos))
    us, them = world.cultures[ours].name, world.cultures[_people(world, rival)].name
    steps, opener = _opening(
        world, pl, "Ask the people of {village} why nobody walks the road to " + rival.name + ".",
        f"The elder lowers his voice: the {them} of {rival.name} are arming. Everyone remembers the fire at {scar.name}, "
        "and nobody agrees who lit it.")
    d_scar = world.direction_to(home.pos, scar.pos) or "here"
    d_rival = world.direction_to(home.pos, rival.pos) or "here"
    steps.append(Step("ashes", 2, f"Search the ashes of {scar.name}, to the {d_scar}: what really happened there?",
                      f"Under a burnt beam you find what the fire left: {scar.story}", "search", key(scar.pos),
                      requires=[opener], reward="ruin"))
    steps.append(Step("rival", 2, f"Go to {rival.name}, to the {d_rival}, and hear the {them} side of the story.",
                      f"The {them} of {rival.name} let you in, and tell the fire their own way: it was never their quarrel.",
                      "talk", key(rival.pos), requires=[opener], reward="village"))
    steps.append(Step("spire", 3, f"Call the {them} of {rival.name} to {home.name}, and stand between the two peoples.",
                      "", "reach", key(home.pos), requires=["ashes", "rival"], replay=False))
    steps += _side_quests(world, pl, species, r)
    return Story(
        "feud", steps, home.pos,
        f"From orbit, your ship saw smoke rising from two towns of {world.name}, and the roads between them empty.",
        f"In the square of {home.name} the {us} stand on one side and the {them} on the other. Nobody has drawn a blade "
        "yet. Every face turns to the stranger who walked between them.",
        [
            Choice("peace", "Make them swear peace over the ashes (they hang on your words)",
                   f"Your words carry. The {us} and the {them} swear on the ashes of {scar.name}, and the road opens again.",
                   ("Presence", 6)),
            Choice("truth", "Tell them what you found in the ashes, all of it",
                   "You tell them everything. It is not what either side wanted to hear, but it is the same story for both."),
            Choice("side", f"Stand with the {us}",
                   f"You stand with the {us}. The {them} go home in silence, and the road stays empty."),
        ],
        [], [], f"The square of {home.name}",
    )


def _beast(world: World, pl: Places, species: list[Species], r) -> Story | None:
    """A beast that takes the herds: hear where it sleeps, hunt it in its lair, come back with proof."""
    if not pl.village:
        return None
    reach = reachable(world, world.start)
    home = pl.village
    hunters = [s for s in species if s.temperament == "aggressive" and s.id != "machine"]
    hunters = hunters or [s for s in species if s.id != "machine"]
    beast = max(hunters, key=lambda s: (["small", "medium", "large"].index(s.size), s.id))
    lairs = [p for p in reach if world.biome_at(*p) in beast.biomes and 9 <= math.dist(p, home.pos) <= 22
             and p not in world.landmarks]
    if not lairs:
        return None
    lair = r.choice(sorted(lairs))
    d_lair = world.direction_to(home.pos, lair) or "here"
    biome = world.biome_at(*lair)
    a = "an" if beast.short()[0] in "aeiou" else "a"
    steps, opener = _opening(
        world, pl, "Ask the people of {village} why their gates are shut at noon.",
        f"The elder tells of {a} {beast.short()} with {beast.coat} that takes their herds. Nobody who followed it came back.")
    after = opener
    others = [lm for lm in _settlements(world, reach) if lm.pos != home.pos]
    if others:
        town = min(others, key=lambda lm: math.dist(lm.pos, lair))
        d_town = world.direction_to(home.pos, town.pos) or "here"
        steps.append(Step("tracks", 2, f"In {town.name}, to the {d_town}, they say someone has seen where the beast sleeps.",
                          f"In {town.name} a hunter draws its trail in the dust: it lairs in the {biome} to the {d_lair} of {home.name}.",
                          "talk", key(town.pos), requires=[opener], reward="village"))
        after = "tracks"
    steps.append(Step("beast", 3, f"Hunt down the {beast.short()} in its lair, in the {biome} to the {d_lair} of {home.name}.",
                      f"The {beast.short()} falls. The herds of {home.name} are safe.", "defeat", "beast",
                      requires=[after], reward="large_creature"))
    steps.append(Step("spire", 4, f"Bring proof of the kill back to {home.name}.", "", "reach", key(home.pos),
                      requires=["beast"], replay=False))
    steps += _side_quests(world, pl, species, r)
    culture = world.cultures[_people(world, home)].name if world.cultures and _people(world, home) is not None else "villagers"
    return Story(
        "beast", steps, home.pos,
        f"Your ship's scanners show herds scattered all over {world.name}, and the gates of a village shut.",
        f"The whole of {home.name} comes out to see what you carry. Children touch the hide; the elder waits for you to say "
        "what should be done with it.",
        [
            Choice("trophy", "Hang its skull over the gate", "The skull goes up over the gate. Nothing with teeth comes near it again."),
            Choice("feast", "Give the meat to the whole village", "The village eats for three days, and sings your name for longer."),
            Choice("rites", f"Bury it with the rites of the {culture} (you have learned their ways)",
                   f"You bury it as the {culture} bury their own. The elder nods: you are less of a stranger now.",
                   ("Intellect", 6)),
        ],
        [{"id": "beast", "species": beast.id, "pos": lair, "hp": 34, "after": after}], [], f"The gate of {home.name}",
    )


ARCS = {"signal": _signal, "hunters": _hunters, "mourning": _mourning, "feud": _feud, "beast": _beast}


def generate(world: World, species: list[Species], event_seed: int, history: list[str] | None = None) -> Story:
    r = rng.stream(event_seed, "story")
    arc = choose_arc(history or [], r)
    pl = places(world)
    return ARCS[arc](world, pl, species, r) or _signal(world, pl, species, r)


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
