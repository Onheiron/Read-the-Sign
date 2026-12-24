"""What a person truly knows: one answer, read by the casting, the validator and the talk.

A healer knows which plants ease a fever; a trader or an elder knows which towns have food to
spare; a hunter or a herder knows where the beasts bed down, if it is near enough their town.
"""

from __future__ import annotations

import math

from ..data import quests as D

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
    raise ValueError(f"no truth for {fact!r}")
