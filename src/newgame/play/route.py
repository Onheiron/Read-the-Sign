"""Ways across the land: what a tile costs to cross, as you know it or as it is."""

from __future__ import annotations

import heapq
import math

import numpy as np

from ..core.known import Known
from ..gen import biomes as B
from ..gen.land import NEIGHBOURS

UNKNOWN_HOURS = 1.4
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


def known_cost(known: Known, x: int, y: int, nx: int, ny: int) -> float | None:
    km = known.map
    diag = x != nx and y != ny
    if km.detail[ny, nx] < 2:
        return UNKNOWN_HOURS * (1.41 if diag else 1.0)
    rise = float(km.height[ny, nx] - km.height[y, x]) if not np.isnan(km.height[y, x]) else 0.0
    h = step_hours(int(km.biome[ny, nx]), int(km.river[ny, nx]), rise, diag, bool(km.road[ny, nx] and km.road[y, x]))
    if h is not None and km.walked[ny, nx]:
        h *= 0.9
    return h


def plan(known: Known, start: tuple[int, int], goal: tuple[int, int], limit: int = 40000) -> tuple[list[tuple[int, int]], float] | None:
    """The quickest way you know of, as tiles after the start, and its hours."""
    w, h = known.map.w, known.map.h
    gx, gy = goal
    frontier = [(0.0, 0.0, start)]
    came: dict[tuple[int, int], tuple[int, int] | None] = {start: None}
    cost = {start: 0.0}
    n = 0
    while frontier and n < limit:
        _, c, cur = heapq.heappop(frontier)
        n += 1
        if cur == goal:
            path = []
            while cur != start:
                path.append(cur)
                cur = came[cur]
            return path[::-1], c
        if c > cost[cur]:
            continue
        x, y = cur
        for dx, dy in NEIGHBOURS:
            nx, ny = x + dx, y + dy
            if not (0 <= nx < w and 0 <= ny < h):
                continue
            step = known_cost(known, x, y, nx, ny)
            if step is None:
                continue
            nc = c + step
            if nc < cost.get((nx, ny), math.inf):
                cost[(nx, ny)] = nc
                came[(nx, ny)] = cur
                heapq.heappush(frontier, (nc + 0.9 * max(abs(gx - nx), abs(gy - ny)), nc, (nx, ny)))
    return None
