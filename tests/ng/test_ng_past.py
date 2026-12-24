"""S4: peoples and the past (history rationalised over real sites, ruins, relics, stones)."""

from __future__ import annotations

import collections

import pytest

from newgame import world as worldgen
from newgame.core.events import Event
from newgame.game import Game
from newgame.gen import history

SEEDS = (11, 302, 4817, 9040, 15121, 27778)


@pytest.fixture(scope="module")
def sites():
    return {s: worldgen.build(s) for s in SEEDS}


def test_peoples_speak_their_own_tongues(sites):
    for w in sites.values():
        st = w.store
        living = [p for p in st.of_kind("people") if not st.get(p, "gone")]
        assert 1 <= len(living) <= 4
        assert len({st.get(p, "tongue") for p in st.of_kind("people")}) == len(st.of_kind("people"))
        for p in living:
            for attr in ("name", "build", "skin", "feature", "craft", "homes", "dress", "level", "first"):
                assert st.get(p, attr) not in (None, ""), (p, attr)
        names = [st.get(e, "name") for e in st.of_kind("person")]
        assert len(names) == len(set(names)), "a name given twice on one site"


def test_towns_and_houses_belong_to_peoples(sites):
    for w in sites.values():
        st = w.store
        towns = [e for e in st.of_kind("place") if st.get(e, "type") in ("village", "town")]
        assert history.MIN_TOWNS <= len(towns) <= history.MAX_TOWNS
        for t in towns:
            assert st.get(st.get(t, "people"), "kind") == "people"
            for h in st.get(t, "houses"):
                folk = {st.get(p, "people") for p in st.get(h, "members")}
                assert folk == {st.get(h, "people")}, "a house of two peoples at the start"
        assert set(w.sim.folk.tolist()) <= set(range(len(w.sim.peoples)))


def test_the_past_is_real(sites):
    """Every deed names real peoples and places; every relic lies somewhere real; ruins hold things."""
    verbs = collections.Counter()
    for w in sites.values():
        st = w.store
        for d in st.of_kind("past"):
            verbs[st.get(d, "verb")] += 1
            assert st.get(st.get(d, "a"), "kind") == "people"
            if st.get(d, "b"):
                assert st.get(st.get(d, "b"), "kind") == "people"
            at = st.get(d, "at")
            assert not at or st.get(at, "kind") == "place"
            assert 0 <= st.get(d, "ago") <= st.get("history", "years")
            if st.get(d, "verb") in ("burned", "took", "repulsed"):
                assert st.get(d, "cause") and st.get(d, "leader")
        for r in st.of_kind("relic"):
            assert st.get(st.get(r, "at"), "type") in ("village", "town", "ruin")
            if st.get(r, "lost"):
                assert any(st.get(f, "of") == r for f in st.of_kind("find")), "a lost relic no one can find"
        for e in st.of_kind("place"):
            if st.get(e, "type") == "ruin":
                assert any(st.get(f, "at") == e for f in st.of_kind("find"))
                assert st.get(e, "fate") in ("burned", "left", "old")
    for v in ("came", "founded", "made"):
        assert verbs[v], v
    assert verbs["burned"] + verbs["took"] + verbs["repulsed"], "no war in six sites"


def test_history_is_the_same_from_the_same_seed():
    a, b = worldgen.build(4817).store, worldgen.build(4817).store
    assert [a.attrs(d) for d in a.of_kind("past")] == [b.attrs(d) for d in b.of_kind("past")]


def test_ruins_are_searched_and_what_you_find_is_kept():
    g = Game(15121)
    st = g.world.store
    rid = next(e for e in st.of_kind("place") if st.get(e, "type") == "ruin")
    g.apply(Event("moved", 0, "you", data={"x": st.get(rid, "x"), "y": st.get(rid, "y")}))
    g.look()
    found = 0
    for _ in range(8):
        choice = next((c for c in g.choices() if c.key == ("search", rid)), None)
        if choice is None:
            break
        g.choose(choice.key)
        found = sum(1 for i in st.where("holder", "you") if st.get(i, "found_at") or g.known.get(i, "found_at"))
    total = sum(1 for f in st.of_kind("find") if st.get(f, "at") == rid)
    assert found == total
    assert all(g.known.get(i, "name") for i in st.where("holder", "you"))


def test_an_empty_land_has_no_peoples():
    w = worldgen.build(27777)
    st = w.store
    assert not [e for e in st.of_kind("place") if st.get(e, "type") in ("village", "town")]
    assert not [p for p in st.of_kind("people") if not st.get(p, "gone")]
