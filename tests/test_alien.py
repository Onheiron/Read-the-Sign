import random

import pytest

from read_the_sign import clock, features, grammar, marks
from read_the_sign.codex import Codex
from read_the_sign.flora import generate_flora
from read_the_sign.perception import gather_facts
from read_the_sign.state import RunState
from read_the_sign.world import World


@pytest.fixture(autouse=True)
def flags(monkeypatch):
    monkeypatch.setenv("READ_THE_SIGN_FEATURES", "alien,civ")
    features.configure(None)
    yield
    clock.use_planet(None)
    monkeypatch.delenv("READ_THE_SIGN_FEATURES")
    features.configure(None)


def planet_with(kind):
    for seed in range(80):
        p = World(seed).planet
        if any(st.kind == kind for st in p.stars):
            return p
    raise AssertionError(kind)


def test_planets_differ_and_are_stable():
    planets = [World(s).planet for s in range(12)]
    assert planets[0] == World(0).planet
    assert len({p.day_hours for p in planets}) > 3
    assert len({len(p.stars) for p in planets}) > 1


def test_day_and_night_come_from_the_main_sun():
    p = World(4).planet
    clock.use_planet(p)
    assert clock.moment(p.day_hours).day == 2
    periods = [clock.moment(t).period for t in range(p.day_hours)]
    assert "day" in periods and "night" in periods
    night = periods.index("night")
    assert 0 < clock.hours_until(night, 6) <= p.day_hours


def test_a_close_pair_rises_and_sets_together():
    p = planet_with("close")
    main, other = p.stars[0], next(s for s in p.stars if s.kind == "close")
    hours = range(p.day_hours * 10)
    agree = sum(p.up(main, t) == p.up(other, t) for t in hours) / len(hours)
    assert agree > 0.85  # never far apart in the sky
    assert any("sets" in line for t in hours for line in p.changes(t))


def test_a_far_sun_drifts_into_the_night_over_the_year():
    p = planet_with("wide")
    year = p.day_hours * p.year_days
    lit = [t for t in range(year) if p.second_light(t) is not None]
    dark = [t for t in range(year) if p.period(t) == "night" and p.second_light(t) is None]
    assert lit and dark  # some nights are lit, some are dark: it depends on the time of year


def test_plants_are_named_on_sight_and_kept_in_the_encyclopedia():
    w = World(4)
    st = RunState(build_seed=4, event_seed=1, character={"race": w.cultures[0].name})
    codex = Codex(st, w, generate_flora(w))
    assert len(codex.flora) >= 30
    land = [(x, y) for y in range(w.height) for x in range(w.width) if w.biome_at(x, y) in ("forest", "grassland", "jungle")]
    tile = land[0]
    main, _ = codex.cover(tile)
    first = " ".join(codex.here(tile, random.Random(0), False))
    assert codex.plant_name(main) in first.lower() and main.trait not in first  # named, not described
    assert any(main.trait in line for line in codex.lines())  # the look is in the encyclopedia


def test_woods_differ_across_the_planet():
    w = World(4)
    codex = Codex(RunState(build_seed=4, event_seed=1), w, generate_flora(w))
    woods = {codex.cover((x, y))[0].id for y in range(w.height) for x in range(w.width) if w.biome_at(x, y) == "forest"}
    assert len(woods) > 1


def test_descriptions_use_the_alien_land():
    w = World(4)
    st = RunState(build_seed=4, event_seed=1)
    codex = Codex(st, w, generate_flora(w))
    facts = gather_facts(w, w.start, 6)
    text = grammar.describe(facts, w, random.Random(1), codex=codex, pos=w.start)
    text = marks.plain(text)
    earth = [n.rstrip("+") for (kind, _s), nouns in grammar.NOUNS.items() if kind == "land" for n in nouns]
    assert "blue flowers" not in text and not any(e in text for e in earth)  # alien plants may be called "pines"
