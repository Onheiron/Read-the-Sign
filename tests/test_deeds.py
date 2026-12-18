"""M15: situations and consequences (deeds.py, titles from deeds, what a site keeps)."""

import pytest

from read_the_sign import cycle, deeds, features, questgen, survival, titles
from read_the_sign.fauna import generate_species
from read_the_sign.profile import PlanetRecord
from read_the_sign.scenes import WorldScene, start_scene
from read_the_sign.state import RunState
from read_the_sign.world import World


@pytest.fixture(autouse=True)
def flags(monkeypatch):
    monkeypatch.setenv("READ_THE_SIGN_FEATURES", "-landing")
    features.configure(None)
    yield
    monkeypatch.delenv("READ_THE_SIGN_FEATURES")
    features.configure(None)


def land(build=17, event=4) -> WorldScene:
    state = RunState(build_seed=build, event_seed=event)
    scene = start_scene(state, lambda _t: None)
    scene = scene.actions()[0].run() or scene
    ws = scene.actions()[0].run()
    assert isinstance(ws, WorldScene)
    return ws


def test_about_forty_titles_and_dark_ones_cost_you():
    assert len(titles.TAGS) >= 40 and titles.BAD <= set(titles.TAGS)
    thief = titles.make("thief", "the Ihyab", 7, 1)
    assert titles.bonus([thief], "Presence", "people", 7, 1)[0] == -2  # the people you robbed
    assert titles.bonus([thief], "Presence", "people", 7, 0)[0] == -1  # any people of that planet heard of it
    assert titles.bonus([thief], "Stealth", "wild", 7)[0] > 0  # it still helps where it fits


def test_deeds_give_titles():
    st = RunState(build_seed=5, event_seed=1)
    deeds.did(st, "slew_large")
    deeds.did(st, "robbed", 2, "Ihyab")
    got = deeds.earned(st, "Wigayve", [])
    names = [t["name"] for t in got]
    assert "Thief of the Ihyab" in names and "Slayer of Wigayve" in names
    assert deeds.earned(st, "Wigayve", got) == []  # never the same title twice


def test_the_site_keeps_what_was_left_undone():
    rec = PlanetRecord(5, "Wigayve")
    st = RunState(build_seed=5, event_seed=1)
    st.ending, st.settled = "failed", {"key": "well|Oku", "people": 1}
    news = deeds.settle_site(rec, st)
    assert rec.push == ["fever|Oku"] and rec.standing["1"] == -1 and "fever" in news[0]
    st.ending, st.settled, st.saga_root = "mended", {"key": "bell|Oku", "people": 1}, 1
    deeds.settle_site(rec, st)
    assert rec.standing["1"] == 1


def test_what_grew_from_it_comes_up_next():
    for build in (3, 17, 41, 58, 77, 11, 23):
        world = World(build)
        species = generate_species(world)
        import random

        fevers = [pr for pr in questgen.problems(questgen.Facts(world, species), random.Random(1)) if pr.key[0] == "fever"]
        if fevers:
            break
    town = fevers[0].key[1]
    hits = sum(questgen.generate(world, species, e, frozenset(), frozenset({f"fever|{town!s}"})).problem.key == ("fever", town)
               for e in range(6))
    plain = sum(questgen.generate(world, species, e).problem.key == ("fever", town) for e in range(6))
    assert hits > plain


def test_a_stranger_helped_thinks_well_of_you():
    ws = land()
    ev = cycle.Events(ws)
    enc = deeds.stranger(ev)
    people = enc.people
    enc.options[0].resolve(3)
    assert any(d.startswith("helped") for d in ws.state.deeds)
    if people is not None:
        assert deeds.standing(ws.state, people) == 1
        assert deeds.people_bonus(ws.state, people)[0] == 1


def test_a_people_that_thinks_ill_of_you_judges_you():
    ws = land()
    lm = next(m for m in ws.world.landmarks.values() if m.kind in ("village", "town") and (m.peoples or m.culture is not None))
    people = lm.peoples[0] if lm.peoples else lm.culture
    assert deeds.trial(ws, lm) is None
    ws.state.standing[str(people)] = -1
    enc = deeds.trial(ws, lm)
    assert enc is not None and enc.kind == "people"
    enc.options[0].resolve(3)  # convinced
    assert deeds.standing(ws.state, people) == 0 and any(d.startswith("convinced") for d in ws.state.deeds)


def test_a_fever_stays_until_cured():
    ws = land()
    st = ws.state
    import random

    deeds.fever(st, random.Random(1))
    assert deeds.ill(st) and any(why == "feverish" for why, _t in survival.causes(st))
    assert deeds.cure(st) and not deeds.ill(st)


def test_a_dream_can_show_the_way():
    ws = land()
    if ws.saga is None:
        pytest.skip("no saga")
    before = sum(k.startswith("heard:") for k in ws.state.knowledge)
    line = deeds.dreamt(ws)
    after = sum(k.startswith("heard:") for k in ws.state.knowledge)
    assert line and (after == before + 1 or "clear head" in line)
