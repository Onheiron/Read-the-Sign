"""A frame of character cells with a style each; drawn whole, every time (no scrolling text).

Styles: "" plain, "b" bold, "d" dim, "r" reversed (the selection), "t" title, "k" key hints, "w" a special word,
"x" a special word under the cursor, "g" good news (green), "a" a warning (amber), and one per kind of marked word
(`KIND_STYLE`, marks.py): the text is coloured by what its words stand for, never by what they look like. A mark whose
kind starts with "=" is a piece of layout drawn in the style after it (a timeline's rail, an outcome's badge: hud_text.py).

Text comes in marked (marks.py). `wrap` lays it out in `Line`s: what each line reads and where its marked words are,
so a name cut over two lines is still one word (`Mark.word`). `Frame.line` draws a Line in its colours.
"""

from __future__ import annotations

import html
import re
from dataclasses import dataclass, field

from .. import marks

ANSI = {"": "\033[0m", "b": "\033[0;1m", "d": "\033[0;2m", "r": "\033[0;7m", "t": "\033[0;1;36m", "k": "\033[0;2;37m",
        "w": "\033[0;4;33m", "x": "\033[0;1;7;33m", "g": "\033[0;32m", "a": "\033[0;1;33m",
        # words of the text by kind (Carlo: highlighted to ease reading): plants, animals, peoples, places, directions, times
        "P": "\033[0;32m", "A": "\033[0;35m", "U": "\033[0;36m", "L": "\033[0;33m", "D": "\033[0;1;34m", "T": "\033[0;1m"}
CSS = {"b": "font-weight:bold", "d": "opacity:.6", "r": "background:#d8d8d8;color:#111", "t": "color:#5fd7d7;font-weight:bold",
       "k": "color:#888", "w": "color:#e5c07b;text-decoration:underline", "x": "background:#e5c07b;color:#111;font-weight:bold",
       "g": "color:#8fd18f", "a": "color:#e5c07b;font-weight:bold",
       "P": "color:#8fd18f", "A": "color:#d79be0", "U": "color:#6fd0d8", "L": "color:#e5c07b", "D": "color:#7fa8ff;font-weight:bold",
       "T": "font-weight:bold;color:#fff"}


KIND_STYLE = {"plant": "P", "material": "P", "animal": "A", "people": "U", "folk": "U", "place": "L", "river": "L", "sky": "S",
              "land": "L", "direction": "D", "time": "T", "gain": "B3", "loss": "B0"}  # changes to your body: badges
ANSI["S"], CSS["S"] = "\033[0;1;33m", "color:#f0d060;font-weight:bold"  # suns and moons
# the map (journal): land by colour, bright where you walked, dim ("X.") where you only saw it
MAP_STYLES = {"Mo": ("34", "#5a7fd0"), "Mr": ("36", "#6fc6e0"), "Ms": ("33", "#d8c07a"), "Mg": ("32", "#8fd18f"),
              "Mf": ("38;5;35", "#4fb06a"), "Mt": ("38;5;30", "#4f9a90"), "Mi": ("37", "#e0e8f0"), "Mx": ("38;5;100", "#a0a050"),
              "Mh": ("38;5;137", "#b89060"), "Mm": ("38;5;250", "#c8c8c8"), "Mp": ("1;97", "#ffffff"), "Mn": ("38;5;179", "#e0b060"),
              "Mv": ("38;5;143", "#c8c070"), "Mb": ("38;5;167", "#d07050")}
for _k, (_a, _c) in MAP_STYLES.items():
    ANSI[_k], CSS[_k] = f"\033[0;{_a}m", f"color:{_c}"
    ANSI[_k + "."], CSS[_k + "."] = f"\033[0;2;{_a}m", f"color:{_c};opacity:.5"
ANSI["Mq"], CSS["Mq"] = "\033[0;1;93m", "color:#ffd75f;font-weight:bold"  # places
ANSI["Mk"], CSS["Mk"] = "\033[0;1;91m", "color:#ff6b6b;font-weight:bold"  # the way on, slopes you could not climb
ANSI["Mu"], CSS["Mu"] = "\033[0;1;30;107m", "background:#ffffff;color:#111;font-weight:bold"  # you
ANSI["Mz"], CSS["Mz"] = "\033[0;30;43m", "background:#8a6d20;color:#fff"  # where you may be
# outcomes of a roll, as badges: epic failure, failure, neutral, success, epic success (hud_text.py)
for _k, (_a, _c) in {"B0": ("1;97;41", "background:#c0392b;color:#fff"), "B1": ("1;30;43", "background:#e5a04b;color:#111"),
                     "B2": ("1;30;47", "background:#b8b8b8;color:#111"), "B3": ("1;30;42", "background:#6cc070;color:#111"),
                     "B4": ("1;30;103", "background:#f0d060;color:#111")}.items():
    ANSI[_k], CSS[_k] = f"\033[0;{_a}m", _c + ";font-weight:bold"
# rarities, from common to mythical (the backpack, finds)
for _k, (_a, _c) in {"R0": ("37", "#c8c8c8"), "R1": ("32", "#7fd07f"), "R2": ("1;34", "#6fa0ff"), "R3": ("1;35", "#c77dff"),
                     "R4": ("1;33", "#f0a030"), "R5": ("1;31", "#ff5f7a")}.items():
    ANSI[_k], CSS[_k] = f"\033[0;{_a}m", f"color:{_c}" + (";font-weight:bold" if ";" in _a else "")
ANSI["Mw"], CSS["Mw"] = "\033[0;4;38;5;179m", "color:#e0b060;text-decoration:underline"  # the last way walked


# -- the theme (the HUD rehaul, Carlo 2026-12-22: "beautiful and functional, with character") --------------------------
def _rgb(hexc: str, bg: bool = False) -> str:
    r, g, b = int(hexc[1:3], 16), int(hexc[3:5], 16), int(hexc[5:7], 16)
    return f"{48 if bg else 38};2;{r};{g};{b}"


def style(key: str, fg: str = "", bg: str = "", bold: bool = False, dim: bool = False, under: bool = False) -> None:
    """Define a style in truecolour for the terminal and the same in CSS for screenshots."""
    codes = ["0"] + (["1"] if bold else []) + (["2"] if dim else []) + (["4"] if under else [])
    codes += ([_rgb(fg)] if fg else []) + ([_rgb(bg, True)] if bg else [])
    ANSI[key] = "\033[" + ";".join(codes) + "m"
    css = ([f"color:{fg}"] if fg else []) + ([f"background:{bg}"] if bg else []) + (["font-weight:bold"] if bold else [])
    css += (["opacity:.55"] if dim else []) + (["text-decoration:underline"] if under else [])
    CSS[key] = ";".join(css)


INK, PAPER, DIM, SELECT = "#dfe3ec", "#12141b", "#6c7488", "#273049"
# each phase has its colour: the frame, its badge, its headings, the bar of the chosen line
PHASES = {"MOVE": ("m", "#6fa0ff"), "SOLVE": ("s", "#f2a23c"), "LOOT": ("l", "#c98bff"), "CHOOSE": ("c", "#4fd6b4"),
          "END": ("e", "#ff5f6d"), "SHIP": ("v", "#a99bff"), "SCAN": ("v", "#a99bff"), "VOYAGE": ("v", "#a99bff"),
          "EXPEDITION": ("x", "#ffb86b"), "": ("c", "#4fd6b4")}
for _code, _col in {c: col for c, col in PHASES.values()}.items():
    style("F" + _code, _col)  # the frame
    style("H" + _code, PAPER, _col, bold=True)  # the badge
    style("C" + _code, _col, bold=True)  # headings
style("b", INK, bold=True)
style("d", DIM)
style("t", "#7fd4e0", bold=True)
style("k", "#7a8296")
style("r", "#ffffff", SELECT, bold=True)  # the chosen line
style("rd", "#aab3c8", SELECT)  # the chosen line, its quiet parts
style("g", "#8fdc8f")
style("a", "#f0c46a", bold=True)
style("Mk", "#ff6b6b", bold=True)
style("card", INK, "#1a1e29")
# the odds of a roll, as pills: sure, good, even, poor
style("O0", PAPER, "#8fdc8f", bold=True)
style("O1", "#8fdc8f", bold=True)
style("O2", "#f0c46a", bold=True)
style("O3", "#ff6b6b", bold=True)
style("Pk", PAPER, "#ff6b6b", bold=True)  # a pill of danger (hud_cards.py)
style("Pu", PAPER, "#f0c46a", bold=True)  # a pill of the unknown
ODDS = {"sure": "O0", "good odds": "O1", "even odds": "O2", "poor odds": "O3"}


PLAIN = False  # M41 (hud_help.Settings): no colours, only bold and the chosen line in reverse


def _plain(s: str) -> str:
    if s in ("r", "rd"):
        return "\033[0;7m"
    if s[:1] in ("H", "C") or s in ("b", "a", "Mk", "Pk", "O0", "O3"):
        return "\033[0;1m"
    return "\033[0m"


def phase_code(phase: str) -> str:
    return PHASES.get(phase, PHASES[""])[0]


BOXES = {"round": "╭╮╰╯─│", "double": "╔╗╚╝═║", "heavy": "┏┓┗┛━┃"}


@dataclass(frozen=True)
class Mark:
    """A marked word on a line: where it is (start, end), what it stands for (kind, key), and which marked word of the
    whole text it is a piece of (`word`)."""

    start: int
    end: int
    kind: str
    key: str
    word: int


@dataclass
class Line:
    text: str  # as it reads
    marks: list[Mark] = field(default_factory=list)


class Frame:
    def __init__(self, width: int, height: int) -> None:
        self.w, self.h = width, height
        self.chars = [[" "] * width for _ in range(height)]
        self.styles = [[""] * width for _ in range(height)]

    def put(self, x: int, y: int, text: str, style: str = "") -> int:
        """Write text at (x, y), clipped to the frame; returns the column after it."""
        if not 0 <= y < self.h:
            return x
        for ch in text:
            if 0 <= x < self.w:
                self.chars[y][x], self.styles[y][x] = ch, style
            x += 1
        return x

    def fill(self, x: int, y: int, w: int, h: int, style: str = "") -> None:
        for yy in range(y, y + h):
            self.put(x, yy, " " * w, style)

    def box(self, x: int, y: int, w: int, h: int, title: str = "", style: str = "d", kind: str = "round", badge: str = "") -> None:
        """A box; its title on the top border as a badge (`badge`: the badge's style, else the title colour)."""
        a, b, c, d, hz, vt = BOXES[kind]
        self.put(x, y, a + hz * (w - 2) + b, style)
        for yy in range(y + 1, y + h - 1):
            self.put(x, yy, vt, style)
            self.put(x + w - 1, yy, vt, style)
        self.put(x, y + h - 1, c + hz * (w - 2) + d, style)
        if title:
            self.put(x + 2, y, f" {marks.plain(title)} ", badge or "t")

    def line(self, x: int, y: int, line: Line, style: str = "", width: int | None = None,
             words: dict[int, str] | None = None) -> int:
        """Draw a laid-out line: its marked words in the colour of their kind, unless the line has a style of its own
        (a selected row) or `words` gives a word another style (explain). `width` pads the line (a row of a list)."""
        text = line.text if width is None else line.text.ljust(width)[:width]
        x0, pos = x, 0
        for m in line.marks:
            if m.start >= len(text):
                break
            x = self.put(x, y, text[pos:m.start], style)
            ws = (words or {}).get(m.word)
            if m.kind.startswith("="):  # a piece of layout (a rail, a badge) in a style of its own
                st = m.kind[1:]
            else:
                st = ws if ws is not None else style or KIND_STYLE.get(m.kind, "")
            x = self.put(x, y, text[m.start:m.end], st)
            pos = m.end
        self.put(x, y, text[pos:], style)
        return x0 + len(text)

    def rule(self, x: int, y: int, w: int, style: str = "d") -> None:
        self.put(x, y, "├" + "─" * (w - 2) + "┤", style)

    def ansi(self) -> str:
        out, cur = [], None
        for y in range(self.h):
            for x in range(self.w):
                s = self.styles[y][x]
                if s != cur:
                    out.append(_plain(s) if PLAIN else ANSI.get(s, ANSI[""]))
                    cur = s
                out.append(self.chars[y][x])
            if y < self.h - 1:
                out.append("\033[0m\r\n")
                cur = None
        return "".join(out) + "\033[0m"

    def text(self) -> str:
        return "\n".join("".join(row).rstrip() for row in self.chars)

    def html(self) -> str:
        """The frame as an HTML page (for screenshots)."""
        rows = []
        for y in range(self.h):
            row, cur, buf = [], None, []
            for x in range(self.w):
                s = self.styles[y][x]
                if s != cur and buf:
                    row.append(_span(cur, "".join(buf)))
                    buf = []
                cur = s
                buf.append(self.chars[y][x])
            if buf:
                row.append(_span(cur, "".join(buf)))
            rows.append("".join(row))
        body = "\n".join(rows)
        return ("<!DOCTYPE html><html><head><meta charset='utf-8'><style>body{margin:0;background:#12141b}"
                "pre{margin:0;padding:14px;color:#dfe3ec;font:15px/1.18 'DejaVu Sans Mono',monospace}</style></head>"
                f"<body><pre>{body}</pre></body></html>")


def _span(style: str | None, text: str) -> str:
    t = html.escape(text)
    return f"<span style='{CSS[style]}'>{t}</span>" if style in CSS else t


def wrap(text: str, width: int) -> list[Line]:
    """Paragraphs kept, long lines wrapped at spaces; an indented line (a log line, a list item) wraps under its own text.
    Marked words keep their marks on whatever line they land, a word cut over two lines in both pieces."""
    plain, found = marks.spans(text)
    out: list[Line] = []
    pos = 0
    for para in plain.split("\n"):
        start, pos = pos, pos + len(para) + 1
        if not para.strip():
            out.append(Line(""))
            continue
        indent = len(para) - len(para.lstrip(" "))
        hang = 8 if re.match(r"\s+\d+:\d\d ", para) else 2 if indent else 0
        room = max(10, width - indent)
        for n, (a, b) in enumerate(_breaks(para, indent, room, hang)):
            lead = indent + (hang if n else 0)
            out.append(_cut(plain, found, start + a, start + b, lead))
    return out


def fit(text: str, width: int) -> Line:
    """One line of marked text, cut with "…" if it is too long (a choice, a list entry)."""
    plain, found = marks.spans(text.replace("\n", " "))
    if len(plain) > width:
        line = _cut(plain, found, 0, max(0, width - 1), 0)
        return Line(line.text + "…", line.marks)
    return _cut(plain, found, 0, len(plain), 0)


def _breaks(para: str, indent: int, room: int, hang: int) -> list[tuple[int, int]]:
    """Where each line of a paragraph starts and ends: whole words while they fit, a word longer than a line cut."""
    lines: list[tuple[int, int]] = []
    a = b = None
    for m in re.finditer(r"\S+", para):
        ws, we = m.start(), m.end()
        while True:
            cap = room - (hang if lines else 0)
            if a is None:
                if we - ws <= cap:
                    a, b = ws, we
                    break
                lines.append((ws, ws + cap))  # a word longer than the line
                ws += cap
                continue
            if we - a <= cap:
                b = we
                break
            lines.append((a, b))
            a = b = None
    if a is not None:
        lines.append((a, b))
    return lines


def _cut(plain: str, found, a: int, b: int, lead: int) -> Line:
    """The piece [a, b) of the text as a line, after `lead` spaces, with the marked words that fall in it."""
    ms = [Mark(max(s, a) - a + lead, min(e, b) - a + lead, kind, key, i)
          for i, (s, e, kind, key) in enumerate(found) if s < b and e > a]
    return Line(" " * lead + plain[a:b], ms)
