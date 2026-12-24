"""The folk of a site: the towns the history left standing, the roads between, houses, names, trades.

Which towns stand, whose they are and who else lives in them comes from the past
(gen.history). Roads are the quickest ways between neighbours, laid on the land. Each town is
a place entity (type village or town) and holds houses; a house is a family of one people: a
couple, their children, sometimes an old parent, named in their own tongue. Every person is
an entity with a name, an age, kin, a people and a trade.
"""

from __future__ import annotations

import heapq
import math
import random

import numpy as np

from ..core.known import BROAD
from ..core.rng import stream
from ..core.store import Store
from ..data import folk as D
from . import biomes as B
from .land import NEIGHBOURS, Land
from .tongue import Namer



def score(land: Land) -> np.ndarray:
    """How good each tile is to build a town on (-1e9 where none can stand)."""
    fert = np.array([D.FERTILE.get(b.name, 0.0) for b in B.BIOMES])[land.biome]
    pad = np.pad(fert, 2)
    around = sum(pad[2 + dy:2 + dy + land.h, 2 + dx:2 + dx + land.w] for dy in range(-2, 3) for dx in range(-2, 3))
    near_river = np.zeros_like(around)
    r = np.pad(land.river > 0, 1)
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            near_river = np.maximum(near_river, r[1 + dy:1 + dy + land.h, 1 + dx:1 + dx + land.w])
    w = np.pad(land.water > 0, 2)
    near_water = np.zeros_like(around)
    for dy in range(-2, 3):
        for dx in range(-2, 3):
            near_water = np.maximum(near_water, w[2 + dy:2 + dy + land.h, 2 + dx:2 + dx + land.w])
    score = around + near_river * 14 + near_water * 8 - land.relief * 10 - np.clip(land.height, 0, None) / 120
    banned = np.isin(land.biome, [B.CODE[b] for b in D.NO_TOWN]) | (land.water > 0) | (land.river >= 2)
    score[banned] = -1e9
    score[:3, :] = score[-3:, :] = score[:, :3] = score[:, -3:] = -1e9
    return score


def _route(land: Land, a: tuple[int, int], b: tuple[int, int]) -> tuple[list[tuple[int, int]], float] | None:
    frontier = [(0.0, 0.0, a)]
    came: dict[tuple[int, int], tuple[int, int]] = {}
    cost = {a: 0.0}
    while frontier:
        _, c, cur = heapq.heappop(frontier)
        if cur == b:
            path = [cur]
            while cur != a:
                cur = came[cur]
                path.append(cur)
            return path[::-1], c
        if c > cost[cur]:
            continue
        x, y = cur
        for dx, dy in NEIGHBOURS:
            nx, ny = x + dx, y + dy
            if not land.inside(nx, ny) or land.water[ny, nx]:
                continue
            base = B.BIOMES[int(land.biome[ny, nx])].hours
            rise = float(land.height[ny, nx] - land.height[y, x])
            if base is None or abs(rise) > 900:
                continue
            step = (0.5 if land.road[ny, nx] else base) * (1.41 if dx and dy else 1.0)
            step += max(rise, 0) / 400 + abs(rise) / 2000 + int(land.river[ny, nx]) * 1.5
            nc = c + step
            if nc < cost.get((nx, ny), math.inf):
                cost[(nx, ny)] = nc
                came[(nx, ny)] = cur
                heapq.heappush(frontier, (nc + 0.5 * max(abs(b[0] - nx), abs(b[1] - ny)), nc, (nx, ny)))
    return None


def _roads(land: Land, towns: list[tuple[int, int, float]]) -> list[tuple[int, int, float]]:
    """Join every town to its nearest neighbours (a spanning tree and a few more), and lay the roads."""
    pairs = sorted((math.dist(a[:2], b[:2]), i, j) for i, a in enumerate(towns) for j, b in enumerate(towns) if i < j)
    group = list(range(len(towns)))

    def root(i: int) -> int:
        while group[i] != i:
            group[i] = group[group[i]]
            i = group[i]
        return i

    links: list[tuple[int, int, float]] = []
    degree = [0] * len(towns)
    for d, i, j in pairs:
        joined = root(i) == root(j)
        if joined and (d > 22 or degree[i] >= 2 or degree[j] >= 2):
            continue
        found = _route(land, towns[i][:2], towns[j][:2])
        if found is None:
            continue
        path, hours = found
        for x, y in path:
            land.road[y, x] = 1
        group[root(i)] = root(j)
        degree[i] += 1
        degree[j] += 1
        links.append((i, j, hours))
    return links


def _people(seed: int, store: Store, town: str, pop: int, rng: random.Random, namers: dict[str, Namer],
            trades: list[str], shares: list[tuple[str, float]]) -> None:
    left = pop
    houses = []
    while left > 0:
        people = rng.choices([p for p, _ in shares], weights=[w for _, w in shares])[0]
        name = namers[people]
        hid = store.new("house", town=town, name=name(2), people=people)
        houses.append(hid)
        size = min(left, rng.choice((2, 3, 4, 4, 5, 5, 6, 7)))
        left -= size
        members: list[str] = []
        if size == 1 or rng.random() < 0.06:
            members.append(store.new("person", name=name(), sex=rng.choice("fm"), age=rng.randint(45, 80), house=hid, town=town,
                                     people=people))
            left += size - 1
            store.set(hid, "members", tuple(members))
            continue
        a_age = rng.randint(20, 55)
        man = store.new("person", name=name(), sex="m", age=a_age + rng.randint(-4, 6), house=hid, town=town, people=people)
        woman = store.new("person", name=name(), sex="f", age=a_age, house=hid, town=town, people=people)
        store.set(man, "spouse", woman)
        store.set(woman, "spouse", man)
        members += [man, woman]
        for _ in range(size - 2):
            if a_age > 45 and rng.random() < 0.35:
                old = store.new("person", name=name(), sex=rng.choice("fm"), age=a_age + rng.randint(22, 30), house=hid, town=town,
                                people=people)
                store.set(rng.choice((man, woman)), "parent", old)
                members.append(old)
                continue
            child_age = rng.randint(0, max(0, min(a_age - 17, 30)))
            child = store.new("person", name=name(), sex=rng.choice("fm"), age=child_age, house=hid, town=town,
                              mother=woman, father=man, people=people)
            members.append(child)
        store.set(hid, "members", tuple(members))
    # trades: the eldest hale adult leads, then the trades the land round allows
    folk = [p for h in houses for p in store.get(h, "members", ())]
    adults = sorted((p for p in folk if store.get(p, "age") >= D.GROWN), key=lambda p: -store.get(p, "age"))
    for p in folk:
        store.set(p, "trade", "child" if store.get(p, "age") < D.GROWN else "")
    main = shares[0][0]
    elder = next((p for p in adults if store.get(p, "age") < 78 and store.get(p, "people") == main),
                 next((p for p in adults if store.get(p, "age") < 78), adults[0] if adults else None))
    if elder:
        store.set(elder, "trade", "elder")
        store.set(town, "elder", elder)
    working = [p for p in adults if store.get(p, "trade") == "" and store.get(p, "age") < D.OLD]
    rng.shuffle(working)
    shares = [(t, D.TRADES[t][0]) for t in trades]
    total = sum(s for _, s in shares)
    i = 0
    for t, s in shares:
        n = max(1, round(len(working) * s / total)) if t in ("healer", "trader") or s / total > 0.05 else round(len(working) * s / total)
        for p in working[i:i + n]:
            store.set(p, "trade", t)
        i += n
    for p in working[i:]:
        store.set(p, "trade", "farmer")
    for p in adults:
        if store.get(p, "trade") == "":
            store.set(p, "trade", "old")
    store.set(town, "houses", tuple(houses))


def build(seed: int, land: Land, store: Store, namers: dict[str, Namer], history) -> dict[int, str]:
    """The towns standing now, peopled; returns each history site's town id."""
    rng = stream(seed, "folk")
    sites = history.living()
    towns = [(s.x, s.y, s.score) for s in sites]
    links = _roads(land, towns)
    game = any(store.get(s, "diet") in ("grazer", "browser") for s in store.of_kind("species"))
    ids = []
    best = max((s for *_, s in towns), default=1.0)
    for i, (x, y, s) in enumerate(towns):
        site = sites[i]
        pop = int(np.clip(6 + 60 * (s / best) ** 3 + site.size * 4 + rng.uniform(-8, 12), 16, 110))
        near = land.biome[max(0, y - 3):y + 4, max(0, x - 3):x + 4]
        water = bool((land.water[max(0, y - 2):y + 3, max(0, x - 2):x + 3] > 0).any() or land.river[max(0, y - 1):y + 2, max(0, x - 1):x + 2].any())
        has = {
            "fields": bool(np.isin(near, [B.GRASS, B.SAVANNA, B.FOREST, B.STEPPE, B.SHORE]).any()),
            "grazing": bool(np.isin(near, [B.GRASS, B.SAVANNA, B.STEPPE, B.TUNDRA, B.ALPINE]).any()),
            "game": game, "water": water, "road": any(i in (a, b) for a, b, _ in links), "": True,
        }
        trades = [t for t, (_, need) in D.TRADES.items() if has[need]]
        shares = [(site.people, 1.0 - sum(site.mix.values())), *sorted(site.mix.items())]
        tid = store.new("place", type="town" if pop >= 75 else "village", x=x, y=y, height=round(float(land.height[y, x])),
                        seen_by=BROAD, size="great" if pop >= 100 else "middling", name=site.name, people=site.people,
                        hidden=("name", "elder", "houses", "pop", "people", "founded", "names", "older", "mix"), pop=pop)
        ids.append(tid)
        _people(seed, store, tid, pop, stream(seed, "folk", "people", i), namers, trades, shares)
    for a, b, hours in links:
        store.new("road", a=ids[a], b=ids[b], hours=round(hours, 1))
    _wants(seed, store)
    return {s.i: ids[k] for k, s in enumerate(sites)}


def _wants(seed: int, store: Store) -> None:
    """What each grown person values: a plant of the land (to eat or for its use), or meat."""
    rng = stream(seed, "folk", "wants")
    plants = [p for p in store.of_kind("plant") if store.get(p, "food") == "good" or store.get(p, "heals")]
    for p in store.of_kind("person"):
        if store.get(p, "trade") == "child":
            continue
        store.set(p, "want", "meat" if not plants or rng.random() < 0.3 else rng.choice(plants))
