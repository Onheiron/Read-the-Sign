"""M33: crossings, the ship's rolls, expeditions, sites going on without you."""

import random

from read_the_sign import space
from read_the_sign.character import STATS
from read_the_sign.profile import Avatar, PlanetRecord, Profile


def test_crossing_drifts_without_fuel_and_engines_shorten_it():
    p = Profile()
    assert space.crossing(p, 20) == (20, 24, "")
    p.fuel = 5
    assert space.crossing(p, 20)[2] == "drift"
    p.fuel, p.unlocks = 100, ["engines"]
    assert space.crossing(p, 20)[0] == 15
    assert space.odds(p, "engines") in ("good odds", "sure")


def test_a_site_goes_on_without_you():
    p = Profile(days=200.0)
    rec = PlanetRecord(1, "X", left=10.0, push=["well|Ozo"], standing={"0": 2})
    news = space.age(p, rec)
    assert rec.push == ["fever|Ozo"] and news and rec.standing["0"] < 2 and rec.aged == 200.0
    assert space.age(p, rec) == []  # nothing more until another AGE_DAYS go by


class _Ship:
    def __init__(self, p, tmp):
        self.profile, self.profile_path, self.write = p, tmp / "p.json", lambda s: None


def test_an_expedition_can_lose_a_body(tmp_path):
    p = Profile(gear={"rebreather": 1, "psuit": 1, "cell": 0})
    a = Avatar("a1", "Keeper", "x", {s: 1 for s in STATS})
    p.avatars.append(a)
    ex = space.ExpeditionScene(_Ship(p, tmp_path), a, "derelict", "a hulk", "the ones before", 5, None)
    assert ex.hours == 12
    ex.r = random.Random(0)
    for _ in range(40):
        go = [x for x in ex.actions() if x.label.startswith("Go on")]
        if not go or ex.over:
            break
        ex.hp = 1
        go[0].run()
    assert a.lost or ex.at >= len(ex.stops) or ex.hours < 4
    assert space.vacuum_hours(Profile()) == 0  # no pressure suit aboard: nobody goes across
