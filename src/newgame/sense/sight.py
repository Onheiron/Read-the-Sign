"""Seeing: what lies in your line of sight is copied from the world into Known.

Rays go out from your eye over the land. A tile is in sight when its top stands above
every angle the rays met before it, after the planet's curve has dropped it away. Woods
hide what lies behind and below them. How well you see a tile depends on its distance,
the light, the weather and your Perception: close by you see the land itself, further
what kind of land it is, far off only its shape against the sky.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from ..core.known import BROAD, CLOSE, OUTLINE, Known, Source
from ..gen import biomes as B
from ..gen.biomes import SEA_WATER
from ..gen.climate import warmth, weather
from ..gen.land import TILE_KM
from ..gen.life import awake

EYE = 1.7
RAYS = 720
MAX_TILES = 40
CANOPY = np.array([b.canopy for b in B.BIOMES], np.float32)
# How far (tiles) each weather lets you see at all, and see land by kind.
WEATHER_RANGE = {"clear": 40, "cloud": 30, "rain": 5, "storm": 3, "fog": 1.2, "snow": 3}


@dataclass
class Sight:
    """What one look saw: every tile in sight, and what was learnt for the first time."""
    visible: list[tuple[int, int, int]] = field(default_factory=list)   # x, y, detail
    learned: list[tuple[int, int, int]] = field(default_factory=list)  # seen better than before
    new_places: list[str] = field(default_factory=list)
    new_plants: list[str] = field(default_factory=list)                # plants seen for the first time
    herds: list[str] = field(default_factory=list)                     # herds in sight, not seen of late
    folk: str = ""                                                     # the town you stand in, if what folk do changed
    sky: dict[str, object] = field(default_factory=dict)              # what changed in the sky
    here_changed: bool = False


def _reach(light: float, wx: str, perception: int, careful: bool) -> tuple[float, float, float]:
    """(see at all, see the kind of land, see the land itself), in tiles."""
    far = WEATHER_RANGE[wx]
    if light < 0.15:
        far = min(far, 1.5 + light * 20)
    elif light < 0.5:
        far = min(far, 6 + light * 30)
    bonus = (perception - 3) * 0.12 + (0.25 if careful else 0)
    broad = min(far, (6.5 + 2.0 * (perception - 3)) * min(1.0, light + 0.25) * (1.3 if careful else 1.0))
    close = min(far, 1.5 + max(0.0, bonus) * 4)
    return max(far * (1 + bonus * 0.5), 1.0), max(broad, 1.0), max(close, 1.0)


def line_of_sight(world, x: int, y: int, reach: float) -> list[tuple[int, int, float]]:
    """Tiles in sight from (x, y) within ``reach`` tiles, with their distance in tiles."""
    land = world.land
    n = land.w
    ground = np.clip(land.height, 0, None)
    top = ground + CANOPY[land.biome]
    here = int(land.biome[y, x])
    eye = float(ground[y, x]) + EYE
    in_wood = B.BIOMES[here].wooded
    radius_m = world.planet.radius_km * 1000.0
    angles = np.linspace(0, 2 * math.pi, RAYS, endpoint=False)
    dx, dy = np.cos(angles), np.sin(angles)
    best = np.full(RAYS, -np.inf)
    seen: dict[tuple[int, int], float] = {(x, y): 0.0}
    steps = np.arange(0.5, min(reach, MAX_TILES) + 0.01, 0.5)
    for r in steps:
        px = np.rint(x + dx * r).astype(int)
        py = np.rint(y + dy * r).astype(int)
        ok = (px >= 0) & (px < n) & (py >= 0) & (py < n) & ~((px == x) & (py == y))
        pxc, pyc = np.clip(px, 0, n - 1), np.clip(py, 0, n - 1)
        dist = r * TILE_KM * 1000.0
        drop = dist * dist / (2 * radius_m)
        t = top[pyc, pxc] - eye - drop
        g = ground[pyc, pxc] - eye - drop
        # Seen if the tile's top rises over what was in the way; inside woods only the next trees are.
        visible = ok & ((t / dist >= best) | (r <= 1.5))
        if in_wood and r > 1.0:
            visible &= g / dist >= best + 0.002
        for i in np.nonzero(visible)[0]:
            key = (int(px[i]), int(py[i]))
            if key not in seen:
                seen[key] = float(r)
        best = np.maximum(best, np.where(ok, t / dist, best))
    return [(tx, ty, d) for (tx, ty), d in seen.items()]


def look(world, known: Known, perception: int, careful: bool = False) -> Sight:
    """Look about from where you stand; copy what you see into Known."""
    x, y = world.you()
    hour = world.hour
    sky = world.sky()
    wx = weather(world, x, y, hour)
    far, broad, close = _reach(sky.light, wx, perception, careful)
    land = world.land
    sight = Sight()
    src = Source("seen", hour)
    known.learn("you", "hour_seen", hour, src)
    known.learn("you", "x", x, src)
    known.learn("you", "y", y, src)
    for tx, ty, d in line_of_sight(world, x, y, far):
        detail = CLOSE if d <= close else BROAD if d <= broad else OUTLINE
        if detail == OUTLINE and land.relief[ty, tx] == 0 and land.water[ty, tx] != SEA_WATER and d > 3:
            continue    # flat land far off is no shape against the sky: only the sea's line is
        if known.map.see(tx, ty, detail, hour, height=float(land.height[ty, tx]), biome=int(land.biome[ty, tx]),
                         water=int(land.water[ty, tx]), river=int(land.river[ty, tx]) if detail >= BROAD else 0,
                         road=int(land.road[ty, tx]) if detail >= BROAD else 0):
            sight.learned.append((tx, ty, detail))
        sight.visible.append((tx, ty, detail))
    in_sight = {(tx, ty): det for tx, ty, det in sight.visible}
    for eid in world.store.of_kind("place"):
        px, py = world.store.get(eid, "x"), world.store.get(eid, "y")
        det = in_sight.get((px, py), 0)
        if det >= world.store.get(eid, "seen_by") and not known.knows(eid, "x"):
            hidden = world.store.get(eid, "hidden", ())
            for attr, value in world.store.attrs(eid).items():
                if attr not in ("seen_by", "hidden") and attr not in hidden:
                    known.learn(eid, attr, value, src)
            sight.new_places.append(eid)
    _life(world, known, sight, in_sight, broad, sky.period, src)
    _folk(world, known, sight, x, y, src)
    # the sky as you see it now; only what changed is news
    for attr, value in (("period", sky.period), ("weather", wx), ("season", sky.season)):
        if known.learn("sky", attr, value, src):
            sight.sky[attr] = value
    up = any(el > 2 and lit > 0.08 for el, lit in sky.moons) and sky.period in ("night", "dusk")
    if known.learn("sky", "moon", up, src) and up:
        sight.sky["moons"] = "up"
    feel = _feel(warmth(world, x, y, hour))
    was = known.get("sky", "warmth")
    if was is None or abs(_FEELS.index(feel) - _FEELS.index(was)) >= 2 or "period" in sight.sky and feel != was:
        known.learn("sky", "warmth", feel, src)
        sight.sky["warmth"] = feel
    sight.here_changed = known.learn("you", "on", int(land.biome[y, x]), src) | known.learn(
        "you", "relief", int(land.relief[y, x]), src)
    return sight


PLANT_LOOKS = ("name", "form", "noun", "layer", "leaf", "colour", "bloom", "bears", "tall")
BEAST_LOOKS = ("name", "size", "legs", "cover", "feature", "active", "diet")
HERD_AGAIN = 6.0        # hours before a herd you saw is news again


def _life(world, known: Known, sight: Sight, in_sight: dict, broad: float, period: str, src: Source) -> None:
    """Plants on the tiles you see well; herds that are about where you can see them. Names on sight."""
    st, life = world.store, world.life
    x, y = world.you()
    for (tx, ty), det in in_sight.items():
        if det < CLOSE:
            continue
        for pid in life.on(tx, ty):
            if not known.knows(pid, "name"):
                for attr in PLANT_LOOKS:
                    known.learn(pid, attr, st.get(pid, attr), src)
                sight.new_plants.append(pid)
    here = tuple(life.plants[k] for k in np.nonzero(life.grows[:, y, x])[0])
    for pid in here:
        if not known.knows(pid, "name"):
            for attr in PLANT_LOOKS:
                known.learn(pid, attr, st.get(pid, attr), src)
            sight.new_plants.append(pid)
    known.learn(f"tile:{x},{y}", "plants", here, src)
    for hid in st.of_kind("herd"):
        n = st.get(hid, "count")
        hx, hy = st.get(hid, "x"), st.get(hid, "y")
        if n <= 0 or (hx, hy) not in in_sight or math.hypot(hx - x, hy - y) > broad:
            continue
        sid = st.get(hid, "species")
        if not awake(st.get(sid, "active"), period):
            continue
        for attr in BEAST_LOOKS:
            known.learn(sid, attr, st.get(sid, attr), src)
        last = known.get(hid, "seen", -99.0)
        known.learn(hid, "species", sid, src)
        known.learn(hid, "x", hx, src)
        known.learn(hid, "y", hy, src)
        known.learn(hid, "count", n, src)
        known.learn(hid, "seen", world.hour, src)
        if world.hour - last >= HERD_AGAIN:
            sight.herds.append(hid)


def _folk(world, known: Known, sight: Sight, x: int, y: int, src: Source) -> None:
    """In a town you see who is about and what the town is doing."""
    st, sim = world.store, world.sim
    here = [e for e in st.where("x", x) if st.get(e, "y") == y and st.get(e, "type") in ("village", "town")]
    if not here or sim is None:
        return
    tid = here[0]
    t = sim.town_of[tid]
    counts = sim.busy(t)
    if known.learn(tid, "busy", counts, src):
        sight.folk = tid
    faces = []
    present = sim.present(t)
    kept = [sim.row[p] for p in known.get(tid, "faces", ()) if sim.row[p] in present]
    sought = [i for i in present if hour_since(known, sim.ids[i]) < 3]
    for i in list(dict.fromkeys(sought + kept + present))[:FACES + len(sought)]:
        pid = sim.ids[i]
        for attr, value in sim.looks(i).items():
            known.learn(pid, attr, value, src)
        faces.append(pid)
    known.learn(tid, "faces", tuple(faces), src)


FACES = 4


def hour_since(known: Known, pid: str) -> float:
    """Hours since you asked for someone by name (they stay with you a while)."""
    at = known.get(pid, "sought")
    return 99.0 if at is None else known.get("you", "hour_seen", 0.0) - at

FEEL = ((-15, "bitter"), (-3, "freezing"), (5, "cold"), (12, "cool"), (20, "mild"), (27, "warm"), (34, "hot"))


_FEELS = [w for _, w in FEEL] + ["scorching"]


def _feel(celsius: float) -> str:
    for limit, word in FEEL:
        if celsius < limit:
            return word
    return "scorching"
