"""The plain text front end: the page, the numbered choices, a few keys."""

from __future__ import annotations

import sys
import textwrap

from ..game import Game
from . import journal, mapview

KEYS = "m map · j journal · s save · q quit"


def page(game: Game, width: int = 88) -> str:
    out = []
    for para in game.text:
        for line in para.split("\n"):
            out.append(textwrap.fill(line, width) if line else "")
        out.append("")
    for i, c in enumerate(game.choices(), 1):
        out.append(f"{i:>2}. {c.glyph} {c.label}")
    out.append(f"    ({KEYS})")
    return "\n".join(out)


def run(game: Game, save_path: str) -> None:
    print(page(game))
    while True:
        try:
            raw = input("> ").strip().lower()
        except EOFError:
            return
        if raw == "q":
            game.save(save_path)
            print(f"Saved to {save_path}.")
            return
        if raw == "s":
            game.save(save_path)
            print(f"Saved to {save_path}.")
            continue
        if raw == "j":
            print("\n".join(journal.render(game.view())))
            continue
        if raw == "m":
            print("\n".join(mapview.render(game.view())))
            continue
        choices = game.choices()
        if raw.isdigit() and 1 <= int(raw) <= len(choices):
            game.choose(choices[int(raw) - 1].key)
            print()
            print(page(game))
        else:
            print(f"Choose 1-{len(choices)}, or {KEYS}.", file=sys.stderr)
