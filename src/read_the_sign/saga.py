"""The run's quest as the tree it really is (Carlo, 2026-12-18: "no thread, I do not know why I go there, what to expect,
how it helps"). The goal is a problem the planet produced (questgen); it has ways to solve it, and each way may need
things first: a material (something sticky and tough-fibred), a people's trust, a beast's lair found, a river crossed.
Those are the steps, each with its own ways. Nothing is there to fill a count.

- A way can be tried once all it needs is done, where the step is ("Try it anyway" skips the needs, harder).
- A failed way is closed for good (an epic failure hurts too). A step with every way closed is lost, and so is every
  way that needed it. When the goal has no way left, the run is lost.
- Every try says what is at stake: *critical* if failing it leaves no way to the goal, else what is left.
- How hard a way is (easy, fair, hard, very hard) comes from the problem, and your odds from your stats.
- A material step is done the moment you carry something that fits, however you came by it.

The tree is pruned so it stays readable: two ways a step at most, three steps deep, the same need met once.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field

from . import marks, questgen, rng
from .fauna import Species
from .world import World

DEPTH = 3  # how deep the tree of steps goes below the goal
WAYS = 2  # ways a step keeps at most (and "Try it anyway")
ANYWAY = 4  # how much harder the "try it anyway" way is
GOAL_HARDER = 2
REWARD = {1: "ruin", 2: "village", 3: "village"}  # the card a step solved at this depth earns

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




@dataclass
class Way:
    text: str
    stat: str
    needs: list[int] = field(default_factory=list)  # the steps it needs done first
    dc: int = 16
    reasons: list[str] = field(default_factory=list)  # why it needs them, as you would hear it
    anyway: bool = False


@dataclass
class Node:
    id: int
    key: tuple
    text: str
    about: str  # what it is, one or two sentences
    pos: tuple[int, int] | None
    depth: int  # 0: the goal
    ways: list[Way] = field(default_factory=list)
    serves: list[tuple[int, int]] = field(default_factory=list)  # (node, way) it is needed by
    purpose: str = ""  # what it is for, in a few words: "to catch it in a net"
    sources: str = ""  # a material step: where such a thing might come from
    beasts: list[str] = field(default_factory=list)  # a material step: species whose bodies would do

    @property
    def tier(self) -> str:  # how heavy an epic failure is
        return "critical" if self.depth <= 1 else "small"

    @property
    def material(self) -> bool:
        return self.key[0] == "have"


@dataclass
class Saga:
    goal_text: str
    why: str
    nodes: dict[int, Node]
    goal: int
    problem: object = None  # questgen.Problem: the stake, the ending, the title


def difficulty(dc: int) -> str:
    return "easy" if dc <= 15 else "fair" if dc <= 17 else "hard" if dc <= 19 else "very hard"


def _dc(how_dc: int) -> int:
    return 11 + 2 * how_dc


def _somewhere(world: World, anchor, r, prev=()) -> tuple[int, int]:
    """A place for a step the quest left placeless, out on the land near where things are happening."""
    ring = [(x, y) for y in range(world.height) for x in range(world.width)
            if world.walkable(x, y) and 4 <= math.dist((x, y), anchor) <= 9 and (x, y) not in prev]
    return r.choice(ring) if ring else world.start


def generate(world: World, species: list[Species], event_seed: int, done: frozenset = frozenset()) -> Saga:
    q = questgen.generate(world, species, event_seed, done)
    r = rng.stream(event_seed, "saga")
    place = getattr(q.problem, "place", "") or ""
    nodes: dict[int, Node] = {}
    by_key: dict[tuple, int] = {}
    homes: dict[str, tuple[int, int]] = {}
    from .cycle import place_fauna

    for h in place_fauna(world, species):
        homes.setdefault(h.species, h.home)

    def it(text: str, target: str) -> str:
        return re.sub(r"\bit\b", target, text, count=1) if target and re.match(r"\w+ it\b", text) else text

    def where(w, anchor) -> tuple[int, int] | None:
        pos = next((q.hows[h].act.pos for h in w.hows if q.hows[h].act.pos), None)
        if pos is not None or w.key[0] == "have":
            return pos
        if w.key[0] == "cross":
            tiles = [p for p, rv in world.river_at.items() if rv.name == w.key[1]]
            if tiles:
                return min(tiles, key=lambda p: (math.dist(p, anchor), p))
        if w.key[0] == "past" and w.key[1] in homes:
            return homes[w.key[1]]
        return _somewhere(world, anchor, r)

    def build(wid: int, depth: int, path: frozenset, anchor) -> int:
        w = q.whats[wid]
        same = ("have", *sorted(p for p, _n in w.key[1:])) if w.key[0] == "have" else w.key  # one step for one kind of thing
        if same in by_key:
            old = nodes[by_key[same]]
            if w.key[0] == "have":  # the same kind of thing asked twice: what fits both
                need = dict(old.key[1:])
                for p_, n_ in w.key[1:]:
                    need[p_] = max(need.get(p_, 0), n_)
                old.key = ("have", *sorted(need.items()))
            return old.id
        nid = len(nodes) + 1
        by_key[same] = nid
        pos = where(w, anchor)
        about = "" if w.key[0] == "have" else re.split(r"(?<=[.!?])\s", marks.plain(w.why).strip(), maxsplit=1)[0]  # one sentence
        if w.key[0] == "trust":  # what a people looks like is in the encyclopedia; here, why it matters
            about = "They will not help a stranger they do not trust."
        node = Node(nid, w.key, need_text(w.key) if w.key[0] == "have" else w.text, about, pos, depth)
        nodes[nid] = node
        if w.key[0] == "have":  # a thing to carry: no ways to roll, only word of where it might come from
            node.sources = _sources(q, w)
            node.beasts = [q.hows[h].act.ref for h in w.hows if q.hows[h].act.verb == "defeat" and q.hows[h].act.ref]
            return nid
        hows = [q.hows[h] for h in w.hows]

        def needs_of(h):
            return [b for b in h.buts if b.what and not b.circular and b.what not in path]

        if depth >= DEPTH:  # deep enough: keep the ways that need nothing more than things to carry
            plain = [h for h in hows if all(q.whats[b.what].key[0] == "have" for b in needs_of(h))]
            hows = plain or hows[:1]
        hows = sorted(hows, key=lambda h: (len(needs_of(h)), h.dc, h.id))
        seen = set()
        for h in hows:
            if h.text in seen or len(node.ways) >= WAYS:
                continue
            seen.add(h.text)
            text = it(h.text, place if wid == q.root else h.act.target)
            way = Way(text, h.stat, dc=_dc(h.dc) + (GOAL_HARDER if wid == q.root else 0))
            for b in needs_of(h):
                if depth >= DEPTH and q.whats[b.what].key[0] != "have":
                    continue
                child = build(b.what, depth + 1, path | {wid}, pos or anchor)
                if child not in way.needs and child != nid:
                    way.needs.append(child)
                    way.reasons.append(_first(b.text))
            node.ways.append(way)
        if node.ways:
            first = node.ways[0]
            node.ways.append(Way(f"Try it anyway: {marks.uncap(first.text)}", first.stat, dc=first.dc + ANYWAY, anyway=True))
        return nid

    goal = build(q.root, 0, frozenset(), world.start)
    for n in nodes.values():  # who needs whom, and what for
        for i, w in enumerate(n.ways):
            for c in w.needs:
                nodes[c].serves.append((n.id, i))
    for n in nodes.values():
        n.purpose = ", or ".join(f"to {marks.uncap(nodes[up].ways[i].text)}" for up, i in n.serves[:2])
        if n.material:
            n.pos = None  # a thing to carry: done wherever you get it
    root = q.whats[q.root]
    return Saga(root.text, root.why, nodes, goal, q.problem)


# --- playing it ---------------------------------------------------------------------
class SagaPlay:
    """The quest in a run. The save keeps the steps done (saga_cleared) and the ways closed (saga_closed_ways "node:way")."""

    def __init__(self, world: World, species: list[Species], state) -> None:
        self.world = world
        self.state = state
        self.saga = generate(world, species, state.event_seed, frozenset(state.planet_done))

    # -- the state of the tree --
    def done(self, node: Node) -> bool:
        return node.id in self.state.saga_cleared

    def _dead(self, extra: frozenset = frozenset()) -> set[int]:
        """The steps that can no longer be done: every way closed, or waiting on a step that is lost."""
        closed = set(self.state.saga_closed_ways) | {f"{n}:{i}" for n, i in extra}
        dead: set[int] = set()
        changed = True
        while changed:
            changed = False
            for n in self.saga.nodes.values():
                if n.id in dead or self.done(n) or n.material:
                    continue
                if all(f"{n.id}:{i}" in closed or (not w.anyway and any(c in dead for c in w.needs)) for i, w in enumerate(n.ways)):
                    dead.add(n.id)
                    changed = True
        return dead

    def way_closed(self, node: Node, i: int) -> bool:
        if f"{node.id}:{i}" in self.state.saga_closed_ways:
            return True
        w = node.ways[i]
        return not w.anyway and any(c in self._dead() for c in w.needs)

    def closed(self, node: Node) -> bool:
        return node.id in self._dead()

    def critical(self, node: Node, i: int) -> bool:
        """Failing this way would leave no way to the goal."""
        return self.saga.goal in self._dead(frozenset({(node.id, i)}))

    def open_next(self) -> list[Node]:
        """The steps still to do that some open way to the goal needs (the goal among them)."""
        dead = self._dead()
        out, seen = [], set()

        def walk(nid: int) -> None:
            if nid in seen or nid in dead:
                return
            seen.add(nid)
            n = self.saga.nodes[nid]
            if self.done(n):
                return
            out.append(n)
            for i, w in enumerate(n.ways):
                if f"{n.id}:{i}" not in self.state.saga_closed_ways:
                    for c in w.needs:
                        walk(c)

        walk(self.saga.goal)
        return out

    def won(self) -> bool:
        return self.saga.goal in self.state.saga_cleared

    def lost(self) -> bool:
        return not self.won() and self.saga.goal in self._dead()

    # -- what you carry --
    def check_pack(self, scene) -> list[str]:
        """A material step is done the moment you carry something that fits, however you came by it."""
        from .questplay import Play

        st = scene.state
        lines: list[str] = []
        for n in self.open_next():
            if n.material:
                mats = Play.covers(st.inventory, n.key[1:])
                if mats:
                    names = " and the ".join(m["name"] for m in mats)
                    st.saga_cleared.append(n.id)
                    lines.append(f"Done: {marks.uncap(n.text)}. The {names} in your pack will do {n.purpose or 'what you need'}.")
        return lines

    def use_of(self, item: dict) -> str:
        """What a material could do for your quest, in words ("to dig a new well upstream"), or ""."""
        from .questplay import Play

        for n in self.open_next():
            if n.material and Play.covers([item], n.key[1:]):
                return n.purpose
        return ""

    def wanted(self) -> dict[str, Node]:
        """Beasts whose bodies would answer a material step: species id -> the step."""
        return {b: n for n in self.open_next() if n.material for b in n.beasts}

    def here(self, pos) -> list[Node]:
        near = [n for n in self.open_next() if not n.material and n.pos is not None and math.dist(n.pos, pos) <= 1.5]
        return sorted(near, key=lambda n: (math.dist(n.pos, pos), n.id))

    def cleared_keys(self) -> set:
        return {self.saga.nodes[i].key for i in self.state.saga_cleared if i in self.saga.nodes}

    def ready(self, node: Node, way: Way, scene) -> tuple[bool, int, str]:
        """Can you try this way now? With what bonus, and what helps (or, if not, what it needs first)."""
        from . import items
        from .questplay import Play

        b, why = 0, []
        if way.anyway:
            return True, 0, ""
        for c in way.needs:
            need = self.saga.nodes[c]
            if need.material:
                mats = Play.covers(scene.state.inventory, need.key[1:])
                if mats is None:
                    return False, 0, f"first: {marks.uncap(need.text)}"
                b += 2
                why.append("with the " + " and the ".join(m["name"] for m in mats))
                continue
            people = need.key[1] if need.key[0] == "trust" else None
            tongue = need.key[0] == "know" and str(need.key[1]).startswith("tongue:")
            if tongue:
                people = int(str(need.key[1]).split(":")[1])
            if self.done(need) or (people is not None and isinstance(people, int) and scene.knows_people(people)):
                b += 2
                if need.key[0] in ("trust", "know") and people is not None:
                    why.append("they know you" if need.key[0] == "trust" else "you know their tongue")
                continue
            return False, 0, f"first: {marks.uncap(need.text)}"
        if way.stat == "Vigor" and items.bonus(scene.state.inventory, "blade"):
            b += 2
            why.append("a blade")
        if way.stat == "Agility" and items.bonus(scene.state.inventory, "rope"):
            b += 2
            why.append("a rope")
        return True, b, ", ".join(dict.fromkeys(why))

    def stake(self, node: Node, i: int) -> str:
        """What a failure would cost, in words."""
        if self.critical(node, i):
            return "critical: if it fails, there is no way left to your goal"
        left = [j for j in range(len(node.ways)) if j != i and not self.way_closed(node, j)]
        if left:
            return f"if it fails, {len(left)} other way{'s' * (len(left) > 1)} to do this remain"
        return "if it fails, this step is lost, but your goal can still be reached another way"

    # -- what the text says --
    def intro(self) -> list[str]:
        pr = self.saga.problem
        news = ["Since the last landing here:"] + [f"  {n}" for n in self.state.planet_news[-6:]] if self.state.planet_news else []
        stake = [pr.stake] if pr is not None and pr.stake else []
        out = news + [self.saga.why] + stake + [f"New goal: {self.saga.goal_text}."]
        return out + (["Your journal holds the quest: what to do, where and why (J)."] if _hud() else self.aim(None))

    def progress(self) -> tuple[int, int]:
        return len([i for i in self.state.saga_cleared if i in self.saga.nodes]), len(self.saga.nodes)

    def aim(self, scene) -> list[str]:
        """The goal and the steps still open, each with why and how hard (the plain text's quest sheet)."""
        out = [f"GOAL: {self.saga.goal_text}."]
        for n in self.open_next():
            if n.id == self.saga.goal:
                continue
            why = f", {n.purpose}" if n.purpose else ""
            if n.material:
                out.append(f"  {n.text}{why}.{n.sources}")
            else:
                ways = "; ".join(f"{w.text} [{w.stat}, {difficulty(w.dc)}]" for i, w in enumerate(n.ways)
                                 if not w.anyway and not self.way_closed(n, i))
                where = f" ({scene.where_text(n.pos)})" if scene is not None and n.pos else ""
                out.append(f"  {n.text}{why}{where}. Ways: {ways}.")
        return out

    def goals(self, pos) -> list[str]:
        return self.aim(None)

    def resolve(self, nid: int, way: int, d: int, scene) -> list[str]:
        """The outcome of trying a way (degree 0 epic failure .. 4 epic success)."""
        node = self.saga.nodes[nid]
        st = scene.state
        lines: list[str] = []
        if d >= 2:
            st.saga_cleared.append(nid)
            lines.append("You get through, but with nothing to show for it." if d == 2
                         else "It is done." if d == 3 else "It is done, and done well.")
            if d >= 3:
                source = scene.find_source() if node.depth >= 2 else "ruin" if node.depth == 1 else "village"
                scene.queue_find(source, f"saga:{nid}", "What you won along the way.", d - 3)
            if node.depth in REWARD:
                st.pending_rewards.append([REWARD[node.depth], f"saga-card:{nid}"])
            if nid != self.saga.goal:
                lines += self._opened(node, scene)
            return lines
        w = node.ways[way]
        tried = marks.uncap(w.text).removeprefix("try it anyway: ")
        crit = self.critical(node, way)
        st.saga_closed_ways.append(f"{nid}:{way}")
        lines.append(f"You try to {tried}. {(FAIL_TEXT if d == 1 else EPIC_TEXT).get(w.stat, 'It does not work.')}")
        left = [i for i in range(len(node.ways)) if not self.way_closed(node, i)]
        if self.lost():
            lines.append("That was your last way to the goal.")
        elif left:
            lines.append(f"That way is closed to you now. {len(left)} other way{'s' * (len(left) > 1)} to {marks.uncap(node.text)} remain.")
        else:
            lines.append(f"There is no way left to {marks.uncap(node.text)}; your goal can still be reached another way.")
        if d == 0:
            from .cycle import epic

            n = epic(scene, heavy=crit or node.depth <= 1)
            lines.append("You come out of it badly hurt.")
            st.hp -= n
            if st.hp <= 0:
                st.hp, st.over = 0, True
                lines.append("It is too much. You fall and do not get up.")
                st.journal.append(f"Died trying to {tried}.")
        return lines

    def _opened(self, node: Node, scene) -> list[str]:
        """What a step done opens: the ways that were waiting on it, now ready or nearer."""
        out = []
        for up, i in node.serves:
            parent, w = self.saga.nodes[up], self.saga.nodes[up].ways[i]
            if self.done(parent) or self.way_closed(parent, i):
                continue
            ok, _b, _why = self.ready(parent, w, scene)
            where = f" at {scene.place_label(parent.pos)}" if parent.pos else ""
            out.append(f"Now you can {marks.uncap(w.text)}{where}." if ok else
                       f"One thing less before you can {marks.uncap(w.text)}.")
        return out

    def can_try(self, node: Node, scene) -> bool:
        return True
