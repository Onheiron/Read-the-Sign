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
"""

from __future__ import annotations

import re
from collections.abc import Callable
from typing import Self

OPEN, SEP, CLOSE = "\ue000", "\ue001", "\ue002"
KINDS = ("plant", "animal", "material", "people", "place", "river", "sky", "land", "direction", "time")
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


def plain(text: str) -> str:
    """The text as it reads, marks taken out."""
    if OPEN not in text:
        return text
    return _MARK.sub(lambda m: m.group(3), text)


def spans(text: str) -> tuple[str, list[tuple[int, int, str, str]]]:
    """The plain text and where its marked words are in it: (start, end, kind, key)."""
    out: list[tuple[int, int, str, str]] = []
    parts: list[str] = []
    pos = n = 0
    for m in _MARK.finditer(text):
        parts.append(text[pos:m.start()])
        n += m.start() - pos
        word = m.group(3)
        out.append((n, n + len(word), m.group(1).lower(), m.group(2)))
        parts.append(word)
        n += len(word)
        pos = m.end()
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
        if ch == OPEN:  # a mark's kind and key are not read: jump to its text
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
