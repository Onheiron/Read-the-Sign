"""The HUD's text, laid out by what each part of it is (Carlo: "group by logical context, so I can see at a glance
what happens"): the lines that say what they are (`marks.block`) become a trip's timeline, the outcome of a roll with
its badge, or a call for your attention; everything else is prose, wrapped as it is. Blocks are kept apart by one
empty line. Layout is drawn with layout marks (kind "=style", ui/frame.py), so the words keep their own colours and
the explain key (E) still finds every marked word."""

from __future__ import annotations

from . import marks
from .ui.frame import Line, Mark, wrap

TRIP = ("trip", "step", "rest", "arrive", "stop")
BADGE = ["EPIC FAILURE", "FAILURE", "SO-SO", "SUCCESS", "EPIC SUCCESS"]
BAR = ["Mk", "a", "d", "g", "S"]  # the colour of an outcome's side bar, by degree
Piece = tuple[str, str]  # (text, style) of layout before a line's words


class _Words:
    """Numbers the marked words of the whole page, across the pieces wrapped one by one."""

    def __init__(self) -> None:
        self.next = 0

    def wrap(self, text: str, width: int) -> list[Line]:
        lines = wrap(text, max(10, width))
        base, top = self.next, -1
        out = []
        for ln in lines:
            out.append(Line(ln.text, [Mark(m.start, m.end, m.kind, m.key, m.word + base) for m in ln.marks]))
            top = max([top] + [m.word for m in ln.marks])
        self.next = base + top + 1
        return out


def _join(pieces: list[Piece], line: Line) -> Line:
    """Layout pieces, then a line of words."""
    text, ms, x = "", [], 0
    for t, st in pieces:
        if st:
            ms.append(Mark(x, x + len(t), "=" + st, "", -1))
        text, x = text + t, x + len(t)
    shifted = [Mark(m.start + x, m.end + x, m.kind, m.key, m.word) for m in line.marks]
    return Line(text + line.text, ms + shifted)


def _hang(words: _Words, text: str, width: int, first: list[Piece], rest: list[Piece]) -> list[Line]:
    """`text` wrapped after `first` on its first line and under `rest` on the others."""
    room = width - sum(len(t) for t, _ in first)
    return [_join(first if i == 0 else rest, ln) for i, ln in enumerate(words.wrap(text, room))]


def _groups(lines: list[str]) -> list[tuple[str, list]]:
    """The page as groups: ("trip", blocks), ("roll", (block, lines after it)), ("alert", block), ("prose", lines)."""
    out: list[tuple[str, list]] = []
    i = 0
    while i < len(lines):
        b = marks.block_of(lines[i])
        if b is None:
            prose = []
            while i < len(lines) and marks.block_of(lines[i]) is None:
                prose.append(lines[i])
                i += 1
            if any(x.strip() for x in prose):
                out.append(("prose", prose))
            continue
        if b[0] in TRIP:
            trip = []
            while i < len(lines) and (marks.block_of(lines[i]) or ("",))[0] in TRIP:
                trip.append(marks.block_of(lines[i]))
                i += 1
            out.append(("trip", trip))
        elif b[0] == "roll":  # the roll, then what came of it, up to an empty line or the next block
            i += 1
            after = []
            while i < len(lines) and lines[i].strip() and marks.block_of(lines[i]) is None:
                after.append(lines[i])
                i += 1
            out.append(("roll", [b, after]))
        else:
            out.append((b[0], [b]))
            i += 1
    return out


def _trip(words: _Words, blocks: list, width: int) -> list[Line]:
    out: list[Line] = []
    steps = [b for b in blocks if b[0] != "trip"]
    for kind, _arg, text in blocks:
        if kind == "trip":
            out += _hang(words, text, width, [("◆ ", "t")], [("  ", "")])
    if out and steps:
        out.append(_join([("│", "d")], Line("")))
    for n, (kind, arg, text) in enumerate(steps):
        last = n == len(steps) - 1
        rail = ("╰─" if last else "├─", "d")
        dot = {"rest": ("☾ ", "t"), "arrive": ("● ", "g"), "stop": ("▲ ", "a")}.get(kind, ("· ", "d"))
        first = [rail, (f" {arg:>5} ", "T"), dot]
        under = [("  " if last else "│ ", "d"), (" " * (len(first[1][0]) + 2), "")]
        out += _hang(words, text, width, first, under)
    return out


def _roll(words: _Words, block, after: list[str], width: int) -> list[Line]:
    _kind, arg, text = block
    d = int(arg) if arg.isdigit() else 2
    what = marks.plain(text).split(":")[0]
    out = [_join([(f" {BADGE[d]} ", f"B{d}"), ("  " + what, "d")], Line(""))]
    bar = [("▌ ", BAR[d])]
    for line in after:
        out += _hang(words, line.strip(), width, bar, bar)
    return out


def layout(lines: list[str], width: int) -> list[Line]:
    """The lines of a page, laid out `width` wide."""
    words = _Words()
    out: list[Line] = []
    for kind, body in _groups(lines):
        if out and out[-1].text.strip():
            out.append(Line(""))
        if kind == "prose":
            text = "\n".join(body).strip("\n")
            out += words.wrap(text, width)
        elif kind == "trip":
            out += _trip(words, body, width)
        elif kind == "roll":
            out += _roll(words, body[0], body[1], width)
        else:  # something that asks for your attention
            out += _hang(words, body[0][2], width, [("▲ ", "a")], [("  ", "")])
    while out and not out[-1].text.strip():
        out.pop()
    return out
