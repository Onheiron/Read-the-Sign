"""A tongue: the sounds a people uses and the words made of them.

Each tongue draws its own inventory of consonants and vowels and its own syllable shapes,
so two peoples' words sound unlike each other. A word must read like a word: no three
vowels in a row, no doubled a/i/u/y, no piece said twice running, at least four letters,
and nothing on the blocked list.
"""

from __future__ import annotations

import random
import re
from dataclasses import dataclass

from ..core.rng import stream
from ..data import blocked

CONSONANTS = ("p", "t", "k", "b", "d", "g", "m", "n", "s", "z", "r", "l", "v", "f", "h", "th", "sh", "ch", "kh", "w", "q")
VOWELS = ("a", "e", "i", "o", "u", "ae", "ai", "ou", "ei", "y")
SHAPES = ("CV", "CVC", "V", "VC", "CVV")
_VOWEL = set("aeiouy")
_STAMMER = re.compile(r"(.{2,3})\1|(.)\2\2|aa|ii|uu|yy|oo|ee|([^aeiouyh])\3|[wq][^aeiouy]|w$|[aeiou]y[^aeiou]|iu|uo|h[^aeiouy]|^y")
_CLUSTER = re.compile(r"[^aeiouy]{3}")


def acceptable(word: str) -> bool:
    w = word.lower()
    return w not in blocked.WORDS and w not in blocked.ENGLISH and not any(root in w for root in blocked.ROOTS)


def well_formed(word: str) -> bool:
    w = word.lower()
    if w.count("y") > 1 or re.search(r"y[aeiou]", w):
        return False
    if not 4 <= len(w) <= 9 or _STAMMER.search(w) or _CLUSTER.search(w.replace("h", "")):
        return False
    run = 0
    for ch in w:
        run = run + 1 if ch in _VOWEL else 0
        if run >= 3:
            return False
    return acceptable(w)


@dataclass(frozen=True)
class Tongue:
    key: str
    consonants: tuple[str, ...]
    vowels: tuple[str, ...]
    shapes: tuple[str, ...]
    ending: tuple[str, ...]       # how its words like to end

    def _syllable(self, rng: random.Random) -> str:
        out = []
        for c in rng.choice(self.shapes):
            out.append(rng.choice(self.consonants if c == "C" else self.vowels))
        return "".join(out)

    def word(self, rng: random.Random, syllables: int | None = None) -> str:
        for _ in range(200):
            n = syllables or rng.choice((2, 2, 2, 3, 3, 1))
            parts: list[str] = []
            for _ in range(n):
                s = self._syllable(rng)
                if parts and (s == parts[-1] or (parts[-1][-1] in _VOWEL and s[0] in _VOWEL)):
                    s = rng.choice(self.consonants) + s
                parts.append(s)
            if rng.random() < 0.5 and parts[-1][-1] in _VOWEL:
                parts.append(rng.choice(self.ending))
            w = "".join(parts)
            if well_formed(w):
                return w
        return "".join(rng.choice(self.consonants) + rng.choice(self.vowels) for _ in range(2)) + "n"

    def name(self, rng: random.Random, syllables: int | None = None) -> str:
        return self.word(rng, syllables).capitalize()


def make(seed: int, key: str) -> Tongue:
    rng = stream(seed, "tongue", key)
    cons = tuple(rng.sample(CONSONANTS, rng.randint(9, 14)))
    vows = tuple(rng.sample(VOWELS, rng.randint(4, 7)))
    if not any(len(v) == 1 for v in vows):
        vows += ("a",)
    shapes = tuple(rng.sample(SHAPES, rng.randint(2, 4)))
    if not any(s.startswith("C") for s in shapes):
        shapes += ("CV",)
    ending = tuple(rng.sample([c for c in cons if len(c) == 1] or ["n"], min(3, len([c for c in cons if len(c) == 1]) or 1)))
    return Tongue(key, cons, vows, shapes, ending)


class Namer:
    """Hands out names that are never given twice on one site."""

    def __init__(self, tongue: Tongue, rng: random.Random) -> None:
        self.tongue, self.rng = tongue, rng
        self.used: dict[str, None] = {}

    def __call__(self, syllables: int | None = None, cap: bool = True) -> str:
        for _ in range(100):
            w = self.tongue.word(self.rng, syllables)
            if w not in self.used:
                self.used[w] = None
                return w.capitalize() if cap else w
        return self.tongue.word(self.rng, syllables)
