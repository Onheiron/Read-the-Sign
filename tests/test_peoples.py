import random

import pytest

from read_the_sign import features, grammar
from read_the_sign.world import World


@pytest.fixture(autouse=True)
def flags(monkeypatch):
    monkeypatch.setenv("READ_THE_SIGN_FEATURES", "civ,peoples")
    features.configure(None)
    yield
    monkeypatch.delenv("READ_THE_SIGN_FEATURES")
    features.configure(None)


def test_each_people_has_its_own_ways():
    w = World(8)
    assert len({c.homes for c in w.cultures}) == 3
    assert len({c.dress for c in w.cultures}) == 3
    assert all(len(c.customs) == 2 for c in w.cultures)


def test_settlements_say_who_lives_there():
    mixed = 0
    for seed in range(12):
        w = World(seed)
        for lm in w.landmarks.values():
            if lm.kind in ("village", "town"):
                assert lm.peoples and all(0 <= p < 3 for p in lm.peoples)
                text = grammar.settlement_here(lm, w, random.Random(0))
                assert w.cultures[lm.peoples[0]].name in text and lm.name in text
                mixed += len(lm.peoples) > 1
    assert mixed > 0, "some towns should be shared after wars and migrations"
