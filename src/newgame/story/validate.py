"""The validator: a quest is proven before it is given.

It checks the graph (every lock has a key, no step waits on itself), that each step can be
done in the world as it is (the people are alive, grown and well, the herd is there, the plant
grows where it can be walked to, the knower truly knows), that nothing asks for what you
already know or carry, that the numbers add up (a donor that can spare enough, a herd with
meat enough), and that every way can reach the goal. A quest that fails is not given.
"""

from __future__ import annotations

import math

import numpy as np

from ..core.known import Known
from ..data import quests as D
from ..sim.engine import MEAT, NEED, T
from . import tellings
from .progress import alive_steps, step_done
from .quest import Quest, Step
from .troubles import clue_look, hale
from .truth import knows, relic_place

VERBS = tuple(D.STEPS)


def problems(world, known: Known, q: Quest, reach: np.ndarray) -> list[str]:
    out: list[str] = []
    st, sim = world.store, world.sim
    if not q.ways:
        return ["no way to mend it"]
    # the graph
    for s in q.steps.values():
        if s.verb not in VERBS:
            out.append(f"{s.id}: unknown verb {s.verb}")
        if not s.needs:
            out.append(f"{s.id}: can never be opened")
        for alt in s.needs:
            for n in alt:
                if n not in q.steps:
                    out.append(f"{s.id}: needs {n}, which is not in the quest")
                elif n == s.id:
                    out.append(f"{s.id}: needs itself")
    order = _order(q)
    if order is None:
        out.append("the steps wait on each other in a ring")
    alive = alive_steps(q, set())
    for sid in q.steps:
        if sid not in alive:
            out.append(f"{sid}: can never be reached")
    for way, last in q.ways.items():
        if last not in alive:
            out.append(f"way {way}: its last step can never be reached")
    used = {n for s in q.steps.values() for alt in s.needs for n in alt} | set(q.ways.values())
    for sid in q.steps:
        if sid not in used:
            out.append(f"{sid}: leads nowhere")
    # each step in the world
    for s in q.steps.values():
        if step_done(world, known, q, s):
            out.append(f"{s.id}: {s.verb} is done already")
        out += [f"{s.id}: {p}" for p in _step(world, known, q, s, reach)]
    # casting
    roles = q.trouble.roles
    if q.giver in (v for k, v in roles.items() if k != "victim"):
        out.append("the giver is one of the trouble's own roles")
    if "a" in roles and roles["a"] == roles["b"]:
        out.append("a feud of one")
    if q.kind == "theft":
        out += _clues(world, q)
    if q.kind == "relic":
        relic = roles["relic"]
        if st.get(relic, "made_by") != st.get(q.giver, "people"):
            out.append("a relic asked home by someone not of its makers")
        if relic_place(world, relic) == q.town:
            out.append("the relic is home already")
    if q.kind == "wrong":
        d = roles["deed"]
        if st.get(q.giver, "people") != st.get(d, "b"):
            out.append("a wrong told by someone it was not done to")
        if st.get(roles["doer_elder"], "people") != st.get(d, "a"):
            out.append("amends asked of a people that did not do it")
    if q.kind == "hunger" and "donor" in q.cast:
        d = sim.town_of[q.cast["donor"]]
        pop = int((sim.alive & (sim.home == d)).sum())
        meals = next(s.roles["meals"] for s in q.steps.values() if s.verb == "persuade" and s.roles["what"] == "send")
        if sim.granary[d] - pop * NEED * 8 < meals:
            out.append("the donor cannot spare enough")
    if q.kind == "hunger" and "game" in q.cast:
        h = q.cast["game"]
        meat = st.get(h, "count") * MEAT[st.get(st.get(h, "species"), "size")] * 0.75
        t = sim.town_of[q.town]
        need = int((sim.alive & (sim.home == t)).sum()) * NEED * (D.GOAL_DAYS - sim.granary_days(t))
        if meat < need:
            out.append("the herd has too little meat for the town")
    return out


def _order(q: Quest) -> list[str] | None:
    deps = {sid: {n for alt in s.needs for n in alt} for sid, s in q.steps.items()}
    out, done = [], set()
    while len(out) < len(deps):
        free = [sid for sid, d in deps.items() if sid not in done and d <= done]
        if not free:
            return None
        for sid in free:
            done.add(sid)
            out.append(sid)
    return out


def _walk(reach: np.ndarray, x: int, y: int) -> bool:
    return bool(np.isfinite(reach[y, x]))


def _person(world, pid: object, reach: np.ndarray, *, grown: bool = True, well: bool = True) -> list[str]:
    sim, st = world.sim, world.store
    if not isinstance(pid, str) or pid not in sim.row:
        return [f"{pid} is nobody"]
    i = sim.row[pid]
    out = []
    if not sim.alive[i]:
        out.append(f"{pid} is dead")
    elif well and not hale(sim, i):
        out.append(f"{pid} is sick or hurt")
    if grown and sim.trade[i] == T["child"]:
        out.append(f"{pid} is a child")
    town = sim.towns[int(sim.home[i])]
    if not _walk(reach, st.get(town, "x"), st.get(town, "y")):
        out.append(f"{pid} lives where you cannot walk")
    return out


def _step(world, known: Known, q: Quest, s: Step, reach: np.ndarray) -> list[str]:
    st, sim, life = world.store, world.sim, world.life
    r = s.roles
    out: list[str] = []
    if "person" in r:
        out += _person(world, r["person"], reach, well=s.verb != "accuse")
    if s.at and s.at.startswith("place:") and not _walk(reach, st.get(s.at, "x"), st.get(s.at, "y")):
        out.append("its town cannot be walked to")
    if s.verb == "ask":
        out += _knows(world, known, q, s)
    if s.verb in ("hunt", "face", "lure"):
        h = r["herd"]
        if st.get(h, "count", 0) <= 0:
            out.append("the herd is gone")
        elif not _walk(reach, st.get(h, "x"), st.get(h, "y")):
            out.append("the herd cannot be walked to")
    if s.verb == "gather":
        x, y = r["spot"]
        k = life.plants.index(r["plant"])
        if not life.grows[k, y, x]:
            out.append("the plant does not grow at its spot")
        if not _walk(reach, x, y):
            out.append("the plant's spot cannot be walked to")
        if r.get("item") != "food" and st.get(r["plant"], "kind") != "plant":
            out.append("not a plant")
    if s.verb == "give":
        to = r["to"]
        if str(to).startswith("person:"):
            out += _person(world, to, reach, grown=False, well=to != q.trouble.roles.get("sick"))
        if r.get("favour") and st.get(to, "want") != r["item"]:
            out.append("a favour for something they do not want")
    if s.verb == "persuade" and r["what"] == "come" and sim.trade[sim.row[r["person"]]] != T["healer"]:
        out.append("asked to come and heal, but no healer")
    if s.verb == "search":
        relic, ruin = r["relic"], r["ruin"]
        if st.get(ruin, "type") != "ruin":
            out.append("searching a place that is no ruin")
        if not any(st.get(f, "of") == relic and not st.get(f, "taken") for f in st.where("at", ruin)):
            out.append("the relic does not lie in that ruin")
        if not _walk(reach, st.get(ruin, "x"), st.get(ruin, "y")):
            out.append("the ruin cannot be walked to")
    if s.verb == "take" and relic_place(world, r["relic"]) != r["from"]:
        out.append("the relic is not kept where it would be taken from")
    if s.verb == "carve" and not _walk(reach, st.get(r["at"], "x"), st.get(r["at"], "y")):
        out.append("the place of the wrong cannot be walked to")
    if s.verb == "persuade" and r["what"] == "return" and relic_place(world, r["relic"]) != r["from"]:
        out.append("asked to give back what they do not keep")
    if s.verb == "persuade" and r["what"] == "amends" and st.get(r["person"], "people") != st.get(r["deed"], "a"):
        out.append("amends asked of someone whose people did not do it")
    if s.verb == "give" and str(r.get("item", "")).startswith("relic:") and r["to"] != q.giver:
        out.append("the relic given to someone other than its keeper")
    if s.verb == "lure":
        prey = st.get(st.get(r["herd"], "species"), "eats")
        if not any(str(q.cast.get("prey")) and st.get(q.cast["prey"], "species") == p for p in prey):
            out.append("lured with meat it does not eat")
    return out


def _knows(world, known: Known, q: Quest, s: Step) -> list[str]:
    """The knower truly knows, and you do not know it yet."""
    st, sim = world.store, world.sim
    r = s.roles
    pid, fact, about = r["person"], r["fact"], r["about"]
    trade = st.get(pid, "trade")
    out = []
    if fact == "cure":
        if trade != "healer":
            out.append("asked about a cure, but no healer")
        if st.get(about, "heals") != "fever":
            out.append("the cure does not heal")
        if known.get(about, "heals"):
            out.append("you know the cure already")
    elif fact == "plenty":
        if trade not in D.KNOWERS["plenty"]:
            out.append("asked about plenty, but neither trader nor elder")
        d = sim.town_of[about]
        if sim.granary_days(d) < D.PLENTY_DAYS:
            out.append("the town of plenty has not plenty")
        if known.get(about, "plenty"):
            out.append("you know of the plenty already")
    if fact in D.KNOWERS and not knows(world, pid, fact, about):
        out.append(f"{pid} is asked of {fact} but does not know it")
    if fact == "ground":
        if trade not in D.KNOWERS["ground"]:
            out.append("asked where a herd beds, but neither hunter nor herder")
        if known.knows(about, "ground"):
            out.append("you know its ground already")
    elif fact in ("look", "house", "named"):
        if about != q.trouble.roles["thief"]:
            out.append("a clue to someone who did not do it")
        if fact == "named" and st.get(pid, "house") != st.get(about, "house"):
            out.append("named by someone not of the thief's house")
        if fact != "named" and pid == about:
            out.append("the thief as their own witness")
    elif fact == "whereabouts":
        if not knows(world, pid, "whereabouts", about):
            out.append(f"{pid} is asked where the relic is but does not know")
        if known.get(about, "where"):
            out.append("you know where the relic is already")
    elif fact == "telling":
        side = r.get("side")
        people = st.get(pid, "people")
        if people != st.get(about, "a" if side == "doer" else "b"):
            out.append("a side's telling asked of someone not of that side")
        if not knows(world, pid, "telling", about):
            out.append(f"{pid} does not know the deed")
        if any(known.get(t, "side") == side for t in tellings.tellings_of(known, about)):
            out.append("you have heard that side already")
    elif fact == "side" and pid not in (q.trouble.roles["a"], q.trouble.roles["b"]):
        out.append("a side told by someone not in the quarrel")
    return out


def _clues(world, q: Quest) -> list[str]:
    """The witness's look and the house, together, point to the thief and no one else."""
    st, sim = world.store, world.sim
    thief = q.trouble.roles["thief"]
    if not any(s.roles.get("fact") == "look" for s in q.steps.values()):
        return []
    look = clue_look(world, thief)
    house = st.get(thief, "house")
    fits = [p for p in st.get(house, "members", ()) if sim.alive[sim.row[p]] and clue_look(world, p) == look]
    return [] if fits == [thief] else ["the look and the house fit more than the thief"]


def distance(world, a: str, b: str) -> float:
    st = world.store
    return math.hypot(st.get(a, "x") - st.get(b, "x"), st.get(a, "y") - st.get(b, "y"))
