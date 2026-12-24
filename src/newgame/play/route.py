"""Ways across the land: what a tile costs to cross, as you know it or as it is.

The costs of every step from every tile you know are worked out at once (``grid``), with the
same rule as the land's own (``gen.ways.step_hours``): a tile you have not seen well is taken
as open land, one you walked is a little quicker. ``ways`` finds the quickest way to many
places in one search; ``plan`` to one.
"""

from __future__ import annotations

import heapq
import math

import numpy as np

from ..core.known import Known
from ..gen import biomes as B
from ..gen.land import NEIGHBOURS
from ..gen.ways import FORD, ROAD_HOURS, STEEP, step_hours  # noqa: F401  (walk reads FORD and step_hours here)

UNKNOWN_HOURS = 1.4
BASE = np.array([np.nan if b.hours is None else b.hours for b in B.BIOMES])
FORDS = np.array([FORD.get(r, 0.0) for r in range(max(FORD) + 1)])


def grid(known: Known) -> np.ndarray:
    """Hours of a step from each tile in each of the eight ways (inf where you cannot go): shape (8, h, w)."""
    km = known.map
    h, w = km.h, km.w
    out = np.full((8, h, w), np.inf)
    height = km.height
    for d, (dx, dy) in enumerate(NEIGHBOURS):
        ys0, ys1 = max(0, -dy), h - max(0, dy)
        xs0, xs1 = max(0, -dx), w - max(0, dx)
        src = (slice(ys0, ys1), slice(xs0, xs1))
        dst = (slice(ys0 + dy, ys1 + dy), slice(xs0 + dx, xs1 + dx))
        diag = 1.41 if dx and dy else 1.0
        here_h, there_h = height[src], height[dst]
        rise = np.where(np.isnan(here_h), 0.0, there_h - here_h)
        rise = np.nan_to_num(rise, nan=0.0)
        base = BASE[km.biome[dst]]
        road = (km.road[dst] > 0) & (km.road[src] > 0)
        base = np.where(road, np.minimum(base, ROAD_HOURS), base)
        cost = base * diag + np.maximum(rise, 0.0) / 600.0 + np.maximum(-rise, 0.0) / 1800.0
        cost = cost + FORDS[np.clip(km.river[dst], 0, len(FORDS) - 1)] * np.where(road, 0.5, 1.0)
        cost = np.where(np.isnan(cost) | (np.abs(rise) > STEEP), np.inf, cost)
        cost = np.where(km.walked[dst], cost * 0.9, cost)
        cost = np.where(km.detail[dst] < 2, UNKNOWN_HOURS * diag, cost)
        out[d][src] = cost
    return out


def ways(known: Known, start: tuple[int, int], goals: set[tuple[int, int]], costs: np.ndarray | None = None,
         limit: int = 40000) -> dict[tuple[int, int], tuple[list[tuple[int, int]], float]]:
    """The quickest way you know of to each goal, as tiles after the start and its hours (goals never reached are left out)."""
    costs = grid(known) if costs is None else costs
    w, h = known.map.w, known.map.h
    best = {start: 0.0}
    came: dict[tuple[int, int], tuple[int, int]] = {}
    todo = [(0.0, start)]
    left = set(goals) - {start}
    out = {}
    n = 0
    while todo and left and n < limit:
        c, cur = heapq.heappop(todo)
        n += 1
        if c > best[cur]:
            continue
        if cur in left:
            left.discard(cur)
            out[cur] = (_path(came, start, cur), c)
        x, y = cur
        for d, (dx, dy) in enumerate(NEIGHBOURS):
            nx, ny = x + dx, y + dy
            if not (0 <= nx < w and 0 <= ny < h):
                continue
            nc = c + costs[d, y, x]
            if nc < best.get((nx, ny), math.inf):
                best[(nx, ny)] = nc
                came[(nx, ny)] = cur
                heapq.heappush(todo, (nc, (nx, ny)))
    return out


def plan(known: Known, start: tuple[int, int], goal: tuple[int, int], costs: np.ndarray | None = None,
         limit: int = 40000) -> tuple[list[tuple[int, int]], float] | None:
    """The quickest way you know of to one place, as tiles after the start, and its hours."""
    costs = grid(known) if costs is None else costs
    w, h = known.map.w, known.map.h
    gx, gy = goal
    best = {start: 0.0}
    came: dict[tuple[int, int], tuple[int, int]] = {}
    todo = [(0.0, 0.0, start)]
    n = 0
    while todo and n < limit:
        _, c, cur = heapq.heappop(todo)
        n += 1
        if cur == goal:
            return _path(came, start, cur), c
        if c > best[cur]:
            continue
        x, y = cur
        for d, (dx, dy) in enumerate(NEIGHBOURS):
            nx, ny = x + dx, y + dy
            if not (0 <= nx < w and 0 <= ny < h):
                continue
            nc = c + costs[d, y, x]
            if nc < best.get((nx, ny), math.inf):
                best[(nx, ny)] = nc
                came[(nx, ny)] = cur
                heapq.heappush(todo, (nc + 0.9 * max(abs(gx - nx), abs(gy - ny)), nc, (nx, ny)))
    return None


def _path(came: dict, start: tuple[int, int], cur: tuple[int, int]) -> list[tuple[int, int]]:
    path = []
    while cur != start:
        path.append(cur)
        cur = came[cur]
    return path[::-1]
