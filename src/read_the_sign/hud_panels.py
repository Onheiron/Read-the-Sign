"""The HUD's big panels (M10): the journal (J) and the backpack (B), and a scrolling text view for any detail.

All the knowing is done here from the run: places from the mental map (mind.py), the encyclopedia from the codex,
the quest from the saga, the avatar from the character sheet, the log from what was written. The panels only draw.
"""

from __future__ import annotations

from . import climate, items, marks, mind, timing, twists, works
from .hud import Panel
from .ui.frame import Frame, Line, fit, wrap

TABS = ["Now", "Map", "Encyclopedia", "Quest", "People", "Avatar", "Log"]


def _area(f: Frame) -> tuple[int, int, int, int]:
    return 0, 0, f.w, f.h  # a panel takes the whole screen


class TextView(Panel):
    """A page of text you can scroll (Esc or Enter closes it)."""

    def __init__(self, title: str, text: str, make=None) -> None:
        """`make(width)` gives rows (a card: hud_cards.py) to show in place of the text."""
        self.title, self.text, self.scroll, self.make = title, text, 0, make

    def draw(self, f: Frame, hud) -> None:
        x, y, w, h = _area(f)
        f.fill(x, y, w, h)
        f.box(x, y, w, h, f"◆ {self.title.upper()}" if self.title else "", "Fc", "double", "Hc")
        card = self.make(w - 6) if self.make is not None else []
        lines = card or wrap(self.text, w - 4)
        rows = h - 3
        self.scroll = max(0, min(self.scroll, max(0, len(lines) - rows)))
        for i, line in enumerate(lines[self.scroll: self.scroll + rows]):
            if card:
                _draw_row(f, x + 3, y + 2 + i, line, w - 6)
            else:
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
    if not ws.located(tuple(pos)):  # only told of: which way, never where, so nothing of the land or the way there
        lines.append(f"You have only heard of it: {ws.where_text(tuple(pos))}.")
        return "\n".join(lines)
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


def codex_detail(ws, key: str) -> str:
    """An encyclopedia entry's notes, and for a plant whether you know it is safe to eat."""
    st = ws.state
    notes = list(st.codex[key]["notes"])
    told = any(n.startswith(("Poison", "Good to eat", "Safe")) for n in notes)  # what you learnt by eating it is noted already
    if key in {p.id for p in ws.flora} and not told:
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
    """The quest as a plan (Carlo, 2026-12-18: "what to do, where, why, what to expect; which tests are minor and which
    critical, which hard and which easy"): the goal and its stake, a bar of the steps done, a key, then the tree: the
    goal's ways, what each way needs first, and so on down; every way with its stat, how hard it is and what a failure
    costs, every step with where it is and whether it is done, waiting, open or lost."""
    from .saga import difficulty

    if ws is None or getattr(ws, "saga", None) is None:
        return [[("No quest yet.", "d")]]
    sg, st = ws.saga, ws.state
    done, total = sg.progress()
    won, lost = sg.won(), sg.lost()
    rows: list[Row] = []
    state = "reached" if won else "lost" if lost else f"{done} of {total} steps done"
    goal = sg.saga.nodes[sg.saga.goal]
    for i, line in enumerate(wrap(marks.cap(sg.saga.goal_text), max(10, width - 6 - len(state) - 2))):
        rows.append(([("GOAL  ", "t")] if i == 0 else [("      ", "")]) + [(line, "b")] +
                    ([(" " * max(2, width - 6 - len(line.text) - len(state)), ""), (state, "g" if won else "a" if lost else "d")] if i == 0 else []))
    pr = sg.saga.problem
    if pr is not None and pr.stake:
        rows += [[("      ", ""), (line, "d")] for line in wrap(pr.stake, width - 6)]
    for said in twists.status(sg, ws):  # M23: the days left, the one in your care, the target, the front
        rows += [[("      ", ""), (line, "a" if said.startswith("⧗") else "b")] for line in wrap(said, width - 6)]
    rows.append([])
    bar = max(8, min(42, width - 30))
    rows.append([(f"{'Steps':<9}", "")] + _gauge(done, total, bar, "g") + [(f" {done}/{total}", "b")])
    rows.append([("Key      ", ""), ("✓ done  ", "g"), ("○ to do  ", "t"), ("◌ needs a step first  ", "d"), ("✗ lost  ", "Mk"),
                 ("⚠ critical: fail it and the quest is lost", "a")])
    rows.append([])
    rows.append(_rule("The plan", width))
    dead = sg._dead()
    shown: set[int] = set()

    def note_row(lead: str, mark: str, mstyle: str, text: str, note: Row, style: str = "") -> list[Row]:
        room = width - len(lead) - len(mark) - sum(len(t) for t, _ in note) - 2
        if note and room < 28:  # a narrow window: the note goes under the step
            under = [(lead.replace("├", "│").replace("└", " ").replace("─", " ") + " " * len(mark), "d")] + note
            return note_row(lead, mark, mstyle, text, [], style) + [under]
        out = []
        for i, line in enumerate(wrap(marks.cap(text), max(10, room))):
            if i == 0:
                pad = " " * max(1, room - len(line.text) + 1)
                out.append([(lead, "d"), (mark, mstyle), (line, style), (pad, "")] + note)
            else:
                out.append([(lead.replace("├", "│").replace("└", " ").replace("─", " "), "d"), (" " * len(mark), ""), (line, style)])
        return out

    def step(nid: int, lead: str, cont: str) -> None:
        n = sg.saga.nodes[nid]
        is_goal = nid == sg.saga.goal
        if n.id in st.saga_cleared:
            mark, ms = "✓ ", "g"
        elif nid in dead:
            mark, ms = "✗ ", "Mk"
        else:
            mark, ms = ("★ ", "a") if is_goal else ("○ ", "t")
        if n.material:
            have = n.id in st.saga_cleared
            carried = sg.carried(n)
            rows.extend(note_row(lead, mark, ms, n.text, [("carry it" if not have else "you have it", "d")], "b" if not have else ""))
            if carried:
                rows.extend([[(cont + "   ", "d"), (line, "g")] for line in wrap(carried, max(10, width - len(cont) - 3))])
            elif not have and n.sources:
                rows.extend([[(cont + "   ", "d"), (line, "k")] for line in wrap(n.sources.strip(), max(10, width - len(cont) - 3))])
            return
        where = marks.plain(ws.where_text(n.pos)) if n.pos else ""
        rows.extend(note_row(lead, mark, ms, n.text, [("▸ " + where[: max(0, width // 3)], "d")] if where else [], "b"))
        if nid in shown:
            rows.append([(cont + "   ", "d"), ("(the same step as above)", "k")])
            return
        shown.add(nid)
        if n.about and n.id not in st.saga_cleared:
            rows.extend([[(cont + "   ", "d"), (line, "d")] for line in wrap(n.about, max(10, width - len(cont) - 3))])
        if n.id in st.saga_cleared:
            return
        ways = list(enumerate(n.ways))
        for k, (i, w) in enumerate(ways):
            last = k == len(ways) - 1
            closed = sg.way_closed(n, i)
            ready = not closed and sg.ready(n, w, ws)[0]
            wm, wst = ("✗ ", "Mk") if closed else ("▶ ", "g") if ready else ("◌ ", "d")
            crit = not closed and sg.critical(n, i)
            dc = sg.dc(n, w)
            note: Row = [(f"{w.stat} · ", "d"), (difficulty(dc), {"easy": "g", "fair": "", "hard": "a", "very hard": "Mk"}[difficulty(dc)])]
            if w.cost:  # M25: paid, not rolled
                note = [("paid · " + works.payable(sg, ws, w)[1], "t")]
            elif not w.stat:  # M24: a choice, not a roll
                note = [("your choice", "t")]
            if w.when:  # M26: only at its hour
                note += [(" · " + timing.words(w.when), "t")]
            if w.ripen:
                note += [(f" · takes {w.ripen} days", "t")]
            note += [(" · ", "d"), ("⚠ critical", "a")] if crit else [(" · minor", "d")] if not closed else [(" · closed", "Mk")]
            branch = cont + ("└─ " if last else "├─ ")
            hidden = sg.hidden(n, w)
            if hidden:
                wm, wst = "? ", "a"
            rows.extend(note_row(branch, wm, wst, sg.way_label(n, i), note, "d" if closed else "k" if hidden else ""))
            sub = cont + ("   " if last else "│  ")
            if closed:
                continue
            needs = [c for c in w.needs if sg.saga.nodes[c].cause] if hidden else w.needs  # the rest shows once you know why
            for j, c in enumerate(needs):
                lastc = j == len(needs) - 1
                step(c, sub + ("└─ " if lastc else "├─ "), sub + ("   " if lastc else "│  "))

    step(goal.id, "", "")
    links = sg.links()
    if links:  # why it is so: what you found out, and what you still wonder (causes.py)
        rows.append([])
        rows.append(_rule("Why", width))
        for i, lk in enumerate(links):
            node = sg.cause_node(i)
            if node is None:
                continue
            lead = "   " * i + ("└─ " if i else "")
            if sg.done(node):
                rows.extend(note_row(lead, "✓ ", "g", node.learn, []))
            else:
                rows.extend(note_row(lead, "? ", "a", node.text, [], "b"))
                for k, w in enumerate(node.ways):
                    if sg.way_closed(node, k):
                        continue
                    where = marks.plain(ws.where_text(w.pos)) if w.pos else ""
                    note: Row = [(f"{w.stat} · {difficulty(w.dc)}", "d")] + ([(" ▸ " + where[: max(0, width // 3)], "d")] if where else [])
                    rows.extend(note_row("   " * i + "   ├─ ", "◇ ", "t", w.text, note))
                break  # what lies beyond the first open question, you do not know yet
    if sg.saga.clues:  # M24: what you can find out before you choose
        from . import inquiry

        rows.append([])
        rows.append(_rule("What you can find out", width))
        for line in inquiry.board(sg, ws):
            rows.extend([[("   ", "d"), (x, "b")] for x in wrap(line, max(10, width - 3))])
        decided = inquiry.decided(sg)
        for c in sg.saga.clues:
            node = sg.saga.nodes[c]
            if sg.done(node):
                rows.extend(note_row("", "✓ ", "g", node.learn, []))
                continue
            if decided or sg.closed(node):
                continue
            rows.extend(note_row("", "? ", "a", node.text, [], "b"))
            for k, w in enumerate(node.ways):
                if sg.way_closed(node, k):
                    continue
                where = marks.plain(ws.where_text(w.pos)) if w.pos else ""
                note = [(f"{w.stat} · {difficulty(w.dc)}", "d")] + ([(" ▸ " + where[: max(0, width // 3)], "d")] if where else [])
                rows.extend(note_row("   ├─ ", "◇ ", "t", w.text, note))
    rows.append([])
    if won:
        rows.append([("★ ", "a"), ("The goal is reached.", "b")])
    elif lost:
        rows.append([("✗ ", "Mk"), ("No way to the goal is left to you.", "a")])
    rows.append([])
    from . import forward

    helping = forward.offers(ws) if forward.on() else []
    if helping:  # M41: who can show you how, who walks with you
        rows.append(_rule("Help at hand", width))
        for n in helping:
            for i, line in enumerate(wrap(n, width - 2)):
                rows.append([("✚ " if i == 0 else "  ", "g"), (line, "")])
        rows.append([])
    word = [n for n in st.quest_notes if not marks.plain(n).startswith("Step ")]
    if word:
        rows.append(_rule("Word along the way", width))
        for n in reversed(word[-12:]):
            for i, line in enumerate(wrap(n, width - 2)):
                rows.append([("• " if i == 0 else "  ", "t"), (line, "")])
    return rows


# --- the avatar: a sheet laid out, not text ----------------------------------------------------
Row = list[tuple[str, str]]  # pieces of a line: (text, style); text with marks is drawn by the colour of its marks

GROUPS = [("Body", ["Vigor", "Endurance", "Agility", "Stealth"]), ("Senses", ["Perception", "Hearing", "Smell", "Instinct"]),
          ("Mind", ["Intellect", "Memory", "Tongues", "Craft"]), ("Heart", ["Presence", "Empathy", "Courage", "Calm"]),
          ("Fortune", ["Luck", "Attention"])]
COLUMN = 35  # width of one group of stats: three side by side in the usual window


RIDE = ["badly", "well enough", "well", "as if born to it"]
DRIVE = ["badly", "well enough", "well", "blind"]


def avatar_rows(ws, width: int) -> list[Row]:
    """The body as a sheet (Carlo: "my stats with a bar, all in order, a real layout"): who it is, how it is now,
    its stats by group with a bar each (what hunger or tiredness take away for now in amber), its titles."""
    if ws is None:
        return [[("No body yet.", "d")]]
    from . import survival
    from .character import Character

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

    from . import needs

    if st.needs:  # M31: what this world asks of a body grown for another
        rows.append(_rule(f"Grown for {st.home.get('world', 'another world')}", width))
        for line in needs.rows(st):
            ok = "nothing answers" not in line
            rows += [[("✓ " if ok else "✗ ", "g" if ok else "Mk"), (w.text, "" if ok else "a")] for w in wrap(line, width - 2)]
        rows.append([])

    rows.append(_rule("Stats", width))
    lost: dict[str, int] = {s: base.stats[s] - now.stats[s] for s in base.stats if now.stats[s] < base.stats[s]}
    rows += stat_rows(base.stats, width, lost)
    why = survival.causes(st)
    why = why + ([("too heavy", needs.weakened(st))] if needs.weakened(st) else [])
    why = why + ([("rebirth modifiers", needs.mod_costs(st))] if needs.mod_costs(st) else [])
    if why:  # what the amber squares are
        rows.append([("■ ", "a"), ("taken away for now, it comes back:", "d")])
        rows += [[(f"  {w:<11}", "a"), (", ".join(f"{s} {v:+d}" for s, v in t.items()), "d")] for w, t in why]
        rows.append([])

    titles = ws.titles()
    if titles:
        rows.append(_rule("Titles", width))
        from .titles import BAD

        rows += [[("✦ ", "a"), (t.name, "b"), (f"  helps with {_title_help(t)}", "d")] if t.tag not in BAD else
                 [("✗ ", "Mk"), (t.name, "b"), ("  held against you by those who know it", "d")] for t in titles]
        rows.append([])
    known = [(int(p), n) for p, n in st.standing.items() if n and ws.world.cultures and int(p) < len(ws.world.cultures)]
    if known:  # how each people takes you (deeds.py)
        rows.append(_rule("How peoples take you", width))
        words = {-3: "hate you", -2: "will not have you", -1: "distrust you", 1: "welcome you", 2: "trust you", 3: "call you one of their own"}
        rows += [[("● " if n > 0 else "○ ", "g" if n > 0 else "Mk"), (str(ws.world.cultures[p].name), "U"), (f"  {words[n]}", "d")]
                 for p, n in sorted(known)]
        rows.append([])
    from . import economy

    rows.append(_rule("Purse", width))  # M22 (economy.py)
    rows.append([("¤ ", "a"), (economy.purse_text(ws.world, st).capitalize(), "b" if economy.purse(st) else "d")])
    rows.append([])
    hands = items.held(st.inventory)
    rows.append(_rule("Hands", width))
    rows.append([("☛ ", "a"), (", ".join(items.name(i) for i in hands) if hands else "Both hands free", "b" if hands else "d")])
    rows.append([])
    if getattr(st, "companion", "") and st.companion in ws.species:  # a beast fed what it eats (ecology.py)
        from .cycle import COMPANION

        sp = ws.species[st.companion]
        rows.append(_rule("Companion", width))
        rows.append([("♞ ", "A"), (marks.tag("animal", sp.id, str(ws.creature_word(sp))), ""), (f"  {COMPANION[sp.size]}", "d")])
        if st.mount == sp.id:
            rows.append([("  ", ""), (f"you ride it {RIDE[st.ride]}", "b")])
        rows.append([])
    if twists.charge(st) is not None:  # M23: someone or something in your care
        rows.append(_rule("In your care", width))
        rows.append([("◈ ", "a"), (twists.charge_text(st), "b")])
        rows.append([])
    if st.vehicle:  # M21 (transport.py)
        v = st.vehicle
        fuel = f", fuel {v.get('fuel', 0)}/6 ({v['fuel_need']})" if v.get("fuel_need") else ""
        rows.append(_rule("Vehicle", width))
        rows.append([("⛭ ", "a"), (v["name"], ""), (f"  you drive it {DRIVE[st.drive]}{fuel}", "d")])
        rows.append([])
    if mind.on() and st.legs:
        rows.append(_rule("Ways you know", width))
        rows += [[(line, "")] for line in mind.legs_text(st)]
    return rows


def _rule(title: str, width: int) -> Row:
    """A section's heading: a diamond, its name, a rule to the edge (the HUD rehaul)."""
    return [("◆ ", "t"), (title + " ", "t"), ("─" * max(0, width - len(title) - 3), "d")]


def stat_rows(stats: dict[str, int], width: int, lost: dict[str, int] | None = None) -> list[Row]:
    """The 18 stats in their five groups, a bar each, the groups side by side as the width allows (the journal's
    Avatar tab, the cradle and the choice of an avatar on the ship): what is taken away for now in amber."""
    from .character import HIGH, LEVELS

    lost = lost or {}
    blocks = [[[("◆ ", "t"), (name + " ", "t"), ("─" * (COLUMN - len(name) - 5), "d")]] + [_stat_row(s, stats[s], lost.get(s, 0), LEVELS, HIGH) for s in names]
              for name, names in GROUPS]
    rows: list[Row] = []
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
    return rows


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
        lines = [f"{marks.cap(c.race.body)}." if c.race.body else "", f"They live in {c.homes}." if c.homes else "",
                 f"They dress in {c.dress}." if c.dress else "", f"Their craft: {c.craft}." if c.craft else ""]
        lines += [marks.cap(x) + "." for x in c.customs]
        if getattr(c, "pid", -1) >= 0:  # M18: how far they have come, and what they had
            from . import tech

            lines.append(f"They live in {tech.age(c)}. {tech.works(c)}")
        from .genesis import HOMES, minds_kin, of_world

        kin = minds_kin(of_world(world))
        if kin is not None:  # where they come from, far back (genesis.py)
            lines.append(f"Far back, their line goes to {kin.name}, the kin that {HOMES[kin.home][1]}.")
        return f"The {c.name}", "\n".join(x for x in lines if x)
    if kind == "folk":
        from . import folk

        p = folk.by_id(world, key)
        entry = st.codex.get(f"folk:{key}")
        if p is None:
            return "", ""
        if entry is None:
            return marks.plain(p.label()), f"You have not spoken to them yet. They are the {p.job} of {p.town}."
        return marks.plain(p.label()), "\n".join(entry["notes"])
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
        hole = getattr(planet, "hole", None) if planet else None
        if hole is not None and hole.name == key:
            return str(hole.name), ("A black hole far out in the system: a ring of fire round nothing. It gives no light; it bends the stars "
                                    "round it, and drifts round the sky once a year. Near it, they say, time runs slow.")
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
        from .hud_codex import CodexView
        from .hud_map import MapView

        self.map, self.codex = MapView(), CodexView()

    @property
    def name(self) -> str:
        return TABS[self.tab]

    def text(self, hud) -> str:
        return "\n".join(hud.log[-1500:])

    def draw(self, f: Frame, hud) -> None:
        x, y, w, h = _area(f)
        f.fill(x, y, w, h)
        f.box(x, y, w, h, "◆ JOURNAL", "Fv", "double", "Hv")
        cx = x + 2
        for i, name in enumerate(TABS):
            label = f" {name} "
            news = name == "Quest" and hud.journal_news()
            cx = f.put(cx, y + 1, label + ("✦ " if news else ""), "Hv" if i == self.tab else ("a" if news else "k")) + 1
        f.put(x, y + 2, "╟" + "─" * (w - 2) + "╢", "Fv")
        body_y, body_h = y + 3, h - 4
        if self.name == "Encyclopedia":
            self.codex.draw(f, x + 2, body_y, w - 4, body_h, hud.world())
            hint = " ←→ tabs · ↑↓ choose · Enter open/close · + open all · - close all · Esc back "
        elif self.name == "Map":
            self.map.draw(f, x + 2, body_y, w - 4, body_h, hud.world())
            hint = " Tab tabs · arrows move · C you · Enter what is there · L legend · Esc back "
        else:
            if self.name == "Quest":
                hud.journal_seen = hud.quest_signature()
            from .hud_env import now_rows
            from .sim.known import rows as people_rows

            rows = {"Now": now_rows, "Quest": quest_rows, "People": people_rows, "Avatar": avatar_rows}.get(self.name)
            lines = rows(hud.world(), w - 4) if rows else wrap(self.text(hud), w - 4)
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
        elif self.name == "Encyclopedia":
            self.codex.key(k, hud.world(), hud.w - 4)
        elif k == "DOWN":
            self.scroll += 1
        elif k == "UP":
            self.scroll = max(0, self.scroll - 1)
        elif k == "PGDN":
            self.scroll += 10
        elif k == "PGUP":
            self.scroll = max(0, self.scroll - 10)


# --- the backpack ---------------------------------------------------------------------------------
KIND_ICON = {"tool": ("⚒", "t"), "use": ("✚", "a"), "food": ("◒", "g"), "material": ("◆", "P")}
KIND_HEAD = {"tool": "Tools", "use": "Supplies", "food": "Food", "material": "Materials"}


def _kind(it: dict) -> str:
    if it["id"] in ("food", "rations"):
        return "food"
    if it["id"] == "material":
        return "material"
    return items.BY_ID[it["id"]].kind if it["id"] in items.BY_ID else "tool"


class Backpack(ListView):
    """The pack laid out (Carlo: "a real layout, with highlights"): how full it is, what you carry by kind with its
    rarity, and a card of the chosen thing beside the list."""

    title = "Backpack"

    def groups(self, hud) -> list[tuple[str, list[int]]]:
        st = hud.game.state
        out: dict[str, list[int]] = {}
        order = list(KIND_HEAD)
        inv = st.inventory if st else []
        for n in sorted(range(len(inv)), key=lambda n: (order.index(_kind(inv[n])), -items.RARITIES.index(inv[n].get("rarity", "common")))):
            out.setdefault(items.name(inv[n]), []).append(n)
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
        f.box(x, y, w, h, "◆ BACKPACK", "Fl", "double", "Hl")
        st = hud.game.state
        if st is None:
            return
        cap = items.capacity(st.inventory)
        food = sum(1 for i in st.inventory if _kind(i) == "food")
        gear = len(st.inventory) - food
        hands = items.held(st.inventory)
        row: Row = [("Gear ", "")] + _gauge(gear, cap, cap * 2, "t" if gear < cap else "a") + [(f" {gear}/{cap}", "b"),
                    ("     Food bag ", "")] + _gauge(food, items.FOOD_BAG, items.FOOD_BAG * 2, "g" if food < items.FOOD_BAG else "a") + \
            [(f" {food}/{items.FOOD_BAG}", "b")] + [("     ☛ ", "a"), (", ".join(items.name(i) for i in hands) or "hands free", "b" if hands else "d")]
        _draw_row(f, x + 3, y + 2, row, w - 6)
        ws = hud.world()
        if ws is not None:  # M22: what you carry in money (economy.py)
            from . import economy

            _draw_row(f, x + 3, y + 3, [("¤ ", "a"), (economy.purse_text(ws.world, st).capitalize(), "b" if economy.purse(st) else "d")], w - 6)
        gs = self.groups(hud)
        lw = max(30, min(46, (w - 8) * 2 // 5))
        rw = w - 8 - lw - 3
        top = y + 4
        if not gs:
            f.put(x + 3, top, "Your pack is empty.", "d")
        else:
            self.sel = max(0, min(self.sel, len(gs) - 1))
            rows: list[tuple[Row, int | None]] = []  # a row of the list, and which group it is (None: a heading)
            last = None
            for j, (name, ns) in enumerate(gs):
                it = st.inventory[ns[0]]
                k = _kind(it)
                if k != last:
                    if last is not None:
                        rows.append(([], None))
                    rows.append((_rule(KIND_HEAD[k], lw), None))
                    last = k
                icon, ist = KIND_ICON[k]
                rar = it.get("rarity", "common")
                r = items.RARITIES.index(rar) if rar in items.RARITIES else 0
                on = j == self.sel
                hand = any(st.inventory[n].get("held") for n in ns)
                rows.append(([("▸ " if on else "  ", "t"), (icon + " ", ist), (f"{name}", "r" if on else ""),
                              (f" ×{len(ns)}" if len(ns) > 1 else "", "b"), (f"  {rar}", f"R{r}"), ("  ☛ in hand" if hand else "", "a")], j))
            view = h - (top - y) - 2
            at = next(i for i, (_r, j) in enumerate(rows) if j == self.sel)
            self.top = max(0, min(self.top, at - 1))
            if at >= self.top + view:
                self.top = at - view + 1
            for i, (r_, _j) in enumerate(rows[self.top: self.top + view]):
                _draw_row(f, x + 3, top + i, r_, lw)
            name, ns = gs[self.sel]
            for i, r_ in enumerate(item_card(st.inventory[ns[0]], len(ns), name, rw, hud)[:view]):
                _draw_row(f, x + 3 + lw + 3, top + i, r_, rw)
        f.put(x + 2, y + h - 1, " ↑↓ choose · Enter eat, use, hold or throw away · Esc back ", "k")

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


def item_card(it: dict, count: int, name: str, width: int, hud) -> list[Row]:
    """The chosen thing in the pack: its name and rarity, what it does, and for food whether it is safe, for a
    material its qualities as bars and what it could help with."""
    st = hud.game.state
    k = _kind(it)
    rar = it.get("rarity", "common")
    r = items.RARITIES.index(rar) if rar in items.RARITIES else 0
    icon, ist = KIND_ICON[k]
    rows: list[Row] = [_rule(marks.plain(name), width), [(icon + " ", ist), (KIND_HEAD[k][:-1] if k != "food" else "Food", "d"),
                                                          ("  ·  ", "d"), (rar, f"R{r}"), (f"  ·  you carry {count}" if count > 1 else "", "d")], []]
    if k == "food":
        plant = it.get("plant")
        safe = it.get("safe") or (plant and f"safe:{plant}" in st.knowledge) or it["id"] == "rations"
        bad = plant and f"poison:{plant}" in st.knowledge
        rows.append([("◒ ", "g"), (f"+{it.get('food', 0) if it['id'] == 'food' else items.amount('rations', rar)} food", "b")]
                    + ([(f"  ·  {it['uses']} meals left", "d")] if "uses" in it else []))
        rows.append([("✗ Poison: it will make you sick", "Mk")] if bad else [("✓ Safe to eat", "g")] if safe else
                    [("? You do not know if it is safe", "a")])
    elif k == "material":
        rows.append([("Qualities", "t")])
        for p, v in sorted(it["props"].items(), key=lambda kv: -kv[1]):
            rows.append([(f"  {p:<11}", "")] + _gauge(v, 9, 18, "P") + [(f" {v}", "b")])
        ws = hud.world()
        use = ws.saga.use_of(it) if ws is not None and getattr(ws, "saga", None) else ""
        if use:
            rows.append([])
            rows += [[(ln, "a")] for ln in wrap(f"It could help {use}.", width)]
        if it.get("made"):
            rows += [[], [(f"Made by hand: {it['made']}.", "d")]]
        from .crafting import could_become

        can = could_become(it)
        if can:
            rows += [[], [("Could become", "t")]] + [[("  · ", "d"), (c, "")] for c in can]
    else:
        d = items.BY_ID[it["id"]]
        rows += [[(ln, "")] for ln in wrap(marks.cap(d.text.format(n=items.amount(it["id"], rar))) + ".", width)]
        if d.uses:
            rows.append([(f"{it.get('uses', d.uses)} uses left", "d")])
        elif it["id"] in items.HELD:
            rows.append([("☛ In your hand." if it.get("held") else
                          "Held in one hand: it works while a hand is free to take it up; in hand it lets you do more.", "a" if it.get("held") else "d")])
        else:
            rows.append([("A tool: it helps for as long as you carry it.", "d")])
    return rows


def item_detail(it: dict, count: int, hud) -> str:
    lines = [items.describe(it), f"How many: {count}.", f"Rarity: {it.get('rarity', 'common')}."]
    if "uses" in it:
        lines.append(f"Uses left: {it['uses']}.")
    ws = hud.world()
    people = ws.nearest_people(ws.pos) if ws is not None and getattr(ws, "world", None) is not None and ws.world.cultures else None
    if people is not None:  # M22: what a market would give for it (economy.py)
        from . import economy

        c = ws.world.cultures[people]
        n = int(economy.worth(it) * 0.5 / economy.rate(c))
        lines.append(f"A market of the {c.name} would give about {economy.money(c, n)} for it." if n else "Nobody would pay for it.")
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
        elif it["id"] in items.HELD:
            out.append((f"Put away the {items.name(it)}" if it.get("held") else f"Hold the {items.name(it)}", pack._hold(self.n)))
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
        f.box(x, y, w, h, f"◆ {self.title.upper()}" if self.title else "", "Fc", "double", "Hc")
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
