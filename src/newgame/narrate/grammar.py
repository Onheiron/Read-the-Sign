"""A small replacement grammar: ``#symbol#`` is filled from the query or the word lists.

``#wood.a#`` puts "a" or "an" before it, ``#wood.cap#`` capitalises it. A symbol whose value
is a list or tuple picks one of its entries, and an entry may hold symbols of its own.
"""

from __future__ import annotations

import random
import re
from collections.abc import Mapping

SYMBOL = re.compile(r"#([a-z_]+)((?:\.[a-z]+)*)#")


def article(word: str) -> str:
    return ("an " if word[:1].lower() in "aeiou" else "a ") + word


def cap(text: str) -> str:
    return text[:1].upper() + text[1:]


MODIFIERS = {"a": article, "cap": cap}


def expand(template: str, symbols: Mapping[str, object], rng: random.Random, depth: int = 0) -> str:
    if depth > 8:
        raise ValueError(f"grammar loops in {template!r}")

    def fill(m: re.Match[str]) -> str:
        name, mods = m.group(1), [s for s in m.group(2).split(".") if s]
        if name not in symbols:
            raise KeyError(f"no symbol #{name}# for {template!r}")
        value = symbols[name]
        if isinstance(value, (list, tuple)):
            value = rng.choice(value)
        text = expand(str(value), symbols, rng, depth + 1)
        for mod in mods:
            text = MODIFIERS[mod](text)
        return text

    return SYMBOL.sub(fill, template)


def symbols_in(template: str) -> list[str]:
    return [m.group(1) for m in SYMBOL.finditer(template)]
