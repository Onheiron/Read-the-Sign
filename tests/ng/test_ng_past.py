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


def test_each_side_tells_it_its_own_way(sites):
    from newgame.story import tellings
    seen = collections.Counter()
    for w in sites.values():
        st = w.store
        wars = [d for d in st.of_kind("past") if st.get(d, "verb") in ("burned", "took") and not st.get(st.get(d, "a"), "gone")]
        for d in wars:
            doers = [p for p in st.of_kind("person") if tellings.side(w, p, d) == "doer" and tellings.knows(w, p, d)]
            wronged = [p for p in st.of_kind("person") if tellings.side(w, p, d) == "done to" and tellings.knows(w, p, d)]
            if not (doers and wronged):
                continue
            a, b = tellings.telling(w, doers[0], d), tellings.telling(w, wronged[0], d)
            assert a["side"] == "doer" and b["side"] == "done to"
            assert a["dead"] <= int(st.get(d, "dead") or 0) <= b["dead"] or not st.get(d, "dead")
            if st.get(d, "cause") in tellings.D.REASONS:
                assert a["why"] != b["why"]
            seen["both"] += 1
    assert seen["both"] >= 2


def test_old_ones_tell_the_past_into_known():
    g = Game(777)
    st = g.world.store
    town = next(e for e in st.of_kind("place") if st.get(e, "type") in ("village", "town"))
    g.apply(Event("moved", 0, "you", data={"x": st.get(town, "x") + 1, "y": st.get(town, "y")}))
    g.look()
    g.choose(("walk", "to", town))
    told = 0
    for _ in range(8):
        c = next((c for c in g.choices() if c.key[0] == "old days"), None)
        if c is None:
            g.choose(("linger",))
            continue
        g.choose(c.key)
        told += 1
    tells = g.known.of_kind("telling")
    assert told and tells
    for t in tells:
        deed = g.known.get(t, "deed")
        assert st.get(deed, "kind") == "past"
        assert g.known.when(t, "verb").how == "told" and not g.known.when(t, "verb").sure
    assert g.known.get(f"tongue:{st.get(town, 'people')}", "heard") >= 1


def test_past_quests_are_valid_and_can_be_won():
    from newgame.story.quest import build, reach_from
    from newgame.story.troubles import find
    from newgame.story.validate import problems
    kinds = collections.Counter()
    for seed in (5, 302, 4817, 9040, 15121, 31337, 4242):
        g = Game(seed)
        for tr in find(g.world.sim):
            if tr.kind in ("relic", "wrong"):
                q = build(g.world, g.known, tr, "quest:t")
                st, reach = g.world.store, reach_from(g.world)
                if q is None:
                    assert not reach[st.get(tr.town, "y"), st.get(tr.town, "x")] < 1e9, (seed, tr)
                    continue
                assert problems(g.world, g.known, q, reach_from(g.world)) == [], (seed, tr)
                kinds[tr.kind] += 1
    assert kinds["wrong"] >= 2


def test_the_same_seed_makes_the_same_world_in_any_process():
    """No set or dict order leaks into what is made: two processes with other hash seeds agree."""
    import os
    import subprocess
    import sys
    code = ("from newgame.game import Game; import hashlib; g = Game(9040); st = g.world.store; "
            "print(hashlib.md5(repr([(e, sorted((k, str(v)) for k, v in st.attrs(e).items())) "
            "for e in sorted(st.of_kind('past') + st.of_kind('person') + st.of_kind('relic'))]).encode()).hexdigest())")
    out = set()
    for h in ("1", "2"):
        env = {**os.environ, "PYTHONHASHSEED": h, "PYTHONPATH": "src"}
        out.add(subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True, check=True).stdout)
    assert len(out) == 1


def _past_quest(kind: str):
    from newgame.story.quest import build, reach_from
    from newgame.story.troubles import find
    from newgame.story.validate import problems
    for seed in (5, 302, 4817, 9040, 15121, 31337, 4242, 777, 2024, 8080):
        g = Game(seed)
        for tr in find(g.world.sim):
            if tr.kind == kind:
                q = build(g.world, g.known, tr, "quest:0")
                if q is not None and not problems(g.world, g.known, q, reach_from(g.world)):
                    return g, q
    pytest.skip(f"no {kind} quest on these sites")


def _given(g, q):
    from newgame.core.known import Source
    from newgame.play import steps as Q
    from newgame.play.deeds import do
    do(g, "quest given", {"quest": q}, quest=q.id)
    said = Source("told", g.world.hour, by=q.giver)
    for attr, value in (("kind", "quest"), ("trouble", q.kind), ("town", q.town), ("giver", q.giver),
                        ("status", "open"), ("given", g.world.hour), *((r, e) for r, e in q.trouble.roles.items())):
        g.known.learn(q.id, attr, value, said)
    Q.reveal(g, q.id, list(q.ways.values()), said)


def test_an_old_wrong_is_heard_from_both_sides_and_mended():
    from newgame.play import steps as Q
    from newgame.play.deeds import do
    from newgame.story import lore, tellings
    from newgame.story.progress import step_done
    g, q = _past_quest("wrong")
    _given(g, q)
    deed = q.trouble.roles["deed"]
    for s in q.steps.values():
        if s.verb == "ask" and s.roles["fact"] == "telling":
            value = lore.answer(g.world, q, s.roles["person"], s.roles["fact"])
            assert value == deed, s.roles
            lore.teach(g.world, g.known, q, s.roles["person"], "telling", value)
            assert step_done(g.world, g.known, q, s)
    assert tellings.both_sides(g.known, deed)
    elder = q.trouble.roles["doer_elder"]
    st = g.world.store
    st.set("you", "x", st.get(q.town, "x"))
    st.set("you", "y", st.get(q.town, "y"))
    g.look()
    do(g, "persuaded", {"quest": q.id}, person=elder, what="amends", to=q.town, deed=deed)
    Q.update(g)
    assert q.status == "mended"
    assert st.get(st.get(deed, "b"), f"feels:{st.get(deed, 'a')}") > -0.6


def test_a_relic_is_found_and_brought_home():
    from newgame.play import steps as Q
    from newgame.play.deeds import do
    from newgame.story import lore
    from newgame.story.kinds.relic import relic_place
    g, q = _past_quest("relic")
    _given(g, q)
    relic = q.trouble.roles["relic"]
    where = relic_place(g.world, relic)
    asks = [s for s in q.steps.values() if s.verb == "ask" and s.roles["fact"] == "whereabouts"]
    assert asks
    for s in asks:
        assert lore.answer(g.world, q, s.roles["person"], "whereabouts") == where
    from newgame.play.kinds.relic import hand_over
    hand_over(g, relic, where)
    assert relic_place(g.world, relic) == "you"
    st = g.world.store
    st.set("you", "x", st.get(q.town, "x"))
    st.set("you", "y", st.get(q.town, "y"))
    g.look()
    do(g, "gave", {"quest": q.id, "count": 1}, item=relic, to=q.giver, town=q.town)
    Q.update(g)
    assert relic_place(g.world, relic) == q.town
    assert q.status == "mended"
