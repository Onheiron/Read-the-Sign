"""When a step is done, and when a trouble is mended: always in the world's own terms.

A step is done when what it asks is true, however you made it so: you know the fact (in
Known), you carry the thing, the deed is in the world's record of what you did, the healer
has come. The goal is the trouble gone from the living world: the granary holds again, the
sick are up, the beast is gone from the town's land, the loss is made good, the two speak.
"""

from __future__ import annotations

from collections.abc import Callable

from ..core.known import Known
from ..data import quests as D
from . import tellings
from .quest import Quest, Step, carried
from .truth import relic_place

DONE: dict[str, Callable[[object, Known, Quest, Step], bool]] = {}
GOALS: dict[str, Callable[[object, Quest], bool]] = {}
LOST: dict[str, Callable[[object, Quest], str]] = {}


def done(verb: str):
    def register(fn):
        DONE[verb] = fn
        return fn
    return register


def goal(kind: str):
    def register(fn):
        GOALS[kind] = fn
        return fn
    return register


def lost(kind: str):
    def register(fn):
        LOST[kind] = fn
        return fn
    return register


def deed(world, verb: str, **roles: object) -> bool:
    """Did you do this? The world keeps every deed of yours as an Event."""
    return any(e.verb == verb and all(e.roles.get(k) == v for k, v in roles.items()) for e in world.deeds)


@done("meet")
def _meet(world, known: Known, q: Quest, s: Step) -> bool:
    return bool(known.get(s.roles["person"], "met"))


@done("ask")
def _ask(world, known: Known, q: Quest, s: Step) -> bool:
    """You know what they would have told you, from them or anyone."""
    fact, about = s.roles["fact"], s.roles["about"]
    if fact == "cure":
        return bool(known.get(about, "heals"))
    if fact == "plenty":
        return bool(known.get(about, "plenty"))
    if fact == "ground":
        return known.knows(about, "ground")
    if fact == "side":
        return bool(known.get(s.roles["person"], "side"))
    if fact == "whereabouts":
        return bool(known.get(about, "where")) or relic_place(world, about) in ("you", q.town)
    if fact == "telling":
        return any(known.get(t, "side") == s.roles["side"] for t in tellings.tellings_of(known, about))
    return bool(known.get(q.id, fact))


@done("gather")
def _gather(world, known: Known, q: Quest, s: Step) -> bool:
    if s.roles.get("item") == "food":
        return carried(world, "food") >= int(s.roles["amount"]) or deed(world, "gave", to=q.cast.get("house"))
    return carried(world, s.roles["plant"]) >= int(s.roles.get("amount", 1)) or _used(world, s.roles["plant"], q)


@done("hunt")
def _hunt(world, known: Known, q: Quest, s: Step) -> bool:
    item = s.roles["item"]
    if item == "food":
        return carried(world, "food") >= int(q.cast.get("loss", 1)) or deed(world, "gave", to=q.cast.get("house"))
    return carried(world, item) >= 1 or _used(world, item, q)


def _used(world, item: object, q: Quest) -> bool:
    """A thing you got and already gave or used for this quest counts as got."""
    return any(e.roles.get("item") == item and e.data.get("quest") == q.id for e in world.deeds)


@done("give")
def _give(world, known: Known, q: Quest, s: Step) -> bool:
    return deed(world, "gave", item=s.roles["item"], to=s.roles["to"])


@done("persuade")
def _persuade(world, known: Known, q: Quest, s: Step) -> bool:
    return deed(world, "persuaded", person=s.roles["person"], what=s.roles["what"])


@done("show")
def _show(world, known: Known, q: Quest, s: Step) -> bool:
    return deed(world, "showed", herd=s.roles["herd"], to=s.roles["to"])


@done("face")
def _face(world, known: Known, q: Quest, s: Step) -> bool:
    return deed(world, "faced", herd=s.roles["herd"])


@done("lure")
def _lure(world, known: Known, q: Quest, s: Step) -> bool:
    return deed(world, "lured", herd=s.roles["herd"])


@done("accuse")
def _accuse(world, known: Known, q: Quest, s: Step) -> bool:
    return deed(world, "accused", person=s.roles["person"])


@done("await")
def _await(world, known: Known, q: Quest, s: Step) -> bool:
    sim = world.sim
    for e in sim.log.events:
        if e.hour < q.hour or e.roles.get("town") != s.roles["to"]:
            continue
        if s.roles["what"] == "food" and e.verb == "sent food" and e.roles.get("whom") == s.roles["from"]:
            return True
        if s.roles["what"] == "healer" and e.verb == "healer came" and e.actor == s.roles["person"]:
            return True
    return False


# goals ----------------------------------------------------------------------------------------
@goal("hunger")
def _fed(world, q: Quest) -> bool:
    return world.sim.granary_days(world.sim.town_of[q.town]) >= D.GOAL_DAYS


@goal("fever")
def _well(world, q: Quest) -> bool:
    sim = world.sim
    i = sim.row[q.cast.get("sick") or q.trouble.roles["sick"]]
    return bool(sim.alive[i] and sim.fever[i] <= 0)


@goal("beast")
def _gone(world, q: Quest) -> bool:
    st = world.store
    herd = q.trouble.roles["beast"]
    tx, ty = st.get(q.town, "x"), st.get(q.town, "y")
    far = max(abs(st.get(herd, "home_x") - tx), abs(st.get(herd, "home_y") - ty)) >= 12
    return st.get(herd, "count") <= 0 or far


@goal("theft")
def _made_good(world, q: Quest) -> bool:
    return deed(world, "accused", person=q.trouble.roles["thief"]) or deed(world, "gave", to=q.trouble.roles["house"])


@goal("feud")
def _peace(world, q: Quest) -> bool:
    sim = world.sim
    a, b = q.trouble.roles["a"], q.trouble.roles["b"]
    return sim.opinion[sim.row[a]].get(b, 0) >= 0 and sim.opinion[sim.row[b]].get(a, 0) >= 0


@lost("fever")
def _died(world, q: Quest) -> str:
    sim = world.sim
    return "died" if not sim.alive[sim.row[q.trouble.roles["sick"]]] else ""


@lost("feud")
def _gone_party(world, q: Quest) -> str:
    sim = world.sim
    return "died" if not all(sim.alive[sim.row[q.trouble.roles[r]]] for r in ("a", "b")) else ""


def step_done(world, known: Known, q: Quest, s: Step) -> bool:
    return DONE[s.verb](world, known, q, s)


def ready(world, known: Known, q: Quest, s: Step, closed: set[str]) -> bool:
    """Every step of one of its alternatives is done (and it is not closed)."""
    if s.id in closed:
        return False
    return any(all(step_done(world, known, q, q.steps[n]) for n in alt) for alt in s.needs)


def alive_steps(q: Quest, closed: set[str]) -> set[str]:
    """Steps that can still be done: not closed, and some alternative of theirs still alive."""
    ok: set[str] = set()
    changed = True
    while changed:
        changed = False
        for sid, s in q.steps.items():
            if sid in ok or sid in closed:
                continue
            if any(all(n in ok for n in alt) for alt in s.needs):
                ok.add(sid)
                changed = True
    return ok


def mended(world, q: Quest) -> bool:
    return GOALS[q.kind](world, q)


def why_lost(world, q: Quest, closed: set[str]) -> str:
    fn = LOST.get(q.kind)
    why = fn(world, q) if fn else ""
    if why:
        return why
    alive = alive_steps(q, closed)
    return "" if any(last in alive for last in q.ways.values()) else "no way left"


# the past -------------------------------------------------------------------------------------
@done("search")
def _search(world, known: Known, q: Quest, s: Step) -> bool:
    return _relic_had(world, q, s.roles["relic"])


@done("take")
def _taken(world, known: Known, q: Quest, s: Step) -> bool:
    return _relic_had(world, q, s.roles["relic"])


def _relic_had(world, q: Quest, relic: str) -> bool:
    return relic_place(world, relic) in ("you", q.town)


@done("carve")
def _carve(world, known: Known, q: Quest, s: Step) -> bool:
    return deed(world, "carved", deed=s.roles["deed"])


@goal("relic")
def _home(world, q: Quest) -> bool:
    return relic_place(world, q.trouble.roles["relic"]) == q.town


@goal("wrong")
def _mended(world, q: Quest) -> bool:
    st = world.store
    d = q.trouble.roles["deed"]
    return st.get(st.get(d, "b"), f"feels:{st.get(d, 'a')}", 0.0) > D.WRONG_FEEL


@lost("relic")
def _keeper_gone(world, q: Quest) -> str:
    sim = world.sim
    return "died" if not sim.alive[sim.row[q.giver]] else ""


@lost("wrong")
def _no_one_left(world, q: Quest) -> str:
    sim = world.sim
    return "died" if not sim.alive[sim.row[q.giver]] else ""
