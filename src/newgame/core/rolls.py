"""Rolls: d20 + 2 x stat + bonus against a difficulty, read as five degrees."""

from __future__ import annotations

import random
from dataclasses import dataclass

DEGREES = ("epic failure", "failure", "partial", "success", "epic success")
EPIC_FAIL, FAIL, PARTIAL, SUCCESS, EPIC = range(5)


def degree_of(d20: int, margin: int) -> int:
    if margin <= -9:
        degree = EPIC_FAIL
    elif margin < 0:
        degree = FAIL
    elif margin < 4:
        degree = PARTIAL
    elif margin < 10:
        degree = SUCCESS
    else:
        degree = EPIC
    if d20 == 1:
        degree = min(degree, FAIL)
    if d20 == 20:
        degree = max(degree, SUCCESS)
    return degree


@dataclass(frozen=True)
class Roll:
    stat: str
    d20: int
    margin: int
    degree: int

    @property
    def word(self) -> str:
        return DEGREES[self.degree]

    @property
    def done(self) -> bool:
        return self.degree >= PARTIAL


def roll(rng: random.Random, stat: str, value: int, bonus: int, dc: int) -> Roll:
    d20 = rng.randint(1, 20)
    margin = d20 + 2 * value + bonus - dc
    return Roll(stat, d20, margin, degree_of(d20, margin))


def odds(value: int, bonus: int, dc: int) -> float:
    """The chance of at least a partial success, counted over the d20."""
    return sum(degree_of(d, d + 2 * value + bonus - dc) >= PARTIAL for d in range(1, 21)) / 20


def need(value: int, bonus: int, dc: int) -> int:
    """The least d20 that gets at least a partial success (21 if none does)."""
    for d in range(1, 21):
        if degree_of(d, d + 2 * value + bonus - dc) >= PARTIAL:
            return d
    return 21
