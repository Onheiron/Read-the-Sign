"""M29 fluids (fluids.py)."""

from read_the_sign import causes, changes, cycle, deeds, fluids, items, questgen, system, titles
from read_the_sign.world import WATER, World


def test_every_kind_is_known_everywhere():
    for kind, (tag, *_rest) in fluids.STORIES.items():
        assert kind in questgen.STORIES and kind in cycle.NODE_KIND and kind in causes.FAMILY and tag in titles.TAGS
    assert set(fluids.ESCALATE) <= set(deeds.ESCALATE) and set(fluids.GROWS) <= set(changes.GROWS)
    for lines in fluids.GROWS.values():
        for line in lines:
            line.format(place="X", P="Y", thing="it")
    for iid in fluids.CARRIED:
        assert iid in items.BY_ID and iid in fluids.SPEED
    for solvent, (_w, _h, fit, hull) in fluids.LIQUIDS.items():
        assert solvent in fluids.TOUCH and all(f in fluids.CARRIED for f in fit) and hull
    assert set(fluids.PACES) <= set(cycle.PACES) and "ferry" in cycle.PACES


def test_route_goes_over_the_liquid_only_when_you_can():
    site = system.system(7300).bodies[6].sites[1]  # an ocean world: islets in a sea
    w = World(site.seed, site)
    assert site.shape == "sea" and sum(b not in WATER for row in w.biome for b in row) < 0.3 * 64 * 64
    town = next(p for p in w.afloat)
    land = cycle.route(w, w.start, town)
    sea = cycle.route(w, w.start, town, water=lambda t: 1.0 if t[0] >= 0 and fluids.wet(w, t) else None)
    assert not land and sea and any(fluids.wet(w, t) for t in sea) and sea[-1] == town
    assert w.walkable(*town) and fluids.story(w, town)


def test_hulls_fit_their_liquid():
    class W:
        def __init__(self, liquid):
            self.planet = type("P", (), {"liquid": liquid, "genesis": None})()

    assert fluids.fit("coracle", W("water")) and not fluids.fit("coracle", W("methane"))
    assert fluids.fit("skiff", W("methane")) and fluids.fit("glasshull", W("acid")) and not fluids.fit("skiff", W("acid"))
    assert fluids.of(W("acid")).sea_word == "sea of sulphuric acid" and fluids.of(W("water")).sea_word == "sea"
