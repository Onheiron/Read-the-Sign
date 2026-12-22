"""The journal's Encyclopedia (Carlo: "a nice layout, split by topic, entries that open and close, symbols that tell an
entry's traits without reading it").

Topics in a fixed order (plants, animals, peoples, places, sky and air, materials), each a header that opens and closes,
with a one-line key to its symbols under it. An entry is one row: a column of symbols (safe to eat or poison, where it
grows, how dangerous an animal is, when it is about ...), its name in the colour of its kind, and on the right where it
lives or what it is good for. Enter opens it in place: what you know of it, under a bar. Only what the run told you
is listed; the words come from the same places as the explain page (E) and the Places tab."""

from __future__ import annotations

from dataclasses import dataclass, field

from . import biology, folk, hud_cards, marks, mind, needs, tech
from .ui.frame import Frame, wrap

Row = list[tuple[str, str]]

LAYER = {"canopy": ("♣", "Mf"), "shrub": ("✿", "Mg"), "ground": ("⁖", "Mg"), "rock": ("◆", "Mm"), "water": ("≈", "Mr")}
TEMPER = {"aggressive": ("!", "Mk"), "wary": ("~", "a"), "skittish": ("·", "d")}
SIZE = {"small": ("▪", "d"), "medium": ("■", ""), "large": ("█", "b")}
ACTIVE = {"day": ("☀", "S"), "night": ("☾", "t"), "any": ("◐", "")}
PLACE = {"village": "v", "town": "T", "ruin": "R", "stone": "I", "signpost": "+"}

KEYS = {  # the key to each topic's symbols: (symbol, style, word)
    "Plants": [("✓", "g", "safe"), ("✗", "Mk", "poison"), ("?", "d", "untried"), ("◇", "a", "you know what it yields"),
               ("♣", "Mf", "tree"), ("✿", "Mg", "shrub"), ("⁖", "Mg", "ground"), ("◆", "Mm", "rock"), ("≈", "Mr", "water")],
    "Animals": [("!", "Mk", "dangerous"), ("~", "a", "wary"), ("·", "d", "shy"), ("▪■█", "", "size"),
                ("☀", "S", "day"), ("☾", "t", "night"), ("◐", "", "day and night")],
    "Peoples": [("⌂", "Mq", "towns of theirs you have been to")],
    "Folk": [("☻", "U", "someone you have spoken to"), ("✦", "a", "they knew something of the trouble")],
    "Places": [("v", "Mq", "village"), ("T", "Mq", "town"), ("R", "Mq", "ruin"), ("I", "Mq", "standing stone"),
               ("+", "Mq", "signpost"), ("✓", "g", "been there"), ("◌", "d", "seen or shown the way"),
               ("?", "a", "only heard of"), ("!", "Mk", "the way on")],
    "Sky and air": [("☀", "S", "sun"), ("☾", "t", "moon"), ("≋", "Mr", "air")],
    "Materials": [("◆", "g", "in your pack"), ("▮", "a", "its strongest qualities")],
    "Old days": [("☻", "U", "told by a people"), ("▭", "a", "carved in stone"), ("≠", "Mk", "the tellings do not agree")],
    "Deep past": [("◎", "S", "seen from orbit"), ("▤", "a", "read in the rocks"), ("☻", "U", "what the peoples remember"),
                  ("✝", "Mk", "a kin that died out")],
}
TOPICS = list(KEYS)
STYLE = {"Plants": "P", "Animals": "A", "Peoples": "U", "Folk": "U", "Places": "L", "Sky and air": "S", "Materials": "P",
         "Deep past": "S", "Old days": "U"}
SEEN = {"orbit": ("◎", "S"), "rocks": ("▤", "a"), "folk": ("☻", "U")}
ICONS = 4  # the width of the symbols' column


@dataclass
class Entry:
    key: str
    topic: str
    title: str
    icons: Row = field(default_factory=list)
    side: str = ""  # on the right: where it lives, who lives there, what it is good for
    detail: str = ""
    rows: object = None  # a card (hud_cards.py): rows(width) shown in place of the detail


def _knowers(ws) -> set[str]:
    play = getattr(ws, "saga", None)
    return {lk.knower.id for lk in play.links() if lk.knower is not None} if play is not None else set()


def entries(ws) -> dict[str, list[Entry]]:
    """Everything the encyclopedia holds, by topic, each sorted by name."""
    from .hud_panels import codex_detail, explain, material_detail, place_detail

    out: dict[str, list[Entry]] = {t: [] for t in TOPICS}
    if ws is None:
        return out
    world, st = ws.world, ws.state
    plants = {p.id: p for p in ws.flora}
    quest = {tuple(n.pos) for n in ws.saga.open_next() if n.pos} if getattr(ws, "saga", None) else set()
    for key, entry in st.codex.items():
        title = marks.plain(entry["title"]).strip()
        if not title:
            continue
        if key in plants:
            p = plants[key]
            safe = ("✓", "g") if f"safe:{key}" in st.knowledge else ("✗", "Mk") if f"poison:{key}" in st.knowledge else ("?", "d")
            lore = ("◇", "a") if f"lore:{key}" in st.knowledge else (" ", "")
            out["Plants"].append(Entry(key, "Plants", title, [safe, LAYER.get(p.layer, ("?", "")), lore],
                                       ", ".join(p.biomes), codex_detail(ws, key), lambda w, k=key: hud_cards.plant(ws, k, w)))
        elif key.startswith("animal:"):
            sp = ws.species.get(key.split(":", 1)[1])
            icons = [TEMPER.get(sp.temperament, ("?", "")), SIZE.get(sp.size, ("?", "")), ACTIVE.get(sp.active, ("?", ""))] \
                if sp else []
            out["Animals"].append(Entry(key, "Animals", title, icons, ", ".join(sp.biomes) if sp else "", codex_detail(ws, key),
                                        lambda w, k=key: hud_cards.animal(ws, k.split(":", 1)[1], w)))
        elif key.startswith("place:"):
            pos = tuple(map(int, key.split(":", 1)[1].split(",")))
            out["Places"].append(_place(ws, pos, "been", quest, place_detail))
        elif key.startswith("folk:"):
            p = folk.by_id(world, key.split(":", 1)[1])
            if p is not None:
                icons = [("☻", "U"), ("✦", "a") if p.id in _knowers(ws) else (" ", "")]
                out["Folk"].append(Entry(key, "Folk", title, icons, f"{p.job} of {p.town}", "\n".join(entry["notes"])))
        elif key.startswith("tale:"):  # M34: the old days, as you heard them
            from . import tales

            e = tales.event(world, int(key.split(":")[1]))
            if e is not None:
                h = tales.heard(st, e["i"])
                icons = [("☻", "U") if h - {"c"} else (" ", ""), ("▭", "a") if "c" in h else (" ", ""),
                         ("≠", "Mk") if tales.disagree(st, e) else (" ", "")]
                out["Old days"].append(Entry(key, "Old days", title, icons, tales.ago(world, e["year"], False),
                                             "\n".join(entry["notes"])))
        elif key == "air":
            out["Sky and air"].append(Entry(key, "Sky and air", title, [("≋", "Mr")], "", codex_detail(ws, key)))
    been = {e.key for e in out["Places"]}
    for lm in world.landmarks.values():  # places you saw, noted or were told the way to, and have not been to yet
        if f"place:{lm.pos[0]},{lm.pos[1]}" not in been and lm.kind != "signpost" and ws.located(lm.pos):
            out["Places"].append(_place(ws, lm.pos, "seen", quest, place_detail))
    for k in st.knowledge:  # places you were only told of: which way, not where
        if k.startswith("heard:"):
            x, y = map(int, k.split(":")[1].split(","))
            if f"place:{x},{y}" not in been and not mind.knows_place(st, (x, y)) and (x, y) in world.landmarks:
                out["Places"].append(_place(ws, (x, y), "heard", quest, place_detail))
    for i, c in enumerate(getattr(world, "cultures", None) or []):
        if ws.knows_people(i):
            towns = sum(1 for lm in world.landmarks.values() if f"place:{lm.pos[0]},{lm.pos[1]}" in st.codex
                        and i in (lm.peoples or [lm.culture]) and lm.kind in ("village", "town"))
            _t, text = explain(ws, "people", str(i))
            out["Peoples"].append(Entry(f"people:{i}", "Peoples", f"The {c.name!s}", [("⌂", "Mq"), (str(min(towns, 9)), "b")],
                                        (f"{tech.LEVELS[c.tech]}{'↓' if c.peak > c.tech else ''}, " if getattr(c, 'pid', -1) >= 0 else "")
                                        + (f"craft: {c.craft}" if c.craft else ""), text))
    planet = world.planet
    if planet is not None and st.sky_seen:
        for star in planet.stars:
            _t, text = explain(ws, "sky", str(star.name))
            out["Sky and air"].append(Entry(f"sky:{star.name!s}", "Sky and air", str(star.name), [("☀", "S")], "a sun", text))
        if getattr(planet, "hole", None) is not None:
            _t, text = explain(ws, "sky", str(planet.hole.name))
            out["Sky and air"].append(Entry(f"sky:{planet.hole.name!s}", "Sky and air", str(planet.hole.name), [("◯", "a")], "a black hole", text))
        for moon in planet.moons:
            _t, text = explain(ws, "sky", str(moon.name))
            out["Sky and air"].append(Entry(f"sky:{moon.name!s}", "Sky and air", str(moon.name), [("☾", "t")], "a moon", text))
    li = biology.of(world) if planet is not None and st.sky_seen else None
    if li is not None:  # M32: the light, and what your body needs here
        out["Sky and air"].append(Entry("sky:light", "Sky and air", "The light", [("☀", "S")], f"{li.star} star",
                                        biology.light_text(li, tuple(biology.my_eyes(st)))))
    if getattr(st, "needs", None) or st.home.get("mods"):
        body = needs.rows(st) or ["Your body can live here as it is."]
        out["Sky and air"].append(Entry("sky:body", "Sky and air", "Your body here", [("▣", "a")],
                                        f"grown for {st.home.get('world', 'this world')}", "\n".join(body)))
    mats: dict[str, Entry] = {}
    for it in st.inventory:
        if it["id"] == "material" and it["name"] not in mats:
            best = sorted(it["props"].items(), key=lambda kv: -kv[1])[:2]
            bar = "▮" * min(3, max(1, best[0][1] // 3)) if best else ""
            mats[it["name"]] = Entry(f"mat:{it['name']}", "Materials", marks.plain(it["name"]), [("◆", "g"), (bar, "a")],
                                     ", ".join(f"{p} {v}" for p, v in best), material_detail(it))
    out["Materials"] = list(mats.values())
    from .genesis import era_note, of_world, when

    past = of_world(world)
    if past is not None:  # the planet's past as far as you know it: the ship's view from orbit, the rocks, the tales
        for i, e in enumerate(past.eras):
            if e.seen == "orbit" or f"era:{i}" in st.knowledge:
                out["Deep past"].append(Entry(f"era:{i}", "Deep past", e.title, [SEEN.get(e.seen, ("?", ""))], when(e.ago), era_note(e)))
        for lin in past.lineages:
            if f"kin:{lin.id}" in st.knowledge:
                out["Deep past"].append(Entry(f"kin:{lin.id}", "Deep past", marks.cap(lin.name), [("✝", "Mk") if lin.extinct else ("▤", "a")],
                                              "died out" if lin.extinct else "a kin of animals", lin.why))
    for t, es in out.items():
        if t not in ("Sky and air", "Deep past"):
            es.sort(key=lambda e: e.title.lower())
    return out


def _words(text: str, width: int) -> str:
    """As many whole words of a list as fit ("hills, taiga…")."""
    if len(text) <= width:
        return text
    out = ""
    for part in text.split(", "):
        nxt = f"{out}, {part}" if out else part
        if len(nxt) + 1 > width:
            break
        out = nxt
    return out + "…" if out else text[:max(0, width - 1)] + "…"


def _place(ws, pos, how: str, quest: set, place_detail) -> Entry:
    """A place as the encyclopedia lists it: what it is, whether you have been there ("been"), only seen it or been
    shown the way ("seen") or only been told of it ("heard": which way, not where), the way on, who lives there."""
    world = ws.world
    lm = world.landmarks.get(pos)
    kind = lm.kind if lm else ""
    icons = [(PLACE.get(kind, "·"), "Mq"), {"been": ("✓", "g"), "seen": ("◌", "d")}.get(how, ("?", "a")), ("!", "Mk") if pos in quest else (" ", "")]
    who = ", ".join(str(world.cultures[i].name) for i in (lm.peoples or [])) if lm and getattr(world, "cultures", None) else ""
    d = world.bearing(ws.pos, pos)
    way = f"to the {marks.plain(d)}" if d else "here"
    if kind == "signpost":  # a signpost has no name of its own: it is known by where it points
        to = world.landmarks.get(tuple(lm.points_to)) if lm.points_to else None
        name, side = "A signpost", f"points to {to.name!s}" if to else way
    else:
        if how == "heard":  # "somewhere to the southeast of X", as you were told
            way = marks.plain(ws.where_text(pos)).split(";")[0]
        name, side = marks.plain(ws.place_label(pos)), f"{who} · {way}" if who else way
    return Entry(f"place:{pos[0]},{pos[1]}", "Places", marks.cap(name), icons, side, place_detail(ws, pos))


class CodexView:
    """The encyclopedia as a list that opens in place: topics and entries are both rows you can select and toggle."""

    def __init__(self) -> None:
        self.sel = 0
        self.top = 0
        self.open: set[str] = set()  # entries open
        self.shut: set[str] = set()  # topics closed

    def items(self, ws, width: int) -> tuple[list[tuple[Row, str | None]], list[str]]:
        """Rows to draw, each with the id it belongs to (a topic "topic:X", an entry's key, or None for its text), and the
        ids you can select, in order."""
        rows: list[tuple[Row, str | None]] = []
        ids: list[str] = []
        side_w = max(0, min(30, width // 3))
        for topic, es in entries(ws).items():
            tid = f"topic:{topic}"
            ids.append(tid)
            shut = topic in self.shut
            head = f"{'▸' if shut else '▾'} {topic} "
            count = f" {len(es)} "
            rows.append(([(head, "t"), ("─" * max(0, width - len(head) - len(count)), "d"), (count, "b" if es else "d")], tid))
            if shut:
                continue
            if not es:
                rows.append(([("    nothing yet", "k")], None))
                rows.append(([], None))
                continue
            key: Row = [("    ", "")]  # the key to the symbols, on as many lines as it takes
            for sym, style, word in KEYS[topic]:
                piece = [(sym, style), (f" {word}  ", "k")]
                if sum(len(t) for t, _ in key + piece) > width and len(key) > 1:
                    rows.append((key, None))
                    key = [("    ", "")]
                key += piece
            rows.append((key, None))
            for e in es:
                ids.append(e.key)
                is_open = e.key in self.open
                icons: Row = list(e.icons)
                used = sum(len(t) for t, _ in icons)
                icons.append((" " * max(1, ICONS - used), ""))
                name_w = width - 6 - ICONS - side_w
                name = e.title if len(e.title) <= name_w else e.title[:max(1, name_w - 1)] + "…"
                side = _words(e.side, side_w)
                row: Row = [("  ", ""), ("▾ " if is_open else "▸ ", "d")] + icons + [(" ", ""), (name + " ", STYLE[topic])]
                row += [(" " * max(1, width - 6 - ICONS - len(name) - len(side)), ""), (side, "k")]
                rows.append((row, e.key))
                if is_open:
                    card = e.rows(width - 10) if e.rows is not None else []
                    for crow in card:
                        rows.append(([("      │ ", "d")] + crow, None))
                    for line in [] if card else wrap(e.detail, width - 8):
                        rows.append(([("      │ ", "d"), (line, "")], None))
                    rows.append(([("      ╵", "d")], None))
            rows.append(([], None))
        return rows, ids

    def draw(self, f: Frame, x: int, y: int, w: int, h: int, ws) -> None:
        from .hud_panels import _draw_row

        rows, ids = self.items(ws, w)
        self.sel = max(0, min(self.sel, len(ids) - 1))
        at = next((i for i, (_r, rid) in enumerate(rows) if rid == ids[self.sel]), 0)
        end = at  # the selected row and, if it is open, its text
        while end + 1 < len(rows) and rows[end + 1][1] is None and rows[end + 1][0]:
            end += 1
        if at < self.top:
            self.top = at
        elif end >= self.top + h:
            self.top = min(at, end - h + 1)
        self.top = max(0, min(self.top, max(0, len(rows) - h)))
        self.top = min(self.top, at)
        for i, (row, rid) in enumerate(rows[self.top: self.top + h]):
            if rid is not None and rid == ids[self.sel]:  # the selected row: its arrow and its name lit, the symbols keep their colours
                lit = {0} if rid.startswith("topic:") else {1, len(row) - 3}
                row = [(t, "r" if j in lit else s) for j, (t, s) in enumerate(row)]
            _draw_row(f, x, y + i, row, w)

    def key(self, k: str, ws, width: int) -> bool:
        _rows, ids = self.items(ws, width)
        if not ids:
            return False
        if k == "UP":
            self.sel = (self.sel - 1) % len(ids)
        elif k == "DOWN":
            self.sel = (self.sel + 1) % len(ids)
        elif k == "PGUP":
            self.sel = max(0, self.sel - 10)
        elif k == "PGDN":
            self.sel = min(len(ids) - 1, self.sel + 10)
        elif k == "HOME":
            self.sel = 0
        elif k == "END":
            self.sel = len(ids) - 1
        elif k in ("ENTER", "SPACE"):
            cur = ids[self.sel]
            if cur.startswith("topic:"):
                self.shut ^= {cur.split(":", 1)[1]}
            else:
                self.open ^= {cur}
        elif k == "+":  # open every entry
            self.open |= {i for i in ids if not i.startswith("topic:")}
        elif k == "-":  # close them all
            self.open.clear()
        else:
            return False
        return True
