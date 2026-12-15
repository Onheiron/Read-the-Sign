"""Procedural languages: a sound inventory, syllable shapes, words and names."""

from __future__ import annotations

import random
from dataclasses import dataclass

from . import rng

CONSONANTS = ["p", "t", "k", "b", "d", "g", "m", "n", "s", "z", "r", "l", "v", "f", "h", "th", "sh", "ch", "kh", "y", "w", "q", "x"]
VOWELS = ["a", "e", "i", "o", "u", "ae", "ai", "ou", "ei", "y"]
PATTERNS = ["CV", "CVC", "V", "VC", "CVV"]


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

    def word(self, r: random.Random, min_syl: int = 1, max_syl: int = 3) -> str:
        w = "".join(self._syllable(r) for _ in range(r.randint(min_syl, max_syl)))
        return w[:14]

    def name(self, r: random.Random, min_syl: int = 2, max_syl: int = 3) -> str:
        return self.word(r, min_syl, max_syl).capitalize()

    def word_for(self, concept: str) -> str:
        """The same concept always gives the same word in this language."""
        return self.word(rng.stream(self.seed, "lexicon", concept), 1, 2)

    def translate(self, concepts: list[str]) -> str:
        return " ".join(self.word_for(c) for c in concepts)
