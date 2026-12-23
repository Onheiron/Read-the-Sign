"""Cards for what you know of a plant or a beast (Carlo, 2026-12-22: "the details are mostly text, little highlight: Grows
could be set apart; make it fancier, more advanced and interesting").

A card is rows (hud_panels.Row): a title line with the thing's name in its kind's colour and pills for what matters most
(safe / poison / untried; dangerous / wary / shy; size; day or night), then sections, each a heading with a rule:
where it lives (biomes as chips), its year (the four seasons as cells: bloom, fruit, leaf, died back; only what you saw
unless folk told you its uses), what it yields (its material's qualities as bars, once you know them), what it is good
for, its place in the web (who pollinates it, who eats it, what it eats, what hunts it: only beasts you know by name),
its senses (eyes, hearing, smell, blood, breath as meters), its signs (tracks, call, ground, breeding, where its herds
go), the names other peoples give it, and your own notes. Nothing is shown you have not learnt.

Used by the explain panel (`hud.Hud._explain_key` → `hud_panels.TextView(rows=)`) and the encyclopedia's open entries
(`hud_codex.Entry.rows`).
"""

from __future__ import annotations

from . import marks

Row = list

SEASON_ICON = {"spring": "❀", "summer": "☀", "autumn": "❦", "winter": "❄"}
LAYER_WORD = {"canopy": "tree", "shrub": "shrub", "ground": "ground cover", "rock": "on rock", "water": "in water"}
LAYER_ICON = {"canopy": "♣", "shrub": "✿", "ground": "⁖", "rock": "◆", "water": "≈"}
TEMPER = {"aggressive": ("▲ DANGEROUS", "Pk"), "wary": ("◐ WARY", "Pu"), "skittish": ("· SHY", "O0")}
SIZE = {"small": "▪ small", "medium": "■ medium", "large": "█ large"}
ACTIVE = {"day": "☀ by day", "night": "☾ by night", "any": "◐ day and night"}
EYES = {"day": ("sees by day", 3), "heat": ("sees your warmth", 4), "none": ("eyeless", 0), "signal": ("sees the colours of blooms", 3),
        "wide": ("wide eyes, sees in the dark", 4), "glow": ("sees glow", 2)}
HEAR = {"far": ("hears far off", 4), "ground": ("feels steps through the ground", 4), "keen": ("keen ears", 3), "plain": ("plain hearing", 2)}
SMELL = {"keen": ("a keen nose", 4), "plain": ("smells as you do", 2), "none": ("no nose", 0)}
BLOOD = {"hot": "hot-blooded: quick at any hour", "warm": "warm-blooded", "cold": "cold-blooded: slow in the cold of dawn",
         "slow": "slow blood: sluggish", "bulk": "keeps warm by its bulk"}
ROLE = {"grazer": "grazer", "pollinator": "pollinator", "hunter": "hunter", "apex": "top hunter", "scavenger": "scavenger", "machine": "machine"}


def heading(text: str, width: int) -> Row:
    return [("◆ ", "t"), (text.upper() + " ", "t"), ("─" * max(0, width - len(text) - 3), "d")]


def pill(text: str, style: str) -> list:
    return [(f" {text} ", style), (" ", "")]


def chips(words: list[str], style: str, width: int, icon: str = "▪") -> list[Row]:
    """Words as chips, as many to a row as fit."""
    rows: list[Row] = []
    row: Row = []
    used = 0
    for w in words:
        n = len(w) + 4
        if row and used + n > width:
            rows.append(row)
            row, used = [], 0
        row += [(icon + " ", style), (w, style), ("  ", "")]
        used += n
    if row:
        rows.append(row)
    return rows


def bar(v: int, top: int, n: int, style: str = "g") -> list:
    k = round(n * max(0, min(v, top)) / max(1, top))
    return [("▰" * k, style), ("▱" * (n - k), "d")]


def para(text: str, width: int, style: str = "", lead: str = "") -> list[Row]:
    from .ui.frame import wrap

    out: list[Row] = []
    for i, line in enumerate(wrap(text, width - len(lead))):
        out.append([(lead if i == 0 else " " * len(lead), "d"), (line, style)])
    return out


def _len(row: Row) -> int:
    return sum(len(t.text) if hasattr(t, "text") else len(marks.plain(t)) for t, _ in row)


def layout(head: list[Row], sections: list[tuple[str, list[Row]]], width: int) -> list[Row]:
    """The title rows across, then the sections: in two columns on a wide card (balanced by height), else one."""
    if width < 76:
        out = list(head)
        for name, body in sections:
            out += [[], heading(name, width)] + body
        return out
    col = (width - 3) // 2
    built = [[heading(name, col)] + body + [[]] for name, body in sections]
    left: list[Row] = []
    right: list[Row] = []
    for b in built:  # each section to the shorter column, in order
        (left if len(left) <= len(right) else right).extend(b)
    out = list(head) + [[]]
    for i in range(max(len(left), len(right))):
        a = left[i] if i < len(left) else []
        b = right[i] if i < len(right) else []
        out.append(a + [(" " * max(0, col - _len(a)), ""), (" │ ", "d")] + b)
    return out


def _known_animal(ws, sid: str) -> str:
    """The name you know a beast by, or "" if you do not know it."""
    e = ws.state.codex.get(f"animal:{sid}")
    return marks.plain(e["title"]) if e else ""


def _known_plant(ws, pid: str) -> str:
    e = ws.state.codex.get(pid)
    return marks.plain(e["title"]) if e else ""


def _split_notes(notes: list[str]) -> tuple[list[str], list[str], list[str]]:
    """(names in other tongues, seen-in-season notes, the rest)."""
    names, seen, rest = [], [], []
    for n in notes:
        p = marks.plain(n)
        if p.startswith("The ") and " call it " in p:
            names.append(n)
        elif p.startswith("Seen "):
            seen.append(n)
        else:
            rest.append(n)
    return names, seen, rest


def _cw(width: int) -> int:
    return (width - 3) // 2 if width >= 76 else width


def hint(text: str, width: int) -> list[Row]:
    return para(text, width, "d", "  ? ")


def plant(ws, pid: str, width: int) -> list[Row]:
    from . import biology, ecology, materials

    p = next((x for x in ws.flora if x.id == pid), None)
    entry = ws.state.codex.get(pid)
    if p is None or entry is None:
        return []
    st, world, cw = ws.state, ws.world, _cw(width)
    title = marks.plain(entry["title"])
    head: list[Row] = [[(LAYER_ICON.get(p.layer, "✿") + " ", "P"), (title.upper(), "P")]]
    top: Row = []
    if f"safe:{pid}" in st.knowledge:
        top += pill(f"✓ SAFE · +{p.food} food", "O0")
    elif f"poison:{pid}" in st.knowledge:
        top += pill(f"✗ POISON · -{p.harm} health", "Pk")
    else:
        top += pill("? UNTRIED", "Pu")
    top += pill(LAYER_WORD.get(p.layer, p.layer), "card")
    feed = biology.feeds(world, p)
    if feed:
        top += pill({"light": "☀ lives on light", "heat": "♨ lives on the rock's heat", "rot": "❦ lives on rot"}.get(feed, feed), "card")
    head.append(top)
    names, seen, rest = _split_notes(entry["notes"])
    secs: list[tuple[str, list[Row]]] = []
    looks = para(marks.cap(p.look()) + "; " + p.trait + ".", cw)
    colour = biology.bloom(world, p)
    if colour:
        looks += para(f"Its blooms and fruit wear {colour}." if biology.can_see(world, st) else
                      "Its blooms show in a light your eyes do not see.", cw, "d")
    secs.append(("Looks", looks))
    secs.append(("Grows in", chips(list(p.biomes), "L", cw)))
    eco = getattr(ws, "eco", None)
    year = eco.years.get(pid) if eco is not None else None
    told = f"uses:{pid}" in st.knowledge
    noted = {x.split()[-1].rstrip(".") for x in (marks.plain(n) for n in seen)}
    if year is not None:
        cells: list[Row] = []
        for season in ecology.SEASONS:
            if not (told or season in noted):
                what, style = "?", "d"
            elif season == year.blooms:
                what, style = "✿ in bloom", "Mg"
            elif season == year.fruits:
                what, style = "● in fruit", "a"
            elif season == "winter" and year.dies_back:
                what, style = "˟ died back", "d"
            else:
                what, style = "· in leaf", "g"
            cells.append([(f"  {SEASON_ICON[season]} {season:<8}", "k"), (what, style)])
        if not told and len(noted) < 4:
            cells += hint("seen in more seasons, or told by a healer", cw)
        secs.append(("Its year", cells))
    known_yield = f"lore:{pid}" in st.knowledge or told or any(marks.plain(n).startswith("Its ") for n in rest)
    rest = [n for n in rest if not marks.plain(n).startswith("Its ")]
    if known_yield:
        mat = materials.of_plant(world.seed, p)
        y = para(marks.cap(marks.plain(mat.name)), cw, "P")
        for prop, v in sorted(mat.props.items(), key=lambda kv: -kv[1])[:6]:
            y.append([(f"  {prop:<12}", ""), *bar(v, 9, min(14, max(6, cw - 20)), "g" if v >= 6 else "a"), (f" {v}", "b")])
        secs.append(("Yields", y))
    else:
        secs.append(("Yields", hint("gather it, or ask a healer, to learn what it gives", cw)))
    if told and year is not None and year.uses:
        good: list[Row] = []
        for use, how in year.uses:
            good += para(f"{use}: {how}", cw, "", "  ◇ ")
        secs.append(("Good for", good))
    web: list[Row] = []
    if year is not None and year.pollinator:
        who = "the wind" if year.pollinator == "wind" else _known_animal(ws, year.pollinator)
        web.append([("  carried by  ", "d"), (who or "something you do not know", "A" if who and who != "the wind" else "d")])
    if eco is not None:
        eaters = [n for n in (_known_animal(ws, w.species) for w in eco.ways.values() if ("plant", pid) in w.eats) if n]
        if eaters:
            web.append([("  eaten by    ", "d"), (", ".join(eaters), "A")])
    if web:
        secs.append(("In the web", web))
    if names:
        secs.append(("Other names", [r for n in names for r in para(marks.plain(n), cw, "U", "  ☻ ")]))
    notes = rest[1:] + seen
    if notes:
        secs.append(("Your notes", [r for n in notes for r in para(marks.plain(n), cw, "", "  · ")]))
    return layout(head, secs, width)


def animal(ws, sid: str, width: int) -> list[Row]:
    from . import biology

    sp = ws.species.get(sid)
    entry = ws.state.codex.get(f"animal:{sid}")
    if sp is None or entry is None:
        return []
    st, world, cw = ws.state, ws.world, _cw(width)
    head: list[Row] = [[("☗ ", "A"), (marks.plain(entry["title"]).upper(), "A")]]
    t = TEMPER.get(sp.temperament, ("?", "card"))
    eco = getattr(ws, "eco", None)
    s = biology.senses(world, sp, eco)
    head.append(pill(*t) + pill(SIZE.get(sp.size, sp.size), "card") + pill(ACTIVE.get(sp.active, sp.active), "card")
                + pill(ROLE.get(s.role, s.role), "card"))
    secs: list[tuple[str, list[Row]]] = [("Looks", para(marks.cap(sp.look()) + ".", cw)), ("Lives in", chips(list(sp.biomes), "L", cw))]
    if not sp.machine:
        sense: list[Row] = []
        for label, (text, lv) in (("Eyes", EYES.get(s.eyes, (s.eyes, 2))), ("Ears", HEAR.get(s.hearing, (s.hearing, 2))),
                                  ("Nose", SMELL.get(s.smell, (s.smell, 2)))):
            sense.append([(f"  {label:<5}", "k"), *bar(lv, 4, 6, "Mk" if lv >= 4 else "a" if lv >= 3 else "d"), (f" {text}", "")])
        sense += para(BLOOD.get(s.blood, s.blood), cw, "", "  ♥ ")
        if s.breath:
            sense += para(s.breath, cw, "d", "  ≋ ")
        secs.append(("Senses", sense))
    w = eco.ways.get(sid) if eco is not None else None
    if w is not None:
        eats = [_known_animal(ws, k) if kind == "animal" else _known_plant(ws, k) if kind == "plant" else "carrion" for kind, k in w.eats]
        hunted = [n for n in (_known_animal(ws, h) for h in w.eaten_by) if n]
        web: list[Row] = []
        if any(eats):
            web.append([("  eats       ", "d"), (", ".join(e for e in eats if e), "A")])
        if len([e for e in eats if e]) < len(eats):
            web.append([("  and        ", "d"), ("things you do not know yet", "d")])
        if hunted:
            web.append([("  hunted by  ", "d"), (", ".join(hunted), "Mk")])
        if web:
            secs.append(("In the web", web))
        signs: list[Row] = []
        if f"signs:{sid}" in st.knowledge:
            signs += para(w.track, cw, "", "  ∴ tracks ") + para(w.sign, cw, "", "  ▤ ground ")
        if f"call:{sid}" in st.knowledge:
            signs += para(w.call, cw, "", "  ♪ call   ")
        if f"ways:{sid}" in st.knowledge:
            signs += para(f"breeds in {w.breeds}" + (f"; its herds go away in {w.away}" if w.away else ""), cw, "", "  ↻ year   ")
        secs.append(("Its signs", signs or hint("read its tracks, or ask a hunter or a herder", cw)))
    names, seen, rest = _split_notes(entry["notes"])
    rest = [n for n in rest[1:] if "hunts by" not in marks.plain(n)]
    if names:
        secs.append(("Other names", [r for n in names for r in para(marks.plain(n), cw, "U", "  ☻ ")]))
    if rest or seen:
        secs.append(("Your notes", [r for n in rest + seen for r in para(marks.plain(n), cw, "", "  · ")]))
    return layout(head, secs, width)


def material(ws, it: dict, width: int) -> list[Row]:
    """A material you carry: its qualities as bars, what it could become, what your quest could use it for."""
    from . import items

    cw = _cw(width)
    head: list[Row] = [[("◆ ", "P"), (marks.plain(items.name(it)).upper(), "P")]]
    made = it.get("made", "")
    head.append(pill(f"made: {made}", "card") if made else pill("raw", "card"))
    q: list[Row] = []
    for prop, v in sorted(it.get("props", {}).items(), key=lambda kv: -kv[1]):
        q.append([(f"  {prop:<12}", ""), *bar(v, 9, 14, "g" if v >= 6 else "a"), (f" {v}", "b")])
    secs: list[tuple[str, list[Row]]] = [("Qualities", q or hint("nothing you can name", cw))]
    secs.append(("What it is", para(marks.cap(marks.plain(items.describe(it))), cw)))
    from . import matter

    if matter.on():  # M43: what it is like to hold
        secs.append(("In the hand", para(marks.cap(matter.words(it)) + ".", cw)))
    from .crafting import could_become

    could = could_become(it)
    if could:
        secs.append(("Could become", [r for c in could[:6] for r in para(marks.plain(str(c)), cw, "", "  ⚒ ")]))
    saga = getattr(ws, "saga", None)
    use = saga.use_of(it) if saga is not None else ""
    if use:
        secs.append(("For your quest", para(f"It could help {marks.plain(use)}.", cw, "a", "  ★ ")))
    return layout(head, secs, width)


def card(ws, kind: str, key: str, width: int) -> list[Row]:
    """A card for a marked word or an encyclopedia key, or [] where there is none (the text is shown then)."""
    if ws is None:
        return []
    if kind == "plant":
        return plant(ws, key, width)
    if kind == "animal":
        return animal(ws, key.split(":", 1)[-1], width)
    if kind == "material":
        it = next((i for i in ws.state.inventory if i["id"] == "material" and (i.get("mat") or i["name"]) == key), None)
        return material(ws, it, width) if it is not None else []
    return []
