"""What a person truly knows: one answer, read by the casting, the validator and the talk.

A healer knows which plants ease a fever; a trader or an elder knows which towns have food to
spare; a hunter or a herder knows where the beasts bed down, if it is near enough their town.
"""

from __future__ import annotations

import math

from ..data import quests as D
from . import tellings

GROUND_REACH = 12       # a hunter knows the grounds this many tiles round their town


def knows(world, pid: str, fact: str, about: str) -> bool:
    st, sim = world.store, world.sim
    trade = st.get(pid, "trade")
    if fact == "cure":
        return trade in D.KNOWERS["cure"] and st.get(about, "heals") == "fever"
    if fact == "plenty":
        return trade in D.KNOWERS["plenty"] and sim.granary_days(sim.town_of[about]) >= D.PLENTY_DAYS
    if fact == "ground":
        town = st.get(pid, "town")
        far = math.hypot(st.get(about, "home_x") - st.get(town, "x"), st.get(about, "home_y") - st.get(town, "y"))
        return trade in D.KNOWERS["ground"] and far <= GROUND_REACH
    if fact == "telling":
        return trade != "child" and tellings.knows(world, pid, about)
    if fact == "whereabouts":
        return trade != "child" and bool(where_known_by(world, pid, about))
    raise ValueError(f"no truth for {fact!r}")


def relic_place(world, relic: str) -> str:
    """Where a relic is now: "you" if you carry it, else the town or ruin it lies in."""
    st = world.store
    if any(st.get(i, "of") == relic and st.get(i, "count", 0) > 0 for i in st.where("holder", "you")):
        return "you"
    return st.get(relic, "at")


def where_known_by(world, pid: str, relic: str) -> str:
    """Where this person would say a relic is ("" if they do not know): the holders see it in their hall;
    the makers' old ones know the deed that carried it off or lost it."""
    st = world.store
    at = st.get(relic, "at")
    if st.get(at, "type") in ("village", "town") and st.get(pid, "town") == at:
        return at
    taken = st.get(relic, "taken")
    if taken and st.get(pid, "people") in (st.get(relic, "made_by"), st.get(taken, "a")) and tellings.knows(world, pid, taken):
        return at
    return ""
