"""Carlo's perils (perils.py) and black holes (alien.make_hole)."""

import random

from read_the_sign import causes, changes, cycle, deeds, perils, questgen, system, titles
from read_the_sign.fauna import generate_species
from read_the_sign.world import World


def test_every_peril_is_known_everywhere():
    for kind, (tag, *_rest) in perils.STORIES.items():
        assert kind in questgen.STORIES and kind in cycle.NODE_KIND and kind in causes.FAMILY
        assert tag in titles.TAGS
    assert set(perils.ESCALATE) <= set(deeds.ESCALATE) and set(perils.GROWS) <= set(changes.GROWS)


def test_perils_come_from_the_land():
    seen = set()
    for sd in range(8500, 8506):
        for b in system.system(sd).bodies:
            for site in (b.sites if b.peoples else [])[:1]:
                w = World(site.seed, site)
                f = questgen.Facts(w, generate_species(w))
                probs = questgen.problems(f, random.Random(1))
                seen |= {pr.key[0] for pr in probs if pr.key[0] in perils.STORIES}
                for pr in probs:
                    if pr.key[0] in perils.CHAINS:
                        causes.Chains(f, probs, random.Random(2), lambda s: None).chain(pr)  # every cause rule runs
    assert len(seen) >= 6


def test_a_black_hole_now_and_then():
    holes = [system.system(sd) for sd in range(20000, 20060)]
    with_hole = [s for s in holes if s.hole is not None]
    assert with_hole and len(with_hole) < len(holes) / 3
    sm = with_hole[0]
    body = sm.bodies[0]
    assert body.planet.hole is sm.hole and any("black hole" in line for line in body.planet.summary())
    pl = body.planet
    lines = [pl.sky_sentence("night", "clear", t, random.Random(t)) for t in range(0, pl.day_hours * pl.year_days, 5)
             if pl.period(t) == "night" and pl.hole_up(t)]
    assert lines and "black star" in lines[0]
