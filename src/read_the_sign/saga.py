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

from . import folk, forward, inquiry, marks, prep, questgen, rng, signs, timing, twists, works
from . import people as folkways  # M27 (inside functions `people` is often a local name)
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
       "cold": "cold", "soft": "soft", "absorbent": "able to soak up water", "elastic": "stretchy",
       "conductive": "that carries a current", "magnetic": "magnetic", "fermentable": "that will ferment", "corrosive": "corrosive",
       "brittle": "brittle", "dense": "heavy and dense", "oily": "oily", "pigmented": "that stains", "bitter": "bitter",
       "sweet": "sweet", "insulating": "that keeps the cold out", "numbing": "numbing"}
KIND_TIER = {"have": "small", "past": "critical", "trust": "critical", "well": "critical", "cross": "big", "lair": "big", "know": "small",
             "range": "big", "journey": "big"}

def _hud() -> bool:
    from . import game as game_mod

    return game_mod.UI["hud"]


def _first(text: str) -> str:
    """Need texts may hold variants ("a|b|c"): the first, as a sentence."""
    t = text.split("|")[0].strip()
    return t if t.endswith((".", "!", "?")) else t + "."


def job_of(n) -> str:
    """M43: what a material step is for (matter.JOBS), from its words."""
    from . import matter

    if not matter.on() or not getattr(n, "material", False):
        return ""
    return matter.job_of(f"{n.text} {n.purpose or ''} {getattr(n, 'about', '') or ''}", n.key[1:])


def _advice(st, n) -> list[str]:
    from . import matter, prep

    job = job_of(n)
    if not job:
        return []
    for ms in prep.choices(st.inventory, n.key[1:], n.much):
        why = matter.unfit(ms[0], job)
        key = f"unfit:{n.id}:{ms[0]['name']}"
        if why and key not in st.knowledge:
            st.knowledge.append(key)
            aim = (n.purpose or "do it").removeprefix("to ")
            return [f"To {aim}: {why}."]
    return []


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
    root: int = 0  # a way at the root of the problem: 1 + the index of its cause (causes.py); hidden until that is known
    pos: tuple[int, int] | None = None  # a cause's ways are each where they are (a person's town, the signs)
    cost: tuple | None = None  # M25: a way that is paid, not rolled: (people, units)
    when: str = ""  # M26: only at an hour or in a season (timing.py)
    ripen: int = 0  # M26: done now, known in so many days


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
    leads: list = field(default_factory=list)  # M36: a material step: (what to do, where) for each source that has a place
    much: int = 1  # a material step that wants a lot of it: so many helpings of one kind (prep.choices)
    learn: str = ""  # a cause: what you find out once it is done

    @property
    def tier(self) -> str:  # how heavy an epic failure is
        return "critical" if self.depth <= 1 and not (self.cause or self.clue) else "small"

    @property
    def cause(self) -> bool:
        return self.key[0] == "cause"

    @property
    def clue(self) -> bool:  # M24: something you can find out before you choose (inquiry.py)
        return self.key[0] == "clue"

    @property
    def part(self) -> bool:  # M25: a part of a work (works.py)
        return self.key[0] == "part"

    @property
    def choice(self) -> bool:  # M24: a choice, not a roll: who did it, what is true, whose side
        return self.key[0] in ("culprit", "chose", "terms", "say")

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
    causes: list[int] = field(default_factory=list)  # the steps that find out why, from the problem up to its root
    clues: list[int] = field(default_factory=list)  # M24: what you can find out before you choose


def difficulty(dc: int) -> str:
    return "easy" if dc <= 15 else "fair" if dc <= 17 else "hard" if dc <= 19 else "very hard"


def _dc(how_dc: int) -> int:
    return 11 + 2 * how_dc


def _somewhere(world: World, anchor, r, prev=()) -> tuple[int, int]:
    """A place for a step the quest left placeless, out on the land near where things are happening."""
    ring = [(x, y) for y in range(world.height) for x in range(world.width)
            if world.walkable(x, y) and 4 <= math.dist((x, y), anchor) <= 9 and (x, y) not in prev]
    return r.choice(ring) if ring else world.start


def generate(world: World, species: list[Species], event_seed: int, done: frozenset = frozenset(),
             push: frozenset = frozenset()) -> Saga:
    q = questgen.generate(world, species, event_seed, done, push)
    r = rng.stream(event_seed, "saga")
    place = getattr(q.problem, "place", "") or ""
    nodes: dict[int, Node] = {}
    by_key: dict[tuple, int] = {}
    homes: dict[str, tuple[int, int]] = {}
    from .cycle import place_fauna

    for h in place_fauna(world, species):
        homes.setdefault(h.species, h.home)

    def it(text: str, target: str) -> str:
        if not target or not re.match(r"\w+ it\b", text) or marks.plain(target).lower() in marks.plain(text).lower():
            return text  # "Piece it together from the old singers": "it" is not the singers
        return re.sub(r"\bit\b", target, text, count=1)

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
            elder = next((p for p in folk.everyone(world) if p.people == w.key[1] and p.role == "elder"), None)
            about = (f"{elder.label()}, speaks for them, and will not help a stranger they do not trust." if elder is not None
                     else "They will not help a stranger they do not trust.")
        learn = ""
        if w.key[0] == "cause":
            about, learn = "Knowing it would show you a way at the root of the trouble, and makes every other way easier.", w.why
        elif w.key[0] == "clue":
            about, learn = "Knowing it would help you choose.", w.why
        elif w.key[0] == "part":
            about = marks.plain(w.why)
        choice = w.key[0] in ("culprit", "chose", "terms", "say")
        node = Node(nid, w.key, need_text(w.key) if w.key[0] == "have" else w.text, about, pos, depth, learn=learn)
        nodes[nid] = node
        if w.key[0] == "have":  # a thing to carry: no ways to roll, only word of where it might come from
            node.sources = _sources(q, w)
            node.beasts = [q.hows[h].act.ref for h in w.hows if q.hows[h].act.verb == "defeat" and q.hows[h].act.ref]
            node.leads = [(q.hows[h].text, tuple(q.hows[h].act.pos)) for h in w.hows
                          if q.hows[h].act.pos is not None and not q.hows[h].text.startswith("Bind")]
            return nid
        hows = [q.hows[h] for h in w.hows]

        def needs_of(h):
            return [b for b in h.buts if b.what and not b.circular and b.what not in path]

        if depth >= DEPTH:  # deep enough: keep the ways that need nothing more than things to carry
            plain = [h for h in hows if all(q.whats[b.what].key[0] == "have" for b in needs_of(h))]
            hows = plain or hows[:1]
        hows = sorted(hows, key=lambda h: (h.act.verb != "finish", h.root > 0, len(needs_of(h)), h.dc, h.id))  # a work's finish first
        seen = set()
        for h in hows:
            if h.text in seen or (not h.root and not getattr(h, "ripen", 0) and not choice and w.key[0] != "part" and len(node.ways) >= WAYS):  # a slow way is always offered (M26)
                continue
            seen.add(h.text)
            text = h.text if choice else it(h.text, h.act.target if h.act.target.startswith("the ") or wid != q.root else place)
            way = Way(text, h.stat, dc=_dc(h.dc) + (GOAL_HARDER if wid == q.root else 0), root=h.root,
                      pos=h.act.pos if w.key[0] in ("cause", "clue", "part") else None,
                      cost=(int(h.act.ref), int(h.act.target)) if h.act.verb == "pay" and h.act.ref != "" else None,
                      when=getattr(h, "when", ""), ripen=getattr(h, "ripen", 0))
            for b in needs_of(h):
                if depth >= DEPTH and q.whats[b.what].key[0] != "have":
                    continue
                child = build(b.what, depth + 1, path | {wid}, pos or anchor)
                if child not in way.needs and child != nid:
                    way.needs.append(child)
                    way.reasons.append(_first(b.text))
                    if prep.MUCH_WORDS in b.text and nodes[child].material:  # a handful will not do
                        nodes[child].much = prep.MUCH
                        nodes[child].text += f" ({prep.MUCH} of one kind)"
            node.ways.append(way)
        if node.ways and not node.cause and not node.clue and not choice and not node.part and node.key[0] not in ("stop", "favour", "garb", "lesson", "vessel") and node.ways[0].stat and \
                not any(nodes[c].choice for c in node.ways[0].needs) and \
                (not prep.on() or any(nodes[c].part for c in node.ways[0].needs)):  # M37: only a work may be tried with parts missing
            first = node.ways[0]
            node.ways.append(Way(f"Try it anyway: {marks.uncap(first.text)}", first.stat, dc=first.dc + ANYWAY, anyway=True))
        return nid

    goal = build(q.root, 0, frozenset(), world.start)
    by_cause = {w.key: w.id for w in q.whats.values() if w.key[0] == "cause"}
    causes = [build(by_cause[("cause", i)], 1, frozenset({q.root}), world.start) for i in range(len(by_cause))]
    by_clue = {w.key: w.id for w in q.whats.values() if w.key[0] == "clue"}
    clues = [build(by_clue[("clue", i)], 2, frozenset({q.root}), world.start) for i in range(len(by_clue))]
    for n in nodes.values():  # who needs whom, and what for
        for i, w in enumerate(n.ways):
            for c in w.needs:
                nodes[c].serves.append((n.id, i))
    for n in nodes.values():
        n.purpose = ", or ".join(f"to {marks.uncap(nodes[up].ways[i].text)}" for up, i in n.serves[:2])
        if any(nodes[up].key[0] in ("say", "lesson") and nodes[up].key[0] == n.key[0] for up, _i in n.serves):  # M28: one line, one lesson, after another
            n.purpose = "to answer what it says next" if n.key[0] == "say" else "to go on to the next lesson"
        if n.material:
            n.pos = None  # a thing to carry: done wherever you get it
    root = q.whats[q.root]
    return Saga(root.text, root.why, nodes, goal, q.problem, causes, clues)


# --- playing it ---------------------------------------------------------------------
class SagaPlay:
    """The quest in a run. The save keeps the steps done (saga_cleared) and the ways closed (saga_closed_ways "node:way")."""

    def __init__(self, world: World, species: list[Species], state) -> None:
        self.world = world
        self.state = state
        self.species = {s.id: s for s in species}
        self.saga = generate(world, species, state.event_seed, frozenset(state.planet_done), frozenset(getattr(state, "planet_push", [])))
        self._front = None
        twists.begin(self)  # M23: the clock, the charge, the target, the front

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
        twists.tick(self)  # M23: a target that moves, a front that spreads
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
        for c in self.saga.causes:  # finding out why is always open, even when no way needs it
            walk(c)
        if not inquiry.decided(self):  # M24: what you can find out, until you have chosen
            for c in self.saga.clues:
                walk(c)
        return out

    def won(self) -> bool:
        return self.saga.goal in self.state.saga_cleared

    def lost(self) -> bool:
        return not self.won() and (self.saga.goal in self._dead() or twists.overdue(self))

    def dc(self, node: Node, way: Way) -> int:
        """How hard a way is now: the goal's ways get harder as the trouble grows while you are away (changes.py)."""
        from . import changes

        return way.dc + (changes.pressure(self.state, self) if node.id == self.saga.goal else 0)

    # -- what you carry --
    def check_pack(self, scene) -> list[str]:
        """A material step is done the moment you carry something that fits, however you came by it."""
        from .questplay import Play

        st = scene.state
        lines: list[str] = []
        for n in self.held():  # M35: a thing you had and no longer carry is to be found again, not a step done for good
            if not Play.covers(st.inventory, n.key[1:]):
                st.saga_cleared[:] = [i for i in st.saga_cleared if i != n.id]
                lines.append(f"You no longer carry {marks.uncap(n.text).removeprefix('find ')}: you will need it again "
                             f"{n.purpose or 'for your quest'}.")
        for n in self.open_next():
            if n.key[0] == "lair" and f"den:{n.key[1]}" in st.knowledge:  # found on the land already (ecology.py)
                st.saga_cleared.append(n.id)
                lines.append(f"Done: {marks.uncap(n.text)}. You found its ground yourself, reading its signs.")
                continue
            if n.key[0] == "vessel":  # M29: a hull of your own fit for this liquid, or a boat bought, will do
                from . import fluids

                own = st.boat.get("name") if st.boat else fluids.items_name(fluids._carried(scene, "liquid")) if fluids._carried(scene, "liquid") else ""
                if own:
                    st.saga_cleared.append(n.id)
                    lines.append(f"Done: {marks.uncap(n.text)}. Your {own} will do {n.purpose or 'what you need'}.")
                continue
            if n.material and prep.on():  # M37: nothing is used for you; you are told once what could do
                mats = next(iter(prep.choices(st.inventory, n.key[1:], n.much, job_of(n))), None)
                if not mats:  # M43: what has the qualities but not the body, said once with what would make it do
                    lines += _advice(st, n)
                if mats and f"fits:{n.id}:{mats[0]['name']}" not in st.knowledge:
                    st.knowledge.append(f"fits:{n.id}:{mats[0]['name']}")
                    lines.append(f"The {prep.names(mats)} you carry could do {n.purpose or 'for your quest'}: "
                                 "you choose what to use when you try.")
                continue
            if n.material:
                mats = Play.covers(st.inventory, n.key[1:])
                if mats:
                    names = " and the ".join(m["name"] for m in mats)
                    st.saga_cleared.append(n.id)
                    lines.append(f"Done: {marks.uncap(n.text)}. The {names} in your pack will do {n.purpose or 'what you need'}.")
        return lines

    def held(self) -> list[Node]:
        """M35: material steps done by what you carry, whose ways are still to be tried: the thing must stay with you."""
        cleared = set(self.state.saga_cleared)
        return [n for n in self.saga.nodes.values() if n.material and n.id in cleared
                and any(sid not in cleared and not self.way_closed(self.saga.nodes[sid], w) for sid, w in n.serves
                        if sid in self.saga.nodes)]

    def use_of(self, item: dict) -> str:
        """What a material could do for your quest, in words ("to dig a new well upstream"), or ""."""
        from . import matter
        from .questplay import Play

        later = ""
        for n in self.open_next() + self.held():
            if n.material and Play.covers([item], n.key[1:]):
                if not matter.unfit(item, job_of(n)):
                    return n.purpose
                later = later or f"{n.purpose or 'your quest'}, once worked into the right shape"  # M43
        return later

    def wanted(self) -> dict[str, Node]:
        """Beasts whose bodies would answer a material step: species id -> the step."""
        return {b: n for n in self.open_next() if n.material for b in n.beasts}

    def places(self, node: Node) -> list[tuple[int, int]]:
        """Where a step can be tried: its place, or for a cause the places of its open ways."""
        if node.id == self.saga.goal:
            twists.tick(self)
        if node.clue or node.part:  # M24, M25: each way to find it out, or to get it done, is where it is
            return [w.pos for i, w in enumerate(node.ways) if w.pos is not None and not self.way_closed(node, i)]
        if node.cause:  # only where you could try now: what lies beyond the first open question, you do not know yet
            return [w.pos for i, w in enumerate(node.ways) if w.pos is not None and not self.way_closed(node, i)
                    and all(self.done(self.saga.nodes[c]) for c in w.needs if self.saga.nodes[c].cause)]
        return [node.pos] if node.pos is not None else []

    def way_here(self, node: Node, way: Way, pos) -> bool:
        return way.pos is None or math.dist(way.pos, pos) <= 1.5

    def here(self, pos) -> list[Node]:
        near = [(min(math.dist(p, pos) for p in self.places(n)), n.id, n) for n in self.open_next()
                if not n.material and self.places(n) and min(math.dist(p, pos) for p in self.places(n)) <= 1.5]
        return [n for _d, _i, n in sorted(near)]

    # -- why it is so (causes.py) --
    def links(self) -> list:
        pr = self.saga.problem
        return list(getattr(pr, "chain", None) or [])

    def cause_node(self, i: int) -> Node | None:
        return self.saga.nodes.get(self.saga.causes[i]) if i < len(self.saga.causes) else None

    def known_causes(self) -> int:
        return sum(1 for c in self.saga.causes if c in self.state.saga_cleared)

    def hidden(self, node: Node, way: Way) -> bool:
        """A way at the root stays a question mark until you know the cause it acts on."""
        c = self.cause_node(way.root - 1) if way.root else None
        return c is not None and not self.done(c)

    def way_label(self, node: Node, i: int) -> str:
        w = node.ways[i]
        return "A way at the root of it, once you know why" if self.hidden(node, w) else w.text

    def cleared_keys(self) -> set:
        return {self.saga.nodes[i].key for i in self.state.saga_cleared if i in self.saga.nodes}

    def ready(self, node: Node, way: Way, scene) -> tuple[bool, int, str]:
        """Can you try this way now? With what bonus, and what helps (or, if not, what it needs first)."""
        from . import items
        from .questplay import Play

        b, why = 0, []
        if way.anyway:
            b, why_ = works.bonus(self, node)  # M25: a work tried with parts missing
            return True, b, why_
        if way.cost:  # M25: paid, not rolled
            ok, what = works.payable(self, scene, way)
            return (True, 0, "") if ok else (False, 0, f"first: {what} in your purse")
        left = timing.pending(self, node) if way.ripen else None
        if left is not None:  # M26: what you began has to take first
            return False, 0, f"what you began must take first: in about {timing.span(left)}"
        if any(self.saga.nodes[c].key[0] == "charge" for c in way.needs) and not twists.charge_ok(self) and \
                any(self.done(self.saga.nodes[c]) for c in way.needs if self.saga.nodes[c].key[0] == "charge"):
            return False, 0, "first: what was in your care is lost"
        if self.hidden(node, way):  # the first thing you do not know yet
            first = next(self.saga.nodes[c] for c in self.saga.causes if not self.done(self.saga.nodes[c]))
            return False, 0, f"first find out: {marks.uncap(first.text)}"
        for c in way.needs:
            need = self.saga.nodes[c]
            if need.material and prep.on():  # M37: the best of what could do; you choose when you try (cycle.challenge)
                if self.done(need):
                    b += 2
                    continue
                opts = prep.choices(scene.state.inventory, need.key[1:], need.much, job_of(need))
                if not opts:
                    return False, 0, f"first: {marks.uncap(need.text)}"
                b += prep.fit(opts[0], need.key[1:])
                why.append("with the " + prep.names(opts[0]))
                continue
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
        if node.key[0] in ("lair", "past") and f"signs:{node.key[1]}" in scene.state.knowledge:
            b += 2
            why.append("you know its signs")
        if way.when and not timing.now(scene, way.when):  # M26: its hour has not come
            return False, 0, timing.wait_text(scene, way.when)
        wb, wwhy = works.bonus(self, node)  # M25: the parts of the work, done well or in haste
        pb, pwhy = folkways.bonus(self, node)  # M27: what you found, at a trial
        wb, wwhy = wb + pb, ", ".join(x for x in (wwhy, pwhy) if x)
        if wb or wwhy:
            b += wb
            if wwhy:
                why.append(wwhy)
        if node.id == self.saga.goal and not way.root and self.known_causes():
            b += self.known_causes()
            why.append("you know why")
        if node.id == self.saga.goal:  # M34: the old event the trouble is about, heard from both sides
            from . import tales

            if tales.both_sides(scene, self.saga.problem):
                b += 1
                why.append("you heard both sides")
        if way.stat == "Vigor" and items.bonus(scene.state.inventory, "blade"):
            b += 2
            why.append("a blade")
        if way.stat == "Agility" and items.bonus(scene.state.inventory, "rope"):
            b += 2
            why.append("a rope")
        gb, gwhy, _gift = signs.gift_bonus(scene, node)  # M39: you bring the elder what they value
        if gb:
            b += gb
            why.append(gwhy)
        if node.ways and way in node.ways:  # M40: a way half done, a helper's showing, an ally
            fb, fwhy = forward.bonus(scene, self, node, node.ways.index(way))
            b += fb
            why += fwhy
        if prep.on():  # M37: what you did to get ready, and whether you bring more than when it failed
            pb = prep.bonus(scene.state, node.id)
            if pb:
                b += pb
                why.append("you prepared")
            i = node.ways.index(way) if way in node.ways else -1
            was = prep.barred(scene.state, node.id, i) if i >= 0 else None
            if was is not None and b <= was:
                return False, 0, ("it failed when you tried; try again once you bring more to it "
                                  "(a better thing to use, preparing, someone's help)")
        return True, b, ", ".join(dict.fromkeys(why))

    def stake(self, node: Node, i: int) -> str:
        """What a failure would cost, in words."""
        if node.choice:
            return inquiry.stake(self, node, i)
        if node.ways[i].cost:
            return "no roll: it costs what it costs"
        if self.critical(node, i):
            return "critical: if it fails, there is no way left to your goal"
        left = [j for j in range(len(node.ways)) if j != i and not self.way_closed(node, j)]
        if left:
            return f"if it fails, {len(left)} other way{'s' * (len(left) > 1)} to do this remain"
        return "if it fails, this step is lost, but your goal can still be reached another way"

    # -- what the text says --
    def intro(self) -> list[str]:
        pr = self.saga.problem
        news = ["Since the last landing here:"] + [f"  {n}" for n in self.state.planet_news[-8:]] if self.state.planet_news else []
        asker = self.asker()
        who = marks.cap(asker.label()) if asker is not None else ""
        stake = ([f"{who}{',' if ', ' in marks.plain(who) else ''} finds you."] if asker is not None else []) + ([pr.stake] if pr is not None and pr.stake else [])
        out = news + [self.saga.why] + stake + [f"New goal: {self.saga.goal_text}."] + twists.status(self)
        return out + (["Your journal holds the quest: what to do, where and why (J)."] if _hud() else self.aim(None))

    def asker(self):
        """Who brings you the trouble: the elder of the town it is in, or the keeper of songs nearest to it."""
        pr = self.saga.problem
        place = str(getattr(pr, "place", "") or "")
        here = [p for p in folk.everyone(self.world) if p.town == place]
        if here:
            return next((p for p in here if p.role == "elder"), here[0])
        goal = self.saga.nodes[self.saga.goal]
        return folk.knower(self.world, "lore", goal.pos or self.world.start) if goal.pos else None

    def progress(self) -> tuple[int, int]:
        return len([i for i in self.state.saga_cleared if i in self.saga.nodes]), len(self.saga.nodes)

    def carried(self, n) -> str:
        """M37: what you carry that could do for a material step, in words ("" if nothing or prep is off)."""
        if not prep.on() or not n.material or n.id in self.state.saga_cleared:
            return ""
        opts = prep.choices(self.state.inventory, n.key[1:], n.much, job_of(n))
        if not opts:
            from . import matter

            near = [i for i in prep.choices(self.state.inventory, n.key[1:], n.much)[:1] for i in i]
            why = matter.unfit(near[0], job_of(n)) if near else ""
            return f"What you carry will not do as it is: {why}." if why else ""
        return f"You carry what could do: the {prep.names(opts[0])}; you choose what to use when you try." if opts else ""

    def aim(self, scene) -> list[str]:
        """The goal and the steps still open, each with why and how hard (the plain text's quest sheet)."""
        out = [f"GOAL: {self.saga.goal_text}."] + [f"  {x}" for x in twists.status(self, scene)]
        for n in self.open_next():
            if n.id == self.saga.goal:
                continue
            why = f", {n.purpose}" if n.purpose else ""
            if n.text.endswith("?") and n.purpose:  # a question: what knowing it would let you do
                why = f" Knowing it would let you {n.purpose.removeprefix('to ')}"
            if n.material:
                have = self.carried(n)
                out.append(f"  {n.text}{why}." + (f" {have}" if have else n.sources))
            else:
                ways = "; ".join(f"{self.way_label(n, i)} [{f'{w.stat}, {difficulty(w.dc)}' if w.stat else 'paid' if w.cost else 'your choice'}]" for i, w in enumerate(n.ways)
                                 if not w.anyway and not self.way_closed(n, i))
                where = f" ({scene.where_text(n.pos)})" if scene is not None and n.pos else ""
                out.append(f"  {n.text}{why}{where}{'' if n.text.endswith('?') and not why else '.'} Ways: {ways}.")
        return out

    def goals(self, pos) -> list[str]:
        return self.aim(None)

    def resolve(self, nid: int, way: int, d: int, scene) -> list[str]:
        """The outcome of trying a way (degree 0 epic failure .. 4 epic success)."""
        node = self.saga.nodes[nid]
        st = scene.state
        lines: list[str] = []
        if prep.on():  # M37: what you used, how you prepared
            using, self.using = getattr(self, "using", []), []
            prep.clear(st, nid)
            if d >= 2 or d == 0:
                prep.spend(st, using)
                if using:
                    lines.append(f"The {prep.names(using)} {'go' if len(using) > 1 or using[0]['name'].endswith('s') else 'goes'} "
                                 + ("into it." if d >= 2 else "to ruin."))
            if d >= 2:
                prep.unbar(st, nid, way)
                for c in node.ways[way].needs:
                    if self.saga.nodes[c].material and c not in st.saga_cleared:
                        st.saga_cleared.append(c)
            if d == 1:
                w = node.ways[way]
                prep.block(st, nid, way, getattr(self, "tried_bonus", 0))
                tried = marks.uncap(w.text).removeprefix("try it anyway: ")
                return [f"You try to {tried}. {FAIL_TEXT.get(w.stat, 'It does not work.')}",
                        ("That way is barred to you until you bring more to it: a better thing to use, more preparation, "
                         "someone's help.")] + (forward.complication(scene, self, node, way) if forward.on() else [])
        if d >= 2 and forward.on() and node.key[0] == "trust":  # M40: one of them comes with you
            lines += forward.ally(scene, node)
        if d >= 2 and signs.on() and node.key[0] == "trust":  # M39: the gift you brought is given
            given = signs.give(scene, node)
            if given:
                lines.append(given)
        if d >= 2 and node.ways[way].ripen and timing.pending(self, node) is None:  # M26: a slow way: it takes in days
            return timing.plant(self, node, node.ways[way], scene)
        if d >= 2:
            st.saga_cleared.append(nid)
            if node.cause:
                lines += self._learnt(node, scene)
                return lines
            if node.clue:  # M24
                return lines + inquiry.learnt(self, node, scene)
            if node.part:  # M25: how well it was done is kept
                lines += works.done_part(self, node, d)
            if node.key[0] == "vessel":  # M29: a boat waits for you
                from . import fluids

                lines += fluids.lend(self, node, scene)
            if node.key[0] == "garb":  # M27: the garb is in your pack
                lines += folkways.got_garb(self, node, scene)
            if nid == self.saga.goal and node.ways[way].root:
                st.saga_root = node.ways[way].root
            if node.key[0] == "charge":  # M23: in your care from now on
                lines += twists.take(self, node, scene)
            elif nid == self.saga.goal and twists.charge(st) is not None:
                lines.append(f"{marks.cap(twists.charge(st)['name'])} is safe at last, out of your care.")
            lines.append("You get through, but with nothing to show for it." if d == 2
                         else "It is done." if d == 3 else "It is done, and done well.")
            if d >= 3:
                source = scene.find_source() if node.depth >= 2 else "ruin" if node.depth == 1 else "village"
                scene.queue_find(source, f"saga:{nid}", "What you won along the way.", d - 3)
            if node.depth in REWARD:
                st.pending_rewards.append([REWARD[node.depth], f"saga-card:{nid}"])
            from . import economy  # M22: those you helped pay you

            paid = economy.reward(scene, node, nid == self.saga.goal, bool(node.ways[way].root)) \
                if hasattr(scene, "nearest_people") and not node.part else ""  # M25: nobody pays you for a part of your own work
            if paid:
                lines.append(paid)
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
            n, spared = forward.spare(scene, n)  # M40: a body still whole is not killed by one blow
            lines.append(spared or "You come out of it badly hurt.")
            st.hp -= n
            if st.hp <= 0:
                st.hp, st.over = 0, True
                lines.append("It is too much. You fall and do not get up.")
                st.journal.append(f"Died trying to {tried}.")
        return lines

    def choose(self, node: Node, i: int, scene) -> list[str]:
        """M24: a choice made (who did it, what is true, whose side): no roll, but it closes the others."""
        return inquiry.choose(self, node, i, scene)

    def learn(self, node: Node, scene) -> list[str]:
        """A cause found out some other way (a person told you while you talked)."""
        if self.done(node):
            return []
        self.state.saga_cleared.append(node.id)
        return self._learnt(node, scene)

    def _learnt(self, node: Node, scene) -> list[str]:
        out = [f"Now you know why: {marks.uncap(node.learn)}" if node.learn else "Now you know why."]
        scene.state.quest_notes.append(f"Why: {node.learn}")
        i = self.saga.causes.index(node.id) if node.id in self.saga.causes else -1
        goal = self.saga.nodes[self.saga.goal]
        for k, w in enumerate(goal.ways):
            if w.root == i + 1 and not self.way_closed(goal, k):
                where = f" at {scene.place_label(goal.pos)}" if goal.pos else ""
                out.append(f"There is a way at the root of it: {marks.uncap(w.text)}{where}.")
        nxt = self.cause_node(i + 1) if i >= 0 else None
        if nxt is not None and not self.done(nxt):
            out.append(f"But that is not the whole of it: {marks.uncap(nxt.text)}")
        return out

    def _opened(self, node: Node, scene) -> list[str]:
        """What a step done opens: the ways that were waiting on it, now ready or nearer."""
        out = []
        for up, i in node.serves:
            parent, w = self.saga.nodes[up], self.saga.nodes[up].ways[i]
            if self.done(parent) or self.way_closed(parent, i):
                continue
            ok, _b, _why = self.ready(parent, w, scene)
            if self.hidden(parent, w):
                out.append("One thing less before you can act at the root of it, once you know why.")
                continue
            where = f" at {scene.place_label(parent.pos)}" if parent.pos else ""
            out.append(f"Now you can {marks.uncap(w.text)}{where}." if ok else
                       f"One thing less before you can {marks.uncap(w.text)}.")
        return out

    def can_try(self, node: Node, scene) -> bool:
        return True
