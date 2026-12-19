"""Carlo (2026-12-19): many more troubles, and no kind coming up over and over."""

from collections import Counter

from read_the_sign import changes, cycle, deeds, questgen, system, titles, troubles
from read_the_sign.fauna import generate_species
from read_the_sign.world import World


def test_every_trouble_is_in_every_table():
    for kind, (tag, *_rest) in troubles.STORIES.items():
        assert kind in questgen.STORIES and kind in cycle.NODE_KIND
        assert tag in titles.TAGS
    for kind in troubles.ESCALATE:
        assert kind in deeds.ESCALATE
    for kind in troubles.GROWS:
        assert kind in changes.GROWS


def test_quests_are_many_and_none_rules():
    kinds = Counter()
    for sd in range(3):
        for b in system.system(sd).bodies:
            if not b.peoples:
                continue
            for site in b.sites[:2]:
                w = World(site.seed, site)
                sp = generate_species(w)
                for ev in (1, 2):
                    kinds[questgen.generate(w, sp, ev).problem.key[0]] += 1
    total = sum(kinds.values())
    assert len(kinds) >= 10
    assert max(kinds.values()) <= total * 0.25
