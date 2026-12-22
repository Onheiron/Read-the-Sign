"""The ship's screens in the HUD (M11): the bridge with a map of the star system, the scan of a planet with a map of its
surface and the sites where your help is needed. The scenes (ship.py) say what is there; this module only draws.

A scene that draws itself has `hud_draw(f, x, y, w, h, chosen)` (`chosen`: the label of the choice under the cursor, so the
map follows it) and `hud_top()` (the header's second and third rows).
"""

from __future__ import annotations

import math

from . import marks
from .hud_map import LAND
from .hud_panels import Row, _draw_row
from .system import KINDS, MAP_H, MAP_W, Body, Site, System
from .ui.frame import Frame, wrap

STAR_STYLE = {"white": "Mp", "yellow": "S", "orange": "Mh", "red": "Mk", "blue": "Mr", "blue-white": "Mr"}


def kind_style(body: Body) -> str:
    return KINDS[body.kind][0]


def where(body: Body, days: float) -> float:
    """Where a planet is on its orbit after `days` of the ship's time (its year in days)."""
    return body.angle + 2 * math.pi * days / max(1, body.planet.year_days)


def system_map(f: Frame, x: int, y: int, w: int, h: int, sysm: System, days: float, chosen: int | None) -> None:
    """The star at the middle, the orbits as dotted ellipses, each planet where it is now, the chosen one marked and named."""
    cx, cy = x + w // 2, y + h // 2
    rx, ry = w / 2 - 2, h / 2 - 0.6
    n = len(sysm.bodies)
    for i in range(n):
        t = (i + 1.2) / (n + 0.2)
        steps = max(8, int(2 * math.pi * math.sqrt((rx * rx + ry * ry * 4) / 2) * t / 3.2))  # a dot every three cells or so
        for k in range(steps):
            a = 2 * math.pi * k / steps
            f.put(round(cx + rx * t * math.cos(a)), round(cy + ry * t * math.sin(a)), "·", "d")
    stars = [s for s in sysm.stars if s.kind != "wide"]
    glyph = "✶" if len(stars) == 1 else "✶✶"
    f.put(cx - len(glyph) // 2, cy, glyph, STAR_STYLE.get(_colour(stars[0]), "S"))
    wide = next((s for s in sysm.stars if s.kind == "wide"), None)
    if wide is not None:  # a far companion, out past the last orbit
        f.put(x + w - 3, y, "✧", STAR_STYLE.get(_colour(wide), "S"))
    if getattr(sysm, "hole", None) is not None:  # a black hole, out past everything: a ring round nothing
        f.put(x + 2, y + h - 1, "◯", "a")
    label = None
    for i, b in enumerate(sysm.bodies):
        t = (i + 1.2) / (n + 0.2)
        a = where(b, days)
        px, py = round(cx + rx * t * math.cos(a)), round(cy + ry * t * math.sin(a))
        if i == chosen:
            f.put(px, py, "●", "Mu")
            label = (px, py, b)
        else:
            f.put(px, py, "●", kind_style(b))
    if label is not None:  # the chosen planet's name beside it, on the side with room
        px, py, b = label
        name = f" {b.name} "
        lx = px + 2 if px + 2 + len(name) < x + w else px - 1 - len(name)
        f.put(lx, py, name, "t")


def _colour(star) -> str:
    return next((c for c in STAR_STYLE if c in str(star.colour)), "yellow")


def surface_map(f: Frame, x: int, y: int, w: int, h: int, body: Body, chosen: int | None, sites: tuple[Site, ...]) -> None:
    """The planet's whole surface (longitude across, latitude down), each cell as the land it is, the sites as numbers."""
    s = body.surface
    w, h = min(w, MAP_W), min(h, MAP_H)
    for row in range(h):
        sy = row * MAP_H // h
        for col in range(w):
            sx = col * MAP_W // w
            glyph, style = LAND.get(s.biome[sy][sx], ("?", ""))
            f.put(x + col, y + row, glyph, style + ("." if s.biome[sy][sx] == "ocean" else ""))
    for site in sites:
        col, row = site.cell[0] * w // MAP_W, site.cell[1] * h // MAP_H
        f.put(x + col, y + row, str(site.index + 1), "Mu" if site.index == chosen else "Mq")


def card(f: Frame, x: int, y: int, w: int, h: int, rows: list[Row]) -> None:
    for i, row in enumerate(rows[:h]):
        _draw_row(f, x, y + i, row, w)


def para(text: str, width: int, style: str = "") -> list[Row]:
    return [[(line, style)] for line in wrap(text, width)]


def heading(text: str, width: int) -> Row:
    """A section of a ship's screen, in the ship's colour (the HUD rehaul)."""
    return [("◆ ", "Cv"), (marks.plain(text).upper(), "Cv"), (" " + "─" * max(0, width - len(marks.plain(text)) - 3), "d")]
