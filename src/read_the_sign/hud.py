"""The HUD (M10, flag "hud"): a fixed screen redrawn on every key, like Birds vs Bats, over the same Scenes.

Layout: a frame; on top the phase and the place ("SOLVE · The Lebud") and the status line; in the middle the text of
what you see and what happens; below it the choices, picked with the arrows and Enter. What a choice writes is cut
into pages by phase ("== MOVE ==", "== SOLVE ==" ...), shown one after the other with "Continue".
Keys: arrows choose, Enter confirms, PgUp/PgDn scroll the text, P pause (save, quit, beam up, settings),
J journal, M map, B backpack, E explain the special words of the text, Esc goes back.
The text loop (game.Game.step) stays for the playtest bot and the tests.

The HUD is the one writer that takes marked text (marks.py): it colours words by what they stand for and E explains
them by their key. It never looks for names in the words.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from . import game as game_mod
from . import marks
from .game import Action, Game
from .ui.frame import Frame, Line, Mark, fit, wrap

Row = list[tuple[str, str]]

PHASE = re.compile(r"^== (\w+) ==$")
STATUS = re.compile(r"^\[(Day|Turn) .*\|.*\]$")
HINTS = "↑↓ choose · Enter confirm · E explain · J journal · M map · B backpack · P pause"
# the title in a small block font (two rows), for windows big enough to spare them
# A block font two rows high, for the title of the page (where you are, what you face) when the screen is big enough.
LETTERS = {
    "A": ("▄▀█", "█▀█"), "B": ("█▄▄", "█▄█"), "C": ("█▀▀", "█▄▄"), "D": ("█▀▄", "█▄▀"), "E": ("█▀▀", "██▄"),
    "F": ("█▀▀", "█▀ "), "G": ("█▀▀", "█▄█"), "H": ("█ █", "█▀█"), "I": ("█", "█"), "J": ("  █", "█▄█"),
    "K": ("█▄▀", "█ █"), "L": ("█  ", "█▄▄"), "M": ("█▀▄▀█", "█ ▀ █"), "N": ("█▄ █", "█ ▀█"), "O": ("█▀█", "█▄█"),
    "P": ("█▀█", "█▀▀"), "Q": ("█▀█", "▀▀█"), "R": ("█▀█", "█▀▄"), "S": ("█▀", "▄█"), "T": ("▀█▀", " █ "),
    "U": ("█ █", "█▄█"), "V": ("█ █", "▀▄▀"), "W": ("█ █ █", "▀▄▀▄▀"), "X": ("▀▄▀", "█ █"), "Y": ("█ █", " █ "),
    "Z": ("▀▀█", "█▄▄"), "0": ("█▀█", "█▄█"), "1": ("▄█", " █"), "2": ("▀█", "█▄"), "3": ("▀▀█", "▄██"),
    "4": ("█ █", "▀▀█"), "5": ("█▀", "▄█"), "6": ("█▄▄", "█▄█"), "7": ("▀▀█", "  █"), "8": ("▄▀▄", "▀▄▀"),
    "9": ("█▀█", "▀▀█"), "'": ("▀", " "), "-": ("▄▄", "  "), ".": (" ", "▄"), ",": (" ", "▄"), " ": (" ", " "),
}


def banner(text: str) -> tuple[str, str]:
    """`text` in the block font (letters it has no shape for are left out)."""
    text = "".join(c for c in text.upper() if c in LETTERS)
    return tuple(" ".join(LETTERS[c][i] for c in text) for i in (0, 1))  # type: ignore[return-value]


BIG_W, BIG_H = 96, 26  # from this size up the header has the title in big letters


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
        w = min(f.w - 8, max(40, max((len(marks.plain(lab)) for lab, _ in self.items), default=10) + 10))
        body = wrap(self.text, w - 4) if self.text else []
        gap = len(body) + 1 if body else 0
        h = gap + len(self.items) + 2
        x, y = (f.w - w) // 2, max(1, (f.h - h) // 2)
        f.fill(x, y, w, h)
        f.box(x, y, w, h, self.title, "b")
        for i, line in enumerate(body):
            f.line(x + 2, y + 1 + i, line)
        top = y + 1 + gap
        for i, (lab, _run) in enumerate(self.items):
            f.line(x + 2, top + i, fit(("▸ " if i == self.sel else "  ") + lab, w - 4), "r" if i == self.sel else "", w - 4)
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
        self.words: list[list[tuple[int, Mark]]] = []  # E: the words you can ask about, each as its pieces (line, mark)

    # --- wiring -------------------------------------------------------------------------------
    def write(self, text: str) -> None:
        """Scenes write here instead of printing: kept, marks and all, for the next pages and for the log."""
        for line in str(text).split("\n"):
            self.feed.append(line)
            if line.strip() and not _status(line):
                self.log.append(line)
        del self.log[:-3000]

    write.marks = True  # type: ignore[attr-defined]  # the HUD reads marked text (marks.wants)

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
        lines = [x for x in s.describe().split("\n") if not _status(x)]
        return Page(phase, marks.plain(title), lines)

    def _paginate(self) -> None:
        """Cut what was written into pages by phase; text with no phase of its own joins the page it belongs to."""
        segs: list[Page] = []
        cur = Page("", "")
        for line in self.feed:
            if _status(line):
                continue  # the status line is always on screen
            m = PHASE.match(marks.plain(line).strip())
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
                said = [marks.plain(ln) for ln in sg.lines]
                sg.title = next((ln.split("for ", 1)[1].rsplit(" (", 1)[0] for ln in said if ln.startswith("You set out for")), "")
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

            self.open(Journal("Quest" if self.journal_news() else "Now"))
        elif k in ("m", "M") and self.world() is not None:
            from .hud_panels import Journal

            self.open(Journal("Map"))
        elif k in ("b", "B") and self.world() is not None and self.game.state is not None:
            from .hud_panels import Backpack

            self.open(Backpack())

    # --- explain (E) ----------------------------------------------------------------------------
    def _lines(self, explaining: bool | None = None) -> list[Line]:
        """The page laid out; explaining, two columns narrower, so the brackets round the chosen word still fit."""
        explaining = self.explain is not None if explaining is None else explaining
        return wrap("\n".join(self.page().lines).strip("\n"), self.w - 4 - 2 * explaining)

    def _find_words(self) -> None:
        """The words of the text you can ask about: every marked word of an explained kind (a name cut over two lines
        is one word, `Mark.word`), in the order you read them."""
        from .hud_panels import EXPLAINED

        words: dict[int, list[tuple[int, Mark]]] = {}
        for li, line in enumerate(self._lines(explaining=True)):
            for m in line.marks:
                if m.kind in EXPLAINED:
                    words.setdefault(m.word, []).append((li, m))
        self.words = list(words.values())

    def _show_word(self) -> None:
        li = self.words[self.explain][0][0]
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
            from .hud_panels import TextView, explain

            pieces = self.words[self.explain]
            m = pieces[0][1]
            title, detail = explain(self.world(), m.kind, m.key)
            said = " ".join(self._lines()[li].text[p.start:p.end] for li, p in pieces)
            self.open(TextView(title or marks.cap(said), detail or "You know nothing more about it yet."))

    # --- drawing ------------------------------------------------------------------------------
    def screen_id(self) -> tuple:
        """What is on screen: a key that changes it ends the keys that came with it."""
        return (id(self.game.scene), len(self.pages), len(self.panels), self.explain is None)

    def _choice_rows(self) -> int:
        return min(len(self.choices()), max(3, self.h // 3))

    def big(self) -> bool:
        return self.w >= BIG_W and self.h >= BIG_H

    def _head_rows(self) -> int:
        """Rows under the top border before the text: the header (4 when big, 2 else) and its rule."""
        return 5 if self.big() else 3

    def _text_rows(self) -> int:
        return self.h - 3 - self._head_rows() - self._choice_rows()

    def status(self) -> str:
        ws = self.world()
        if ws is None:
            return ""
        return ws.status().strip("[]")

    def draw(self) -> Frame:
        f = Frame(self.w, self.h)
        p = self.page()
        f.box(0, 0, self.w, self.h, "", "d")
        top = 1 + self._header(f, p)
        if self.journal_news():  # on the top border, out of the way of the header
            news = " ✦ Journal updated (J) "
            f.put(self.w - 2 - len(news), 0, news, "a")
        f.rule(0, top, self.w)
        top += 1
        rows = self._text_rows()
        lines = self._lines()
        self.scroll = max(0, min(self.scroll, max(0, len(lines) - rows)))
        styles: dict[int, str] = {}  # explaining: the words you can ask about stand out, the chosen one most
        if self.explain is not None:
            styles = {ps[0][1].word: "w" for ps in self.words}
            chosen = self.words[self.explain]
            styles[chosen[0][1].word] = "x"
            lines = list(lines)
            for n, (li, m) in enumerate(chosen):  # >the chosen word<, even when it is cut over two lines
                lines[li] = _bracket(lines[li], m, n == 0, n == len(chosen) - 1)
        for i, line in enumerate(lines[self.scroll: self.scroll + rows]):
            f.line(2, top + i, line, words=styles)
        if self.scroll > 0:
            f.put(self.w - 3, top, "▲", "a")
        if self.scroll + rows < len(lines):
            f.put(self.w - 12, top - 1 + rows, " ▼ PgDn ", "a")
        cy = top + rows
        f.rule(0, cy, self.w)
        ch = self.choices()
        n = self._choice_rows()
        self.sel = min(self.sel, len(ch) - 1) if ch else 0
        first = max(0, min(self.sel - n + 1, len(ch) - n)) if self.sel >= n else 0
        for i, (lab, _run) in enumerate(ch[first: first + n]):
            j = first + i
            f.line(2, cy + 1 + i, fit(("▸ " if j == self.sel else "  ") + lab, self.w - 4), "r" if j == self.sel else "", self.w - 4)
        hint = "↑↓ next word · Enter what you know · Esc back" if self.explain is not None else HINTS
        f.put(2, self.h - 1, f" {hint} ", "k")
        for panel in self.panels:
            panel.draw(f, self)
        return f

    def _header(self, f: Frame, p: Page) -> int:
        """The top of the screen: the title (in big letters when there is room), the phase, the place, the time, the
        season, the warmth, the weather and the sky, and your gauges with the light (hud_env.py). Returns its rows."""
        from .hud_env import header
        from .hud_panels import _draw_row

        ws = self.world()
        phase: Row = ([(f" {p.phase} ", "x"), (" ", "")] if p.phase else []) + ([(p.title, "b")] if p.title else [])
        place, top, gauges, days = header(ws, self.w >= 100) if ws is not None else ([], [], [], [])
        right = days if p.title or not days else place  # the page's title already names the place
        width = sum(len(t) for t, _ in right)
        if self.big():  # the phase as a badge, the page's title in big letters, the days left at the right
            title = marks.plain(p.title or (place[0][0] if place else ""))
            x = 2
            if p.phase:
                f.put(x, 1, f" {p.phase} ", "x")
                f.put(x, 2, " " * (len(p.phase) + 2), "x")
                x += len(p.phase) + 4
            room = self.w - x - 4 - width
            for words in (title, title.removeprefix("the ").removeprefix("The ")):
                b1, b2 = banner(words)
                if len(b1) <= room:
                    f.put(x, 1, b1, "t")
                    f.put(x, 2, b2, "t")
                    break
            else:  # too long for the big letters
                _draw_row(f, x, 1, [(title, "b")], room)
            _draw_row(f, self.w - 2 - width, 1, right, width)
            _draw_row(f, 2, 3, top, self.w - 4)
            _draw_row(f, 2, 4, gauges, self.w - 4)
            return 4
        f.put(2, 0, " READ THE SIGN ", "t")
        if phase:
            _draw_row(f, 18, 0, [(" ", "")] + phase + [(" ", "")], self.w - 22)
        here = [] if p.title else place + [(" · ", "d")]  # the page's title already names the place
        _draw_row(f, 2, 1, here + top if ws is not None else [(self.status(), "d")], self.w - 4)
        _draw_row(f, 2, 2, gauges + days, self.w - 4)
        return 2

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


def _status(line: str) -> bool:
    return bool(STATUS.match(marks.plain(line).strip()))


def _bracket(line: Line, m: Mark, first: bool, last: bool) -> Line:
    """The line with ">" before the chosen word and "<" after it, the brackets in the word's own style (`first`, `last`:
    whether the word starts, ends on this line)."""
    grow = int(first) + int(last)
    text = line.text[:m.start] + ">" * first + line.text[m.start:m.end] + "<" * last + line.text[m.end:]
    ms = [Mark(m.start, m.end + grow, m.kind, m.key, m.word) if k == m else
          k if k.end <= m.start else Mark(k.start + grow, k.end + grow, k.kind, k.key, k.word) for k in line.marks]
    return Line(text, ms)


MIN_W, MIN_H = 60, 20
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
