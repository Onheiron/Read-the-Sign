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

from . import chronicle, marks
from . import game as game_mod
from .game import Action, Game
from .ui.frame import Frame, Line, Mark, fit, wrap

Row = list[tuple[str, str]]

PHASE = re.compile(r"^== (\w+) ==$")
STATUS = re.compile(r"^\[(Day|Turn) .*\|.*\]$")
HINTS = "↑↓ choose · Enter confirm · E explain · J journal · M map · B backpack · H help · P pause"
# the title in a small block font (two rows), for windows big enough to spare them
PAD = 2  # the room between the text and its box


@dataclass
class Page:
    phase: str
    title: str
    lines: list[str] = field(default_factory=list)
    said: list[str] = field(default_factory=list)  # what was just written on the scene's own page (a screen that draws itself)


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
        f.box(x, y, w, h, f"◆ {self.title.upper()}" if self.title else "", "Fc", "double", "Hc")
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


class HelpPanel(Panel):
    """M41, H: the keys and the symbols (hud_help.HELP)."""

    def draw(self, f: Frame, hud: Hud) -> None:
        from .hud_help import help_columns
        from .hud_panels import _draw_row

        w = min(f.w - 6, 96)
        cols = help_columns(w - 4)
        h = min(f.h - 2, max(len(c) for c in cols) + 2)
        x, y = (f.w - w) // 2, max(1, (f.h - h) // 2)
        f.fill(x, y, w, h)
        f.box(x, y, w, h, "◆ HELP", "Fc", "double", "Hc")
        cw = (w - 4) // len(cols)
        for j, rows in enumerate(cols):
            for i, row in enumerate(rows[: h - 2]):
                _draw_row(f, x + 2 + j * (cw + 1), y + 1 + i, row, cw - 1)
        f.put(x + 2, y + h - 1, " Esc back ", "k")

    def key(self, k: str, hud: Hud) -> None:
        if k in ("ESC", "ENTER", "h", "H", "?"):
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
        from .hud_help import Settings

        self.settings = Settings()  # M41: read from beside the saves in `start`
        self.hint = ""  # M41: the first-time hint this screen shows (hud_help.HINTS)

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
        from .hud_help import Settings

        self.game = g
        if g.save_path is not None:
            self.settings = Settings(g.save_path.parent / "settings.json")
        g.write = chronicle.tee(self.write)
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
        lines = [x for x in self.game.describe().split("\n") if not _status(x)]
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
            page.said = [x for x in last.lines if x.strip()]
            page.lines = page.said + [""] + page.lines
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
        return [(a.label, lambda a=a: self._maybe(a)) for a in acts]

    def _maybe(self, action: Action) -> None:
        """M41: a choice that could kill you or lose the quest asks first (Settings.confirm)."""
        from .hud_help import risky

        if not (self.settings.confirm and risky(action.label)) or \
                all(risky(a.label) for a in self.game.scene.actions()):  # nothing safer to pick: no question
            self._choose(action)
            return
        why = "A bad failure could kill you as you are." if "could kill you" in marks.plain(action.label) else \
            "Fail it and the quest is lost."
        self.open(Menu("Are you sure?", [("No, look again", lambda: self.close()),
                                         ("Yes, do it", lambda: (self.close(), self._choose(action)))],
                       f"{why} (P, Settings turns this question off.)"))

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
        st = self.game.state
        return f"{sorted(st.saga_cleared)}{sorted(st.saga_closed_ways)}#{len(st.quest_notes)}"

    def journal_news(self) -> bool:
        sig = self.quest_signature()
        return bool(sig) and sig != self.journal_seen

    def _choose(self, action: Action) -> None:
        if self.hint:  # M41: seen once, then never again
            self.settings.seen.add(self.hint)
            self.settings.save()
            self.hint = ""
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
        items.append(("Settings", lambda: self.open(self.settings_menu())))
        items.append(("Help: keys and symbols", lambda: self.open(HelpPanel())))
        items.append(("Erase all saves (full reset)", lambda: self.open(Menu("Erase all saves?", [
            ("No, go back", lambda: self.close()),
            ("Yes, erase everything: ship, avatars, planets, this run", self._erase)],
            "Every avatar, every planet, the credits and the run in progress are gone for good. The game closes; "
            "the next time you start, everything begins anew."))))
        return Menu("Pause", items)

    def settings_menu(self) -> Menu:
        """M41: what the player can set (hud_help.Settings); Enter toggles, the menu stays open."""
        s = self.settings

        def flip(what):
            def run():
                s.toggle(what)
                self.panels[-1] = self.settings_menu()
                self.panels[-1].sel = order.index(what)
            return run

        order = ["hints", "colour", "confirm", "reset"]

        def reset():
            s.seen = set()
            s.save()
            self.close()
            self._toast("The first-time hints will show again.")

        return Menu("Settings", [
            (f"First-time hints: {'on' if s.hints else 'off'}", flip("hints")),
            (f"Colours: {'full' if s.colour else 'none (plain terminal)'}", flip("colour")),
            (f"Ask before a choice that could kill you or lose the quest: {'yes' if s.confirm else 'no'}", flip("confirm")),
            ("Show the first-time hints again", reset)],
            "Enter changes a setting. They are kept for the next time you play. Sound and music: none, by design.")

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
        if k in ("m", "M") and self.world() is not None:  # the map, from anywhere: again to close it
            from .hud_panels import TABS, Journal

            top = self.panels[-1] if self.panels else None
            if isinstance(top, Journal) and top.name == "Map":
                self.panels.pop()
            elif isinstance(top, Journal):
                top.tab, top.sel, top.top = TABS.index("Map"), 0, 0
            else:
                self.panels, self.explain = [], None
                self.open(Journal("Map"))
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
        elif k in ("h", "H", "?"):
            self.open(HelpPanel())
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
        elif k in ("b", "B") and self.world() is not None and self.game.state is not None:
            from .hud_panels import Backpack

            self.open(Backpack())

    # --- explain (E) ----------------------------------------------------------------------------
    def _lines(self, explaining: bool | None = None) -> list[Line]:
        """The page laid out; explaining, two columns narrower, so the brackets round the chosen word still fit."""
        explaining = self.explain is not None if explaining is None else explaining
        from .hud_text import layout

        return layout(self.page().lines, self._text_width(explaining))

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
            from .hud_cards import card

            ws = self.world()
            make = (lambda w, kind=m.kind, key=m.key: card(ws, kind, key, w)) if m.kind in ("plant", "animal", "material") else None
            self.open(TextView(title or marks.cap(said), detail or "You know nothing more about it yet.", make))

    # --- drawing ------------------------------------------------------------------------------
    def screen_id(self) -> tuple:
        """What is on screen: a key that changes it ends the keys that came with it."""
        return (id(self.game.scene), len(self.pages), len(self.panels), self.explain is None)

    def _choice_rows(self) -> int:
        """As many rows as the choices need: a third of the screen, more when the text is short."""
        n = len(self.choices())
        if self._drawn() is not None:
            return min(n, max(3, self.h // 3))
        room = self.h - 3 - self._head_rows() - (len(self._lines()) + 3)
        return max(1, min(n, max(3, self.h // 3, room)))

    def _head_rows(self) -> int:
        """Rows under the top border before the text: the header (3) and its rule."""
        return 4

    def _text_rows(self) -> int:
        return self.h - 3 - self._head_rows() - self._choice_rows()

    def status(self) -> str:
        ws = self.world()
        if ws is None:
            return ""
        return ws.status().strip("[]")

    def draw(self) -> Frame:
        ws = self.world()
        marks.known = ws.known_mark if ws is not None else None  # ✓ / ✗ after a plant you know is safe or not
        try:
            return self._draw()
        finally:
            marks.known = None

    def _code(self) -> str:
        from .ui.frame import phase_code

        p = self.page()
        return phase_code(p.phase or self.phase)

    def _side(self) -> int:
        """The width of the side card (hud_side.py, or a ship scene's own `hud_side`): beside the text, on a window wide
        enough, not on a screen that draws itself."""
        if self.w < 96 or self._drawn() is not None:
            return 0
        if self.world() is None and not hasattr(self.game.scene, "hud_side"):
            return 0
        return max(30, min(42, self.w // 3))

    def _text_width(self, explaining: bool = False) -> int:
        side = self._side()
        return self.w - 4 - 2 * PAD - (side + 1 if side else 0) - 2 * explaining

    def _draw(self) -> Frame:
        from .hud_help import hint_for
        from .hud_side import choice_parts
        from .hud_side import rows as side_rows

        self.hint = hint_for(self) if not self.panels and self.explain is None else self.hint
        if self.hint and not self._side() and self._drawn() is None:  # no room for the side card: a note, once
            from . import hud_help

            seen, self.hint = self.hint, ""
            self.settings.seen.add(seen)
            self.settings.save()
            self.open(Note("First time", hud_help.HINTS[seen]))

        f = Frame(self.w, self.h)
        p = self.page()
        code = self._code()
        frame = "F" + code
        f.box(0, 0, self.w, self.h, "", frame, "double")
        top = 1 + self._header(f, p, code)
        if self.journal_news():  # on the top border, out of the way of the header
            news = " ✦ Journal updated · J "
            f.put(self.w - 3 - len(news), 0, news, "H" + code)
        f.put(0, top, "╟" + "─" * (self.w - 2) + "╢", frame)
        top += 1
        rows = self._text_rows()
        view = max(1, rows - 2)  # a row of room above the text and below it
        side = self._side()
        sx = self.w - 1 - side  # where the side card's rule stands
        ch = self.choices()
        self.sel = min(self.sel, len(ch) - 1) if ch else 0
        chosen = ch[self.sel][0] if ch else ""
        drawn = self._drawn()
        if drawn is not None:  # a screen that draws itself (the ship's bridge, a planet's scan): what was just said above it
            from .hud_text import layout

            said = layout(p.said, self.w - 4 - 2 * PAD)[: max(0, view - 8)]
            if self.hint:  # M41: a screen that draws itself has the first-time hint above it
                from . import hud_help

                said = [Line(ln.text, []) for ln in wrap("▲ First time: " + hud_help.HINTS[self.hint], self.w - 4 - 2 * PAD)] + said
            for i, line in enumerate(said):
                f.line(2 + PAD, top + 1 + i, line)
            skip = len(said) + bool(said)
            drawn.hud_draw(f, 2 + PAD, top + 1 + skip, self.w - 4 - 2 * PAD, view - skip, chosen)
            lines: list[Line] = []
        else:
            lines = self._lines()
        self.scroll = max(0, min(self.scroll, max(0, len(lines) - view)))
        styles: dict[int, str] = {}  # explaining: the words you can ask about stand out, the chosen one most
        if self.explain is not None:
            styles = {ps[0][1].word: "w" for ps in self.words}
            pick = self.words[self.explain]
            styles[pick[0][1].word] = "x"
            lines = list(lines)
            for n, (li, m) in enumerate(pick):  # >the chosen word<, even when it is cut over two lines
                lines[li] = _bracket(lines[li], m, n == 0, n == len(pick) - 1)
        for i, line in enumerate(lines[self.scroll: self.scroll + view]):  # top left, with room round it
            f.line(2 + PAD, top + 1 + i, line, words=styles)
        if self.scroll > 0:
            f.put(sx - 3 if side else self.w - 3, top, "▲", "a")
        if self.scroll + view < len(lines):
            f.put((sx if side else self.w) - 12, top - 1 + rows, " ▼ PgDn ", "a")
        cy = top + rows
        if side:  # the side card: what needs you, the goal, the next steps, this choice
            from .hud_panels import _draw_row

            f.put(sx, top - 1, "┬", frame)
            for yy in range(top, cy):
                f.put(sx, yy, "│", frame)
            f.put(sx, cy, "┴", frame)
            own = getattr(self.game.scene, "hud_side", None) if self.world() is None else None
            card = own(side - 3) if own is not None else side_rows(self, side - 3, code, chosen if len(self.pages) == 1 else "")
            for i, row in enumerate(card[: cy - top - 1]):
                _draw_row(f, sx + 2, top + 1 + i, row, side - 3)
        f.put(0, cy, "╟", frame)
        f.put(1, cy, "─" * (self.w - 2), frame)
        f.put(self.w - 1, cy, "╢", frame)
        if side:
            f.put(sx, cy, "┴", frame)
        n = self._choice_rows()
        first = max(0, min(self.sel - n + 1, len(ch) - n)) if self.sel >= n else 0
        quest = self._quest_labels()
        for i, (lab, _run) in enumerate(ch[first: first + n]):
            j = first + i
            self._choice_row(f, cy + 1 + i, j, lab, j == self.sel, code, choice_parts(lab, marks.plain(lab) in quest))
        if len(ch) > n:
            f.put(self.w - 10, cy, f" {self.sel + 1}/{len(ch)} ", "k")
        hint = "↑↓ next word · Enter what you know · Esc back" if self.explain is not None else \
            HINTS if self.world() is not None else "↑↓ choose · Enter confirm · P pause"
        f.put(2, self.h - 1, f" {hint} ", "k")
        for panel in self.panels:
            panel.draw(f, self)
        return f

    def _quest_labels(self) -> set[str]:
        """The labels of the choices that are a step of the quest (marked ★)."""
        ws = self.world()
        sg = getattr(ws, "saga", None) if ws is not None else None
        if sg is None or ws.state is None:
            return set()
        return {marks.plain(n.text) for n in sg.here(tuple(ws.state.pos))}

    def _choice_row(self, f: Frame, y: int, j: int, lab: str, on: bool, code: str, parts) -> None:
        """A choice: a bar when chosen, its number, an icon, the label, and its roll as a pill at the right."""
        icon, istyle, line, pill = parts
        w = self.w - 4
        base = "r" if on else ""
        f.put(1, y, "▌" if on else " ", "C" + code)
        f.put(2, y, " " * w, base)
        x = f.put(2, y, f"{j + 1:>2} " if j < 9 else "   ", "rd" if on else "k")
        if icon:
            x = f.put(x, y, icon + " ", base if on else istyle)
        room = w - (x - 2) - (len(pill[0]) + 1 if pill else 0)
        text = line.text.rstrip()
        cut = Line(text[:room], [m for m in line.marks if m.start < room]) if len(text) <= room else \
            Line(text[: max(0, room - 1)] + "…", [m for m in line.marks if m.start < room - 1])
        head = cut.text.find(": ")
        rare = re.search(r"\[(common|uncommon|rare|epic|legendary|mythical)\] ?", cut.text)
        if rare:  # a find: its rarity in its own colour, then what it is
            from .items import RARITIES

            st = f"R{RARITIES.index(rare.group(1))}" if rare.group(1) in RARITIES else "b"
            x = f.line(x, y, Line(cut.text[: rare.start()], [m for m in cut.marks if m.end <= rare.start()]), base)
            x = f.put(x, y, f"◆ {rare.group(1)} ", st)
            rest = cut.text[rare.end():]
            f.line(x, y, Line(rest, [type(m)(m.start - rare.end(), m.end - rare.end(), m.kind, m.key, m.word)
                                     for m in cut.marks if m.start >= rare.end()]), base)
        elif 0 < head <= 26 and "(" in cut.text[:head] and not on:  # "Rush (about 18h): faster, but ...": the name bright, what it means quiet
            f.line(x, y, Line(cut.text[: head + 1], [m for m in cut.marks if m.start <= head]), "b")
            f.line(x + head + 1, y, Line(cut.text[head + 1:], [type(m)(m.start - head - 1, m.end - head - 1, m.kind, m.key, m.word)
                                                              for m in cut.marks if m.start > head]), "d")
        else:
            f.line(x, y, cut, base)
        if pill:
            f.put(2 + w - len(pill[0]), y, pill[0], pill[1])

    def _drawn(self):
        """The scene, if it draws its own screen and its page is the one shown."""
        s = self.game.scene if self.game else None
        return s if len(self.pages) == 1 and hasattr(s, "hud_draw") else None

    def _header(self, f: Frame, p: Page, code: str = "c") -> int:
        """The top of the screen: the phase as a badge in its colour and the page's title in capitals, the days left as a
        bar; then the time, the season, the warmth, the weather and the sky; then your gauges (hud_env.py). Returns its rows."""
        from .hud_env import header
        from .hud_panels import _draw_row

        ws = self.world()
        place, top, gauges, days = header(ws, self.w >= 100) if ws is not None else ([], [], [], [])
        right = days if self.w >= 100 else []  # on a narrow screen the days left go with the gauges
        width = sum(len(t) for t, _ in right)
        title = marks.plain(p.title or (place[0][0] if place else ""))
        x = 2
        if p.phase:
            x = f.put(x, 1, f" ◆ {p.phase} ", "H" + code) + 1
        x = f.put(x, 1, "▶ ", "C" + code)
        _draw_row(f, x, 1, [(title.upper(), "b")], self.w - x - 4 - width)
        _draw_row(f, self.w - 2 - width, 1, right, width)
        drawn = self.game.scene if ws is None and self.game and hasattr(self.game.scene, "hud_top") else None
        if drawn is not None:
            top, gauges = drawn.hud_top()
        _draw_row(f, 2, 2, top if ws is not None or drawn is not None else [(self.status(), "d")], self.w - 4)
        _draw_row(f, 2, 3, gauges + ([] if self.w >= 100 else days), self.w - 4)
        return 3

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
