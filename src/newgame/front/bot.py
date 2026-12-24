"""A bot that explores: makes for places it has not stood on, else the way it knows least."""

from __future__ import annotations

import random

import numpy as np

from ..core.actions import Choice
from ..game import Game
from ..play.walk import DIRS


def pick(game: Game, rng: random.Random, visited: set[tuple[int, int]]) -> Choice:
    choices = game.choices()
    k = game.known
    period = k.get("sky", "period")
    talks = [c for c in choices if c.key[0] == "talk" and c.key[1] not in game.bot_talked]
    if talks and rng.random() < 0.7:
        c = talks[0]
        game.bot_talked.add(c.key[1])
        return c
    sleep = [c for c in choices if c.key[1:] == ("sleep",)]
    if sleep and period == "night":
        return sleep[0]
    places = [c for c in choices if c.key[:2] == ("walk", "to")
              and (k.get(c.key[2], "x"), k.get(c.key[2], "y")) not in visited]
    towns = [c for c in places if k.get(c.key[2], "type") in ("village", "town")]
    if towns and rng.random() < 0.8:
        return min(towns, key=lambda c: c.hours or 99)
    if places and rng.random() < 0.6:
        return min(places, key=lambda c: c.hours or 99)
    x, y = game.view().here
    km = k.map
    best, score = None, -1.0
    for c in choices:
        if c.key[:2] != ("walk", "go"):
            continue
        dx, dy = DIRS[c.key[2]]
        xs = np.clip(np.arange(x, x + dx * 12 + (1 if dx >= 0 else -1), dx or 1), 0, km.w - 1) if dx else np.full(13, x)
        ys = np.clip(np.arange(y, y + dy * 12 + (1 if dy >= 0 else -1), dy or 1), 0, km.h - 1) if dy else np.full(13, y)
        n = min(len(xs), len(ys))
        unknown = float((km.detail[ys[:n], xs[:n]] < 2).mean())
        s = unknown + rng.random() * 0.3
        if s > score:
            best, score = c, s
    if best is not None and rng.random() < 0.9:
        return best
    return rng.choice(choices)


def play(seed: int, steps: int, bot_seed: int = 0) -> list[str]:
    game = Game(seed)
    game.bot_talked = set()
    rng = random.Random(bot_seed)
    visited = {game.view().here}
    out = [f"# seed {seed}", *game.text]
    for _ in range(steps):
        c = pick(game, rng, visited)
        out.append(f"> {c.glyph} {c.label}")
        out.extend(game.choose(c.key))
        visited.add(game.view().here)
    return out
