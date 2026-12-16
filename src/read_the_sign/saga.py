"""The run's quest as 21 events (feature flag "saga"): 7 cycles of small, big and critical, like Balatro's blinds.

The graph is directional: 21 levels in a row, two or three nodes on each, edges only forward; some
nodes are reached from more than one parent (the crossings). You stand on a node and see its
children, the next events you can take on. Each is a check (stat + what you carry, know or have
done, d20 + 2*stat + bonus against the node's difficulty, five degrees):
- success or better: you move onto it; it opens a find (rarer for a big event, rarer still for an
  epic success) and a critical event also gives a card;
- neutral: you get through, empty-handed;
- failure: that way is closed for good (an epic failure also hurts).
If no child of where you stand is left open, the run is lost. The last critical event is the goal.

What the events are comes from the questgen graph of the planet (its WHAT/HOW/BUT), laid out from
the needs furthest from the goal to the goal itself; when it runs short, the planet's towns, stones,
ruins, rivers and herds fill in. Difficulty rises a little every cycle. A critical event carries a
twist, like a boss blind.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from . import questgen, rng
from .fauna import Species
from .world import World

CYCLES = 7
TIERS = ["small", "big", "critical"]
WIDTH = {"small": 3, "big": 2, "critical": 2}
BASE_DC = {"small": 12, "big": 15, "critical": 17}
REWARD = {1: "village", 2: "village", 3: "ruin", 4: "ruin", 5: "ruin", 6: "large_creature", 7: "large_creature"}
TWISTS = [
    ("night", "It can only be done after dark.", {}),
    ("proud", "They will not be bought: Presence -2.", {"Presence": -2}),
    ("bare", "No tool helps you here.", {}),
    ("watched", "Every eye is on you: Stealth -2.", {"Stealth": -2}),
    ("thin", "The air is thin and the way is steep: Vigor -2.", {"Vigor": -2}),
    ("riddle", "Nothing is what it seems: Perception -2.", {"Perception": -2}),
]


@dataclass
class Node:
    id: int
    level: int
    text: str
    stat: str
    pos: tuple[int, int] | None
    needs: list[tuple] = field(default_factory=list)  # questgen keys that help: ("have", ...), ("trust", p), ...
    twist: str = ""
    twist_text: str = ""
    malus: dict[str, int] = field(default_factory=dict)
    children: list[int] = field(default_factory=list)
    purpose: str = ""  # what it serves: the step it helps, in the quest's own words
    mat: dict | None = None  # what you carry away from it, for a later step

    @property
    def cycle(self) -> int:
        return self.level // 3 + 1

    @property
    def tier(self) -> str:
        return TIERS[self.level % 3]

    @property
    def dc(self) -> int:
        return BASE_DC[self.tier] + (self.cycle - 1) * 2 // 3


@dataclass
class Saga:
    goal_text: str
    why: str
    nodes: dict[int, Node]
    first: list[int]  # the nodes open at landing (level 0)
    goal: int

    def level(self, n: int) -> list[Node]:
        return [x for x in self.nodes.values() if x.level == n]


def _filler(world: World, species: list[Species], r) -> list[tuple[str, str, tuple[int, int] | None, list]]:
    """Events the planet offers on its own, when the quest graph runs short."""
    out = []
    for lm in world.landmarks.values():
        if lm.kind in ("village", "town"):
            out.append((f"Win a hearing in {lm.name}", "Presence", lm.pos, [], "so its people will stand with you"))
            out.append((f"Trade at the market of {lm.name}", "Intellect", lm.pos, [], "for what the road ahead will ask"))
        elif lm.kind == "ruin":
            out.append((f"Search the halls of {lm.name}", "Perception", lm.pos, [], "for what the old builders knew"))
        elif lm.kind == "stone":
            out.append((f"Read the stone {lm.name}", "Intellect", lm.pos, [], "for the old words carved on it"))
    for river in world.rivers:
        mid = river.path[len(river.path) // 2]
        out.append((f"Cross the {river.name} where it runs wide", "Agility", mid, [], "to reach the far bank"))
    from .cycle import place_fauna

    homes = {h.species: h.home for h in place_fauna(world, species)}
    for s in species[:6]:
        if s.id != "machine" and s.temperament != "aggressive" and s.id in homes:
            out.append((f"Track the {s.short()} herds to their grounds", "Perception", homes[s.id], [], "to learn the land they graze"))
    r.shuffle(out)
    return out


def _somewhere(world: World, anchor, needs, r, prev=()) -> tuple[int, int]:
    """A place for an event the quest left placeless: making things in a town, the rest out on the land."""
    towns = [lm.pos for lm in world.landmarks.values() if lm.kind in ("village", "town") and lm.pos not in prev]
    if towns and any(k and k[0] == "have" for k in needs):
        return min(towns, key=lambda t: (math.dist(t, anchor), t))
    ring = [(x, y) for y in range(world.height) for x in range(world.width)
            if world.walkable(x, y) and 4 <= math.dist((x, y), anchor) <= 9]
    return r.choice(ring) if ring else world.start


def generate(world: World, species: list[Species], event_seed: int) -> Saga:
    q = questgen.generate(world, species, event_seed)
    r = rng.stream(event_seed, "saga")
    what_of = {hid: w for w in q.whats.values() for hid in w.hows}
    root = q.whats[q.root]
    # every HOW once (by its text and place), deepest first: the goal's own HOWs come last
    seen: set = set()
    hows = []
    for h in sorted(q.hows.values(), key=lambda h: (-what_of[h.id].depth, h.id)):
        if (h.text, h.act.pos) in seen or what_of[h.id].id == q.root:
            continue
        seen.add((h.text, h.act.pos))
        hows.append(h)
    goal_hows = [q.hows[h] for h in root.hows]
    final = max(goal_hows, key=lambda h: len(h.buts))

    parent = {b.what: h for h in q.hows.values() for b in h.buts if b.what}  # the step a WHAT serves

    def entry(h):
        up = parent.get(what_of[h.id].id)
        purpose = f"to {up.text[0].lower()}{up.text[1:]}" if up is not None else f"to {root.text[0].lower()}{root.text[1:]}"
        m = q.materials.get(h.act.ref)
        mat = {"id": "material", "mat": m.id, "name": m.name, "props": dict(m.props), "rarity": "uncommon", "uses": 1} if m else None
        return (h.text, h.stat, h.act.pos, [q.whats[b.what].key for b in h.buts if not b.circular and b.what], purpose, mat)

    # critical events: the strong steps (the goal's other ways, trust, lairs, beasts, crossings, the planet's problems)
    major = [entry(h) for h in goal_hows if h is not final]
    minor = []
    for h in hows:
        kind = what_of[h.id].key[0]
        (minor if kind in ("have", "know", "journey") else major).append(entry(h))
    filler = _filler(world, species, r)
    pools = {"small": minor, "big": filler, "critical": major}
    backup = {"small": [filler, major], "big": [minor, major], "critical": [filler, minor]}
    nodes: dict[int, Node] = {}
    levels: list[list[int]] = []
    anchor = world.start
    for lv in range(CYCLES * 3):
        if levels:
            placed = [nodes[i].pos for i in levels[-1] if nodes[i].pos]
            if placed:
                anchor = (sum(p[0] for p in placed) / len(placed), sum(p[1] for p in placed) / len(placed))
        ids = []
        tier = TIERS[lv % 3]
        if lv == CYCLES * 3 - 1:
            entries = [(root.text,) + entry(final)[1:4] + ("", None)]
        else:
            entries = []
            for _ in range(WIDTH[tier]):
                src = next((p for p in [pools[tier], *backup[tier]] if p), None)
                if src is not None:
                    # the saga moves across the map: take what lies nearest to where the last events were
                    # lean toward what lies near the last events, without forcing it: one of the three nearest
                    # and never on the spot of the last events: every event is a place to go to
                    prev = [nodes[i].pos for i in levels[-1] if nodes[i].pos] if levels else [world.start]

                    def far_from(i, src=src, prev=prev, anchor=anchor):
                        pos = src[i][2]
                        same = pos is not None and any(math.dist(pos, q) <= 1.5 for q in prev)
                        return (math.dist(pos, anchor) if pos else 4.0) + 0.01 * i + (100 if same else 0)

                    near = sorted(range(len(src)), key=far_from)
                    entries.append(src.pop(r.choice(near[:3])))
        for text, stat, pos, needs, *more in entries:
            purpose, mat = (more[0] if more else ""), (more[1] if len(more) > 1 else None)
            if pos is None:
                pos = _somewhere(world, anchor, needs, r, [nodes[i].pos for i in levels[-1]] if levels else [])  # every event happens at a place you walk to
            nid = len(nodes) + 1
            node = Node(nid, lv, text, stat, pos, [k for k in needs if k], purpose=purpose, mat=mat)
            if node.tier == "critical":
                tw = r.choice(TWISTS)
                node.twist, node.twist_text, node.malus = tw[0], tw[1], dict(tw[2])
            nodes[nid] = node
            ids.append(nid)
        levels.append(ids)
    # edges: each node leads to two of the next level, the nearest ones; every node has a parent
    for lv in range(len(levels) - 1):
        nxt = levels[lv + 1]
        for nid in levels[lv]:
            here = nodes[nid].pos
            order = sorted(nxt, key=lambda c: (math.dist(here, nodes[c].pos) if here and nodes[c].pos else 30, c))
            nodes[nid].children = order[:2] if len(order) > 1 else order
        for c in nxt:
            if not any(c in nodes[p].children for p in levels[lv]):
                nodes[r.choice(levels[lv])].children.append(c)
    return Saga(root.text, root.why, nodes, levels[0], levels[-1][0])


# --- playing it ---------------------------------------------------------------------
class SagaPlay:
    """The saga in a run. The save keeps where you stand, what is closed and what you cleared."""

    def __init__(self, world: World, species: list[Species], state) -> None:
        self.world = world
        self.state = state
        self.saga = generate(world, species, state.event_seed)

    @property
    def at(self) -> int | None:
        return self.state.saga_at or None

    def open_next(self) -> list[Node]:
        ids = self.saga.first if self.at is None else self.saga.nodes[self.at].children
        return [self.saga.nodes[i] for i in ids if i not in self.state.saga_closed]

    def won(self) -> bool:
        return self.at == self.saga.goal

    def lost(self) -> bool:
        return not self.won() and not self.open_next()

    def here(self, pos) -> list[Node]:
        near = [n for n in self.open_next() if n.pos is None or math.dist(n.pos, pos) <= 1.5]
        return sorted(near, key=lambda n: (math.dist(n.pos, pos) if n.pos else 0, n.id))  # the one right here first

    def bonus(self, node: Node, scene) -> tuple[int, str]:
        """What helps: materials that answer the node's needs, people you know, a fitting tool."""
        from . import items
        from .questplay import Play

        b, why = 0, []
        for key in node.needs:
            if key[0] == "have" and Play.covers(scene.state.inventory, key[1:]):
                b += 4
                why.append("you have what it takes")
            elif key[0] == "trust" and scene.knows_people(key[1]):
                b += 3
                why.append("they know you")
            elif key[0] == "know" and str(key[1]).startswith("tongue:") and scene.knows_people(int(str(key[1]).split(":")[1])):
                b += 3
                why.append("you know their tongue")
        if node.twist != "bare":
            if node.stat == "Vigor" and items.bonus(scene.state.inventory, "blade"):
                b += 2
                why.append("a blade")
            if node.stat == "Agility" and items.bonus(scene.state.inventory, "rope"):
                b += 2
                why.append("a rope")
        return b, ", ".join(dict.fromkeys(why))

    def stat_for(self, node: Node, stats: dict[str, int]) -> int:
        return stats[node.stat] + node.malus.get(node.stat, 0)

    def label(self, node: Node) -> str:
        return {"small": "", "big": "Big event: ", "critical": "CRITICAL: "}[node.tier] + node.text

    def intro(self) -> list[str]:
        return [self.saga.why, f"New goal: {self.saga.goal_text}.",
                f"The way there is long: {CYCLES * 3} steps, in {CYCLES} stages of three, each stage ending in a hard test."]

    def progress(self) -> str:
        """Where you are on the way: one mark a step, a bar between stages."""
        done = len(self.state.saga_cleared)
        marks = "".join("#" if i < done else "." for i in range(CYCLES * 3))
        return "|".join(marks[i:i + 3] for i in range(0, len(marks), 3))

    def aim(self, scene) -> list[str]:
        """What you are doing and why: the goal, how far along you are, your leads."""
        nxt = self.open_next()
        if not nxt:
            return []
        lv = nxt[0].level
        out = [f"GOAL: {self.saga.goal_text}. Step {lv + 1} of {CYCLES * 3} [{self.progress()}]"]
        for n in nxt:
            where = scene.place_label(n.pos) if n.pos else "anywhere"
            d = scene.world.direction_to(scene.pos, n.pos) if n.pos else ""
            where += f", to the {d}" if d else ", here"
            hard = f" A hard test: {n.twist_text[0].lower()}{n.twist_text[1:]}" if n.twist else (" A hard test." if n.tier == "critical" else "")
            why = f" {n.purpose}" if n.purpose and n.level < CYCLES * 3 - 1 else ""
            out.append(f"  Lead: {n.text[0].lower()}{n.text[1:]}{why} ({where}).{hard}")
        return out

    def goals(self, pos) -> list[str]:
        nxt = self.open_next()
        if not nxt:
            return []
        lv = nxt[0].level
        out = [f"Cycle {lv // 3 + 1} of {CYCLES}, {TIERS[lv % 3]} event {lv + 1} of {CYCLES * 3}. Your ways on:"]
        for n in nxt:
            where = ""
            if n.pos is not None and math.dist(n.pos, pos) > 1.5:
                where = f", {round(math.dist(n.pos, pos))} leagues {self.world.direction_to(pos, n.pos)}"
            twist = f" ({n.twist_text})" if n.twist else ""
            out.append(f"{self.label(n)} [{n.stat}{where}]{twist}")
        return out

    def attempt(self, nid: int, scene, r) -> list[str]:
        from . import cycle

        node = self.saga.nodes[nid]
        bonus, _why = self.bonus(node, scene)
        roll = r.randint(1, 20)
        d = cycle.degree(roll + 2 * self.stat_for(node, scene.character.stats) + bonus - node.dc)
        return [f"{self.label(node)} ({node.stat} roll {roll}: {cycle.DEGREES[d]})"] + self.resolve(nid, d, scene)

    def resolve(self, nid: int, d: int, scene) -> list[str]:
        """The outcome of an event, from its degree (0 epic failure .. 4 epic success)."""
        node = self.saga.nodes[nid]
        st = scene.state
        lines: list[str] = []
        if d >= 2:
            st.saga_at = nid
            st.saga_cleared.append(nid)
            if node.mat is not None:
                from . import pack

                if pack.add_item(st, scene.write, dict(node.mat)):
                    lines.append(f"You pack the {node.mat['name']}" + (f": you will need it {node.purpose}." if node.purpose else "."))
            if d == 2:
                lines.append("You get through, but with nothing to show for it.")
            else:
                lines.append("It is done." if d == 3 else "It is done, and done well.")
                source = {"small": scene.find_source(), "big": "ruin" if node.cycle >= 4 else "village", "critical": "ruin"}[node.tier]
                scene.queue_find(source, f"saga:{nid}", "What you won along the way.", (d - 3) + (node.tier != "small"))
                if node.tier == "critical":
                    st.pending_rewards.append([REWARD[node.cycle], f"saga-card:{nid}"])
        else:
            st.saga_closed.append(nid)
            lines.append("It fails. This way is closed for good." if d == 1 else "It goes badly wrong. This way is closed, and you pay for it.")
            if d == 0:
                st.hp -= 2 + node.cycle // 2
                if st.hp <= 0:
                    st.hp, st.over = 0, True
                    st.journal.append(f"Died trying to {node.text[0].lower()}{node.text[1:]}.")
        return lines

    def can_try(self, node: Node, scene) -> bool:
        if node.twist == "night":
            from . import clock

            return clock.moment(scene.state.turn).period in ("night", "dusk")
        return True
