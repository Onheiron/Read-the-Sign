"""Generate quests for the new game on many sites and run the validator on every one.

    PYTHONPATH=src python tools/ng_quests.py [SEEDS] [FIRST]

For each site the sim is run to a few days; every trouble found is given a quest against
several states of what you know (nothing; some folk met; some herds' grounds and cures known),
so the grammar's "nothing to do if you know it" rules are exercised too.
"""

from __future__ import annotations

import sys
import time

from newgame import world as worldgen
from newgame.story.sweep import sweep

if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 40
    first = int(sys.argv[2]) if len(sys.argv) > 2 else 1
    t = time.perf_counter()
    quests, distinct, bad, kinds, ways = sweep(worldgen.build, range(first, first + n))
    print(f"{quests} quests ({distinct} distinct) on {n} sites in {time.perf_counter() - t:.0f}s")
    print("troubles:", dict(kinds))
    print("ways:", dict(ways))
    print("problems:", dict(bad.most_common()) or "none")
