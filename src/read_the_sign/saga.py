"""The run's quest as 21 steps (feature flag "saga"): 7 stages of small, big and hard, like Balatro's blinds.

The graph is directional: 21 levels in a row, two or three nodes on each, edges only forward; some
nodes are reached from more than one parent. A node is a *problem* at a place: a beast in the way,
a people that will not trust you, a river to cross, a poisoned well, or the goal itself. Its ways
(the questgen HOWs of that WHAT) are the approaches you can try when you stand there:
- a way that needs a material (something scented, sharp, buoyant...) shows only if you carry one
  that has it: "Mask your smell from the strider with the sheo leaves";
- a way that needs another problem solved first (trust, a lair found) shows once it is;
- a last "try it anyway" way is always there, harder.
A failed way is closed for good; a node with every way closed is closed. If no node ahead is left
open, the run is lost. The last node is the goal.

You learn of a node, and why it matters, from the one before: solving a step tells you what it
opened up ("Now you know: ..."), with word of what would help ("something strong-smelling").
Materials are not steps: you gather, hunt, trade or build them at places, and they open the ways
that need them.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field

from . import marks, questgen, rng
from .fauna import Species
from .world import World

CYCLES = 7
TIERS = ["small", "big", "critical"]
WIDTH = {"small": 3, "big": 2, "critical": 2}
BASE_DC = {"small": 12, "big": 15, "critical": 17}
ANYWAY = 4  # how much harder the "try it anyway" way is
REWARD = {1: "village", 2: "village", 3: "ruin", 4: "ruin", 5: "ruin", 6: "large_creature", 7: "large_creature"}
TWISTS = [
    ("night", "It can only be done after dark.", {}),
    ("proud", "They will not be bought: Presence -2.", {"Presence": -2}),
    ("bare", "No tool helps you here.", {}),
    ("watched", "Every eye is on you: Stealth -2.", {"Stealth": -2}),
    ("thin", "The air is thin and the way is steep: Vigor -2.", {"Vigor": -2}),
    ("riddle", "Nothing is what it seems: Perception -2.", {"Perception": -2}),
]
# What a material property is good for, as people would put it
PROP_WORD = {"sticky": "something sticky", "fibrous": "strong fibres", "hard": "something hard", "sharp": "something sharp",
             "buoyant": "something that floats", "waterproof": "something that keeps water out",
             "flammable": "something that burns well", "glowing": "something that gives light", "resonant": "something that rings",
             "scented": "something strong-smelling", "toxic": "poison", "healing": "something that heals",
             "nutritious": "good food", "warm": "something warm", "cold": "something cold", "soft": "something soft",
             "absorbent": "something that soaks up water", "elastic": "something that stretches"}
ADJ = {"sticky": "sticky", "fibrous": "tough-fibred", "hard": "hard", "sharp": "sharp", "buoyant": "light enough to float",
       "waterproof": "proof against water", "flammable": "quick to burn", "glowing": "glowing", "resonant": "ringing",
       "scented": "strong-smelling", "toxic": "poisonous", "healing": "healing", "nutritious": "nourishing", "warm": "warm",
       "cold": "cold", "soft": "soft", "absorbent": "able to soak up water", "elastic": "stretchy"}
KIND_TIER = {"have": "small", "past": "critical", "trust": "critical", "well": "critical", "cross": "big", "lair": "big", "know": "small",
             "range": "big", "journey": "big"}
_ALT_TEXT = {"Vigor": "Force your way through", "Agility": "Do it quick and light", "Perception": "Watch and pick your moment",
             "Intellect": "Think it through first", "Presence": "Talk your way through", "Luck": "Trust your luck",
             "Attention": "Take it slowly, step by step", "Stealth": "Do it unseen"}


@dataclass
class Way:
    text: str
    stat: str
    needs: list[tuple] = field(default_factory=list)  # questgen keys: ("have", (prop, n)...), ("trust", p), ...
    harder: int = 0
    reasons: list[str] = field(default_factory=list)  # why a material is needed, as you would see it on the spot


@dataclass
class Node:
    id: int
    level: int
    text: str
    pos: tuple[int, int] | None
    ways: list[Way] = field(default_factory=list)
    key: tuple = ()  # the questgen WHAT key it answers: ("past", "s3"), ...
    purpose: str = ""  # what it serves, in the quest's own words
    clue: str = ""  # how you hear of it, with word of what would help
    about: str = ""  # the clue without the step's own name: what you know of it (the journal's tree names it already)
    twist: str = ""
    twist_text: str = ""
    malus: dict[str, int] = field(default_factory=dict)
    children: list[int] = field(default_factory=list)
    beasts: list[str] = field(default_factory=list)  # a material step: species whose bodies would do

    @property
    def cycle(self) -> int:
        return self.level // 3 + 1

    @property
    def tier(self) -> str:
        return TIERS[self.level % 3]

    @property
    def dc(self) -> int:
        return BASE_DC[self.tier] + (self.cycle - 1) * 2 // 3

    @property
    def stat(self) -> str:
        return self.ways[0].stat


@dataclass
class Saga:
    goal_text: str
    why: str
    nodes: dict[int, Node]
    first: list[int]  # the nodes open at landing (level 0)
    goal: int
    problem: object = None  # questgen.Problem: the stake, the ending, the title

    def level(self, n: int) -> list[Node]:
        return [x for x in self.nodes.values() if x.level == n]


def _hud() -> bool:
    from . import game as game_mod

    return game_mod.UI["hud"]


def _first(text: str) -> str:
    """Need texts may hold variants ("a|b|c"): the first, as a sentence."""
    t = text.split("|")[0].strip()
    return t if t.endswith((".", "!", "?")) else t + "."


def need_text(key: tuple) -> str:
    """A material need in words: "Find something hard and sharp"."""
    adj = [ADJ.get(p, p) for p, _n in key[1:]]
    return "Find something " + " and ".join(adj)


def _sources(q, w) -> str:
    """Where such a thing might come from, as people tell it (any other thing that fits will do as well)."""
    texts = [q.hows[h].text for h in w.hows if not q.hows[h].text.startswith("Bind")][:2]
    if not texts:
        return ""
    said = " Word is that you could " + ", or ".join(marks.uncap(t) for t in texts) + "; anything like it will do."
    return re.sub(r"\ba ([aeiou])", r"an \1", said)


def _filler(world: World, species: list[Species], r) -> list[dict]:
    """Problems the planet offers on its own, when the quest graph runs short."""
    out = []

    def add(text, stat, alt, pos, purpose, clue):
        out.append({"text": text, "ways": [Way(text, stat), Way(_ALT_TEXT[alt], alt, harder=2)], "pos": pos,
                    "key": ("filler", text), "purpose": purpose, "clue": clue, "about": clue})

    for lm in world.landmarks.values():
        if lm.kind in ("village", "town"):
            add(f"Win a hearing in {lm.name}", "Presence", "Intellect", lm.pos, "so its people will stand with you",
                f"The elders of {lm.name} could open doors for you, if they hear you out.")
        elif lm.kind == "ruin":
            add(f"Search the halls of {lm.name}", "Perception", "Attention", lm.pos, "for what the old builders knew",
                f"The old halls of {lm.name} may hold something of use.")
        elif lm.kind == "stone":
            add(f"Read the stone {lm.name}", "Intellect", "Perception", lm.pos, "for the old words carved on it",
                f"The stone {lm.name} is carved with words nobody reads any more.")
    for river in world.rivers:
        mid = river.path[len(river.path) // 2]
        add(f"Cross the {river.name} where it runs wide", "Agility", "Vigor", mid, "to reach the far bank",
            f"The {river.name} runs wide across the land; the way goes on from the far bank.")
    from .cycle import place_fauna

    homes = {h.species: h.home for h in place_fauna(world, species)}
    for s in species[:6]:
        if s.id != "machine" and s.temperament != "aggressive" and s.id in homes:
            add(f"Track the {s.short()} herds to their grounds", "Perception", "Stealth", homes[s.id],
                "to learn the land they graze", f"The {s.short()} herds know the land better than anyone.")
    r.shuffle(out)
    return out


# What a failed attempt looks like, by the stat it tested (Carlo: "It failed" says nothing)
FAIL_TEXT = {
    "Vigor": "You throw your strength at it until your arms shake, and it does not give.",
    "Endurance": "You keep at it for hours, but your body gives out before the task does.",
    "Agility": "You slip at the wrong moment and have to start over, and then the light goes.",
    "Stealth": "Something hears you, and the chance is gone.",
    "Perception": "You look and look, and see nothing that helps.",
    "Hearing": "The noise of the place drowns out what you were listening for.",
    "Smell": "Everything smells of the same bitter green; by the end you cannot tell one thing from another.",
    "Instinct": "Your gut tells you nothing, or tells you wrong.",
    "Intellect": "You turn it over and over, and it does not come together.",
    "Memory": "What you need is on the tip of your tongue, and stays there.",
    "Tongues": "Your words come out wrong, and they stop listening.",
    "Craft": "It falls apart in your hands.",
    "Presence": "They hear you out, then turn away.",
    "Empathy": "You misread them, and they close up.",
    "Courage": "At the last moment your nerve goes.",
    "Calm": "You lose your temper, and the moment with it.",
    "Luck": "Luck is not with you today.",
    "Attention": "Your mind wanders at the wrong moment.",
}
EPIC_TEXT = {
    "Vigor": "Something tears in your back.", "Endurance": "You push past the last of your strength and collapse.",
    "Agility": "You fall, badly.", "Stealth": "It hears you, and it comes for you.",
    "Perception": "You never see what hits you.", "Hearing": "You never hear it coming.",
    "Smell": "One of them was poison. You vomit until you see stars.", "Instinct": "You walk straight into the danger.",
    "Intellect": "You get it badly wrong, and it goes off in your face.", "Memory": "You say the wrong word, and it is the worst one.",
    "Tongues": "Your words are an insult in their tongue. They answer with fists.", "Craft": "It breaks and lays your arm open.",
    "Presence": "They take you for a threat.", "Empathy": "You read them so wrong that they turn on you.",
    "Courage": "You freeze, and it is on you.", "Calm": "You lash out, and they lash back harder.",
    "Luck": "Everything that could go wrong does.", "Attention": "Your mind slips, and so does your footing.",
}


def _somewhere(world: World, anchor, r, prev=()) -> tuple[int, int]:
    """A place for a problem the quest left placeless, out on the land near where things are happening."""
    ring = [(x, y) for y in range(world.height) for x in range(world.width)
            if world.walkable(x, y) and 4 <= math.dist((x, y), anchor) <= 9 and (x, y) not in prev]
    return r.choice(ring) if ring else world.start


def generate(world: World, species: list[Species], event_seed: int, done: frozenset = frozenset()) -> Saga:
    q = questgen.generate(world, species, event_seed, done)
    r = rng.stream(event_seed, "saga")
    root = q.whats[q.root]
    what_of = {hid: w for w in q.whats.values() for hid in w.hows}
    parent = {b.what: h for h in q.hows.values() for b in h.buts if b.what}  # the HOW a WHAT serves
    place = getattr(q.problem, "place", "") or ""  # the goal's place: what "it" means in its ways

    def purpose_of(w) -> str:
        """What a problem is for: the first step up the graph that is not just getting a material."""
        seen = set()
        while w.id in parent and w.id not in seen:
            seen.add(w.id)
            up = parent[w.id]
            if what_of[up.id].key[0] != "have":
                text = up.text
                if what_of[up.id].id == q.root and place:
                    text = re.sub(r"\bit\b", place, text, count=1)
                elif up.act.target and re.match(r"\w+ it\b", text):  # "Hunt it down": say what "it" is
                    text = re.sub(r"\bit\b", up.act.target, text, count=1)
                return f"to {marks.uncap(text)}"
            w = what_of[up.id]
        return f"to {marks.uncap(root.text)}"

    def low(text: str) -> str:
        return marks.uncap(text)

    def chain_of(w) -> str:
        """Carlo: say why a step matters, all the way up to the goal. "Why: dig a new well upstream, to clean the poisoned
        well of Naaduereb (the violet web-tree edges ... seeped into its water); that wins the trust of the Sheyyay; ..."."""
        links, seen = [], set()
        while w.id in parent and w.id not in seen:
            seen.add(w.id)
            up = parent[w.id]
            w = what_of[up.id]
            if w.key[0] == "have":
                continue
            how = up.text
            if w.id == q.root and place:
                how = re.sub(r"\bit\b", place, how, count=1)
            elif up.act.target and re.match(r"\w+ it\b", how):
                how = re.sub(r"\bit\b", up.act.target, how, count=1)
            cause = f" ({low(w.why.rstrip('.'))})" if w.key[0] in ("well", "fever", "beast", "cold", "famine", "bell", "bridge",
                                                                   "flooded", "dark") and w.why else ""
            links.append((low(how), f"{low(w.text)}{cause}"))
        if not links:
            return ""
        out = f" Why: that would let you {links[0][1]}"
        for how, what in links[1:]:
            out += f"; then you could {how}, to {what}"
        return out + "."

    def ways_of(w) -> list[Way]:
        out, seen = [], set()
        for hid in w.hows:
            h = q.hows[hid]
            if h.text not in seen:
                seen.add(h.text)
                reasons = [_first(b.text) for b in h.buts if b.what and q.whats[b.what].key[0] == "have"]
                out.append(Way(h.text, h.stat, [q.whats[b.what].key for b in h.buts if b.what and not b.circular], reasons=reasons))
        return out

    def pos_of(w):
        return next((q.hows[h].act.pos for h in w.hows if q.hows[h].act.pos), None)

    def for_material(w) -> bool:
        """Only there to get a material (a beast's lair for its hide): the material is the step, not this."""
        seen = set()
        while w.id in parent and w.id not in seen:
            seen.add(w.id)
            w = what_of[parent[w.id].id]
            if w.key[0] == "have":
                return True
        return False

    problems: dict[str, list[dict]] = {"small": [], "big": [], "critical": []}
    for w in sorted(q.whats.values(), key=lambda w: (-w.depth, w.id)):
        if w.id == q.root or for_material(w):
            continue
        purpose = purpose_of(w)
        if w.key[0] == "have":
            text = need_text(w.key)
            up = parent.get(w.id)
            reason = next((_first(b.text) for b in (up.buts if up else []) if b.what == w.id), "")
            beasts = [q.hows[h].act.ref for h in w.hows if q.hows[h].act.verb == "defeat" and q.hows[h].act.ref]
            problems["small"].append({"text": text, "ways": [Way(text, "Craft", [w.key])], "pos": None, "key": w.key,
                                      "purpose": purpose, "clue": f"{text}, {purpose}.{' ' + reason if reason else ''}{chain_of(w)}{_sources(q, w)}",
                                      "about": f"{marks.cap(purpose)}.{' ' + reason if reason else ''}{chain_of(w)}{_sources(q, w)}",
                                      "beasts": beasts})
            continue
        ways = ways_of(w)
        problems[KIND_TIER.get(w.key[0], "big")].append(
            {"text": w.text, "ways": ways, "pos": pos_of(w), "key": w.key, "purpose": purpose,
             "clue": f"{w.text}, {purpose}.{chain_of(w)}", "about": f"{marks.cap(purpose)}.{chain_of(w)}"})  # what it takes is seen on the spot (cycle.challenge)
    filler = _filler(world, species, r)
    backup = {"small": ["big", "critical"], "big": ["small", "critical"], "critical": ["big", "small"]}
    nodes: dict[int, Node] = {}
    levels: list[list[int]] = []
    anchor = world.start
    for lv in range(CYCLES * 3):
        prev = [nodes[i].pos for i in levels[-1] if nodes[i].pos] if levels else [world.start]
        if levels and prev:
            anchor = (sum(p[0] for p in prev) / len(prev), sum(p[1] for p in prev) / len(prev))
        tier = TIERS[lv % 3]
        if lv == CYCLES * 3 - 1:
            ways = ways_of(root)
            entries = [{"text": root.text, "ways": ways, "pos": pos_of(root), "key": root.key, "purpose": "",
                        "clue": f"{root.text}: {root.why}", "about": marks.cap(root.why)}]
        else:
            entries = []
            for _ in range(WIDTH[tier]):
                if not filler:
                    filler = _filler(world, species, r)
                src = next((p for p in [problems[tier], *(problems[b] for b in backup[tier]), filler] if p), None)
                if src is None:
                    break

                def score(i, src=src, prev=prev, anchor=anchor):
                    # lean toward what lies near the last steps, never on their very spot
                    pos = src[i]["pos"]
                    same = pos is not None and any(math.dist(pos, p) <= 1.5 for p in prev)
                    return (math.dist(pos, anchor) if pos else 4.0) + 0.01 * i + (100 if same else 0)

                near = sorted(range(len(src)), key=score)
                entries.append(src.pop(r.choice(near[:3])))
        ids = []
        for e in entries:
            first = e["ways"][0]
            have = e["key"][0] == "have"  # solved by what you carry, wherever you are
            anyway = [] if have else [Way(f"Try it anyway: {marks.uncap(first.text)}", first.stat, harder=ANYWAY)]
            nid = len(nodes) + 1
            node = Node(nid, lv, e["text"], None if have else e["pos"] or _somewhere(world, anchor, r, prev), e["ways"] + anyway,
                        e["key"], e["purpose"], e["clue"], about=e.get("about", ""), beasts=e.get("beasts", []))
            if node.tier == "critical":
                tw = r.choice(TWISTS)
                node.twist, node.twist_text, node.malus = tw[0], tw[1], dict(tw[2])
            nodes[nid] = node
            ids.append(nid)
        levels.append(ids)
    for lv in range(len(levels) - 1):
        nxt = levels[lv + 1]
        for nid in levels[lv]:
            here = nodes[nid].pos
            order = sorted(nxt, key=lambda c: (math.dist(here, nodes[c].pos) if here and nodes[c].pos else 30, c))
            nodes[nid].children = order[:2] if len(order) > 1 else order
        for c in nxt:
            if not any(c in nodes[p].children for p in levels[lv]):
                nodes[r.choice(levels[lv])].children.append(c)
    return Saga(root.text, root.why, nodes, levels[0], levels[-1][0], q.problem)


# --- playing it ---------------------------------------------------------------------
class SagaPlay:
    """The saga in a run. The save keeps where you stand, the ways closed and the steps cleared."""

    def __init__(self, world: World, species: list[Species], state) -> None:
        self.world = world
        self.state = state
        self.saga = generate(world, species, state.event_seed, frozenset(state.planet_done))
        for moved in state.saga_moved:  # problems that moved after a failed try: "you could try again there"
            nid, x, y = (int(v) for v in moved.split(":"))
            if nid in self.saga.nodes:
                self.saga.nodes[nid].pos = (x, y)

    @property
    def at(self) -> int | None:
        return self.state.saga_at or None

    def way_closed(self, node: Node, i: int) -> bool:
        """Failed, or waiting on a problem that can no longer be solved."""
        if f"{node.id}:{i}" in self.state.saga_closed_ways:
            return True
        cleared = self.cleared_keys()
        dead = {n.key for n in self.saga.nodes.values() if n.id != node.id and n.key not in cleared
                and (n.id in self.state.saga_closed or all(f"{n.id}:{j}" in self.state.saga_closed_ways for j in range(len(n.ways)))
                     or (self.at is not None and n.level <= self.saga.nodes[self.at].level))}
        return any(k in dead for k in node.ways[i].needs if k[0] != "have")

    def closed(self, node: Node) -> bool:
        return node.id in self.state.saga_closed or all(self.way_closed(node, i) for i in range(len(node.ways)))

    def open_next(self) -> list[Node]:
        ids = self.saga.first if self.at is None else self.saga.nodes[self.at].children
        return [self.saga.nodes[i] for i in ids if not self.closed(self.saga.nodes[i])]

    def won(self) -> bool:
        return self.at == self.saga.goal

    def lost(self) -> bool:
        return not self.won() and not self.open_next()

    def check_pack(self, scene) -> list[str]:
        """A material step is done the moment you carry something that fits, however you came by it;
        and anything you carry that some way ahead could use is pointed out once (Carlo)."""
        from .questplay import Play

        st = scene.state
        lines: list[str] = []
        for _ in range(3):  # one step done can open another you already hold the answer to
            done = False
            for n in self.open_next():
                if n.key[0] != "have":
                    continue
                mats = Play.covers(st.inventory, n.key[1:])
                if mats:
                    names = " and the ".join(m["name"] for m in mats)
                    lines.append(f"The {names} in your pack will do {n.purpose or 'what you need'}."
                                 f" (step {n.level + 1} of {CYCLES * 3} done)")
                    st.saga_at = n.id
                    st.saga_cleared.append(n.id)
                    done = True
                    break
            if not done:
                break
        for n in self.open_next():
            for w in n.ways:
                for key in w.needs:
                    if key[0] != "have" or n.key[0] == "have":
                        continue
                    mats = Play.covers(st.inventory, key[1:])
                    tag = marks.plain(f"useful:{n.id}:{w.text}")
                    if mats and tag not in st.claimed:
                        st.claimed.append(tag)
                        names = " and the ".join(m["name"] for m in mats)
                        lines.append(f"The {names} you carry could help: {marks.uncap(w.text)}.")
        return lines

    def use_of(self, item: dict) -> str:
        """What a material could do for your quest, in words ("to dig a new well upstream"), or ""."""
        from .questplay import Play

        for n in self.open_next():
            for w in n.ways:
                for key in w.needs:
                    if key[0] == "have" and Play.covers([item], key[1:]) and not Play.covers(self.state.inventory, key[1:]):
                        return n.purpose if n.key[0] == "have" else f"to {marks.uncap(w.text)}"
        return ""

    def wanted(self) -> dict[str, Node]:
        """Beasts whose bodies would answer a material step ahead: species id -> the step."""
        return {b: n for n in self.open_next() if n.key[0] == "have" for b in n.beasts}

    def here(self, pos) -> list[Node]:
        near = [n for n in self.open_next() if n.key[0] != "have" and (n.pos is None or math.dist(n.pos, pos) <= 1.5)]
        return sorted(near, key=lambda n: (math.dist(n.pos, pos) if n.pos else 0, n.id))

    def cleared_keys(self) -> set:
        return {self.saga.nodes[i].key for i in self.state.saga_cleared}

    def ready(self, node: Node, way: Way, scene) -> tuple[bool, int, str]:
        """Can you try this way now? With what bonus, and what helps."""
        from . import items
        from .questplay import Play

        b, why = 0, []
        placed = {n.key for n in self.saga.nodes.values()}
        for key in way.needs:
            if key[0] == "have":
                mats = Play.covers(scene.state.inventory, key[1:])
                if mats is None:
                    return False, 0, ""
                b += 2
                why.append("with the " + " and the ".join(m["name"] for m in mats))
            elif key[0] in ("trust", "know"):
                tongue = str(key[1]).startswith("tongue:")
                people = key[1] if key[0] == "trust" else int(str(key[1]).split(":")[1]) if tongue else None
                if key in self.cleared_keys() or (people is not None and scene.knows_people(people)):
                    b += 2
                    why.append("they know you" if key[0] == "trust" else "you know their tongue")
                elif key in placed:
                    return False, 0, ""
            elif key in placed and key not in self.cleared_keys():
                return False, 0, ""  # another problem must be solved first
        if node.twist != "bare":
            if way.stat == "Vigor" and items.bonus(scene.state.inventory, "blade"):
                b += 2
                why.append("a blade")
            if way.stat == "Agility" and items.bonus(scene.state.inventory, "rope"):
                b += 2
                why.append("a rope")
        return True, b - way.harder + 2 * node.malus.get(way.stat, 0), ", ".join(dict.fromkeys(why))

    def intro(self) -> list[str]:
        pr = self.saga.problem
        news = ["Since the last landing here:"] + [f"  {n}" for n in self.state.planet_news[-3:]] if self.state.planet_news else []
        stake = [pr.stake] if pr is not None and pr.stake else []
        return news + [self.saga.why] + stake + [f"New goal: {self.saga.goal_text}.",
                f"The way there is long: {CYCLES * 3} steps, in {CYCLES} stages of three, each stage ending in a hard test.",
                "What you know so far:"] + [f"  {n.clue}" for n in self.open_next()] if not _hud() else \
            news + [self.saga.why] + stake + [f"New goal: {self.saga.goal_text}.", "Your journal holds what you know of the way (J)."]

    def progress(self) -> str:
        done = len(self.state.saga_cleared)
        marks = "".join("#" if i < done else "." for i in range(CYCLES * 3))
        return "|".join(marks[i:i + 3] for i in range(0, len(marks), 3))

    def aim(self, scene) -> list[str]:
        """The goal, how far along you are, and what you know of the way on (never what to do about it)."""
        nxt = self.open_next()
        if not nxt:
            return []
        lv = nxt[0].level
        out = [f"GOAL: {self.saga.goal_text}. Step {lv + 1} of {CYCLES * 3} [{self.progress()}]", "What you know:"]
        for n in nxt:
            where = scene.where_text(n.pos) if n.pos else ""
            out.append(f"  {n.clue}" + ("" if n.key[0] == "have" else f" ({where})"))
        return out

    def goals(self, pos) -> list[str]:
        nxt = self.open_next()
        if not nxt:
            return []
        lv = nxt[0].level
        return [f"Stage {lv // 3 + 1} of {CYCLES}, step {lv + 1} of {CYCLES * 3}. What you know:"] + [n.clue for n in nxt]

    def resolve(self, nid: int, way: int, d: int, scene) -> list[str]:
        """The outcome of trying a way (degree 0 epic failure .. 4 epic success)."""
        node = self.saga.nodes[nid]
        st = scene.state
        lines: list[str] = []
        if d >= 2:
            st.saga_at = nid
            st.saga_cleared.append(nid)
            lines.append("You get through, but with nothing to show for it." if d == 2
                         else "It is done." if d == 3 else "It is done, and done well.")
            if d >= 3:
                source = {"small": scene.find_source(), "big": "ruin" if node.cycle >= 4 else "village", "critical": "ruin"}[node.tier]
                scene.queue_find(source, f"saga:{nid}", "What you won along the way.", (d - 3) + (node.tier != "small"))
            if node.tier == "critical":
                st.pending_rewards.append([REWARD[node.cycle], f"saga-card:{nid}"])
            nxt = self.open_next()
            if nxt and nid != self.saga.goal:
                from . import game as game_mod

                told = scene.tell_steps()  # who you helped tell you which way the next steps lie (not where)
                if game_mod.UI["hud"]:  # the clues go to the journal (Quest); the text only says there is news
                    st.quest_notes.append(f"Step {node.level + 1} done: {node.text}.")
                    st.quest_notes += told
                    lines.append("Your journal has news of the way on (J).")
                else:
                    lines.append("Now you know:")
                    lines += [f"  {n.clue}" for n in nxt] + [f"  {t}" for t in told]
        else:
            w = node.ways[way]
            tried = marks.uncap(w.text)
            tried = tried.removeprefix("try it anyway: ")
            if d == 1:
                # a failure is a setback, not the end: nothing more to learn here, but the problem can be met elsewhere
                lines.append(f"You try to {tried}. {FAIL_TEXT.get(w.stat, 'It does not work.')}")
                there = self._move(node, scene)
                lines.append(f"Nothing more will come of it here. You could try again at {there}." if there
                             else "Nothing more will come of it here today.")
                return lines
            st.saga_closed_ways.append(f"{nid}:{way}")
            left = [i for i in range(len(node.ways)) if not self.way_closed(node, i)]
            lines.append(f"You try to {tried}. {EPIC_TEXT.get(w.stat, 'It goes badly wrong.')}")
            lines.append("You will not try that again. " + ("You will have to find another way to "
                         f"{marks.uncap(node.text)}." if left else "There is no other way to "
                         f"{marks.uncap(node.text)} left to you."))
            if d == 0:
                from .cycle import epic

                n = epic(scene, heavy=node.tier == "critical" and node.cycle >= 2)  # the first stage's test only bruises
                lines.append(f"You come out of it badly hurt. (-{n} health)")
                st.hp -= n
                if st.hp <= 0:
                    st.hp, st.over = 0, True
                    lines.append("It is too much. You fall and do not get up.")
                    st.journal.append(f"Died trying to {marks.uncap(node.text)}.")
        return lines

    def _move(self, node: Node, scene) -> str:
        """After a failure the problem can be met again somewhere else nearby: other trees, another herd, another door."""
        st = scene.state
        r = rng.stream(st.event_seed, "saga-move", str(node.id), str(st.turn))
        w = self.world
        if node.pos is None or node.pos in w.landmarks or node.key[0] == "trust" or node.level == CYCLES * 3 - 1:
            return ""  # towns, ruins, peoples and the goal stay where they are: come back another day
        near = [(x, y) for y in range(w.height) for x in range(w.width)
                if w.walkable(x, y) and 3 <= math.dist((x, y), scene.pos) <= 8 and (x, y) != node.pos]
        river = node.key[1] if node.key[0] == "cross" else w.river_at[node.pos].name if node.pos in w.river_at else None
        if river is not None:  # a crossing: further along the same river
            same = [p for p in near if p in w.river_at and w.river_at[p].name == river]
        else:  # the same kind of land: other trees, other herds
            same = [p for p in near if w.biome_at(*p) == w.biome_at(*node.pos) and p not in w.river_at]
        if not same:
            return ""
        pos = r.choice(same)
        node.pos = pos
        st.saga_moved = [m for m in st.saga_moved if not m.startswith(f"{node.id}:")] + [f"{node.id}:{pos[0]}:{pos[1]}"]
        d = self.world.bearing(scene.pos, pos)
        where = f"a spot further along the {river}" if river is not None else scene.place_label(pos)
        return f"{where}, to the {d}" if d else where

    def can_try(self, node: Node, scene) -> bool:
        if node.twist == "night":
            from . import clock

            return clock.moment(scene.state.turn).period in ("night", "dusk")
        return True
