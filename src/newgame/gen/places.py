"""The places of the land worth walking to: peaks, lakes, springs, falls, river forks and mouths, caves.

Each is an entity of kind "place" in the world store, with the detail you need to see it
by (a peak shows against the sky from far off; a spring only close by).
"""

from __future__ import annotations

import numpy as np

from ..core.known import BROAD, CLOSE, OUTLINE
from ..core.rng import stream
from ..core.store import Store
from . import biomes as B
from .land import NEIGHBOURS, Land, _components

CAP = {"peak": 8, "lake": 8, "spring": 5, "fork": 4, "mouth": 4, "falls": 4, "cave": 3}
SEEN_BY = {"peak": OUTLINE, "lake": BROAD, "falls": BROAD, "fork": BROAD, "mouth": BROAD, "spring": CLOSE, "cave": CLOSE}


def _apart(spots: list[tuple[int, int]], x: int, y: int, gap: int) -> bool:
    return all(max(abs(x - a), abs(y - b)) >= gap for a, b in spots)


def _size(value: float, cuts: tuple[float, float]) -> str:
    return "small" if value < cuts[0] else "middling" if value < cuts[1] else "great"


def find(seed: int, land: Land, store: Store) -> None:
    n = land.w
    hgt = land.height
    found: dict[str, list[tuple[int, int]]] = {k: [] for k in SEEN_BY}

    def add(kind: str, x: int, y: int, gap: int, **attrs: object) -> None:
        if len(found[kind]) < CAP[kind] and _apart(found[kind], x, y, gap):
            found[kind].append((x, y))
            store.new("place", type=kind, x=x, y=y, height=round(float(hgt[y, x])), seen_by=SEEN_BY[kind], **attrs)

    # peaks: the highest point within 5 tiles, standing well above the land round it
    pad = np.pad(hgt, 6, mode="edge")
    cand = []
    for y in range(n):
        for x in range(n):
            z = float(hgt[y, x])
            if z < 500 or land.water[y, x]:
                continue
            win = pad[y + 1:y + 12, x + 1:x + 12]
            if z >= win.max() and z - float(pad[y:y + 13, x:x + 13].min()) > 300:
                cand.append((z, x, y))
    for z, x, y in sorted(cand, reverse=True)[:9]:
        add("peak", x, y, 6, size=_size(z, (1200, 2400)))

    # lakes
    for part in sorted(_components(land.water == 2), key=len, reverse=True)[:8]:
        if len(part) < 2:
            continue
        cx = sum(p[0] for p in part) / len(part)
        cy = sum(p[1] for p in part) / len(part)
        x, y = min(part, key=lambda p: (p[0] - cx) ** 2 + (p[1] - cy) ** 2)
        add("lake", x, y, 3, size=_size(len(part), (12, 80)), area=len(part))

    # rivers: where they rise, fork, fall and meet the sea
    inflow = np.zeros((n, n), np.int8)
    for y in range(n):
        for x in range(n):
            if land.river[y, x]:
                d = land.downstream(x, y)
                if d and land.river[d[1], d[0]]:
                    inflow[d[1], d[0]] += 1
    rng = stream(seed, "places")
    for y in range(n):
        for x in range(n):
            r = int(land.river[y, x])
            if not r:
                continue
            d = land.downstream(x, y)
            if inflow[y, x] == 0 and hgt[y, x] > 200:
                add("spring", x, y, 12)
            if inflow[y, x] >= 2 and r >= 2:
                add("fork", x, y, 8, size=_size(r, (2, 3)))
            if d and land.water[d[1], d[0]] == 1 and r >= 2:
                add("mouth", x, y, 6, size=_size(r, (2, 3)))
            if d and hgt[y, x] - hgt[d[1], d[0]] > 150 and r >= 2:
                add("falls", x, y, 6, size=_size(float(hgt[y, x] - hgt[d[1], d[0]]), (220, 450)), drop=round(float(hgt[y, x] - hgt[d[1], d[0]])))

    # caves in steep rock or hill country
    hills = [(x, y) for y in range(n) for x in range(n)
             if land.relief[y, x] >= 2 and land.biome[y, x] not in (B.SEA, B.LAKE, B.ICE)]
    rng.shuffle(hills)
    for x, y in hills[:40]:
        if len(found["cave"]) >= 3:
            break
        steep = max(abs(float(hgt[y, x] - hgt[y + dy, x + dx])) for dx, dy in NEIGHBOURS
                    if 0 <= x + dx < n and 0 <= y + dy < n)
        if steep > 250:
            add("cave", x, y, 10)
