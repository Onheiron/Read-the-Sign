"""M41 ready to play (Carlo, 2026-12-23, "Parti con M41"): the HUD's settings, its first-time hints and the help (H).

**Settings** (`Settings`, kept in `settings.json` beside the saves, erased with them): hints on or off, colours full or
none (plain terminals, screen readers: `ui.frame.PLAIN`), and a confirm before a choice that could kill you or lose the
quest (`risky`).
**Hints** (`HINTS`): the first time something comes up (the first moves, how you go, a roll, a quest step, a find,
hunger, a bad wound, the ship), a few lines in the side card say how to read it; once you choose on that screen it is
never shown again (`Settings.seen`). On a window too narrow for the side card it comes as a note.
**Help** (`help_text`, H): the keys and the symbols.
"""

from __future__ import annotations

import json
from pathlib import Path

from . import marks

# (id, the hint): which one shows is decided by `hint_for`, the most pressing first
HINTS = {
    "ship": "This is your ship. Pick a planet to scan it from orbit, then a site and the body that goes down. "
            "P pauses, H shows the keys.",
    "hurt": "You are badly hurt: a bad failure could kill you now, and every roll says so. A bed in a village, a camp "
            "or your lander mends you; the route card says if one lies on the way.",
    "hungry": "You are hungry. B opens your pack: eat what you know is safe. Food you have not tried can be tested "
              "first, at no risk.",
    "quest": "★ is a step of your quest. Its position says what a failure costs (controlled, risky, desperate). "
             "Prepare first for a bigger bonus; a plain failure only bars the way. J opens the whole plan.",
    "solve": "A roll: the stat it uses, your odds and the number the d20 needs. What helps is in green. "
             "Walking away costs nothing, and wins nothing.",
    "loot": "A find: take one thing, or nothing. What you take goes in your pack (B); a full pack asks what to leave.",
    "pace": "How you go: faster tires you and you notice less, slower eats and rests on the way. The card tells "
            "the hours, the food, the beds and the dangers you know of.",
    "move": "Every choice is a place to go; its hours are a guess until you have walked the way. "
            "M map · J journal · B pack · E explain a word · H help.",
}


class Settings:
    """What the player set, kept between sessions."""

    def __init__(self, path: Path | None = None) -> None:
        self.path = path
        self.hints, self.colour, self.confirm, self.seen = True, True, True, set()
        if path is not None and path.is_file():
            try:
                d = json.loads(path.read_text())
                self.hints, self.colour = bool(d.get("hints", True)), bool(d.get("colour", True))
                self.confirm, self.seen = bool(d.get("confirm", True)), set(d.get("seen", []))
            except (ValueError, OSError):
                pass
        self.apply()

    def save(self) -> None:
        if self.path is None:
            return
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text(json.dumps({"hints": self.hints, "colour": self.colour, "confirm": self.confirm,
                                             "seen": sorted(self.seen)}))
        except OSError:
            pass

    def apply(self) -> None:
        from .ui import frame

        frame.PLAIN = not self.colour

    def toggle(self, what: str) -> None:
        setattr(self, what, not getattr(self, what))
        self.apply()
        self.save()


def risky(label: str) -> bool:
    """A choice worth a second thought: it could kill you, or fail it and the quest is lost."""
    plain = marks.plain(label)
    return "could kill you" in plain or "⚠ critical" in plain


def hint_for(hud) -> str:
    """The id of the hint this screen calls for, or ""."""
    s = hud.settings
    if not s.hints:
        return ""
    want = [k for k in _wanted(hud) if k not in s.seen]
    return want[0] if want else ""


def _wanted(hud) -> list[str]:
    from . import forward, survival

    g, ws = hud.game, hud.world()
    out: list[str] = []
    if ws is None:
        return ["ship"] if type(g.scene).__name__ == "ShipScene" else []
    st = ws.state
    if st is None or st.over:
        return []
    hp_max = survival.current(st).hp_max
    if forward.frail(st, hp_max):
        out.append("hurt")
    if getattr(ws, "survive", False) and st.food <= 3:
        out.append("hungry")
    labels = [marks.plain(lab) for lab, _ in hud.choices()]
    if any(lab in hud._quest_labels() for lab in labels) or any("risky" in lab or "controlled" in lab or "desperate" in lab
                                                              for lab in labels):
        out.append("quest")
    phase = hud.page().phase or hud.phase
    if any("on the d20" in lab for lab in labels):
        out.append("solve")
    if phase == "LOOT":
        out.append("loot")
    if type(g.scene).__name__ == "PaceScene":
        out.append("pace")
    if phase == "CHOOSE" or (len(hud.pages) == 1 and type(g.scene).__name__ == "WorldScene"):
        out.append("move")
    return out


HELP = [
    ("Keys", [("↑ ↓, Enter, 1-9", "choose"), ("PgUp PgDn", "scroll the text"), ("E", "explain a coloured word"),
              ("J", "journal: now, map, encyclopedia, quest, avatar, log"), ("M", "the map, from anywhere"),
              ("B", "backpack: eat, use, hold, throw away"), ("P / Esc", "pause: save, beam up, settings"),
              ("H", "this help")]),
    ("A choice", [("★", "a step of your quest"), ("▲", "a bad failure could kill you"),
                  ("Stat · odds · N+", "what it rolls, your odds, the number the d20 needs"),
                  ("controlled", "a failure only bars the way"), ("risky", "a bad failure hurts"),
                  ("desperate", "even a failure hurts"), ("limited effect", "a bare success gets it half done"),
                  ("great effect", "what you bring fits: a bare success counts as clean"),
                  ("⚠ critical", "fail it and the quest is lost")]),
    ("Gauges", [("♥", "health"), ("◒", "food"), ("ϟ", "energy"), ("◉", "attention: what you can still notice"),
                ("⧗", "days this body has left here")]),
    ("Words", [("green", "plants and materials"), ("magenta", "animals"), ("cyan", "peoples and folk"),
               ("yellow", "places, rivers, the land"), ("✓ / ✗", "a plant you know is safe / poison")]),
]


def help_rows(width: int, sections=None) -> list[list[tuple[str, str]]]:
    """The help as rows, each item's meaning wrapped under its key."""
    from .ui.frame import wrap

    rows: list[list[tuple[str, str]]] = []
    for title, items in sections or HELP:
        rows.append([("◆ " + title.upper(), "Cc")])
        key_w = max(len(k) for k, _ in items) + 2
        for k, what in items:
            for i, ln in enumerate(wrap(what, max(10, width - key_w - 2))):
                rows.append([("  " + (k if i == 0 else "").ljust(key_w), "b"), (ln.text, "")])
        rows.append([])
    return rows


def help_columns(width: int) -> list[list[list[tuple[str, str]]]]:
    """Two columns when there is room: keys and gauges, then choices and words."""
    if width < 70:
        return [help_rows(width)]
    half = (width - 3) // 2
    return [help_rows(half, [HELP[0], HELP[2]]), help_rows(half, [HELP[1], HELP[3]])]
