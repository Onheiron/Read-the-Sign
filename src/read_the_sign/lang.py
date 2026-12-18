"""Procedural languages: a sound inventory, syllable shapes, words and names."""

from __future__ import annotations

import random
import re
from dataclasses import dataclass

from . import rng

CONSONANTS = ["p", "t", "k", "b", "d", "g", "m", "n", "s", "z", "r", "l", "v", "f", "h", "th", "sh", "ch", "kh", "y", "w", "q", "x"]
VOWELS = ["a", "e", "i", "o", "u", "ae", "ai", "ou", "ei", "y"]
PATTERNS = ["CV", "CVC", "V", "VC", "CVV"]

# Generated words must not read as slurs or crude words in English or Italian.
# Whole words are refused if they match BANNED_WORDS; any word containing a BANNED_ROOTS entry is refused.
BANNED_WORDS = frozenset({
    "pedo", "pede", "ass", "anus", "anal", "tit", "tits", "fag", "gay", "dick", "cock", "cum", "poo", "pee", "piss", "fart",
    "nazi", "kkk", "rape", "slut", "whore", "porn", "sex", "sexy", "negro", "nig", "coon", "spic", "kike", "gook", "homo",
    "culo", "cul", "cazo", "figa", "fica", "pene", "tette", "troia", "zoccola", "merda", "frocio", "negra", "nego", "puta",
    "putt", "piscio", "scemo", "stronzo", "coglio", "pisello", "sega", "mona", "pirla", "kaka", "caca", "cacca", "shit", "fuk",
})
BANNED_ROOTS = ("pedo", "nigg", "nazi", "fuck", "shit", "cunt", "rape", "whor", "slut", "porn", "dick", "cock", "fag",
                "cazz", "figa", "fica", "merd", "putt", "troi", "frocio", "stronz", "coglio", "pompin", "kkk", "sex", "piss",
                "tett", "culo", "fottu", "fott")


def acceptable(word: str) -> bool:
    w = word.lower()
    return w not in BANNED_WORDS and not any(root in w for root in BANNED_ROOTS)


VOWEL_LETTERS = set("aeiouy")
STUTTER = re.compile(r"(.{2,3})\1|(.)\2\2")  # "eiei", "oqoq", "ifif", "aaa": a word that stammers


def well_formed(word: str) -> bool:
    """A word that reads like a word (Carlo, 2026-12-18, after "Fuqouou", "Eiei", "Oqoq", "Saehaeaev"): no three vowels
    in a row, no vowel doubled (but "ee" and "oo"), no piece said twice running."""
    w = word.lower()
    run = 0
    for i, ch in enumerate(w):
        run = run + 1 if ch in VOWEL_LETTERS else 0
        if run > 2 or (i and ch == w[i - 1] and ch in "aiuy"):
            return False
    return not STUTTER.search(w)


@dataclass(frozen=True)
class Language:
    seed: int
    consonants: tuple[str, ...]
    vowels: tuple[str, ...]
    patterns: tuple[str, ...]
    finals: tuple[str, ...]

    @classmethod
    def generate(cls, seed: int) -> Language:
        r = rng.stream(seed, "lang")
        consonants = tuple(r.sample(CONSONANTS, k=r.randint(7, 12)))
        vowels = tuple(r.sample(VOWELS[:5], k=r.randint(3, 5)) + r.sample(VOWELS[5:], k=r.randint(0, 2)))
        patterns = tuple(r.sample(PATTERNS, k=r.randint(2, 4)))
        finals = tuple(r.sample(consonants, k=min(len(consonants), r.randint(2, 5))))
        return cls(seed, consonants, vowels, patterns, finals)

    def _syllable(self, r: random.Random) -> str:
        out = []
        for ch in r.choice(self.patterns):
            if ch == "V":
                out.append(r.choice(self.vowels))
            elif out:  # a consonant closing a syllable comes from the finals
                out.append(r.choice(self.finals))
            else:
                out.append(r.choice(self.consonants))
        return "".join(out)

    def _join(self, r: random.Random, count: int) -> str:
        """Syllables strung together: a vowel never runs into the next syllable's vowel (a consonant comes between) and
        a syllable is never said twice running."""
        w = ""
        last = ""
        for _ in range(count):
            syl = self._syllable(r)
            for _ in range(4):
                if syl != last:
                    break
                syl = self._syllable(r)
            if w and w[-1] in VOWEL_LETTERS and syl[0] in VOWEL_LETTERS:
                syl = r.choice(self.consonants) + syl
            w += syl
            last = syl
        return w

    def word(self, r: random.Random, min_syl: int = 1, max_syl: int = 3, shortest: int = 1) -> str:
        best = ""
        for _ in range(50):  # draw again (same stream, so still deterministic) until the word is clean and reads well
            w = self._join(r, r.randint(min_syl, max_syl))[:14]
            if acceptable(w):
                best = best or w
                if well_formed(w) and len(w) >= shortest:
                    return w
        return best or w

    def name(self, r: random.Random, min_syl: int = 2, max_syl: int = 3) -> str:
        return self.word(r, min_syl, max_syl, shortest=4).capitalize()

    def word_for(self, concept: str) -> str:
        """The same concept always gives the same word in this language."""
        return self.word(rng.stream(self.seed, "lexicon", concept), 1, 2)

    def translate(self, concepts: list[str]) -> str:
        return " ".join(self.word_for(c) for c in concepts)
