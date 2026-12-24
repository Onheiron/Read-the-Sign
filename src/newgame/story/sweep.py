"""Many quests, checked: every trouble of many sites given a quest against several states of what you
know, and the validator run on each (tools/ng_quests.py prints it; a test asks for a thousand clean)."""

from __future__ import annotations

import collections

from .knowing import sample_known
from .quest import build, reach_from
from .troubles import find
from .validate import problems


def sweep(make, seeds, days=(0, 8, 18), variants=4):
    """make(seed) builds a site's world."""
    quests, bad, kinds, ways, sig = 0, collections.Counter(), collections.Counter(), collections.Counter(), set()
    for seed in seeds:
        w = make(seed)
        for d in days:
            w.sim.run_to(24 * d)
            w.hour = 24.0 * d
            reach = reach_from(w)
            for tr in find(w.sim):
                for v in range(variants):
                    k = sample_known(w, v)
                    q = build(w, k, tr, f"q{quests}", v)
                    if q is None:
                        bad["no way could be cast: " + tr.kind] += 1
                        continue
                    quests += 1
                    kinds[tr.kind] += 1
                    ways.update(list(q.ways))
                    sig.add((tr.key, str([(s.verb, sorted(s.roles.items()), s.needs) for s in q.steps.values()]).replace(q.id + ".", "")))
                    for p in problems(w, k, q, reach):
                        bad[p.split(": ", 1)[-1]] += 1
    return quests, len(sig), bad, kinds, ways
