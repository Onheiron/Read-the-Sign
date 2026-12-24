"""The peoples of a site: each with its own tongue, looks, customs, craft and age.

A people is an entity of kind "people". Its tongue makes its names (towns, persons, relics),
so two peoples' words never sound alike. What it makes and how it lives follows the land
round its first seat; how far it has come (stone, bronze, iron) is climbed in its history
(gen.history), as the land allows. The ones who were here before are a people too, gone,
with a tongue no one speaks: only their ruins are left.
"""

from __future__ import annotations

import random

import numpy as np

from ..core.rng import stream
from ..core.store import Store
from ..data import peoples as D
from . import biomes as B
from .land import Land
from .tongue import Namer, make

GRASSY = (B.GRASS, B.SAVANNA, B.STEPPE)
WOODED = (B.FOREST, B.RAINFOREST, B.BOREAL)


def namer(seed: int, key: str, used: dict[str, None]) -> Namer:
    """A people's namer: its own tongue, its own stream, names never given twice on the site."""
    n = Namer(make(seed, key), stream(seed, "names", key))
    n.used = used
    return n


def make_peoples(seed: int, store: Store, count: int, used: dict[str, None]) -> tuple[list[str], dict[str, Namer]]:
    """The living peoples (``people:0`` speaks the tongue the land's things are named in) and the ones before."""
    rng = stream(seed, "peoples")
    builds, skins, features = (rng.sample(D.BUILDS, count), rng.sample(D.SKINS, count), rng.sample(D.FEATURES, count))
    greetings, burials = rng.sample(D.GREETINGS, count), rng.sample(D.BURIALS, count)
    ids, namers = [], {}
    for i in range(count):
        key = f"people:{i}"
        name = namer(seed, key, used)
        pid = store.new("people", name=name(2), tongue=key, build=builds[i], skin=skins[i], feature=features[i],
                        greeting=greetings[i], burial=burials[i], level="stone", gone=False)
        assert pid == key
        ids.append(pid)
        namers[pid] = name
    gone = store.new("people", name="", tongue="people:gone", gone=True, look=rng.choice(D.GONE_LOOK))
    namers[gone] = namer(seed, "people:gone", used)
    store.set(gone, "name", namers[gone](2))
    return ids, namers


def _around(land: Land, x: int, y: int, r: int) -> np.ndarray:
    return land.biome[max(0, y - r):y + r + 1, max(0, x - r):x + r + 1]


def land_has(land: Land, x: int, y: int) -> set[str]:
    """What the land round a seat gives: river, grass, wood, hills, shore, grazing."""
    near = _around(land, x, y, 4)
    has = set()
    if land.river[max(0, y - 2):y + 3, max(0, x - 2):x + 3].any():
        has.add("river")
    if np.isin(near, GRASSY).any():
        has |= {"grass", "grazing"}
    if np.isin(near, (B.TUNDRA, B.ALPINE)).any():
        has.add("grazing")
    if np.isin(near, WOODED).any():
        has.add("wood")
    if (land.relief[max(0, y - 6):y + 7, max(0, x - 6):x + 7] >= 2).any() or np.isin(_around(land, x, y, 6), (B.ROCK,)).any():
        has.add("hills")
    if np.isin(near, (B.SHORE,)).any() or (land.water[max(0, y - 3):y + 4, max(0, x - 3):x + 4] == 1).any():
        has.add("shore")
    return has


def settle(seed: int, land: Land, store: Store, pid: str, seat: tuple[int, int]) -> None:
    """A people at its first seat: what the land there teaches its hands, its dress, its sacred place."""
    rng = stream(seed, "peoples", pid, "seat")
    x, y = seat
    has = land_has(land, x, y)
    crafts = [c for need, c in D.CRAFTS if need in has] or ["weaving"]
    store.set(pid, "craft", rng.choice(crafts))
    store.set(pid, "land", tuple(sorted(has)))
    t = float(land.temp[y, x])
    store.set(pid, "dress", rng.choice(D.DRESS["cold" if t < 6 else "hot" if t > 22 else "mild"]))
    places = [e for e in store.of_kind("place") if store.get(e, "type") in D.SACRED]
    if places:
        kinds = list(dict.fromkeys(store.get(e, "type") for e in places))
        kind = rng.choice(kinds)
        best = min((e for e in places if store.get(e, "type") == kind),
                   key=lambda e: (store.get(e, "x") - x) ** 2 + (store.get(e, "y") - y) ** 2)
        store.set(pid, "sacred", best)
    homes(store, pid)


def can_learn(store: Store, pid: str, years: int) -> str:
    """The next age a people could reach now, or "" (the land or the years do not allow it yet)."""
    level = store.get(pid, "level")
    i = D.LEVELS.index(level)
    if i + 1 >= len(D.LEVELS):
        return ""
    nxt = D.LEVELS[i + 1]
    has = set(store.get(pid, "land", ()))
    if years < D.LEARN_AFTER[nxt] or not all(n in has for n in D.NEEDS[nxt]):
        return ""
    return nxt


def homes(store: Store, pid: str) -> None:
    level = store.get(pid, "level")
    has = store.get(pid, "land", ())
    word = next((D.HOMES[(level, h)] for h in ("grazing" if store.get(pid, "craft") == "leatherwork" else "", "wood",
                                                 "grass", "hills", "") if (level, h) in D.HOMES and (not h or h in has)),
                D.HOMES[("stone", "")])
    store.set(pid, "homes", word)


def relic_kind(store: Store, pid: str, rng: random.Random) -> tuple[str, str]:
    """What a people would make as its great thing: its craft's, or its age's."""
    craft, level = store.get(pid, "craft"), store.get(pid, "level")
    fits = [(what, gloss) for what, by, gloss in D.RELICS if craft in by or level in by]
    return rng.choice(fits or [("staff", "the staff of the elders")])
