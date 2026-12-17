"""The HUD's big panels (M10): the journal (J) and the backpack (B), and a scrolling text view for any detail.

All the knowing is done here from the run: places from the mental map (mind.py), the encyclopedia from the codex,
the quest from the saga, the avatar from the character sheet, the log from what was written. The panels only draw.
"""

from __future__ import annotations

import math

from . import climate, items, marks, mind
from .hud import Panel
from .ui.frame import Frame, Line, fit, wrap

TABS = ["Places", "Map", "Encyclopedia", "Quest", "Avatar", "Log"]


def _area(f: Frame) -> tuple[int, int, int, int]:
    return 0, 0, f.w, f.h  # a panel takes the whole screen


class TextView(Panel):
    """A page of text you can scroll (Esc or Enter closes it)."""

    def __init__(self, title: str, text: str) -> None:
        self.title, self.text, self.scroll = title, text, 0

    def draw(self, f: Frame, hud) -> None:
        x, y, w, h = _area(f)
        f.fill(x, y, w, h)
        f.box(x, y, w, h, self.title, "b")
        lines = wrap(self.text, w - 4)
        rows = h - 2
        self.scroll = max(0, min(self.scroll, max(0, len(lines) - rows)))
        for i, line in enumerate(lines[self.scroll: self.scroll + rows]):
            f.line(x + 2, y + 1 + i, line)
        if self.scroll + rows < len(lines):
            f.put(x + w - 12, y + h - 1, " ▼ more ", "a")
        f.put(x + 2, y + h - 1, " ↑↓ scroll · Esc back ", "k")

    def key(self, k: str, hud) -> None:
        if k in ("ESC", "ENTER", "BACKSPACE"):
            hud.close(self)
        elif k == "DOWN":
            self.scroll += 1
        elif k == "UP":
            self.scroll = max(0, self.scroll - 1)
        elif k == "PGDN":
            self.scroll += 10
        elif k == "PGUP":
            self.scroll = max(0, self.scroll - 10)


class ListView(Panel):
    """Entries to pick from, each with a detail page; shared by the journal's lists and the backpack."""

    def __init__(self) -> None:
        self.sel, self.top = 0, 0

    def entries(self, hud) -> list[tuple[str, str]]:  # (label, detail)
        return []

    def draw_list(self, f: Frame, x: int, y: int, w: int, h: int, hud) -> None:
        es = self.entries(hud)
        if not es:
            f.put(x, y, "Nothing yet.", "d")
            return
        self.sel = max(0, min(self.sel, len(es) - 1))
        self.top = min(self.top, self.sel)
        if self.sel >= self.top + h:
            self.top = self.sel - h + 1
        for i, (label, _d) in enumerate(es[self.top: self.top + h]):
            j = self.top + i
            f.line(x, y + i, fit(("▸ " if j == self.sel else "  ") + label, w), "r" if j == self.sel else "", w)

    def list_key(self, k: str, hud, title: str) -> bool:
        es = self.entries(hud)
        if k == "UP" and es:
            self.sel = (self.sel - 1) % len(es)
        elif k == "DOWN" and es:
            self.sel = (self.sel + 1) % len(es)
        elif k == "PGDN":
            self.sel = min(len(es) - 1, self.sel + 10)
        elif k == "PGUP":
            self.sel = max(0, self.sel - 10)
        elif k == "ENTER" and es:
            label, detail = es[self.sel]
            hud.open(TextView(label, detail))
        else:
            return False
        return True


# --- the journal ----------------------------------------------------------------------------------
def places(ws) -> list[tuple[str, str]]:
    """Places you know, nearest first, with the time you think it takes from here, and what you saw there."""
    if ws is None:
        return []
    world, st = ws.world, ws.state
    known = [lm for lm in world.landmarks.values() if lm.kind != "signpost" and mind.knows_place(st, lm.pos)]
    known.sort(key=lambda lm: math.dist(lm.pos, ws.pos))
    out = [(f"Here: {ws.place_title()}", place_detail(ws, ws.pos))]
    for lm in known[:30]:
        if lm.pos == ws.pos:
            continue
        path = ws._plan(lm.pos)
        when = mind.say(*mind.guess(ws, path)) if path and mind.on() else (f"{ws._hours(path)}h" if path else "no way you know")
        d = world.bearing(ws.pos, lm.pos)
        out.append((f"{ws.place_label(lm.pos)} — {when}, to the {d}", place_detail(ws, lm.pos)))
    for k in st.knowledge:  # places you were only told of: which way, not where (Carlo)
        if not k.startswith("heard:"):
            continue
        x, y = map(int, k.split(":")[1].split(","))
        if ws.located((x, y)):
            continue
        out.append((f"{ws.kind_of((x, y))} — {ws.where_text((x, y))}",
                    "You were told it exists and which way it lies, nothing more. Head that way and look for it."))
    return out


def place_detail(ws, pos) -> str:
    world, st = ws.world, ws.state
    from .world import SEA_LEVEL

    x, y = pos
    lm = world.landmarks.get(tuple(pos))
    lines = []
    entry = st.codex.get(f"place:{x},{y}")
    if lm is not None:
        kind = {"village": "A village", "town": "A town", "ruin": "A ruin", "stone": "A standing stone"}.get(lm.kind, lm.kind)
        lines.append(f"{kind}: {ws.place_label(tuple(pos))}.")
        if lm.peoples and getattr(world, "cultures", None):
            lines.append("Who lives here: " + ", ".join(world.cultures[i].name for i in lm.peoples) + ".")
    if entry:
        lines += entry["notes"]
    elif lm is not None and tuple(pos) != ws.pos:
        how = "You saw it from afar" if f"noted:{x},{y}" in st.knowledge else "You have only heard of it"
        lines.append(f"{how}; you have not been there.")
    lines.append("")
    biome = world.biome_at(x, y)
    alt = max(0, round((world.alt[y][x] - SEA_LEVEL) * 3000 / 10) * 10)
    lines.append(f"Land: {biome}. Height: about {alt} m above the sea.")
    if ws.codex is not None:
        main, under = ws.codex.cover(tuple(pos))
        grow = [ws.codex.ref(p) for p in (main, under) if p is not None and ws.codex.known(p.id)]
        if grow:
            lines.append("Growing there: " + ", ".join(grow) + ".")
    beasts = []
    for _h, sp, _p in ws.herds_near(tuple(pos), 3):
        if sp.id in st.known_species:
            beasts.append(ws._creature_name(sp))
    if beasts:
        lines.append("Animals seen about: " + ", ".join(dict.fromkeys(beasts)) + ".")
    if tuple(pos) == ws.pos:
        t = ws.temp_at(tuple(pos))
        lines.append(f"Now: {climate.feel(t)}, about {round(t)}°.")
    if tuple(pos) != ws.pos:
        path = ws._plan(tuple(pos))
        if path:
            hours, exact = mind.guess(ws, path) if mind.on() else (ws._hours(path), True)
            lines.append(f"From here: {mind.say(hours, exact)} on foot, to the {world.bearing(ws.pos, tuple(pos))}.")
    name = ws.place_label(tuple(pos))
    legs = [g for g in st.legs if name in (g["a"], g["b"])]
    if legs:
        lines.append("Ways you know: " + "; ".join(mind.legs_text(_Legs(legs))) + ".")
    return "\n".join(lines)


class _Legs:
    def __init__(self, legs) -> None:
        self.legs = legs


def encyclopedia(ws) -> list[tuple[str, str]]:
    if ws is None:
        return []
    st = ws.state
    groups = {"Plant": [], "Animal": [], "Place": [], "Other": []}
    plant_ids = {p.id for p in ws.flora}
    for key, entry in st.codex.items():
        kind = "Plant" if key in plant_ids else "Animal" if key.startswith("animal:") else "Place" if key.startswith("place:") else "Other"
        if entry["title"].strip():
            groups[kind].append((f"{kind}: {entry['title']}", codex_detail(ws, key)))
    mats = {}
    for it in st.inventory:
        if it["id"] == "material":
            mats[it["name"]] = (f"Material: {it['name']}", material_detail(it))
    out = []
    for kind in ("Plant", "Animal", "Place", "Other"):
        out += sorted(groups[kind])
    return out + sorted(mats.values())


def codex_detail(ws, key: str) -> str:
    """An encyclopedia entry's notes, and for a plant whether you know it is safe to eat."""
    st = ws.state
    notes = list(st.codex[key]["notes"])
    if key in {p.id for p in ws.flora}:
        if f"safe:{key}" in st.knowledge:
            notes.append("Safe to eat.")
        elif f"poison:{key}" in st.knowledge:
            notes.append("Poison: do not eat.")
        else:
            notes.append("You do not know yet whether it is safe to eat.")
    return "\n".join(notes)


def material_detail(it: dict) -> str:
    props = ", ".join(f"{p} {v}" for p, v in sorted(it["props"].items(), key=lambda kv: -kv[1]))
    return f"{items.describe(it)}\nQualities: {props}."


# --- the quest: a sheet with the way as a tree ---------------------------------------------------
def quest_rows(ws, width: int) -> list[Row]:
    """The quest laid out (Carlo: "real progress bars, a tree of its own"): the goal and its stake, a bar of the steps
    done, the seven stages step by step, then the way as a tree: the steps you took, the ones you left aside or lost at
    each fork, the steps open now with what you know of them, and what lies beyond as unknown. Nothing is told that
    the run has not told you: the steps ahead are only counted."""
    from . import saga as saga_mod

    if ws is None or getattr(ws, "saga", None) is None:
        return [[("No quest yet.", "d")]]
    sg, st = ws.saga, ws.state
    total = saga_mod.CYCLES * 3
    cleared = [i for i in st.saga_cleared if i in sg.saga.nodes]
    nxt = sg.open_next()
    won, lost = sg.won(), sg.lost()
    rows: list[Row] = []

    state = "done" if won else "lost" if lost else f"step {len(cleared) + 1} of {total}"
    head = [("GOAL ", "t"), (marks.cap(sg.saga.goal_text), "b")]
    if len(marks.plain(sg.saga.goal_text)) + len(state) + 8 <= width:
        used = 5 + len(marks.plain(sg.saga.goal_text))
        rows.append(head + [(" " * (width - used - len(state)), ""), (state, "g" if won else "a" if lost else "d")])
    else:
        rows += [[("GOAL ", "t")] + [(line, "b")] if i == 0 else [("     ", ""), (line, "b")]
                 for i, line in enumerate(wrap(marks.cap(sg.saga.goal_text), width - 5))]
        rows.append([(state.rjust(width), "g" if won else "a" if lost else "d")])
    pr = sg.saga.problem
    if pr is not None and pr.stake:
        rows += [[(line, "d")] for line in wrap(pr.stake, width)]
    rows.append([])

    rows.append(_rule("Progress", width))
    bar = max(8, min(42, width - 30))
    rows.append([(f"{'Steps':<9}", "")] + _gauge(len(cleared), total, bar, "g") + [(f" {len(cleared)}/{total}", "b"),
                 (f"  stage {min(len(cleared) // 3 + 1, saga_mod.CYCLES)} of {saga_mod.CYCLES}", "d")])
    cells: list[Row] = []  # one per stage: its number and its three steps
    for c in range(saga_mod.CYCLES):
        cell: Row = [(f"{c + 1} ", "d")]
        for t in range(3):
            lv = c * 3 + t
            test = t == 2  # every stage ends in a hard test: you were told so at landing
            if lv < len(cleared):
                cell.append(("◆ " if test else "● ", "g"))
            elif lv == len(cleared) and not won:
                cell.append(("◈ " if test else "◉ ", "r" if lost else "a"))
            else:
                cell.append(("◇ " if test else "○ ", "d"))
        cells.append(cell + [(" ", "")])
    per = max(1, (width - 9) // 9)  # as many stages to a line as fit
    for i in range(0, len(cells), per):
        rows.append([(f"{'Stages' if i == 0 else '':<9}", "")] + [p for cell in cells[i:i + per] for p in cell])
    rows.append([("         ", ""), ("● done  ◉ now  ○ ahead  ◆ a stage's hard test", "k")])
    rows.append([])

    rows.append(_rule("The way", width))
    prev = None
    for nid in cleared:  # the spine: the steps you took; off it, the others you were told of at that fork
        node = sg.saga.nodes[nid]
        rows += _branch("● ", "│ ", f"{node.level + 1:>2}", "g", node.text, "", width, "")
        told = sg.saga.first if prev is None else sg.saga.nodes[prev].children
        others = [sg.saga.nodes[i] for i in told if i != nid]
        for j, other in enumerate(others):
            gone = sg.closed(other)
            rows += _branch("│   " + ("└╌ " if j == len(others) - 1 else "├╌ "), "│      ", "✗" if gone else "·",
                            "a" if gone else "d", other.text, "lost" if gone else "left aside", width, "d")
        prev = nid
    if won:
        rows.append([("★ ", "a"), ("The goal is reached.", "b")])
    elif lost:
        rows.append([("✗ ", "a"), ("No way on is left to you.", "a")])
    else:
        if cleared:
            rows.append([("│", "d")])
        for j, node in enumerate(nxt):  # the fork you stand at
            last = j == len(nxt) - 1
            rows += _branch("├─◉ " if len(nxt) > 1 else "◉ ", "│   ", f"{node.level + 1:>2}", "a", node.text, "", width, "b")
            pad = ("│" if not last else "┊") + "       " if len(nxt) > 1 else "┊    "
            for line in wrap(node.about or node.clue, width - len(pad)):
                rows.append([(pad, "d"), (line, "")])
            where = "you can do it wherever you are: it is something to carry" if node.key[0] == "have" \
                else ws.where_text(node.pos) if node.pos else "here"
            rows.append([(pad, "d"), ("▸ ", "t"), (fit(marks.cap(where), width - len(pad) - 2), "")])
            for i, w in enumerate(node.ways):
                if f"{node.id}:{i}" in st.saga_closed_ways:
                    rows.append([(pad, "d"), ("✗ ", "a"), (fit(f"tried and lost: {marks.uncap(w.text)}", width - len(pad) - 2), "d")])
            rows.append([(pad[0], "d")])
        ahead = total - len(cleared) - 1
        if ahead > 0:
            rows.append([("┊ ", "d"), (f"{ahead} more step{'s' if ahead > 1 else ''} you know nothing of yet", "k")])
            rows.append([("┊", "d")])
        rows.append([("★ ", "a"), (f"{total:>2}", "a"), ("  ", ""), (fit(marks.cap(sg.saga.goal_text), width - 6), "b")])
    rows.append([])

    word = [n for n in st.quest_notes if not marks.plain(n).startswith("Step ")]
    if word:
        rows.append(_rule("Word along the way", width))
        for n in reversed(word[-12:]):
            for i, line in enumerate(wrap(n, width - 2)):
                rows.append([("• " if i == 0 else "  ", "t"), (line, "")])
    return rows


def _branch(first: str, rest: str, mark: str, mstyle: str, text: str, note: str, width: int, style: str) -> list[Row]:
    """A step on the tree: its branch, its mark and number, its words wrapped under themselves, a note on the right."""
    lead = len(first) + len(mark) + 2
    room = width - lead - (len(note) + 2 if note else 0)
    out: list[Row] = []
    for i, line in enumerate(wrap(marks.cap(text), max(10, room))):
        dot = first.rstrip()[-1:] in "●◉"  # the step's own dot on the spine takes its colour
        head: Row = [(first[:-2], "d"), (first[-2:], mstyle)] if dot and first.endswith(" ") else [(first, "d")]
        row: Row = head + [(mark, mstyle), ("  ", "")] if i == 0 else [(rest, "d"), (" " * (lead - len(rest)), "")]
        row.append((line, style))
        if i == 0 and note:
            row += [(" " * max(2, room - len(line.text) + 2), ""), (note, "a" if note == "lost" else "k")]
        out.append(row)
    return out


# --- the avatar: a sheet laid out, not text ----------------------------------------------------
Row = list[tuple[str, str]]  # pieces of a line: (text, style); text with marks is drawn by the colour of its marks

GROUPS = [("Body", ["Vigor", "Endurance", "Agility", "Stealth"]), ("Senses", ["Perception", "Hearing", "Smell", "Instinct"]),
          ("Mind", ["Intellect", "Memory", "Tongues", "Craft"]), ("Heart", ["Presence", "Empathy", "Courage", "Calm"]),
          ("Fortune", ["Luck", "Attention"])]
COLUMN = 35  # width of one group of stats: three side by side in the usual window


def avatar_rows(ws, width: int) -> list[Row]:
    """The body as a sheet (Carlo: "my stats with a bar, all in order, a real layout"): who it is, how it is now,
    its stats by group with a bar each (what hunger, tiredness or a new body take away for now in amber), its titles."""
    if ws is None:
        return [[("No body yet.", "d")]]
    from . import survival
    from .character import HIGH, LEVELS, Character

    st, base = ws.state, Character.from_dict(ws.state.character)
    now = survival.current(st)
    rows: list[Row] = []
    left = f"{survival.days_left(st)} days left" if getattr(ws, "cycle", False) else ""
    head = [(base.name, "b"), (f"  one of the {base.race}", "")]
    used = sum(len(t) for t, _ in head)
    rows.append(head + [(" " * max(2, width - used - len(left)), ""), (left, "a" if survival.days_left(st) <= 10 else "d")])
    rows += [[(line.text, "d")] for line in wrap(marks.cap(base.looks()) + ".", width)]
    rows.append([])

    rows.append(_rule("Condition", width))
    bar = max(8, min(30, width - 30))  # label 11, numbers 8, a word of up to 11
    food, energy = survival.words(st).split(", ")
    conds = [("Health", st.hp, now.hp_max, "wounded" if st.hp < now.hp_max else "whole"),
             ("Food", st.food, survival.FULL, food), ("Energy", st.energy, survival.FULL, energy),
             ("Attention", st.attention, now.attention_max, "")]
    if getattr(ws, "cycle", False):
        conds.append(("Days left", survival.days_left(st), survival.LIFESPAN, ""))
    for label, v, top, word in conds:
        rows.append([(f"{label:<11}", "")] + _gauge(v, top, bar) + [(f" {v}/{top}".ljust(8), "b"), (word, "d")])
    rows.append([])

    rows.append(_rule("Stats", width))
    lost: dict[str, int] = {s: base.stats[s] - now.stats[s] for s in base.stats if now.stats[s] < base.stats[s]}
    blocks = [[[(name + " ", "t"), ("─" * (COLUMN - len(name) - 3), "d")]] + [_stat_row(s, base.stats[s], lost.get(s, 0), LEVELS, HIGH) for s in names]
              for name, names in GROUPS]
    cols = max(1, width // COLUMN)
    for i in range(0, len(blocks), cols):
        band = blocks[i:i + cols]
        for j in range(max(len(b) for b in band)):
            row: Row = []
            for b in band:
                cell = b[j] if j < len(b) else []
                row += cell + [(" " * (COLUMN - sum(len(t) for t, _ in cell)), "")]
            rows.append(row)
        rows.append([])
    why = survival.causes(st, survival.adapt_days(st))
    if why:  # what the amber squares are
        rows.append([("■ ", "a"), ("taken away for now, it comes back:", "d")])
        rows += [[(f"  {w:<11}", "a"), (", ".join(f"{s} {v:+d}" for s, v in t.items()), "d")] for w, t in why]
        rows.append([])

    titles = ws.titles()
    if titles:
        rows.append(_rule("Titles", width))
        rows += [[("✦ ", "a"), (t.name, "b"), (f"  helps with {_title_help(t)}", "d")] for t in titles]
        rows.append([])
    if mind.on() and st.legs:
        rows.append(_rule("Ways you know", width))
        rows += [[(line, "")] for line in mind.legs_text(st)]
    return rows


def _rule(title: str, width: int) -> Row:
    return [(title + " ", "t"), ("─" * max(0, width - len(title) - 1), "d")]


def _gauge(v: int, top: int, width: int, style: str = "") -> Row:
    """A bar: green while there is plenty, amber when it runs low (or always `style`)."""
    n = round(width * max(0, min(v, top)) / max(1, top))
    return [("█" * n, style or ("g" if v * 2 > top else "a")), ("░" * (width - n), "d")]


def _stat_row(stat: str, base: int, lost: int, levels: dict, high: int) -> Row:
    now = base - lost
    bar = [("■ " * now, "t"), ("■ " * lost, "a"), ("□ " * max(0, high - base), "d")]
    return [(f" {stat:<11}", "")] + bar + [(levels.get(now, "beyond measure" if now > high else "nothing"), "d")]


def _title_help(t) -> str:
    from .titles import TAGS

    return TAGS[t.tag][3]


def explain(ws, kind: str, key: str) -> tuple[str, str]:
    """What you know of a marked word of the text (marks.py): its kind and key say what it is, nothing is guessed from
    the word itself. (title, what you know)."""
    if ws is None:
        return "", ""
    world, st = ws.world, ws.state
    if kind in ("plant", "animal"):
        ck = key if kind == "plant" else f"animal:{key}"
        entry = st.codex.get(ck)
        if entry is None:
            return "", "You know nothing more about it yet."
        return entry["title"], codex_detail(ws, ck)
    if kind == "material":
        for it in st.inventory:
            if it["id"] == "material" and (it.get("mat") or it["name"]) == key:
                return items.name(it), material_detail(it)
        return "", "You no longer carry it."
    if kind == "people":
        c = world.cultures[int(key)]
        lines = [f"{c.race.body}." if c.race.body else "", f"They live in {c.homes}." if c.homes else "",
                 f"They dress in {c.dress}." if c.dress else "", f"Their craft: {c.craft}." if c.craft else ""]
        lines += [marks.cap(x) + "." for x in c.customs]
        return f"The {c.name}", "\n".join(x for x in lines if x)
    if kind == "place":
        pos = tuple(map(int, key.split(",")))
        return ws.place_label(pos), place_detail(ws, pos)
    if kind == "river":
        return f"The {key}", "A river. Where you met it, you crossed it or walked its banks."
    if kind == "sky":
        planet = world.planet
        for star in planet.stars if planet else ():
            if star.name == key:
                return str(star.name), f"A sun of this world, its light {star.light}. {SUN_KIND[star.kind]}"
        for moon in planet.moons if planet else ():
            if moon.name == key:
                return str(moon.name), f"A {moon.colour} moon of this world; it goes round in about {round(moon.month_days)} days."
    return "", ""


SUN_KIND = {"primary": "It is the sun this world circles: its noon is your noon.",
            "close": "It is the other half of a close pair: it rises and sets a little before or after the main sun.",
            "wide": "It is far: its rising drifts round the clock once a year, and for part of the year it lights the night."}
EXPLAINED = ("plant", "animal", "material", "people", "place", "river", "sky")  # the kinds of word E can tell you about


def _draw_row(f: Frame, x: int, y: int, row: Row, width: int) -> None:
    """A row of styled pieces, cut at `width` so it never runs over the panel's border."""
    end = x + width
    for text, style in row:
        room = end - x
        if room <= 0:
            break
        if isinstance(text, Line):  # laid out already (wrap): drawn with its marks, cut at the border
            x = f.line(x, y, Line(text.text[:room], [m for m in text.marks if m.start < room]), style)
        else:
            x = f.line(x, y, fit(text, room), style) if marks.OPEN in text else f.put(x, y, text[:room], style)


class Journal(ListView):
    title = "Journal"

    def __init__(self, tab: int | str = 0) -> None:
        super().__init__()
        self.tab = TABS.index(tab) if isinstance(tab, str) else tab
        self.scroll = -1 if self.name == "Log" else 0
        from .hud_map import MapView

        self.map = MapView()

    @property
    def name(self) -> str:
        return TABS[self.tab]

    def entries(self, hud) -> list[tuple[str, str]]:
        ws = hud.world()
        return places(ws) if self.name == "Places" else encyclopedia(ws) if self.name == "Encyclopedia" else []

    def text(self, hud) -> str:
        return "\n".join(hud.log[-1500:])

    def draw(self, f: Frame, hud) -> None:
        x, y, w, h = _area(f)
        f.fill(x, y, w, h)
        f.box(x, y, w, h, "Journal", "b")
        cx = x + 2
        for i, name in enumerate(TABS):
            label = f" {name} "
            news = name == "Quest" and hud.journal_news()
            cx = f.put(cx, y + 1, label + ("✦" if news else ""), "r" if i == self.tab else ("a" if news else "")) + 1
        f.put(x + 1, y + 2, "─" * (w - 2), "d")
        body_y, body_h = y + 3, h - 4
        if self.name in ("Places", "Encyclopedia"):
            self.draw_list(f, x + 2, body_y, w - 4, body_h, hud)
            hint = " ←→ tabs · ↑↓ choose · Enter open · Esc back "
        elif self.name == "Map":
            self.map.draw(f, x + 2, body_y, w - 4, body_h, hud.world())
            hint = " Tab tabs · arrows move · C you · Enter what is there · L legend · Esc back "
        else:
            if self.name == "Quest":
                hud.journal_seen = hud.quest_signature()
            lines = quest_rows(hud.world(), w - 4) if self.name == "Quest" else avatar_rows(hud.world(), w - 4) \
                if self.name == "Avatar" else wrap(self.text(hud), w - 4)
            if self.name == "Log" and self.scroll < 0:
                self.scroll = max(0, len(lines) - body_h)
            self.scroll = max(0, min(self.scroll, max(0, len(lines) - body_h)))
            for i, line in enumerate(lines[self.scroll: self.scroll + body_h]):
                if isinstance(line, list):
                    _draw_row(f, x + 2, body_y + i, line, w - 4)
                else:
                    f.line(x + 2, body_y + i, line)
            hint = " ←→ tabs · ↑↓ scroll · Esc back "
        f.put(x + 2, y + h - 1, fit(hint, w - 4).text, "k")

    def turn(self, step: int) -> None:
        self.tab, self.sel, self.top = (self.tab + step) % len(TABS), 0, 0
        self.scroll = -1 if self.name == "Log" else 0

    def key(self, k: str, hud) -> None:
        if k in ("ESC", "j", "J"):
            hud.close(self)
        elif k in ("TAB", "]"):
            self.turn(1)
        elif k in ("BACKTAB", "["):
            self.turn(-1)
        elif self.name == "Map":  # the arrows move over the map; Tab changes tab
            ws = hud.world()
            if k == "ENTER" and ws is not None:
                page = self.map.detail(ws)
                if page:
                    hud.open(TextView(*page))
            else:
                self.map.key(k, ws)
        elif k == "RIGHT":
            self.turn(1)
        elif k == "LEFT":
            self.turn(-1)
        elif self.name in ("Places", "Encyclopedia"):
            self.list_key(k, hud, self.name)
        elif k == "DOWN":
            self.scroll += 1
        elif k == "UP":
            self.scroll = max(0, self.scroll - 1)
        elif k == "PGDN":
            self.scroll += 10
        elif k == "PGUP":
            self.scroll = max(0, self.scroll - 10)


# --- the backpack ---------------------------------------------------------------------------------
class Backpack(ListView):
    title = "Backpack"

    def groups(self, hud) -> list[tuple[str, list[int]]]:
        st = hud.game.state
        out: dict[str, list[int]] = {}
        for n, it in enumerate(st.inventory if st else []):
            out.setdefault(items.name(it), []).append(n)
        return list(out.items())

    def entries(self, hud) -> list[tuple[str, str]]:
        st = hud.game.state
        out = []
        for name, ns in self.groups(hud):
            it = st.inventory[ns[0]]
            out.append((f"{name} ×{len(ns)}" if len(ns) > 1 else name, item_detail(it, len(ns), hud)))
        return out

    def draw(self, f: Frame, hud) -> None:
        x, y, w, h = _area(f)
        f.fill(x, y, w, h)
        st = hud.game.state
        cap = items.capacity(st.inventory) if st else 0
        food = sum(1 for i in st.inventory if i["id"] in ("food", "rations")) if st else 0
        gear = (len(st.inventory) - food) if st else 0
        f.box(x, y, w, h, f"Backpack · gear {gear}/{cap} · food bag {food}/{items.FOOD_BAG}", "b")
        self.draw_list(f, x + 2, y + 2, w - 4, h - 4, hud)
        f.put(x + 2, y + h - 1, " ↑↓ choose · Enter open · Esc back ", "k")

    def key(self, k: str, hud) -> None:
        if k in ("ESC", "b", "B"):
            hud.close(self)
        elif k == "ENTER":
            gs = self.groups(hud)
            if gs:
                name, ns = gs[min(self.sel, len(gs) - 1)]
                hud.open(ItemView(name, ns[0], len(ns)))
        else:
            self.list_key(k, hud, "Backpack")


def item_detail(it: dict, count: int, hud) -> str:
    lines = [items.describe(it), f"How many: {count}.", f"Rarity: {it.get('rarity', 'common')}."]
    if "uses" in it:
        lines.append(f"Uses left: {it['uses']}.")
    if it["id"] == "food":
        st = hud.game.state
        plant = it.get("plant")
        safe = it.get("safe") or (plant and f"safe:{plant}" in st.knowledge)
        bad = plant and f"poison:{plant}" in st.knowledge
        lines.append(f"Food: +{it.get('food', 0)}. " + ("Poison." if bad else "Safe to eat." if safe else "You do not know if it is safe."))
    if it["id"] == "material":
        lines.append("Qualities: " + ", ".join(f"{p} {v}" for p, v in sorted(it["props"].items(), key=lambda kv: -kv[1])) + ".")
        ws = hud.world()
        use = ws.saga.use_of(it) if ws is not None and getattr(ws, "saga", None) else ""
        if use:
            lines.append(f"It could help {use}.")
    return "\n".join(lines)


class ItemView(TextView):
    """One thing in the pack: what it is, and what you can do with it."""

    def __init__(self, name: str, n: int, count: int) -> None:
        super().__init__(name, "")
        self.n, self.count, self.sel = n, count, 0

    def acts(self, hud) -> list[tuple[str, object]]:
        from .pack import PackScene

        st = hud.game.state
        ws = hud.world()
        if st is None or self.n >= len(st.inventory) or ws is None:
            return []
        it = st.inventory[self.n]
        pack = PackScene(st, ws.write, ws, ws.flora, ws.codex)
        out = []
        kind = "food" if it["id"] == "food" else items.BY_ID[it["id"]].kind if it["id"] in items.BY_ID else ""
        if kind == "food":
            out.append((f"Eat the {items.name(it)}", pack._use(self.n)))
        elif kind == "use":
            out.append((f"Use the {items.name(it)}", pack._use(self.n)))
        out.append((f"Throw away the {items.name(it)}", pack._drop(self.n)))
        return out

    def draw(self, f: Frame, hud) -> None:
        st = hud.game.state
        if st is None or self.n >= len(st.inventory):
            hud.close(self)
            return
        self.text = item_detail(st.inventory[self.n], self.count, hud)
        x, y, w, h = _area(f)
        f.fill(x, y, w, h)
        f.box(x, y, w, h, self.title, "b")
        lines = wrap(self.text, w - 4)
        for i, line in enumerate(lines[: h - 6]):
            f.line(x + 2, y + 1 + i, line)
        acts = self.acts(hud)
        top = y + h - 2 - len(acts)
        for i, (lab, _r) in enumerate(acts):
            f.line(x + 2, top + i, fit(("▸ " if i == self.sel else "  ") + lab, w - 4), "r" if i == self.sel else "", w - 4)
        f.put(x + 2, y + h - 1, " ↑↓ choose · Enter do it · Esc back ", "k")

    def key(self, k: str, hud) -> None:
        acts = self.acts(hud)
        if k in ("ESC", "BACKSPACE"):
            hud.close(self)
        elif k == "UP" and acts:
            self.sel = (self.sel - 1) % len(acts)
        elif k == "DOWN" and acts:
            self.sel = (self.sel + 1) % len(acts)
        elif k == "ENTER" and acts:
            from .game import Action

            lab, run = acts[self.sel]
            hud.close(self)
            hud.panels.clear()
            hud.act(Action(lab, run))
