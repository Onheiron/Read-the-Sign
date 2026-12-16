"""M8: titles as tags, credits after the run, the planet remembers what was settled, many kinds of problem."""

import random

from read_the_sign import questgen, titles
from read_the_sign.fauna import generate_species
from read_the_sign.profile import Avatar, PlanetRecord, Profile
from read_the_sign.ship import UNLOCKS, WorkshopScene, recap, record_run
from read_the_sign.state import RunState
from read_the_sign.world import World


def test_a_title_helps_where_it_fits():
    t = titles.make("healer", "Wigayve", planet=5, people=1)
    assert t.name == "Healer of Wigayve"
    anywhere, _ = titles.bonus([t], "Empathy", "sick", planet=9)
    here, why = titles.bonus([t], "Empathy", "sick", planet=5)
    home, _ = titles.bonus([t], "Empathy", "sick", planet=5, people=1)
    off, _ = titles.bonus([t], "Vigor", "beast", planet=5)
    assert off == 0 < anywhere < here < home and why == "as Healer of Wigayve"


def test_every_problem_has_a_stake_an_ending_and_a_title():
    kinds = set()
    for seed in random.Random(3).sample(range(50000), 12):
        w = World(seed)
        for pr in questgen.problems(questgen.Facts(w, generate_species(w)), random.Random(1)):
            kinds.add(pr.key[0])
            assert pr.stake and pr.win and pr.lose and pr.tag in titles.TAGS and pr.place
    assert len(kinds) >= 18


def test_a_settled_problem_does_not_come_back():
    w = World(11)
    sp = generate_species(w)
    first = questgen.generate(w, sp, 3).problem
    key = "|".join(map(str, first.key))
    again = questgen.generate(w, sp, 3, frozenset({key})).problem
    assert again.key != first.key


def test_credits_come_after_the_run_and_titles_stay_on_the_avatar():
    profile = Profile(avatars=[Avatar("a1", "Kho", "Weakhri", {})])
    st = RunState(build_seed=11, event_seed=2, avatar_id="a1", ending="mended", turn=24 * 12,
                  saga_cleared=list(range(1, 22)), title="Healer of Wigayve",
                  earned=titles.make("healer", "Wigayve", 11, 0).to_dict(),
                  settled={"key": "well|Wigayve", "news": "The water of Wigayve runs clear again."})
    total = sum(n for _, n in recap(st))
    assert total >= 31
    record_run(profile, st, World(11), None)
    assert profile.avatars[0].tags[0]["name"] == "Healer of Wigayve"
    rec = profile.planet(11)
    assert isinstance(rec, PlanetRecord) and rec.done == ["well|Wigayve"] and rec.news


def test_the_workshop_sells_unlocks(tmp_path):
    from read_the_sign.ship import ShipScene

    ship = ShipScene(Profile(credits=20), tmp_path / "p.json", tmp_path / "r.json", lambda _t: None)
    shop = WorkshopScene(ship)
    buy = [a for a in shop.actions() if a.label.startswith("Fit the")]
    assert len(buy) == len(UNLOCKS)
    buy[0].run()
    assert ship.profile.credits == 20 - UNLOCKS[0][2] and ship.profile.unlocks == [UNLOCKS[0][0]]
