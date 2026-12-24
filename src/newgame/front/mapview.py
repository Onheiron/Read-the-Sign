"""The map as you know it, in text: only what you saw, never the land itself."""

from __future__ import annotations

from ..core.actions import View
from ..core.known import BROAD, OUTLINE

GLYPH = "~≈.\",T%;:_'t-^n*"     # by biome code
PLACE = {"peak": "A", "lake": "O", "spring": "o", "fork": "Y", "mouth": "V", "falls": "F", "cave": "C", "village": "v", "town": "T"}


def render(view: View, width: int = 48, height: int = 22) -> list[str]:
    km = view.known.map
    x, y = view.here
    left = max(0, min(km.w - width, x - width // 2))
    top = max(0, min(km.h - height, y - height // 2))
    places = {(view.known.get(e, "x"), view.known.get(e, "y")): PLACE[view.known.get(e, "type")]
              for e in view.known.of_kind("place") if view.known.get(e, "x") is not None}
    rows = []
    for ty in range(top, min(km.h, top + height)):
        row = []
        for tx in range(left, min(km.w, left + width)):
            d = int(km.detail[ty, tx])
            if (tx, ty) == (x, y):
                ch = "@"
            elif (tx, ty) in places:
                ch = places[(tx, ty)]
            elif d >= BROAD:
                ch = "=" if km.river[ty, tx] >= 2 else "#" if km.road[ty, tx] else GLYPH[int(km.biome[ty, tx])]
            elif d >= OUTLINE:
                ch = "^" if float(km.height[ty, tx]) > 1200 else "·"
            else:
                ch = " "
            row.append(ch)
        rows.append("".join(row).rstrip())
    return rows
