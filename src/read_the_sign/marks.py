"""Marked text: the words of the game's prose that stand for something (a plant, an animal, a people, a place, a sun,
the lie of the land, a direction, a time) carry what they stand for, from the function that wrote them.

A mark is invisible: OPEN kind ":" key SEP text CLOSE, with characters from Unicode's private use area that no
generated word or English text ever holds. Nothing guesses afterwards which words are names (Carlo: no matching strings,
an article "a" is never a sun called "A").

Two ways a word gets its mark, both where it is made:
- a generated name is a `Name` (a str that knows what it names): written into prose with an f-string or .format() it
  carries its mark; as data (==, dict keys, JSON, str(), + and slicing) it is the plain word;
- a phrase made on the spot (a plant's name in the avatar's tongue, a time) is wrapped with `tag`.

Who sees marks: only a writer that asks for them (`wants`), i.e. the HUD, which colours and explains by kind and key.
Every other writer (the plain terminal, the bot, the tests) gets the text with the marks taken out (`plain_writer`).
Data never holds marks (ids, keys, item names, legs: `str(name)` or f"{name!s}" when a name goes into a key); prose kept
for the journal (journal lines, quest notes) keeps its marks, so the journal is coloured like the rest.

A line can also say what it is (Carlo: "group by logical context, so I see at a glance what happens"): a block, BLOCK
kind ":" arg SEP text at the start of the line, written with `block` where the line is made. The kinds (`BLOCKS`): the
steps of a trip (a timeline: "trip" heads it, "step" and "rest" lines carry the time into the trip as arg, "arrive" or
"stop" ends it), the outcome of a roll ("roll", arg = the degree 0..4) and something that asks for your attention
("alert"). The HUD lays blocks out (hud_text.py); every other reader gets the line as it always read (`FORMAT`).
"""

from __future__ import annotations

import re
from collections.abc import Callable
from typing import Self

OPEN, SEP, CLOSE = "\ue000", "\ue001", "\ue002"
KINDS = ("plant", "animal", "material", "people", "folk", "place", "river", "sky", "land", "direction", "time", "gain", "loss")
# what a change to your body is drawn with (Carlo, 2026-12-18: "not in brackets, a nice badge with an icon and colours")
ICONS = {"health": "♥", "food": "◒", "energy": "ϟ", "attention": "◉"}
BLOCK = "\ue003"
# how a block line reads where it is not laid out (the bot, the tests, the plain terminal)
FORMAT = {"trip": "{text}", "step": "  {arg:>6}  {text}", "rest": "  {arg:>6}  {text}", "arrive": "  {arg:>6}  {text}",
          "stop": "  {arg:>6}  {text}", "roll": "({text})", "alert": "{text}"}
BLOCKS = tuple(FORMAT)
_BLOCK = re.compile("^" + BLOCK + r"([a-z]+):([^" + SEP + r"\n]*)" + SEP)
_MARK = re.compile(OPEN + r"([A-Za-z]+):([^" + SEP + r"]*)" + SEP + r"([^" + OPEN + CLOSE + r"]*)" + CLOSE)


class Name(str):
    """A generated name that knows what it names: plain as data, marked when written into prose."""

    kind: str
    key: str

    def __new__(cls, text: str, kind: str, key: str) -> Self:
        assert kind in KINDS, kind
        obj = super().__new__(cls, text)
        obj.kind, obj.key = kind, key
        return obj

    def __format__(self, spec: str) -> str:
        return tag(self.kind, self.key, format(str(self), spec))

    def __reduce__(self):
        return (Name, (str(self), self.kind, self.key))


def direction(d: str) -> Name:
    """A compass direction as the text says it."""
    return Name(d, "direction", d)


def tag(kind: str, key: str, text: str) -> str:
    """`text` as the name of something of `kind` (key: what it is, e.g. a plant's id or a place's "x,y")."""
    if not text:
        return text
    assert kind in KINDS, kind
    return f"{OPEN}{kind}:{key!s}{SEP}{plain(text)!s}{CLOSE}"


def block(kind: str, text: str, arg: object = "") -> str:
    """A line that says what it is (see the module's doc): `text` may hold marks, `arg` is plain data."""
    assert kind in FORMAT, kind
    return f"{BLOCK}{kind}:{arg}{SEP}{text}"


def block_of(line: str) -> tuple[str, str, str] | None:
    """(kind, arg, text) of a block line, or None."""
    m = _BLOCK.match(line)
    return (m.group(1), m.group(2), line[m.end():]) if m else None


def unblock(text: str) -> str:
    """Every block line as it reads plainly (`FORMAT`), its marks kept."""
    if BLOCK not in text:
        return text
    out = []
    for line in text.split("\n"):
        b = block_of(line)
        out.append(FORMAT[b[0]].format(arg=b[1], text=b[2]) if b else line)
    return "\n".join(out)


def plain(text: str) -> str:
    """The text as it reads, marks taken out (and block lines as they read plainly)."""
    text = unblock(text)
    if OPEN not in text:
        return text
    return _MARK.sub(_reads, text)


def _reads(m: re.Match) -> str:
    """How a marked word reads plainly: its text; a change to your body as it always read, "(-3 health)"."""
    if m.group(1) in ("gain", "loss"):
        what, n = m.group(2).split("=")
        return f"({n} {what})"
    return m.group(3)


def change(what: str, n: int) -> str:
    """A change to your body (health, food, energy, attention) as a badge: icon, sign and amount, green for a gain and
    red for a loss in the HUD; "(+2 food)", "(-3 health)" everywhere else."""
    sign = "+" if n > 0 else "-"
    return tag("gain" if n > 0 else "loss", f"{what}={sign}{abs(n)}", f" {ICONS.get(what, '•')} {'+' if n > 0 else '−'}{abs(n)} {what} ")


# What you have learnt of a thing, shown after its name wherever it is written (Carlo, 2026-12-18: "a tick or a cross by
# a plant's name, everywhere, once I know whether it is safe to eat"): set by the HUD for the run it shows, (kind, key)
# -> (text, style) or None. It is read when the text is laid out, so a line written before you knew shows it too.
known: Callable[[str, str], tuple[str, str] | None] | None = None


def spans(text: str) -> tuple[str, list[tuple[int, int, str, str]]]:
    """The plain text and where its marked words are in it: (start, end, kind, key). What you know of a word (`known`)
    follows it, as a piece of layout (kind "=style")."""
    text = unblock(text)
    out: list[tuple[int, int, str, str]] = []
    parts: list[str] = []
    pos = n = 0
    for m in _MARK.finditer(text):
        parts.append(text[pos:m.start()])
        n += m.start() - pos
        word = m.group(3)
        kind = m.group(1).lower()
        out.append((n, n + len(word), kind, m.group(2)))
        parts.append(word)
        n += len(word)
        pos = m.end()
        after = known(kind, m.group(2)) if known is not None else None
        if after:
            out.append((n, n + len(after[0]), "=" + after[1], ""))
            parts.append(after[0])
            n += len(after[0])
    parts.append(text[pos:])
    return "".join(parts), out


def cap(text: str) -> str:
    """The first character you read made upper case, marks or not."""
    return _first(text, str.upper)


PROPER = ("people", "place", "river", "sky")  # kinds whose words are names: they keep their capital


def uncap(text: str) -> str:
    """The first character you read made lower case ("Clean the well" -> "to clean the well"); a name stays a name
    ("Menifem stands in the grassland")."""
    m = _MARK.match(text)
    if m is not None and m.group(1).lower() in PROPER:
        return text
    return _first(text, str.lower)


def lower(text: str) -> str:
    """The text you read in lower case; what the marks stand for is left as it is."""
    out, pos = [], 0
    for m in _MARK.finditer(text):
        out += [text[pos:m.start()].lower(), f"{OPEN}{m.group(1)}:{m.group(2)}{SEP}{m.group(3).lower()}{CLOSE}"]
        pos = m.end()
    return "".join(out) + text[pos:].lower()


def _first(text: str, change: Callable[[str], str]) -> str:
    i = 0
    while i < len(text):
        ch = text[i]
        if ch in (OPEN, BLOCK):  # a mark's kind and key, a block's kind and arg are not read: jump past them
            i = text.index(SEP, i) + 1
            continue
        if ch == CLOSE:
            i += 1
            continue
        return text[:i] + change(ch) + text[i + 1:]
    return text


def plural(name: str) -> str:
    """The plural of a name as it reads ("dos" -> "doses"); a marked name keeps its mark round the new word."""
    if name.endswith(CLOSE):
        head, _, word = name[:-1].rpartition(SEP)
        return f"{head}{SEP}{plural(word)}{CLOSE}"
    if name.endswith(("s", "x", "sh", "ch")):
        return name + "es"
    if name.endswith("y") and name[-2:-1] not in "aeiou":
        return name[:-1] + "ies"
    return name + "s"


def wants(write: Callable[[str], None]) -> bool:
    return bool(getattr(write, "marks", False))


def plain_writer(write: Callable[[str], None]) -> Callable[[str], None]:
    """A writer that never sees marks, unless it asked for them."""
    if wants(write) or getattr(write, "plain", False):
        return write

    def out(text: str) -> None:
        write(plain(text))

    out.plain = True  # type: ignore[attr-defined]
    return out
