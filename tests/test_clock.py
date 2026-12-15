from read_the_sign import clock
from read_the_sign.world import World


def test_moment():
    assert clock.moment(0).label() == "Day 1, 08:00"
    assert clock.moment(16).label() == "Day 2, 00:00"
    assert clock.moment(16).period == "night"
    assert clock.moment(10).period == "dusk"
    assert clock.hours_until(16, 6) == 6


def test_weather_is_stable_within_a_block_and_varies():
    w = World(1)
    pos = w.start
    assert clock.weather(w, pos, 3, 0) == clock.weather(w, pos, 3, 1)
    kinds = {clock.weather(w, pos, s, t) for s in range(10) for t in range(0, 60, 6)}
    assert len(kinds) >= 2
