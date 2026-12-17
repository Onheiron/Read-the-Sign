"""The HUD (M10, flag "hud"): a fixed screen redrawn on every key, like Birds vs Bats, over the same Scenes.

Layout: a frame; on top the phase and the place ("SOLVE · The Lebud") and the status line; in the middle the text of
what you see and what happens; below it the choices, picked with the arrows and Enter. What a choice writes is cut
into pages by phase ("== MOVE ==", "== SOLVE ==" ...), shown one after the other with "Continue".
Keys: arrows choose, Enter confirms, PgUp/PgDn scroll the text, P pause (save, quit, beam up, settings),
J journal, B backpack, E explain the special words of the text, Esc goes back.
The text loop (game.Game.step) stays for the playtest bot and the tests.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from . import game as game_mod
from .game import Action, Game
from .ui.frame import Frame, wrap

PHASE = re.compile(r"^== (\w+) ==$")
STATUS = re.compile(r"^\[(Day|Turn) .*\|.*\]$")
HINTS = "↑↓ choose · Enter confirm · E explain · J journal · B backpack · P pause"


@dataclass
class Page:
    phase: str
    title: str
    lines: list[str] = field(default_factory=list)


class Panel:
    """An overlay (pause, journal, backpack, a note): it draws itself over the frame and takes the keys."""

    title = ""

    def draw(self, f: Frame, hud: Hud) -> None: ...

    def key(self, k: str, hud: Hud) -> None: ...


class Menu(Panel):
    """A list to pick from; Enter runs the item, Esc closes."""

    def __init__(self, title: str, items: list[tuple[str, object]], text: str = "") -> None:
        self.title, self.items, self.text, self.sel = title, items, text, 0

    def draw(self, f: Frame, hud: Hud) -> None:
        w = min(f.w - 8, max(40, max((len(lab) for lab, _ in self.items), default=10) + 10))
        body = wrap(self.text, w - 4) if self.text else []
        gap = len(body) + 1 if body else 0
        h = gap + len(self.items) + 2
        x, y = (f.w - w) // 2, max(1, (f.h - h) // 2)
        f.fill(x, y, w, h)
        f.box(x, y, w, h, self.title, "b")
        for i, line in enumerate(body):
            f.put(x + 2, y + 1 + i, line)
        top = y + 1 + gap
        for i, (lab, _run) in enumerate(self.items):
            mark = "▸ " if i == self.sel else "  "
            f.put(x + 2, top + i, (mark + lab).ljust(w - 4)[: w - 4], "r" if i == self.sel else "")
        f.put(x + 2, y + h - 1, " Enter choose · Esc back ", "k")

    def key(self, k: str, hud: Hud) -> None:
        if k == "UP":
            self.sel = (self.sel - 1) % len(self.items)
        elif k == "DOWN":
            self.sel = (self.sel + 1) % len(self.items)
        elif k == "ENTER":
            _lab, run = self.items[self.sel]
            run()
        elif k == "ESC":
            hud.close(self)


class Note(Menu):
    """Some text and an OK."""

    def __init__(self, title: str, text: str) -> None:
        super().__init__(title, [("OK", lambda: None)], text)

    def key(self, k: str, hud: Hud) -> None:
        if k in ("ENTER", "ESC"):
            hud.close(self)


class Hud:
    def __init__(self, width: int = 100, height: int = 32) -> None:
        self.w, self.h = width, height
        self.game: Game | None = None
        self.feed: list[str] = []  # what the last choice wrote
        self.log: list[str] = []  # everything written this session (the journal's Log)
        self.pages: list[Page] = []  # pages waiting before the current scene's own
        self.sel = 0
        self.scroll = 0
        self.panels: list[Panel] = []
        self.farewell = ""  # said in the plain terminal once the HUD closes
        self.phase = ""  # the phase of the page last shown
        self.journal_seen = ""  # what the quest said when you last looked (for "Journal updated")
        self.explain: int | None = None  # E: which special word of the text is selected (None: the choices have the focus)
        self.words: list[tuple[int, int, int, str]] = []  # (line, start, end, key) of the special words on screen
        self.word_parts: list[list[tuple[int, int, int]]] = []  # every piece of each word, when it is cut over lines

    # --- wiring -------------------------------------------------------------------------------
    def write(self, text: str) -> None:
        """Scenes write here instead of printing: kept for the next pages and for the log."""
        for line in str(text).split("\n"):
            self.feed.append(line)
            if line.strip() and not STATUS.match(line.strip()):
                self.log.append(line)
        del self.log[:-3000]

    def start(self, g: Game) -> None:
        self.game = g
        g.write = self.write
        game_mod.UI["hud"] = True
        self._paginate()

    def world(self):
        """The world scene behind the current scene, if any (for the status line, the journal, the backpack)."""
        from .scenes import WorldScene

        s = self.game.scene if self.game else None
        for _ in range(4):
            if isinstance(s, WorldScene):
                return s
            s = getattr(s, "back", None) or getattr(s, "scene", None)
        return None

    # --- pages --------------------------------------------------------------------------------
    def _scene_page(self) -> Page:
        s = self.game.scene
        head = (s.header() or "").split("\n")
        phase = next((m.group(1) for m in (PHASE.match(x.strip()) for x in head) if m), "")
        title = ""
        for x in head:
            x = x.strip()
            if x.startswith("[") and x.endswith("]") and "|" not in x:
                title = x[1:-1]
        ws = self.world()
        if not title and ws is not None and s is ws:
            title = ws.place_title()
        lines = [x for x in s.describe().split("\n") if not STATUS.match(x.strip())]
        return Page(phase, title, lines)

    def _paginate(self) -> None:
        """Cut what was written into pages by phase; text with no phase of its own joins the page it belongs to."""
        segs: list[Page] = []
        cur = Page("", "")
        for line in self.feed:
            if STATUS.match(line.strip()):
                continue  # the status line is always on screen
            m = PHASE.match(line.strip())
            if m:
                if any(x.strip() for x in cur.lines):
                    segs.append(cur)
                cur = Page(m.group(1), "")
                continue
            cur.lines.append(line)
        if any(x.strip() for x in cur.lines) or cur.phase:
            segs.append(cur)
        self.feed = []
        page = self._scene_page()
        if segs and (segs[-1].phase in ("", page.phase)):
            last = segs.pop()  # what just happened here leads the page of the scene
            page.lines = [x for x in last.lines if x.strip()] + [""] + page.lines
        for sg in segs:
            if not sg.phase:
                sg.phase = self.phase
            if sg.phase == "MOVE":
                sg.title = next((ln.split("for ", 1)[1].rsplit(" (", 1)[0] for ln in sg.lines if ln.startswith("You set out for")), "")
        self.pages = [sg for sg in segs if any(x.strip() for x in sg.lines)] + [page]
        self.sel, self.scroll, self.explain = 0, 0, None

    def page(self) -> Page:
        return self.pages[0]

    def choices(self) -> list[tuple[str, object]]:
        if len(self.pages) > 1:
            return [("Continue", self._next_page)]
        acts = self.game.scene.actions()
        return [(a.label, lambda a=a: self._choose(a)) for a in acts]

    def _next_page(self) -> None:
        self.phase = self.pages.pop(0).phase or self.phase
        self.sel, self.scroll, self.explain = 0, 0, None

    def act(self, action: Action) -> None:
        """Do something from a panel (eat, throw away) as if it were a choice: the game moves on, the text tells it."""
        self._choose(action)

    def quest_signature(self) -> str:
        ws = self.world()
        if ws is None or getattr(ws, "saga", None) is None or self.game.state is None:
            return ""
        return "|".join(n.clue for n in ws.saga.open_next()) + "#" + str(len(self.game.state.quest_notes))

    def journal_news(self) -> bool:
        sig = self.quest_signature()
        return bool(sig) and sig != self.journal_seen

    def _choose(self, action: Action) -> None:
        self.phase = self.page().phase or self.phase
        self.game.choose(action)
        self._paginate()

    # --- panels -------------------------------------------------------------------------------
    def open(self, panel: Panel) -> None:
        self.panels.append(panel)

    def close(self, panel: Panel | None = None) -> None:
        if panel is None or panel in self.panels:
            self.panels.remove(panel or self.panels[-1])

    def pause(self) -> Menu:
        g = self.game
        items: list[tuple[str, object]] = [("Resume", lambda: self.close())]
        in_run = getattr(g.scene, "in_run", True) and g.state is not None
        if in_run:
            items.append(("Save", lambda: (g._save(), self.close(), self._toast("Saved."))))
            ws = self.world()
            if ws is not None and getattr(ws, "cycle", False) and not g.state.over:
                from .scenes import BeamScene

                items.append(("Call the ship to beam you up", lambda: (self.close(), self._choose(Action("beam", lambda: BeamScene(ws))))))
            items.append(("Save and quit", lambda: (g._quit(), self.close())))
        else:
            items.append(("Quit", lambda: self._stop()))
        items.append(("Settings", lambda: self.open(Note("Settings", "Nothing to set yet: sound, music and video come later."))))
        items.append(("Erase all saves (full reset)", lambda: self.open(Menu("Erase all saves?", [
            ("No, go back", lambda: self.close()),
            ("Yes, erase everything: ship, avatars, planets, this run", self._erase)],
            "Every avatar, every planet, the credits and the run in progress are gone for good. The game closes; "
            "the next time you start, everything begins anew."))))
        return Menu("Pause", items)

    def _erase(self) -> None:
        """Full reset: every save goes, and the game closes without saving again."""
        from .save import default_save_dir, erase_all

        n = erase_all(default_save_dir(), self.game.save_path)
        self.farewell = f"All saves erased ({n} files). Start again for a new ship."
        self.game.running = False

    def _stop(self) -> None:
        self.game.running = False

    def _toast(self, text: str) -> None:
        self.open(Note("", text))

    # --- keys ---------------------------------------------------------------------------------
    def key(self, k: str) -> None:
        if k == "QUIT":
            if self.game.state is not None and getattr(self.game.scene, "in_run", True):
                self.game._quit()
            self.game.running = False
            return
        if self.panels:
            self.panels[-1].key(k, self)
            return
        if self.explain is not None:
            self._explain_key(k)
            return
        ch = self.choices()
        if k == "UP":
            self.sel = (self.sel - 1) % len(ch)
        elif k == "DOWN":
            self.sel = (self.sel + 1) % len(ch)
        elif k == "ENTER" and ch:
            ch[min(self.sel, len(ch) - 1)][1]()
        elif k.isdigit() and k != "0" and int(k) <= len(ch):
            ch[int(k) - 1][1]()
        elif k == "PGDN":
            self.scroll += max(1, self._text_rows() - 2)
        elif k == "PGUP":
            self.scroll = max(0, self.scroll - max(1, self._text_rows() - 2))
        elif k in ("p", "P", "ESC"):
            self.open(self.pause())
        elif k in ("e", "E"):
            self._find_words()
            if self.words:
                self.explain = 0
                self._show_word()
            else:
                self._toast("Nothing here you could say more about.")
        elif k in ("j", "J") and self.world() is not None:
            from .hud_panels import Journal

            self.open(Journal(2 if self.journal_news() else 0))
        elif k in ("b", "B") and self.world() is not None and self.game.state is not None:
            from .hud_panels import Backpack

            self.open(Backpack())

    # --- explain (E) ----------------------------------------------------------------------------
    def _lines(self) -> list[str]:
        return wrap("\n".join(self.page().lines).strip("\n"), self.w - 4)

    def _find_words(self) -> None:
        """Where the special words are in the text as it is wrapped now (longest names first, no overlaps). A name cut
        over two lines ("zeguu" at the end of one, "trees" at the start of the next) is still one word."""
        from .hud_panels import lexicon

        self.lex = lexicon(self.world())
        lines = self._lines()
        found = [(parts, key) for parts, key in _locate(lines, [(_name_rx(n), n) for n in sorted(self.lex, key=len, reverse=True)])]
        found.sort(key=lambda w: w[0][0])
        self.words = [(*parts[0], key) for parts, key in found]
        self.word_parts = [parts for parts, _key in found]

    def _marks(self, lines: list[str]) -> dict[int, list[tuple[int, int, str]]]:
        """The words to colour (Carlo: names, places, directions, times stand out): from the lexicon by kind, then
        directions, land words and times. Kept until the page or the width changes."""
        key = (id(self.page()), self.w, len(lines))
        if getattr(self, "_mark_key", None) == key:
            return self._mark_cache
        from .hud_panels import lexicon

        lex = lexicon(self.world())
        rules = [(_name_rx(n), KIND_STYLE.get(lex[n][2], "L")) for n in sorted(lex, key=len, reverse=True)] + WORD_MARKS
        out: dict[int, list[tuple[int, int, str]]] = {}
        for parts, style in _locate(lines, rules):
            for li, a, b in parts:
                out.setdefault(li, []).append((a, b, style))
        self._mark_key, self._mark_cache = key, out
        return out

    def _show_word(self) -> None:
        li = self.words[self.explain][0]
        rows = self._text_rows()
        if li < self.scroll or li >= self.scroll + rows:
            self.scroll = max(0, li - rows // 2)

    def _explain_key(self, k: str) -> None:
        n = len(self.words)
        if k in ("ESC", "e", "E"):
            self.explain = None
        elif k in ("DOWN", "RIGHT"):
            self.explain = (self.explain + 1) % n
            self._show_word()
        elif k in ("UP", "LEFT"):
            self.explain = (self.explain - 1) % n
            self._show_word()
        elif k == "ENTER":
            from .hud_panels import TextView

            title, detail, _kind = self.lex[self.words[self.explain][3]]
            self.open(TextView(title, detail or "You know nothing more about it yet."))

    # --- drawing ------------------------------------------------------------------------------
    def screen_id(self) -> tuple:
        """What is on screen: a key that changes it ends the keys that came with it."""
        return (id(self.game.scene), len(self.pages), len(self.panels), self.explain is None)

    def _choice_rows(self) -> int:
        return min(len(self.choices()), max(3, self.h // 3))

    def _text_rows(self) -> int:
        return self.h - 5 - self._choice_rows()

    def status(self) -> str:
        ws = self.world()
        if ws is None:
            return ""
        return ws.status().strip("[]")

    def draw(self) -> Frame:
        f = Frame(self.w, self.h)
        p = self.page()
        title = " · ".join(x for x in (p.phase, p.title) if x) or "READ THE SIGN"
        f.box(0, 0, self.w, self.h, title, "d")
        f.put(2, 1, self.status()[: self.w - 4], "d")
        if self.journal_news():  # on the top border, out of the way of the status line
            news = " ✦ Journal updated (J) "
            f.put(self.w - 2 - len(news), 0, news, "a")
        f.rule(0, 2, self.w)
        rows = self._text_rows()
        lines = self._lines()
        self.scroll = max(0, min(self.scroll, max(0, len(lines) - rows)))
        marks: dict[int, list[tuple[int, int, bool]]] = {}
        if self.explain is not None:
            for j, parts in enumerate(self.word_parts):
                for li, a, b in parts:
                    marks.setdefault(li, []).append((a, b, j == self.explain))
        colours = self._marks(lines) if self.explain is None else {}
        for i, line in enumerate(lines[self.scroll: self.scroll + rows]):
            li = self.scroll + i
            if li in marks:  # explaining: the words you can ask about, the chosen one marked
                x, pos = 2, 0
                for a, b, chosen in sorted(marks[li]):
                    x = f.put(x, 3 + i, line[pos:a])
                    x = f.put(x, 3 + i, f">{line[a:b]}<" if chosen else line[a:b], "x" if chosen else "w")
                    pos = b
                f.put(x, 3 + i, line[pos:])
                continue
            x, pos = 2, 0
            for a, b, style in sorted(colours.get(li, [])):
                x = f.put(x, 3 + i, line[pos:a])
                x = f.put(x, 3 + i, line[a:b], style)
                pos = b
            f.put(x, 3 + i, line[pos:])
        if self.scroll > 0:
            f.put(self.w - 3, 3, "▲", "a")
        if self.scroll + rows < len(lines):
            f.put(self.w - 12, 2 + rows, " ▼ PgDn ", "a")
        cy = 3 + rows
        f.rule(0, cy, self.w)
        ch = self.choices()
        n = self._choice_rows()
        self.sel = min(self.sel, len(ch) - 1) if ch else 0
        first = max(0, min(self.sel - n + 1, len(ch) - n)) if self.sel >= n else 0
        for i, (lab, _run) in enumerate(ch[first: first + n]):
            j = first + i
            mark = "▸ " if j == self.sel else "  "
            text = mark + lab
            if len(text) > self.w - 4:
                text = text[: self.w - 5] + "…"
            f.put(2, cy + 1 + i, text.ljust(self.w - 4), "r" if j == self.sel else "")
        hint = "↑↓ next word · Enter what you know · Esc back" if self.explain is not None else HINTS
        f.put(2, self.h - 1, f" {hint} ", "k")
        for panel in self.panels:
            panel.draw(f, self)
        return f

    # --- running ------------------------------------------------------------------------------
    def run(self, g: Game) -> None:
        from .ui.term import Terminal

        self.start(g)
        with Terminal() as t:
            while g.running:
                self.w, self.h = t.size()
                if self.w < MIN_W or self.h < MIN_H:
                    t.show(_too_small(self.w, self.h))
                    if "QUIT" in t.keys():  # noqa: SIM118 - Terminal.keys reads the keyboard
                        self.key("QUIT")
                    continue
                t.show(self.draw().ansi())
                for k in t.keys():  # noqa: SIM118 - Terminal.keys reads the keyboard
                    before = self.screen_id()
                    self.key(k)
                    if not g.running or self.screen_id() != before:
                        break  # keys typed ahead never act on a screen you have not seen
        if self.farewell:
            print(self.farewell)


def _name_rx(name: str) -> re.Pattern:
    """A name as it may stand in wrapped text: any run of spaces or a line break between its words."""
    return re.compile(r"(?<![\w-])" + r"\s+".join(re.escape(w) for w in name.split()) + r"(?![\w-])", re.IGNORECASE)


def _locate(lines: list[str], rules: list[tuple[re.Pattern, object]]) -> list[tuple[list[tuple[int, int, int]], object]]:
    """Find each rule's matches in the wrapped text as a whole (first rules win, no overlaps); every match comes back as
    its pieces, one per line it touches: (line, start, end)."""
    text = "\n".join(lines)
    starts, pos = [], 0
    for line in lines:
        starts.append(pos)
        pos += len(line) + 1
    taken: list[tuple[int, int]] = []
    out = []
    for rx, tag in rules:
        for m in rx.finditer(text):
            a, b = m.start(), m.end()
            if any(not (b <= x or a >= y) for x, y in taken):
                continue
            taken.append((a, b))
            parts = []
            for li, st in enumerate(starts):
                end = st + len(lines[li])
                lo, hi = max(a, st), min(b, end)
                if lo < hi:
                    seg = lines[li][lo - st:hi - st]
                    lead = len(seg) - len(seg.lstrip())
                    parts.append((li, lo - st + lead, hi - st))
            out.append((parts, tag))
    return out


MIN_W, MIN_H = 60, 20
KIND_STYLE = {"plant": "P", "material": "P", "animal": "A", "people": "U", "place": "L", "other": "L", "sky": "a"}
WORD_MARKS = [  # what else stands out in a text: directions, the land's features, times and spans
    (re.compile(r"\b(?:north|south)(?:-?(?:east|west))?\b|\b(?:east|west)\b", re.IGNORECASE), "D"),
    (re.compile(r"\b(?:hills?|mountains?|peaks?|ridges?|sea|ocean|lake|coast|shore|beach|river|stream|ford|road|"
                r"plains?|grassland|forests?|woods?|swamps?|marsh|desert|dunes|sand|tundra|taiga|jungle|ruins?|villages?|towns?|"
                r"signposts?|standing\s+stones?|camp)\b", re.IGNORECASE), "L"),
    (re.compile(r"\b(?:about )?\d+(?:\.\d+)?h(?: \d+m)?\b|\b\d+m\b|\b\d+:\d\d\b|\b\d+ days?\b"), "T"),
]


def _too_small(w: int, h: int) -> str:
    """What a window too small for the HUD shows instead of a broken frame."""
    msg = [f"The window is {w}x{h}.", f"Make it at least {MIN_W}x{MIN_H}", "then press a key (Ctrl+C quits)."]
    rows = ["\033[2J"] + [line[:w] for line in msg]
    return "\r\n".join(rows)


def play(g: Game, keys: list[str], width: int = 100, height: int = 32) -> Hud:
    """Drive the HUD with a list of keys (tests and screenshots)."""
    h = Hud(width, height)
    h.start(g)
    for k in keys:
        if not g.running:
            break
        h.key(k)
    return h
