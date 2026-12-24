"""The director: what happens on the road is read from the world; the director only says when.

What can happen on a trip is what is truly there: a trader of the sim on the road you walk, a
herd crossing ahead, a hunter of the wild that has your scent, the empty walls of a ruin by the
way, a stone. The director picks among what is near and lets it through only when the pacing
allows: some hours between two moments, a longer calm after a danger, fewer on a way you have
walked before (you no longer look up at it), and a pity timer so a long walk is not empty.
Nothing it says is new in the world; it only lets you meet what the world already holds.
"""

from __future__ import annotations

import math

from ..core.actions import Beat
from ..core.known import Source
from ..core.rng import stream
from ..sim.engine import TRADES

GAP = 4.0           # walking hours between two moments
CALM = 10.0         # after a danger
PITY = 12.0         # this long with nothing, and the next thing near is let through
NEAR = 2            # tiles: what is this close can be met
WALKED = 0.35       # chance kept on a way you have walked before
BASE = 0.55         # chance a moment near you is let through
SAME = 48.0         # hours before the same herd or person can be met again
WEIGHT = {"trader": 3.0, "hunter": 2.5, "herd": 1.5, "ruin": 1.0}


class Director:
    def __init__(self, seed: int) -> None:
        self.seed = seed
        self.last = -1e9            # the walking hour of the last moment
        self.calm = 0.0
        self.walked = 0.0           # walking hours since the trip began, summed over trips
        self.met: dict[str, float] = {}

    def step(self, game, hours: float, was_walked: bool) -> tuple[list[Beat], bool]:
        """After a tile walked: the moment to tell, if any, and whether the trip stops for it."""
        self.walked += hours
        since = self.walked - self.last
        if since < GAP + self.calm:
            return [], False
        rng = stream(self.seed, "director", round(self.walked * 4))
        options = self._near(game)
        if not options:
            return [], False
        chance = BASE * (WALKED if was_walked else 1.0)
        if since < PITY and rng.random() > chance:
            return [], False
        total = sum(WEIGHT[o[0]] for o in options)
        pick = rng.random() * total
        for kind, eid in options:
            pick -= WEIGHT[kind]
            if pick <= 0:
                break
        self.last, self.calm = self.walked, CALM if kind == "hunter" else 0.0
        self.met[eid] = game.world.hour
        return MOMENTS[kind](game, eid)

    def _near(self, game) -> list[tuple[str, str]]:
        world = game.world
        st, sim = world.store, world.sim
        x, y = world.you()
        hour = world.hour
        out: list[tuple[str, str]] = []

        def fresh(eid: str) -> bool:
            return hour - self.met.get(eid, -1e9) >= SAME

        for i, trip in sim.trips.items():
            pid = sim.ids[i]
            if not fresh(pid) or trip.why != "trade":
                continue
            a, b = sim.towns[trip.frm], sim.towns[trip.to]
            f = min(1.0, max(0.0, (hour - trip.left) / max(1.0, trip.arrive - trip.left)))
            px = st.get(a, "x") + (st.get(b, "x") - st.get(a, "x")) * f
            py = st.get(a, "y") + (st.get(b, "y") - st.get(a, "y")) * f
            if math.hypot(px - x, py - y) <= NEAR + 1:
                out.append(("trader", pid))
        for h in st.of_kind("herd"):
            if st.get(h, "count", 0) <= 0 or not fresh(h):
                continue
            if max(abs(st.get(h, "x") - x), abs(st.get(h, "y") - y)) > NEAR:
                continue
            sid = st.get(h, "species")
            if st.get(sid, "diet") == "hunter" and st.get(sid, "temper") == "bold":
                out.append(("hunter", h))
            elif st.get(sid, "diet") in ("grazer", "browser"):
                out.append(("herd", h))
        for p in st.of_kind("place"):
            if st.get(p, "type") == "ruin" and fresh(p) and max(abs(st.get(p, "x") - x), abs(st.get(p, "y") - y)) == 1:
                out.append(("ruin", p))
        return out


def _trader(game, pid: str) -> tuple[list[Beat], bool]:
    world, known = game.world, game.known
    st, sim = world.store, world.sim
    trip = sim.trips[sim.row[pid]]
    seen = Source("seen", world.hour)
    said = Source("told", world.hour, by=pid)
    known.learn(pid, "met", True, seen)
    for attr in ("name", "sex", "town", "people"):
        known.learn(pid, attr, st.get(pid, attr), said if attr != "sex" else seen)
    known.learn(pid, "trade", TRADES[int(sim.trade[sim.row[pid]])], said)
    to = sim.towns[trip.to]
    for attr in ("name", "type", "x", "y"):
        if not known.get(to, attr):
            known.learn(to, attr, st.get(to, attr), said)
    known.learn(to, "kind", "place", said)
    people = st.get(pid, "people")
    if people:
        known.learn(f"tongue:{people}", "heard", int(known.get(f"tongue:{people}", "heard") or 0) + 1,
                    Source("heard", world.hour))
    return [Beat("road.trader", {"name": str(st.get(pid, "name")), "to": str(st.get(to, "name")),
                                 "load": "heavy" if trip.carry > 10 else "light", "key": pid})], False


def _herd(game, h: str) -> tuple[list[Beat], bool]:
    st = game.world.store
    sid = st.get(h, "species")
    return [Beat("road.herd", {"name": str(game.known.get(sid, "name") or "beasts"), "many": "yes" if st.get(h, "count") > 6
                               else "no", "key": h})], False


def _hunter(game, h: str) -> tuple[list[Beat], bool]:
    """A hunter of the wild has your scent: you stop, and wait for it to lose interest."""
    st = game.world.store
    sid = st.get(h, "species")
    game.apply_hours(1.0)
    return [Beat("road.hunter", {"name": str(game.known.get(sid, "name") or "a beast"), "size": str(st.get(sid, "size")),
                                 "key": h})], True


def _ruin(game, p: str) -> tuple[list[Beat], bool]:
    k = game.known
    return [Beat("road.ruin", {"fate": str(k.get(p, "fate") or ""), "name": str(k.get(p, "name") or ""), "key": p})], False


MOMENTS = {"trader": _trader, "herd": _herd, "hunter": _hunter, "ruin": _ruin}
