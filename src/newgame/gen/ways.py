"""What it costs to cross the land, as it truly is: the one rule for walking.

Play plans on what you know with the same costs (``play.route``); the story checks that a
place can be reached at all (``reachable``) before it sends you there.
"""

from __future__ import annotations

import heapq

import numpy as np

from . import biomes as B
from .land import NEIGHBOURS, Land

FORD = {1: 0.3, 2: 1.0, 3: 3.0}        # hours to get over a stream, a river, a great river
STEEP = 1500.0                         # metres a tile you cannot climb
ROAD_HOURS = 0.8                       # a road across a tile, on the flat


def step_hours(biome: int, river: int, rise: float, diagonal: bool, road: bool = False) -> float | None:
    base = B.BIOMES[biome].hours
    if base is None:
        return None
    if abs(rise) > STEEP:
        return None
    if road:
        base = min(base, ROAD_HOURS)
    h = base * (1.41 if diagonal else 1.0)
    h += max(rise, 0.0) / 600.0 + max(-rise, 0.0) / 1800.0
    return h + FORD.get(river, 0.0) * (0.5 if road else 1.0)


def hours_from(land: Land, start: tuple[int, int]) -> np.ndarray:
    """Hours of walking from ``start`` to every tile by the quickest way (inf where none goes)."""
    best = np.full((land.h, land.w), np.inf)
    sx, sy = start
    best[sy, sx] = 0.0
    todo = [(0.0, sx, sy)]
    while todo:
        d, x, y = heapq.heappop(todo)
        if d > best[y, x]:
            continue
        for dx, dy in NEIGHBOURS:
            nx, ny = x + dx, y + dy
            if not land.inside(nx, ny):
                continue
            h = step_hours(int(land.biome[ny, nx]), int(land.river[ny, nx]),
                           float(land.height[ny, nx] - land.height[y, x]), dx != 0 and dy != 0,
                           bool(land.road[ny, nx] and land.road[y, x]))
            if h is None or d + h >= best[ny, nx]:
                continue
            best[ny, nx] = d + h
            heapq.heappush(todo, (d + h, nx, ny))
    return best
