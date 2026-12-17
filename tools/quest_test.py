"""Generate quest graphs with the quest engine, on fresh random planets every time.

Each call writes a new file in quest-tests/ (next to this repo's README) and prints its path.

Usage:
  python tools/quest_test.py            10 examples, new seeds each call
  python tools/quest_test.py 3          3 examples
  python tools/quest_test.py 1 BUILD EVENT   one quest from given seeds (to look again at one you liked)
"""

import contextlib
import datetime
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))

from read_the_sign import marks, questgen, rng
from read_the_sign.character import BASE, STATS
from read_the_sign.fauna import generate_species
from read_the_sign.world import World


def say(text: str = "") -> None:
    """Print game prose as it reads: without its marks (marks.py)."""
    print(marks.plain(str(text)))


def example(n: int, build: int, event: int) -> None:
    world = World(build)
    q = questgen.generate(world, generate_species(world), event)
    say("=" * 100)
    say(f"EXAMPLE {n}: planet {world.name}   (python tools/quest_test.py 1 {build} {event})")
    say("Peoples: " + "; ".join(f"{c.name} ({c.race.traits[0]}, {c.race.traits[1]}, but {c.race.weakness})" for c in world.cultures))
    say()
    for line in questgen.render(q):
        say(line)
    say()
    say(f"Graph: {len(q.whats)} WHAT, {len(q.hows)} HOW, depth {q.depth()}, "
          f"{len(q.whats[q.root].hows)} ways in at the top, fewest actions to win: {q.cost()}")
    r = rng.stream(event, "quest-test")
    for c in world.cultures:
        stats = {s: max(1, BASE + c.race.modifiers.get(s, 0)) for s in STATS}
        won, log = questgen.simulate(q, stats, r.randrange(1 << 30))
        say(f"\nTrial: a fresh avatar of the {c.name} -> {'WON' if won else 'LOST'}")
        for line in log:
            say("   " + line)
    say()


def main() -> None:
    count = int(sys.argv[1]) if len(sys.argv) > 1 else 10
    folder = pathlib.Path(__file__).resolve().parents[1] / "quest-tests"
    folder.mkdir(exist_ok=True)
    path = folder / f"quests-{datetime.datetime.now():%Y%m%d-%H%M%S}.txt"
    with path.open("w", encoding="utf-8") as out, contextlib.redirect_stdout(out):
        if len(sys.argv) > 3:
            example(1, int(sys.argv[2]), int(sys.argv[3]))
        else:
            for n in range(1, count + 1):
                example(n, rng.new_seed(), rng.new_seed())
    say(f"Wrote {path}")


if __name__ == "__main__":
    main()
