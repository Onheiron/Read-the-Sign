"""The journal's Map (Carlo: "the world map in ascii, rebuilt from what you visited and saw, with the places, the area
where you think you are; navigable with the arrows; with a legend").

Only what the run told you is drawn: land you walked (bright) or saw (dim), rivers and roads on it, the places you know
(seen, noted, read on a sign, told the way), camps you saw, your lander, the steps of the quest you know where to find,
the slopes you could not climb and the last way you walked. Where you are is a point when you are sure of it, a patch
when you are lost (`state.unsure`). Places you were only told of (which way, not where) are listed, never drawn.
A tile is two characters wide, so the land keeps its shape. The map is data turned into cells; it never writes prose."""

from __future__ import annotations

import math

from . import marks, mind, plan, twists
from .ui.frame import Frame, fit, wrap

LAND = {"ocean": ("~", "Mo"), "lake": ("~", "Mr"), "beach": (".", "Ms"), "desert": (":", "Ms"), "grassland": ('"', "Mg"),
        "forest": ("%", "Mf"), "jungle": ("&", "Mf"), "taiga": ("y", "Mt"), "tundra": ("-", "Mi"), "swamp": (",", "Mx"),
        "hills": ("n", "Mh"), "mountain": ("^", "Mm"), "peak": ("A", "Mp"), "glacier": ("*", "Mi"),
        "savanna": (";", "Mv"), "badlands": ("=", "Mb"), "mangrove": ("$", "Mx")}
PLACE = {"village": "v", "town": "T", "ruin": "R", "stone": "I", "signpost": "+"}
LEGEND_PLACES = [("@", "Mu", "you"), ("  ", "Mz", "where you may be"), ("v", "Mq", "village"), ("T", "Mq", "town"),
                 ("R", "Mq", "ruin"), ("I", "Mq", "standing stone"), ("+", "Mq", "signpost"), ("c", "Mq", "camp"),
                 ("L", "Mq", "your lander"), ("!", "Mk", "the way on (quest)"), ("x", "Mk", "a slope you could not climb"),
                 ("▒", "Mk", "what spreads over the land (quest)")]
LEGEND_LAND = [("~", "Mo", "sea"), ("~", "Mr", "river, lake"), ("#", "Mn", "road"), ('"', "Mg", "grassland"),
               ("%", "Mf", "forest"), ("&", "Mf", "jungle"), ("y", "Mt", "taiga"), ("-", "Mi", "tundra"), (",", "Mx", "swamp"),
               (".", "Ms", "shore"), (":", "Ms", "desert"), ("n", "Mh", "hills"), ("^", "Mm", "mountains"), ("A", "Mp", "peaks"),
               (";", "Mv", "savanna"), ("=", "Mb", "badlands"), ("$", "Mx", "mangrove"), ("*", "Mi", "glacier")]
SIDE = 32  # the legend's column, when the window is wide enough for it
WIDE = 84


def sure(ws) -> bool:
    return ws.state.unsure == 0


def quest_spots(ws) -> dict[tuple[int, int], object]:
    """Steps of the quest open now whose place you know (a material step has no place)."""
    sg = getattr(ws, "saga", None)
    if sg is None:
        return {}
    return {tuple(n.pos): n for n in sg.open_next() if n.pos is not None and n.key[0] != "have" and ws.located(tuple(n.pos))}


def cell(ws, pos, quest: dict, last: set) -> tuple[str, str]:
    """What a tile shows: (glyph, style). Blank where you know nothing."""
    world, st = ws.world, ws.state
    x, y = pos
    known = ws.knows_tile(pos)
    lm = world.landmarks.get(pos)
    place = lm is not None and (bool(known) or mind.knows_place(st, pos))  # a village you saw is on the map
    if lm is not None and not place and plan.orbit_only(st, pos):
        return "?", "Mq"  # M36: a mark on the scan: somebody lives, or lived, there
    if not known and plan.charted(st):
        known = "charted"  # M36: the land as the scan charted it, dimmer than what you saw
    if pos in quest:
        return "!", "Mk"
    if pos == tuple(world.start) and (known or place):
        return "L", "Mq"
    if place:
        return PLACE.get(lm.kind, "?"), "Mq"
    if not known:
        return " ", ""
    spread = twists.map_glyph(ws, pos)  # M23: the fire, the blight, the crystal, where you have seen the land
    if spread is not None:
        return spread
    if f"{x},{y}" in st.blocked:
        return "x", "Mk"
    if pos in world.camps:
        return "c", "Mq"
    dim = "" if known == "walked" else "."
    if known == "charted" and pos not in last:
        style = LAND.get(world.biome_at(x, y), ("?", ""))[1]
        glyph = "#" if pos in world.roads else "~" if pos in world.river_at and world.biome_at(x, y) not in ("ocean", "lake") \
            else LAND.get(world.biome_at(x, y), ("?", ""))[0]
        return glyph, (style + "." if style else "")
    biome = world.biome_at(x, y)
    if pos in world.roads:
        glyph, style = "#", "Mn"
    elif pos in world.river_at and biome not in ("ocean", "lake"):
        glyph, style = "~", "Mr"
    else:
        glyph, style = LAND.get(biome, ("?", ""))
    if pos in last:
        return glyph, "Mw"
    return glyph, style + dim if style else ""


def label(ws, pos) -> str:
    """What the tile is, as far as you know it (no plant is named here: the map does not look at the land for you)."""
    world = ws.world
    lm = world.landmarks.get(pos)
    if lm is not None and ws.located(pos):
        return "a signpost" if lm.kind == "signpost" else ws.place_label(pos)
    if pos == tuple(world.start):
        return "your lander"
    if pos in world.camps:
        return "a roadside camp"
    biome = world.biome_at(*pos)
    land = f"the {marks.tag('land', biome, biome)}"
    river = world.river_at.get(pos)
    if pos in world.roads:
        land = f"the road through {land}"
    if river is not None and biome not in ("ocean", "lake"):
        land += f", by the {river.name}"
    return land


def cursor_text(ws, pos) -> str:
    """One line about the tile under the cursor: what it is, how you know it, which way and how far you think it is."""
    st = ws.state
    here = tuple(ws.pos)
    if pos == here and sure(ws):
        return f"You are here: {ws.place_label(here)}."
    known = ws.knows_tile(pos)
    lm = ws.world.landmarks.get(pos)
    if not known and not (lm is not None and mind.knows_place(st, pos)):
        d = ws.world.bearing(here, pos)
        return f"Land you have never seen{', to the ' + d if d else ''}."
    what = marks.cap(label(ws, pos))
    how = {"walked": "you walked here", "seen": "seen from afar"}.get(known, "you know where it is")
    out = f"{what}: {how}"
    if pos != here:
        path = ws._plan(pos)
        if path:
            hours, exact = mind.guess(ws, path) if mind.on() else (ws._hours(path), True)
            out += f"; {mind.say(hours, exact)} on foot, to the {ws.world.bearing(here, pos)}"
    if st.unsure and math.dist(pos, here) <= st.unsure + 0.5:
        out += "; you may be about here"
    quest = quest_spots(ws).get(pos)
    if quest is not None:
        out += f". The way on: {marks.uncap(quest.text)}"
    return out + "."


def heard(ws) -> list[str]:
    """Places you were only told of: which way, never where (so they are not drawn)."""
    out = []
    for k in ws.state.knowledge:
        if k.startswith("heard:"):
            x, y = map(int, k.split(":")[1].split(","))
            if not ws.located((x, y)):
                out.append(f"{marks.cap(ws.kind_of((x, y)))}: {ws.where_text((x, y))}.")
    return out


def legend_rows(ws, width: int) -> list[list[tuple[str, str]]]:
    def two(items) -> list[list[tuple[str, str]]]:
        half = width // 2
        rows = []
        for i in range(0, len(items), 2):
            row: list[tuple[str, str]] = []
            for g, s, word in items[i:i + 2]:
                piece = [(g if len(g) == 2 else g + " ", s), (" " + word, "")]
                row += piece + [(" " * max(1, half - 3 - len(word)), "")]
            rows.append(row)
        return rows

    rows: list[list[tuple[str, str]]] = []
    for t in heard(ws):  # first: it is news, the legend never changes
        rows += [[(line, "")] for line in wrap(t, width)]
    if rows:
        rows = [_rule("Heard of", width)] + rows + [[]]
    rows += [_rule("Places", width)] + [[(g if len(g) == 2 else g + " ", s), (" " + word, "")] for g, s, word in LEGEND_PLACES]
    rows += [[], _rule("Land", width)] + two(LEGEND_LAND)
    rows += [[], [("bright", "Mg"), (" walked  ", ""), ("dim", "Mg."), (" only seen", "")], [("underlined", "Mw"), (" the last way", "")]]
    return rows


def _rule(title: str, width: int) -> list[tuple[str, str]]:
    return [(title + " ", "t"), ("─" * max(0, width - len(title) - 1), "d")]


class MapView:
    """The map in the journal: a cursor you move with the arrows, a window on the island that follows it."""

    def __init__(self) -> None:
        self.cur: tuple[int, int] | None = None
        self.ox = self.oy = 0
        self.legend = True

    def home(self, ws) -> None:
        self.cur = tuple(ws.pos)

    def draw(self, f: Frame, x: int, y: int, w: int, h: int, ws) -> None:
        if ws is None:
            f.put(x, y, "No map yet.", "d")
            return
        world = ws.world
        if ws.state.below:  # under a ruin: the way down, not the land (depths.py)
            from .depths import map_rows

            f.line(x, y, fit(f"Under the ruin, {len([r for r in map_rows(ws) if r[0] in '·@'])} rooms known", w), "b")
            for k, (glyph, text, style) in enumerate(map_rows(ws)[: h - 2]):
                f.put(x + 2, y + 2 + k, glyph, style or "")
                f.line(x + 4, y + 2 + k, fit(text, w - 6), style or "")
            return
        if self.cur is None:
            self.home(ws)
            self.ox = self.oy = -1
        side = SIDE if w >= WIDE and self.legend else 0
        mw = w - side - (2 if side else 0)
        cols, rows = min(world.width, mw // 2), min(world.height, h - 2)
        cx, cy = self.cur
        if self.ox < 0 or not self.ox + 2 <= cx < self.ox + cols - 2:  # the window follows the cursor, a few tiles ahead
            self.ox = cx - cols // 2
        if self.oy < 0 or not self.oy + 2 <= cy < self.oy + rows - 2:
            self.oy = cy - rows // 2
        self.ox = max(0, min(self.ox, world.width - cols))
        self.oy = max(0, min(self.oy, world.height - rows))

        quest, last = quest_spots(ws), {tuple(t) for t in ws.state.last_path}
        here, zone = tuple(ws.pos), ws.state.unsure
        for j in range(rows):
            ty = self.oy + j
            for i in range(cols):
                tx = self.ox + i
                pos = (tx, ty)
                glyph, style = cell(ws, pos, quest, last)
                fill = " "
                if pos == here and not zone:
                    glyph, style = "@", "Mu"
                elif zone and math.dist(pos, here) <= zone + 0.5:
                    style = "Mz"
                if pos == self.cur:
                    style, fill = "r", "<" if glyph == " " else " "
                    glyph = ">" if glyph == " " else glyph
                f.put(x + 2 * i, y + j, glyph + fill, style)
        # what lies off the window, on its edges
        if self.oy > 0:
            f.put(x + mw // 2 - 1, y, " ▲ ", "k")
        if self.oy + rows < world.height:
            f.put(x + mw // 2 - 1, y + rows - 1, " ▼ ", "k")
        f.line(x, y + h - 1, fit(cursor_text(ws, self.cur), w), "")
        if side:
            sx = x + w - side
            for k in range(rows):
                f.put(sx - 2, y + k, "│", "d")
            from .hud_panels import _draw_row

            for k, row in enumerate(legend_rows(ws, side)[:h - 2]):
                _draw_row(f, sx, y + k, row, side)

    def key(self, k: str, ws) -> bool:
        """Move the cursor; True if the key was the map's."""
        if ws is None:
            return False
        if self.cur is None:
            self.home(ws)
            self.ox = self.oy = -1
        steps = {"UP": (0, -1), "DOWN": (0, 1), "LEFT": (-1, 0), "RIGHT": (1, 0), "PGUP": (0, -8), "PGDN": (0, 8),
                 "w": (0, -1), "s": (0, 1), "a": (-1, 0), "d": (1, 0)}
        if k in steps:
            dx, dy = steps[k]
            self.cur = (max(0, min(ws.world.width - 1, self.cur[0] + dx)), max(0, min(ws.world.height - 1, self.cur[1] + dy)))
            return True
        if k in ("HOME", "c", "C", "SPACE"):
            self.home(ws)
            return True
        if k in ("l", "L"):
            self.legend = not self.legend
            return True
        return False

    def detail(self, ws) -> tuple[str, str] | None:
        """Enter on a place you know: what you know of it (the same page as in Places)."""
        from .hud_panels import place_detail

        pos = self.cur
        lm = ws.world.landmarks.get(pos)
        if pos == tuple(ws.pos) or ws.knows_tile(pos) or (lm is not None and mind.knows_place(ws.state, pos)):
            return marks.plain(marks.cap(label(ws, pos))), place_detail(ws, pos)
        return None
