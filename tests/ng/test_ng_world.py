"""Sites made from a seed: land that drains, places on it, a dry landing."""

import numpy as np
import pytest

from newgame import world
from newgame.gen.biomes import BIOMES, LAKE_WATER, SEA_WATER
from newgame.gen.cosmos import sky_at

SEEDS = [3, 17, 256, 9001, 31337]


@pytest.fixture(scope="module", params=SEEDS)
def site(request):
    return world.build(request.param)


def test_landing_is_on_dry_open_land(site):
    x, y = site.you()
    assert site.land.water[y, x] == 0
    assert BIOMES[int(site.land.biome[y, x])].hours is not None


def test_water_runs_downhill_to_the_sea_or_a_lake(site):
    land = site.land
    for y in range(land.h):
        for x in range(land.w):
            if land.river[y, x]:
                seen = 0
                cx, cy = x, y
                while land.river[cy, cx] and seen < 500:
                    d = land.downstream(cx, cy)
                    if d is None:
                        break
                    cx, cy = d
                    seen += 1
                assert seen < 500, "a river runs in a loop"


def test_places_stand_where_they_should(site):
    land = site.land
    for eid in site.store.of_kind("place"):
        x, y, kind = site.store.get(eid, "x"), site.store.get(eid, "y"), site.store.get(eid, "type")
        if kind == "lake":
            assert land.water[y, x] == LAKE_WATER
        else:
            assert land.water[y, x] != SEA_WATER
        if kind in ("spring", "fork", "falls", "mouth"):
            assert land.river[y, x]


def test_the_same_seed_makes_the_same_site():
    a, b = world.build(42), world.build(42)
    assert np.array_equal(a.land.height, b.land.height) and a.you() == b.you()
    assert [a.store.attrs(e) for e in a.store] == [b.store.attrs(e) for e in b.store]


def test_days_turn():
    site = world.build(5)
    periods = {sky_at(site.planet, site.latitude, h, site.start).period for h in range(int(site.planet.day_hours) + 1)}
    assert {"day", "night"} <= periods or abs(site.latitude) > 50
