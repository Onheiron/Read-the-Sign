import random

import pytest

from read_the_sign import clock, features, grammar
from read_the_sign.perception import gather_facts
from read_the_sign.world import World


@pytest.fixture(autouse=True)
def flags(monkeypatch):
    monkeypatch.setenv("READ_THE_SIGN_FEATURES", "alien")
    features.configure(None)
    yield
    clock.use_planet(None)
    monkeypatch.delenv("READ_THE_SIGN_FEATURES")
    features.configure(None)


def test_planets_differ_and_are_stable():
    planets = [World(s).planet for s in range(12)]
    assert planets[0] == World(0).planet
    assert len({p.day_hours for p in planets}) > 3
    assert len({len(p.stars) for p in planets}) > 1
    assert all(0.5 <= p.gravity <= 1.7 for p in planets)


def test_clock_follows_the_planet_day():
    p = World(4).planet
    clock.use_planet(p)
    assert clock.moment(p.day_hours).day == 2
    assert clock.moment(0).period == "day"
    night = next(t for t in range(p.day_hours) if clock.moment(t).period == "night")
    assert 0 < clock.hours_until(night, 6) < p.day_hours
    assert "of" in clock.moment(0).label()


def test_suns_rise_and_set_on_their_own():
    p = next(w.planet for s in range(40) if len((w := World(s)).planet.stars) > 1)
    events = [line for t in range(p.day_hours * 6) for line in p.changes(t)]
    assert any("rises" in e for e in events) and any("sets" in e for e in events)
    # the light pattern does not simply repeat each day
    pattern = [tuple(s.name for s in p.suns_up(t)) for t in range(p.day_hours * 6)]
    days = [tuple(pattern[i * p.day_hours:(i + 1) * p.day_hours]) for i in range(6)]
    assert len(set(days)) > 1


def test_descriptions_use_the_alien_land():
    w = World(4)
    facts = gather_facts(w, w.start, 6)
    for f in facts:
        f.detailed = True
    text = grammar.describe(facts, w, random.Random(1))
    p = w.planet
    assert p.tree in text or p.ground in text or p.sand in text or p.rock in text
    assert "blue flowers" not in text and "pines" not in text
