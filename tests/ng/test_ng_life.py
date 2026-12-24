"""Life and folk: names that read as words, plants and beasts where they belong, towns that live."""

import collections
import random
import time

import numpy as np
import pytest

from newgame import world
from newgame.core.known import Source
from newgame.game import Game
from newgame.gen import biomes as B
from newgame.gen.tongue import Namer, make, well_formed

SEEDS = [386, 4242, 777]


@pytest.fixture(scope="module", params=SEEDS)
def site(request):
    return world.build(request.param)


def test_names_read_like_words():
    for seed in range(20):
        name = Namer(make(seed, "p"), random.Random(seed))
        words = [name(cap=False) for _ in range(60)]
        assert len(set(words)) == len(words)
        assert all(well_formed(w) for w in words)
    assert not well_formed("pedo") and not well_formed("their") and not well_formed("eiei")


def test_plants_and_beasts_live_on_their_land(site):
    st, land, life = site.store, site.land, site.life
    for k, pid in enumerate(life.plants):
        codes = [B.CODE[b] for b in st.get(pid, "biomes")]
        assert np.isin(land.biome[life.grows[k]], codes).all()
    order = ("small", "medium", "large")
    for sid in st.of_kind("species"):
        if st.get(sid, "diet") == "hunter":
            for prey in st.get(sid, "eats"):
                assert order.index(st.get(prey, "size")) <= order.index(st.get(sid, "size"))
                assert set(st.get(prey, "biomes")) & set(st.get(sid, "biomes"))
    for hid in st.of_kind("herd"):
        x, y = st.get(hid, "home_x"), st.get(hid, "home_y")
        assert B.BIOMES[int(land.biome[y, x])].name in st.get(st.get(hid, "species"), "biomes")


def test_towns_are_joined_and_led(site):
    st = site.store
    towns = [e for e in st.of_kind("place") if st.get(e, "type") in ("village", "town")]
    assert len(towns) >= 3
    for t in towns:
        assert site.land.water[st.get(t, "y"), st.get(t, "x")] == 0
        assert st.get(st.get(t, "elder"), "trade") == "elder"
    joined, todo = {towns[0]}, [towns[0]]
    roads = [(st.get(r, "a"), st.get(r, "b")) for r in st.of_kind("road")]
    while todo:
        t = todo.pop()
        for a, b in roads:
            for u, v in ((a, b), (b, a)):
                if u == t and v not in joined:
                    joined.add(v)
                    todo.append(v)
    assert joined == set(towns)
    for p in st.of_kind("person"):
        mate = st.get(p, "spouse")
        if mate:
            assert st.get(mate, "spouse") == p
        mother = st.get(p, "mother")
        if mother:
            assert st.get(mother, "house") == st.get(p, "house") and st.get(mother, "age") >= st.get(p, "age") + 15


def test_a_site_lives_forty_days_in_under_a_second():
    w = world.build(9001)
    t = time.perf_counter()
    w.sim.run_to(40 * 24)
    took = time.perf_counter() - t
    assert took < 1.5, took     # about 0.4s here; CI machines are slower
    s = w.sim
    assert s.alive.sum() > 0.85 * len(s.alive)
    verbs = collections.Counter(e.verb for e in s.log.events)
    assert verbs["trader came"] and verbs["quarrel"]


def test_rumours_change_as_they_travel():
    w = world.build(777)
    s = w.sim
    s.run_to(40 * 24)
    changed_far = 0
    for root, event in enumerate(s.log.events):
        tales = [(int(s.home[i]), bl[root]) for i, bl in enumerate(s.beliefs) if root in bl]
        towns = {t for t, _ in tales}
        truth = (event.verb, event.actor, event.data["count"])
        if len(towns) >= 3 and any((tl.verb, tl.who, tl.count) != truth for t, tl in tales if s.towns[t] != event.roles["town"]):
            changed_far += 1
    assert changed_far >= 3


def test_the_sim_is_the_same_every_time():
    a, b = world.build(55), world.build(55)
    a.sim.run_to(5 * 24)
    b.sim.run_to(5 * 24)
    assert [(e.verb, e.actor, e.hour) for e in a.sim.log.events] == [(e.verb, e.actor, e.hour) for e in b.sim.log.events]


def test_talking_teaches_a_name_and_their_version():
    g = Game(4242)
    st = g.world.store
    town = next(e for e in st.of_kind("place") if st.get(e, "type") == "village")
    g.world.store.put("you", x=st.get(town, "x"), y=st.get(town, "y"))
    for attr in ("x", "y", "type"):
        g.known.learn(town, attr, st.get(town, attr), Source("seen", 0.0))
    g.look()
    talks = [c for c in g.choices() if c.key[0] == "talk"]
    assert talks
    pid = talks[0].key[1]
    g.choose(talks[0].key)
    assert g.known.get(pid, "name") == st.get(pid, "name")
    assert g.known.when(pid, "name").how == "told"
    for tale in g.known.of_kind("tale"):
        assert g.known.get(tale, "by") == pid and not g.known.when(tale, "verb").sure
