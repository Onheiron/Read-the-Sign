"""The land of a site: height, water, rivers, climate and the kind of land on each tile.

A tile is 4 km across. Heights are metres above the sea; water drains by a priority flood
(depressions fill into lakes), rivers grow from the rain that runs into them, climate falls
with height and rain falls on the windward side of the hills.
"""

from __future__ import annotations

import heapq
import math
from dataclasses import dataclass

import numpy as np

from ..core.rng import stream
from . import biomes as B
from .noise import fbm, ridged

SIZE = 96
TILE_KM = 4.0
NEIGHBOURS = ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1))
SHAPES = ("island", "coast", "inland", "highland")
from .biomes import DRY, LAKE_WATER, SEA_WATER  # noqa: F401  (values of Land.water)


@dataclass
class Land:
    w: int
    h: int
    height: np.ndarray      # metres; below 0 under the sea
    water: np.ndarray       # 0 land, 1 sea, 2 lake
    river: np.ndarray       # 0 none, 1 stream, 2 river, 3 great river
    flow: np.ndarray        # index of the tile the water runs to (-1 none)
    temp: np.ndarray        # mean °C over the year
    wet: np.ndarray         # 0 dry .. 1 wet
    biome: np.ndarray       # Biome code
    relief: np.ndarray      # index into biomes.RELIEF
    road: np.ndarray = None  # 1 where a road runs (laid by the folk who live here)  # type: ignore[assignment]

    def __post_init__(self) -> None:
        if self.road is None:
            self.road = np.zeros((self.h, self.w), np.int8)

    def inside(self, x: int, y: int) -> bool:
        return 0 <= x < self.w and 0 <= y < self.h

    def downstream(self, x: int, y: int) -> tuple[int, int] | None:
        i = int(self.flow[y, x])
        return None if i < 0 else (i % self.w, i // self.w)


def _elevation(seed: int, shape: str) -> np.ndarray:
    n = SIZE
    rng = stream(seed, "land", "shape")
    base = fbm(n, n, seed, "land", "base", scale=42)
    ridges = ridged(n, n, seed, "land", "ridges", scale=30)
    where = fbm(n, n, seed, "land", "ranges", scale=56, octaves=3)
    e = 0.55 * base + 0.55 * ridges * np.clip(where * 1.6 - 0.35, 0, 1)
    ys, xs = np.mgrid[0:n, 0:n] / (n - 1)
    if shape == "island":
        cx, cy = rng.uniform(0.4, 0.6), rng.uniform(0.4, 0.6)
        r = np.hypot(xs - cx, ys - cy) + 0.12 * fbm(n, n, seed, "land", "rim", scale=20)
        mask = np.clip(1 - (r / 0.5) ** 2, -1, 1)
    elif shape == "coast":
        a = rng.uniform(0, 2 * math.pi)
        p = (xs - 0.5) * math.cos(a) + (ys - 0.5) * math.sin(a)
        mask = np.clip(0.4 + p * 1.6 + 0.25 * fbm(n, n, seed, "land", "rim", scale=24), -1, 1)
    else:
        mask = np.ones((n, n)) * 0.8
    e = e * 0.75 + mask * 0.55
    if shape == "highland":
        e = e + 0.25
    return e


def _priority_flood(height: np.ndarray, drains: np.ndarray) -> np.ndarray:
    """The height water stands at: every depression filled to its spill point."""
    h, w = height.shape
    filled = np.full_like(height, np.inf)
    heap: list[tuple[float, int, int]] = []
    for y, x in zip(*np.nonzero(drains), strict=True):
        filled[y, x] = height[y, x]
        heapq.heappush(heap, (float(height[y, x]), int(y), int(x)))
    while heap:
        z, y, x = heapq.heappop(heap)
        for dx, dy in NEIGHBOURS:
            nx, ny = x + dx, y + dy
            if 0 <= nx < w and 0 <= ny < h and filled[ny, nx] == np.inf:
                filled[ny, nx] = max(float(height[ny, nx]), z + 0.01)
                heapq.heappush(heap, (float(filled[ny, nx]), ny, nx))
    return filled


def _components(mask: np.ndarray) -> list[list[tuple[int, int]]]:
    h, w = mask.shape
    seen = np.zeros_like(mask, bool)
    out = []
    for y, x in zip(*np.nonzero(mask), strict=True):
        if seen[y, x]:
            continue
        part, todo = [], [(int(x), int(y))]
        seen[y, x] = True
        while todo:
            cx, cy = todo.pop()
            part.append((cx, cy))
            for dx, dy in NEIGHBOURS[:4]:
                nx, ny = cx + dx, cy + dy
                if 0 <= nx < w and 0 <= ny < h and mask[ny, nx] and not seen[ny, nx]:
                    seen[ny, nx] = True
                    todo.append((nx, ny))
        out.append(part)
    return out


def _sea_distance(sea: np.ndarray) -> np.ndarray:
    h, w = sea.shape
    dist = np.full((h, w), 999.0)
    todo = [(int(x), int(y)) for y, x in zip(*np.nonzero(sea), strict=True)]
    for x, y in todo:
        dist[y, x] = 0
    i = 0
    while i < len(todo):
        x, y = todo[i]
        i += 1
        for dx, dy in NEIGHBOURS[:4]:
            nx, ny = x + dx, y + dy
            if 0 <= nx < w and 0 <= ny < h and dist[ny, nx] > dist[y, x] + 1:
                dist[ny, nx] = dist[y, x] + 1
                todo.append((nx, ny))
    return dist


def _mean_temp(mean: float, latitude: float) -> float:
    return mean + 13.0 - 40.0 * math.sin(math.radians(latitude)) ** 2


def build(seed: int, shape: str, latitude: float, mean_temp: float) -> Land:
    n = SIZE
    rng = stream(seed, "land", "scale")
    e = _elevation(seed, shape)
    land_share = {"island": 0.42, "coast": 0.62, "inland": 1.0, "highland": 1.0}[shape]
    sea_level = float(np.quantile(e, 1 - land_share)) if land_share < 1 else float(e.min()) - 0.01
    peak = rng.uniform(1700, 3200) + (1200 if shape == "highland" else 0)
    above = np.clip(e - sea_level, 0, None)
    top = above.max() + 1e-9
    height = np.where(e > sea_level, (above / top) ** 1.35 * peak, (e - sea_level) / (sea_level - e.min() + 1e-9) * 400)
    if shape == "highland":
        height = np.where(height > 0, height + 500, height)
    sea = height <= 0
    edge = np.zeros_like(sea)
    edge[0, :] = edge[-1, :] = edge[:, 0] = edge[:, -1] = True
    drains = sea | edge
    filled = _priority_flood(height, drains)

    water = np.where(sea, 1, 0).astype(np.int8)
    lakes = (filled - height > 3.0) & ~sea
    wet_guess = np.clip(0.2 + 0.5 * fbm(n, n, seed, "land", "rain", scale=34), 0, 1)
    for part in _components(lakes):
        # A basin holds as much lake as its rain keeps against the sun; the rest is dry floor.
        keep = int(len(part) * float(np.clip(np.mean([wet_guess[y, x] for x, y in part]) * 0.7, 0.08, 0.6)))
        if keep < 2:
            continue
        level = sorted(float(height[y, x]) for x, y in part)[keep - 1]
        for x, y in part:
            if height[y, x] <= level:
                water[y, x] = 2
                filled[y, x] = level + 0.01
            else:
                filled[y, x] = height[y, x]
    surface = np.where(water == 2, filled, height)

    # climate
    temp = _mean_temp(mean_temp, latitude) - 6.5 * np.clip(height, 0, None) / 1000.0
    dist = _sea_distance(sea) if sea.any() else np.full((n, n), 60.0)
    wind = 1 if abs(latitude) > 30 else -1       # westerlies or trade winds: whence the rain comes
    upwind = np.zeros_like(height)
    cols = range(n) if wind > 0 else range(n - 1, -1, -1)
    run = np.zeros(n)
    for x in cols:
        run = np.maximum(run * 0.93, np.clip(height[:, x], 0, None))
        upwind[:, x] = run
    shadow = np.clip((upwind - np.clip(height, 0, None)) / 1600.0, 0, 0.6)
    rain_noise = fbm(n, n, seed, "land", "rain", scale=34)
    wet = np.clip(0.12 + 0.55 * np.exp(-dist / 18.0) + 0.38 * rain_noise - 0.65 * shadow
                  + 0.1 * np.clip(height, 0, 2000) / 2000, 0, 1)
    if not sea.any():
        wet = np.clip(wet - 0.05, 0, 1)

    # drainage
    flow = np.full((n, n), -1, np.int64)
    order = sorted(((float(surface[y, x]), y, x) for y in range(n) for x in range(n) if water[y, x] != 1), reverse=True)
    acc = np.where(water == 1, 0.0, 0.3 + wet)
    for z, y, x in order:
        best, target = z, None
        for dx, dy in NEIGHBOURS:
            nx, ny = x + dx, y + dy
            if 0 <= nx < n and 0 <= ny < n and surface[ny, nx] < best:
                best, target = float(surface[ny, nx]), (nx, ny)
        if target is not None:
            flow[y, x] = target[1] * n + target[0]
            acc[target[1], target[0]] += acc[y, x]
    river = np.zeros((n, n), np.int8)
    land = water == 0
    river[land & (acc > 26)] = 1
    river[land & (acc > 110)] = 2
    river[land & (acc > 420)] = 3

    # the land on each tile
    biome = np.full((n, n), B.GRASS, np.int8)
    span = np.zeros_like(height)
    pad = np.pad(height, 2, mode="edge")
    hi = np.full_like(height, -np.inf)
    lo = np.full_like(height, np.inf)
    for dy in range(5):
        for dx in range(5):
            win = pad[dy:dy + n, dx:dx + n]
            hi = np.maximum(hi, win)
            lo = np.minimum(lo, win)
    span = np.clip(hi, 0, None) - np.clip(lo, 0, None)
    relief = np.searchsorted(np.array(B.RELIEF_RANGE), span).astype(np.int8)
    marshy = fbm(n, n, seed, "land", "marsh", scale=10)
    for y in range(n):
        for x in range(n):
            if water[y, x] == 1:
                biome[y, x] = B.SEA
                continue
            if water[y, x] == 2:
                biome[y, x] = B.LAKE
                continue
            t, wt, z = temp[y, x], wet[y, x], height[y, x]
            if t < -9:
                b = B.ICE
            elif relief[y, x] >= 4 and t < 3 or (t < -4 and z > 1400):
                b = B.ROCK
            elif t < -3:
                b = B.TUNDRA
            elif t < 2 and z > 1100:
                b = B.ALPINE
            elif t < 4:
                b = B.BOREAL if wt > 0.35 else B.STEPPE
            elif t < 18:
                b = B.DESERT if wt < 0.12 else B.STEPPE if wt < 0.3 and t < 9 else B.GRASS if wt < 0.46 else B.FOREST
            else:
                b = (B.DESERT if wt < 0.15 else B.SCRUB if wt < 0.3 else B.SAVANNA if wt < 0.5
                     else B.FOREST if wt < 0.72 else B.RAINFOREST)
            near_water = any(
                0 <= x + dx < n and 0 <= y + dy < n and (water[y + dy, x + dx] or river[y + dy, x + dx] >= 2)
                for dx, dy in NEIGHBOURS
            )
            if near_water and z < 80 and relief[y, x] == 0 and wt > 0.5 and t > -3 and marshy[y, x] > 0.55:
                b = B.MARSH
            if z < 25 and any(0 <= x + dx < n and 0 <= y + dy < n and water[y + dy, x + dx] == 1 for dx, dy in NEIGHBOURS):
                b = B.SHORE if t > -3 else b
            biome[y, x] = b
    return Land(n, n, height.astype(np.float32), water, river, flow, temp.astype(np.float32),
                wet.astype(np.float32), biome, relief)
