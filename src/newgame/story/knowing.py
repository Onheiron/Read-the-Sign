"""States of knowing for trying the story: what a player could know at some point of a run.

The quest grammar does nothing for what you already know, so a quest built for a player who
has met the healer or seen the herd is a different graph. ``sample_known`` makes such states
from the world (as sight and talk would have made them) for the validator's sweep.
"""

from __future__ import annotations

from ..core.known import Known, Source
from ..core.rng import stream


def sample_known(world, variant: int) -> Known:
    known = Known(world.land.w, world.land.h)
    if variant == 0:
        return known
    st = world.store
    rng = stream(world.seed, "knowing", variant, world.hour)
    seen = Source("seen", world.hour)
    share = 0.15 * variant
    for pid in st.of_kind("person"):
        if rng.random() < share:
            known.learn(pid, "name", st.get(pid, "name"), seen)
            known.learn(pid, "met", True, seen)
    for hid in st.of_kind("herd"):
        if rng.random() < share:
            known.learn(hid, "ground", (st.get(hid, "home_x"), st.get(hid, "home_y")), seen)
    for pid in st.of_kind("plant"):
        if st.get(pid, "heals") and rng.random() < share:
            known.learn(pid, "heals", st.get(pid, "heals"), seen)
    for tid in st.of_kind("place"):
        if st.get(tid, "type") in ("village", "town") and rng.random() < share:
            known.learn(tid, "plenty", True, Source("told", world.hour, sure=False))
    return known
