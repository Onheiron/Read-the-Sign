"""The HUD's side card (the rehaul, Carlo 2026-12-22: "show me what matters for what I am doing, with a clear highlight").

Beside the text, top to bottom: what needs you now (alerts: hunger, tiredness, wounds, gear running down, being lost,
a deadline), the goal and how far along it is, the next steps and where they are, and the choice under the cursor:
what it rolls, its odds, what helps, what is at stake. Built from the world scene (`hud.world()`), drawn by `hud.Hud`.
Also the icon and the pill of each choice (`choice_parts`), so the choices read at a glance.
"""

from __future__ import annotations

import math
import re

from . import marks
from .ui.frame import ODDS, Line, fit, wrap

Row = list[tuple[object, str]]
# what a choice is about, by how its label starts: (words, icon, style)
ICONS = [
    (("Tend the sick", "Give food to"), "♥", "g"), (("Steal", "Lift food", "Rob "), "✂", "Mk"), (("Let ",), "↩", "d"),
    (("Continue",), "»", "b"), (("Talk", "Ask", "Listen", "Hail"), "☻", "U"), (("Go to the market", "Buy", "Sell", "Change", "Haggle", "Fill", "Mend"), "¤", "a"),
    (("Gather", "Pick"), "✿", "P"), (("Hunt", "Strike", "Drive it off", "Fight"), "⚔", "Mk"), (("Try to flee", "Run", "Slip"), "➶", "d"),
    (("Search", "Go down", "Study", "Climb back"), "⌂", "L"), (("Test", "Eat", "Feed", "Taste", "Look for food"), "◒", "a"),
    (("Wait",), "⧗", "t"), (("Leave", "Back", "Walk on", "Just pass", "Move on", "Done", "Ignore", "Wave", "Fly on"), "↩", "d"),
    (("Set course", "Come into orbit"), "✶", "S"), (("Land", "Send"), "▼", "t"), (("Wear", "Grow"), "☺", "U"),
    (("Work", "Patch", "Make", "Break"), "⚒", "P"), (("Take",), "✚", "g"), (("Accuse", "Stand for", "Plead", "Give"), "⚖", "a"),
    (("Save", "Call the ship"), "◈", "d"), (("Visit",), "◈", "v"),
]
ARROWS = "←↑→↓↖↗↘↙⟲"


ROLL = re.compile(r"\s*\[(?P<stat>[A-Z][a-z]+)(?P<extra>(?:, [^\]]*?)?)(?:, (?P<odds>[a-z ]+odds|sure))?\]"
                  r"(?:\s*\((?P<need>\d+)\+ on the d20\))?\s*$")
POSITION = re.compile(r"\b(controlled|risky|desperate)(?:, (limited|great) effect)?\)")
# M41: what the position and the effect of a quest try mean (forward.py)
MEANS = {"controlled": ("g", "Controlled: you looked it over; a bad failure only bars the way"),
         "risky": ("a", "Risky: a failure bars the way, a bad one hurts"),
         "desperate": ("Mk", "Desperate: no room for a mistake, even a failure hurts"),
         "limited": ("a", "Limited effect: a bare success gets it only half done"),
         "great": ("g", "Great effect: what you bring fits; a bare success counts as clean")}
KILL = "a bad failure could kill you"


def roll_of(plain: str) -> dict | None:
    """What a choice's label says of its roll: stat, odds, the d20 it needs, what helps, the warning, position, effect;
    `start` is where the roll's bracket begins."""
    m = ROLL.search(plain)
    if not m:
        return None
    extra = [x.strip() for x in m.group("extra").split(", ") if x.strip()]
    warn = any(KILL in x for x in extra)
    pos = POSITION.search(plain[: m.start()])
    return {"stat": m.group("stat"), "odds": m.group("odds") or "", "need": m.group("need") or "", "warn": warn,
            "helps": [x for x in extra if KILL not in x], "position": pos.group(1) if pos else "",
            "effect": (pos.group(2) or "") if pos else "", "start": m.start()}


def choice_parts(label: str, quest: bool) -> tuple[str, str, Line, tuple[str, str] | None]:
    """A choice as the HUD lays it out: (icon, its style, the label without its roll, the pill (text, style) or None)."""
    plain = marks.plain(label)
    r = roll_of(plain)
    pill = None
    line = fit(label, 400)
    if r is not None:
        odds = r["odds"].replace(" odds", "")
        pill = (f" {r['stat']}{' · ' + odds if odds else ''}{' · ' + r['need'] + '+' if r['need'] else ''} ",
                ODDS.get(r["odds"], "t"))
        cut = len(line.text.rstrip()) - (len(plain.rstrip()) - r["start"])
        line = Line(line.text[:cut], [k for k in line.marks if k.start < cut])
        if r["warn"]:  # M40: it could kill you, before anything else
            return "▲", "Mk", line, pill
    if quest:
        return "★", "a", line, pill
    if plain[:1] in ARROWS:
        return "", "", line, pill
    for words, icon, style in ICONS:
        if plain.startswith(words):
            return icon, style, line, pill
    return "•", "d", line, pill


# -- the card ---------------------------------------------------------------------------------------------------------
def heading(text: str, width: int, code: str) -> Row:
    return [("◆ ", "C" + code), (text.upper(), "C" + code), (" " + "─" * max(0, width - len(text) - 3), "d")]


def rows(hud, width: int, code: str, chosen: str) -> list[Row]:
    ws = hud.world()
    if ws is None or ws.state is None:
        return []
    out: list[Row] = []
    hint = getattr(hud, "hint", "")
    if hint:  # M41: the first time this comes up, how to read it
        from .hud_help import HINTS

        out.append(heading("First time", width, code))
        out += [[(ln, "t")] for ln in wrap(HINTS[hint], width)]
        out.append([])
    alerts = _alerts(ws)
    if alerts:
        out.append(heading("Needs you", width, code))
        for text, st in alerts:
            out += [[("▲ " if i == 0 else "  ", st), (ln, st)] for i, ln in enumerate(wrap(text, width - 2))]
        out.append([])
    this = _choice(hud, ws, width, code, chosen)
    out += this + ([[]] if this else [])
    out += _goal(ws, width, code)
    out += _help(ws, width, code)
    return out


def _help(ws, width: int, code: str) -> list[Row]:
    """M41: who offered to show you how a step is done, and who walks with you (forward.py)."""
    from . import forward

    lines = forward.offers(ws) if forward.on() else []
    if not lines:
        return []
    out: list[Row] = [heading("Help at hand", width, code)]
    for text in lines:
        out += [[("✚ " if i == 0 else "  ", "g"), (ln, "")] for i, ln in enumerate(wrap(text, width - 2))]
    return out + [[]]


def _alerts(ws) -> list[tuple[str, str]]:
    from . import needs, survival

    st = ws.state
    c = survival.current(st)
    out: list[tuple[str, str]] = []
    if st.hp * 10 < c.hp_max * 4:
        out.append((f"Badly hurt: {st.hp}/{c.hp_max} health. A bed in a village mends you.", "Mk"))
    if getattr(ws, "survive", False):
        if st.food <= 0:
            out.append(("Starving: the hunger eats your health hour by hour.", "Mk"))
        elif st.food <= 3:
            out.append(("Hungry: eat soon (B).", "a"))
        if st.energy <= 0:
            out.append(("Exhausted: you will sleep where you fall.", "Mk"))
        elif st.energy <= 3:
            out.append(("Tired: a rest spot would do.", "a"))
    low = needs.least(st)
    if low is not None:
        name, hours = low
        if hours <= 0:
            out.append((f"Nothing answers it: {name}.", "Mk"))
        elif needs.wants_lander(st) or hours < 12:
            out.append((f"Your {name}: {round(hours)}h of charge. Your lander charges it.", "Mk" if hours < 8 else "a"))
    if getattr(st, "unsure", False):
        out.append(("Lost: you are not sure where you are.", "a"))
    if getattr(ws, "cycle", False) and survival.days_left(st) <= 10:
        out.append((f"This body has {survival.days_left(st)} days left here.", "a"))
    sg = getattr(ws, "saga", None)
    if sg is not None:
        from . import twists

        for said in twists.status(sg, ws):
            if marks.plain(said).startswith("⧗"):
                out.append((marks.plain(said)[1:].strip(), "a"))
    return out[:4]


def _goal(ws, width: int, code: str) -> list[Row]:
    sg = getattr(ws, "saga", None)
    if sg is None:
        return []
    out: list[Row] = [heading("Goal", width, code)]
    out += [[(ln, "b")] for ln in wrap(marks.cap(sg.saga.goal_text), width)]
    done, total = sg.progress()
    if sg.won():
        out.append([("✓ reached", "g")])
    elif sg.lost():
        out.append([("✗ lost", "Mk")])
    else:
        n = max(6, width - 10)
        k = round(n * done / max(1, total))
        out.append([("▰" * k, "g"), ("▱" * (n - k), "d"), (f" {done}/{total}", "b")])
    out.append([])
    nxt = [n for n in sg.open_next() if not sg.done(n) and n.id != sg.saga.goal][:3]
    if nxt and not sg.won() and not sg.lost():
        out.append(heading("Next", width, code))
        for n in nxt:
            text = marks.cap(n.text)
            out += [[("○ " if i == 0 else "  ", "t"), (ln, "")] for i, ln in enumerate(wrap(text, width - 2))]
            out.append([("  ▸ ", "d"), (fit(_where(ws, sg, n), width - 4), "d")])
        out.append([])
    return out


def _where(ws, sg, node) -> str:
    places = [p for p in sg.places(node) if ws.located(p)]
    if places:
        p = min(places, key=lambda q: math.dist(q, ws.pos))
        if tuple(p) == tuple(ws.pos):
            return "here"
        return ws.where_text(p)
    if node.pos is None:
        return "anywhere: something you carry or know"
    return ws.where_text(node.pos)


def _choice(hud, ws, width: int, code: str, chosen: str) -> list[Row]:
    """The choice under the cursor: its roll, its odds, what helps, what is at stake, how long it takes."""
    if not chosen:
        return []
    plain = marks.plain(chosen)
    out: list[Row] = [heading("This choice", width, code)]
    r = roll_of(plain)
    opt = _option(hud, plain)
    if r is not None:
        stat, odds = r["stat"], r["odds"]
        out.append([("Rolls ", "d"), (stat, "b")] + ([("  ", ""), (f" {odds} ", ODDS.get(odds, "t"))] if odds else []))
        if r["need"]:
            out.append([("Needs ", "d"), (f"{r['need']}+", "b"), (" on the d20", "d")])
        st = ws.state
        if st.character and stat in st.character.get("stats", {}):
            from . import survival
            from .character import LEVELS

            v = max(0, min(5, survival.current(st).stats.get(stat, 3)))  # hunger can take a stat to 0
            out.append([("Your ", "d"), (stat, ""), (f" {'●' * v}{'○' * (5 - v)} ", "t"), (LEVELS.get(v, ""), "d")])
        hp_max = getattr(getattr(ws, "character", None), "hp_max", 0) or 0
        if r["warn"] or (hp_max and st.hp <= hp_max // 2):  # M35/M40: said before the roll, not after the fall
            warn = f"{KILL} (health {st.hp}/{hp_max})" if hp_max else KILL
            out += [[("▲ " if i == 0 else "  ", "Mk"), (ln, "Mk")] for i, ln in enumerate(wrap(warn, width - 2))]
        for what in (r["position"], r["effect"]):
            if what:
                sty, text = MEANS[what]
                out += [[("◇ " if i == 0 else "  ", sty), (ln, sty)] for i, ln in enumerate(wrap(text, width - 2))]
    if opt is not None and getattr(opt, "why", ""):
        out += [[("✚ " if i == 0 else "  ", "g"), (ln, "g")] for i, ln in enumerate(wrap(f"helped by {opt.why}", width - 2))]
    if "⚠ critical" in plain or "critical" in plain.split("·")[-1]:
        out.append([("⚠ ", "Mk"), ("critical: fail it and the quest is lost", "Mk")])
    elif re.search(r"\bminor\b", plain):
        out += [[("· " if i == 0 else "  ", "d"), (ln, "d")] for i, ln in enumerate(wrap("minor: a failure costs only this way", width - 2))]
    hours = re.search(r"\((?:about )?(\d+(?:h| days?))[^)]*\)", plain)
    if hours:
        out.append([("⧗ ", "t"), (hours.group(1).replace("h", " hours") if hours.group(1).endswith("h") else hours.group(1), "")])
    if plain[:1] in ARROWS:
        out.append([("➜ ", "t"), ("a move; the place opens a find", "d")])
    return out if len(out) > 1 else []


def _option(hud, plain: str):
    """The encounter option behind a label, if the scene is a SOLVE (for what helps)."""
    enc = getattr(hud.game.scene, "enc", None)
    for o in getattr(enc, "options", []) or []:
        if marks.plain(o.label) and plain.startswith(marks.plain(o.label)[:30]):
            return o
    return None
