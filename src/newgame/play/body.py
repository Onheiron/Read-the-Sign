"""Your body: 18 stats from 1 to 5, always summing to 54."""

from __future__ import annotations

from ..core.rng import stream

STATS = ("Vigor", "Endurance", "Agility", "Stealth", "Perception", "Hearing", "Smell", "Instinct", "Intellect",
         "Memory", "Tongues", "Craft", "Presence", "Empathy", "Courage", "Calm", "Luck", "Attention")
TOTAL = 54


def roll_stats(*name: object) -> dict[str, int]:
    rng = stream(*name, "body")
    stats = {s: 3 for s in STATS}
    for _ in range(14):
        give, take = rng.sample(STATS, 2)
        if stats[give] < 5 and stats[take] > 1:
            stats[give] += 1
            stats[take] -= 1
    assert sum(stats.values()) == TOTAL
    return stats
