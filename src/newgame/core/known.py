"""What the player knows: a store of its own, every fact with where it came from.

Nothing the player reads is drawn from the world. Perception and telling copy facts from
the world (or from someone's beliefs) into Known, with a Source: how, when, from whom and
whether it is sure. The map is known tile by tile, as a copy of what was seen.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

import numpy as np

from .store import Store

# How well a tile is known: its shape against the sky, what kind of land, the land itself.
UNKNOWN, OUTLINE, BROAD, CLOSE = -1, 1, 2, 3


@dataclass(frozen=True)
class Source:
    how: str            # seen, walked, told, read, scan, guessed
    hour: float
    by: str = ""        # who told it, or what was read
    sure: bool = True


class KnownMap:
    """A copy of the land as far as it was seen."""

    def __init__(self, w: int, h: int) -> None:
        self.w, self.h = w, h
        self.detail = np.full((h, w), UNKNOWN, np.int8)
        self.biome = np.full((h, w), -1, np.int8)
        self.height = np.full((h, w), np.nan, np.float32)
        self.water = np.full((h, w), -1, np.int8)
        self.river = np.zeros((h, w), np.int8)
        self.road = np.zeros((h, w), np.int8)
        self.seen = np.full((h, w), -1.0, np.float32)
        self.walked = np.zeros((h, w), bool)

    def known(self, x: int, y: int) -> bool:
        return bool(self.detail[y, x] >= OUTLINE)

    def see(self, x: int, y: int, detail: int, hour: float, *, height: float, biome: int, water: int,
            river: int, road: int = 0) -> bool:
        """Learn a tile as seen at this detail; True if anything new was learnt."""
        new = detail > self.detail[y, x]
        if new:
            self.detail[y, x] = detail
        self.height[y, x] = height
        if detail >= BROAD:
            new = new or self.biome[y, x] != biome
            self.biome[y, x] = biome
            self.water[y, x] = water
            self.river[y, x] = max(int(self.river[y, x]), river)
            new = new or road > self.road[y, x]
            self.road[y, x] = max(int(self.road[y, x]), road)
        self.seen[y, x] = hour
        return bool(new)

    def dump(self) -> dict[str, Any]:
        return {k: getattr(self, k).tolist() for k in ("detail", "biome", "height", "water", "river", "road", "seen", "walked")}


class Known:
    def __init__(self, w: int, h: int) -> None:
        self.store = Store()
        self.source: dict[tuple[str, str], Source] = {}
        self.map = KnownMap(w, h)
        self.told: dict[str, float] = {}    # what the narrator said, and when

    def learn(self, eid: str, attr: str, value: Any, src: Source) -> bool:
        """Learn one fact; True if it is new or changed. A sure fact is not undone by a rumour."""
        old = self.source.get((eid, attr))
        if old is not None and old.sure and not src.sure:
            return False
        before = self.store.get(eid, attr, _MISSING) if eid in self.store else _MISSING
        if eid not in self.store:
            self.store.put(eid)
        self.store.set(eid, attr, value)
        self.source[(eid, attr)] = src
        return before != value

    def knows(self, eid: str, attr: str = "kind") -> bool:
        return eid in self.store and self.store.get(eid, attr, _MISSING) is not _MISSING

    def get(self, eid: str, attr: str, default: Any = None) -> Any:
        return self.store.get(eid, attr, default)

    def of_kind(self, kind: str) -> list[str]:
        return self.store.of_kind(kind)

    def when(self, eid: str, attr: str = "kind") -> Source | None:
        return self.source.get((eid, attr))

    def dump(self) -> dict[str, Any]:
        return {"store": self.store.dump(), "told": self.told,
                "source": [[e, a, asdict(s)] for (e, a), s in self.source.items()], "map": self.map.dump()}


_MISSING = object()
