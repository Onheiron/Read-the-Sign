"""The view: what you see now, told from what you know.

It reads only Known (the tiles the last look learnt are named by position; their kind,
height and water are read from Known's own copy of the map). Land is told by what it is
and where it lies; only what was learnt is told, so a view you know says nothing has changed.
"""

from __future__ import annotations

import math
from collections import Counter, defaultdict
from typing import Any

from ..core.actions import View
from ..core.known import BROAD, OUTLINE
from ..data.words import NOUN
from ..data.words import RELIEF as RELIEF_WORDS
from ..gen.biomes import BIOMES, LAKE_WATER, RELIEF, SEA_WATER

SECTORS = ("north", "northeast", "east", "southeast", "south", "southwest", "west", "northwest")
BANDS = ((3.0, "near"), (10.0, "mid"), (999.0, "far"))
RIVER_SIZE = {1: "stream", 2: "river", 3: "great river"}

Moment = tuple[str, dict[str, Any]]


def sector(x: int, y: int, tx: int, ty: int) -> int:
    angle = math.degrees(math.atan2(-(ty - y), tx - x))
    return round(((90 - angle) % 360) / 45) % 8


def band(d: float) -> str:
    for limit, name in BANDS:
        if d <= limit:
            return name
    return "far"


def where(sectors: list[int]) -> str:
    s = sorted(set(sectors))
    if len(s) >= 6:
        return "all around"
    names = [SECTORS[i] for i in s]
    if len(names) == 1:
        return f"to the {names[0]}"
    return "to the " + ", ".join(names[:-1]) + " and " + names[-1]


def _class(view: View, tx: int, ty: int, detail: int) -> str | None:
    km = view.known.map
    if detail >= BROAD:
        return BIOMES[int(km.biome[ty, tx])].name
    hx, hy = view.here
    rise = float(km.height[ty, tx]) - float(km.height[hy, hx])
    if km.water[ty, tx] == SEA_WATER or float(km.height[ty, tx]) <= 0:
        return "sea"
    if rise > 1200:
        return "mountains"
    if rise > 250:
        return "heights"
    return None


def noun(view: View, cls: str) -> str | tuple[str, ...]:
    """The one word this body uses for a kind of land, so the same land is always called the same."""
    return view.known.get("lexicon", cls) or NOUN.get(cls, (cls,))


def here(view: View) -> Moment:
    known = view.known
    x, y = view.here
    km = known.map
    b = BIOMES[int(km.biome[y, x])].name
    r = int(km.river[y, x])
    by = ""
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            nx, ny = x + dx, y + dy
            if 0 <= nx < km.w and 0 <= ny < km.h and km.water[ny, nx] in (SEA_WATER, LAKE_WATER):
                by = "sea" if km.water[ny, nx] == SEA_WATER else "lake"
    relief = RELIEF[int(known.get("you", "relief", 0))]
    river = {0: "none", 1: "stream", 2: "river", 3: "great"}[r]
    return "here", {"biome": b, "noun": noun(view, b), "relief": RELIEF_WORDS[relief], "river": river, "by": by,
                    "period": known.get("sky", "period", "day")}


def around(view: View, learned: list[tuple[int, int, int]]) -> list[Moment]:
    """Moments for the land learnt in this look, the widest first, at most five."""
    x, y = view.here
    km = view.known.map
    groups: dict[str, list[int]] = defaultdict(list)
    counts: Counter[str] = Counter()
    nearest: dict[str, float] = {}
    rivers: dict[int, list[tuple[int, int, float]]] = defaultdict(list)
    for tx, ty, detail in learned:
        if (tx, ty) == (x, y):
            continue
        d = math.hypot(tx - x, ty - y)
        cls = _class(view, tx, ty, detail)
        if cls is not None:
            groups[cls].append(sector(x, y, tx, ty))
            counts[cls] += 1
            nearest[cls] = min(nearest.get(cls, 999.0), d)
        if detail >= BROAD and km.river[ty, tx]:
            rivers[int(km.river[ty, tx])].append((tx, ty, d))
    out: list[Moment] = []
    told = view.known.told
    underfoot = BIOMES[int(km.biome[y, x])].name
    for cls, _n in counts.most_common():
        secs = groups[cls]
        b = band(nearest[cls])
        # The land you stand on, or a kind told a short while ago, is no news unless it is far off.
        if b != "far" and (cls == underfoot or view.hour - told.get(f"land:{cls}", -99.0) < 6.0):
            continue
        told[f"land:{cls}"] = view.hour
        common = [s for s, c in Counter(secs).items() if c >= max(2, len(secs) // 8)]
        if not common:
            continue
        out.append(("land", {"cls": cls, "noun": noun(view, cls), "where": where(common), "band": b}))
        if len(out) >= 4:
            break
    for size in sorted(rivers, reverse=True)[:1]:
        tiles = rivers[size]
        secs = [sector(x, y, tx, ty) for tx, ty, _ in tiles]
        near = min(d for *_, d in tiles)
        ends = sorted({secs[0], secs[-1]})
        course = f"from the {SECTORS[ends[0]]} to the {SECTORS[ends[-1]]}" if len(ends) > 1 else f"to the {SECTORS[ends[0]]}"
        out.append(("river", {"size": RIVER_SIZE[size], "course": course, "close": "yes" if near <= 1.5 else "no"}))
    return out


def place(view: View, eid: str) -> Moment:
    k = view.known
    x, y = view.here
    px, py = k.get(eid, "x"), k.get(eid, "y")
    d = math.hypot(px - x, py - y)
    w = "close by" if d < 1 else where([sector(x, y, px, py)])
    return "place", {"type": k.get(eid, "type"), "size": k.get(eid, "size", "middling"), "where": w, "band": band(d),
                     "fate": str(k.get(eid, "fate") or ""), "look": str(k.get(eid, "look") or ""), "key": eid}


def outline_only(detail: int) -> bool:
    return detail == OUTLINE
