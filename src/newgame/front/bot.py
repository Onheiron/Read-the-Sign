"""A bot that explores: makes for places it has not stood on, else the way it knows least."""

from __future__ import annotations

import random

import numpy as np

from ..core.actions import Choice
from ..game import Game
from ..play import quest as Q
from ..play.walk import DIRS


def _targets(game: Game) -> set[str]:
    """Where the steps it can do now are: their towns, the people's towns, the spots."""
    view, k = game.view(), game.known
    out: set[str] = set()
    for qid in Q.known_quests(view):
        for sid, wait in Q.blocked(view, qid):
            if wait:
                continue
            r = k.get(sid, "roles") or {}
            at = k.get(sid, "at") or ""
            if at.startswith("place:"):
                out.add(at)
            elif r.get("person") and k.get(r["person"], "town"):
                out.add(k.get(r["person"], "town"))
            for key in ("plant", "herd"):
                if r.get(key) and k.knows(f"spot:{r[key]}", "x"):
                    out.add(f"spot:{r[key]}")
    return out


def _step_people(game: Game) -> set[str]:
    view, k = game.view(), game.known
    return {(k.get(s, "roles") or {}).get("person") for q in Q.known_quests(view) for s in Q.known_steps(view, q)}


def quest_pick(game: Game, choices: list[Choice], rng: random.Random) -> Choice | None:
    k = game.known
    view = game.view()
    open_q = Q.known_quests(view)
    for c in choices:
        if c.group == "quest" and c.glyph in ("★", "♦", "⚖", "✿", "⚔", "↝", "✋", "✎") and (c.key[0] != "accuse" or c.rank == 0):
            if c.key[0] == "hunt" and not any(k.get(s, "verb") == "hunt" for q in open_q for s in Q.known_steps(view, q)):
                continue
            if c.key[0] == "gather" and c.key[1] in game.bot_gathered:
                continue
            if c.key[0] == "gather":
                game.bot_gathered.add(c.key[1])
            return c
    for c in choices:
        if c.key[0] == "ask" and c.glyph == "★":
            return c
    sought = {k.get(s, "at") for q in open_q for s in Q.known_steps(view, q) if k.get(s, "verb") == "search"}
    for c in choices:
        if c.key[0] == "search" and c.key[1] in sought:
            return c
    for c in choices:
        if c.key[0] == "seek":
            return c
    tid = next((e for e in k.of_kind("place") if k.get(e, "type") in ("village", "town")
                and (k.get(e, "x"), k.get(e, "y")) == view.here), "")
    waiting = [p for p in k.of_kind("person") if k.get(p, "town") == tid
               and (k.get(f"seek:{p}", "until") or -1) > view.hour and (k.get(p, "troubled") or p in _step_people(game))]
    if tid and waiting:
        rest = [c for c in choices if c.key in (("linger",), ("wait", "hour"), ("wait", "sleep"))]
        if rest:
            return rest[-1] if k.get("sky", "period") == "night" else rest[0]
    for c in choices:
        if c.key[0] == "ask" and rng.random() < 0.5:
            return c
    if not open_q or rng.random() < 0.3:
        for c in choices:
            if c.key[0] == "trouble":
                return c
    targets = _targets(game)
    here = game.view().here
    for t in targets:
        if (k.get(t, "x"), k.get(t, "y")) == here and t.startswith("spot:"):
            look = [c for c in choices if c.key in (("look",), ("wait", "hour"))]
            if look:
                return rng.choice(look)
    walks = [c for c in choices if c.key[:2] == ("walk", "to") and c.key[2] in targets]
    if walks:
        return min(walks, key=lambda c: c.hours or 99)
    return None


def pick(game: Game, rng: random.Random, visited: set[tuple[int, int]]) -> Choice:
    choices = game.choices()
    k = game.known
    period = k.get("sky", "period")
    c = quest_pick(game, choices, rng)
    if c is not None:
        return c
    talks = [c for c in choices if c.key[0] == "talk" and c.key[1] not in game.bot_talked]
    if talks and rng.random() < 0.7:
        c = talks[0]
        game.bot_talked.add(c.key[1])
        return c
    lore = [c for c in choices if c.key[0] in ("old days", "read", "search") and c.key[1] not in game.bot_talked]
    if lore and rng.random() < 0.5:
        c = lore[0]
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
    game.bot_gathered = set()
    rng = random.Random(bot_seed)
    visited = {game.view().here}
    out = [f"# seed {seed}", *game.text]
    for _ in range(steps):
        if game.over:
            break
        c = pick(game, rng, visited)
        out.append(f"> {c.glyph} {c.label}")
        out.extend(game.choose(c.key))
        visited.add(game.view().here)
    return out
