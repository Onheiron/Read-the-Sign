"""python -m newgame [SEED] [--load SAVE] [--bot STEPS]"""

from __future__ import annotations

import argparse
import random
from pathlib import Path

from .game import Game


def main() -> None:
    ap = argparse.ArgumentParser(prog="newgame")
    ap.add_argument("seed", nargs="?", type=int)
    ap.add_argument("--load", help="a save to go on with")
    ap.add_argument("--save", default="newgame-save.json")
    ap.add_argument("--bot", type=int, help="let the bot play this many choices and print the run")
    a = ap.parse_args()
    seed = a.seed if a.seed is not None else random.randrange(1, 10**6)
    if a.bot:
        from .front.bot import play
        print("\n".join(play(seed, a.bot, seed)))
        return
    from .front.text import run
    game = Game.load(a.load) if a.load and Path(a.load).exists() else Game(seed)
    run(game, a.load or a.save)


if __name__ == "__main__":
    main()
