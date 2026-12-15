import itertools

import pytest

from read_the_sign import civ, clock, features
from read_the_sign.world import World


@pytest.fixture(autouse=True)
def flags(monkeypatch):
    monkeypatch.setenv("READ_THE_SIGN_FEATURES", "civ")
    features.configure(None)
    yield
    monkeypatch.delenv("READ_THE_SIGN_FEATURES")
    features.configure(None)


@pytest.mark.parametrize("seed", [1, 7, 42])
def test_peoples_settle_and_build_roads(seed):
    w = World(seed)
    assert len(w.cultures) == 3
    assert len({c.name for c in w.cultures}) == 3
    assert w.chronicle, "history should be written down"
    settlements = [lm for lm in w.landmarks.values() if lm.kind in ("village", "town")]
    assert settlements
    assert w.village in settlements and not w.village.ancient
    for lm in settlements:
        assert lm.culture is not None
        assert w.biome_at(*lm.pos) not in ("ocean", "lake")
    if len(settlements) > 1:
        assert w.roads
        assert all(w.biome_at(x, y) not in ("ocean",) for x, y in w.roads)


def test_history_is_deterministic():
    a, b = World(5), World(5)
    assert a.chronicle == b.chronicle
    assert a.roads == b.roads
    assert [(lm.name, lm.pos) for lm in a.landmarks.values()] == [(lm.name, lm.pos) for lm in b.landmarks.values()]


def test_road_path_connects_endpoints():
    w = World(3)
    land = [(x, y) for y in range(w.height) for x in range(w.width) if w.biome_at(x, y) not in ("ocean", "lake")]
    a, b = land[0], land[len(land) // 3]
    path = civ.road_path(w, a, b)
    if path:
        assert path[0] == a and path[-1] == b
        for p, q in itertools.pairwise(path):
            assert max(abs(p[0] - q[0]), abs(p[1] - q[1])) == 1


def test_seasons_turn_every_ten_days():
    seen = {clock.season(t, 9) for t in range(0, 24 * 40, 24)}
    assert seen == set(clock.SEASONS)
    assert clock.season(0, 9) == clock.season(23, 9)
