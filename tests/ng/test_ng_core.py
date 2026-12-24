"""The new game's core: streams, the store, Known, rolls, the grammar and the rules."""

import random

import pytest

from newgame.core.known import BROAD, Known, Source
from newgame.core.rng import seed_of, stream
from newgame.core.rolls import EPIC, EPIC_FAIL, degree_of, need, odds
from newgame.core.store import Store
from newgame.data.words import WORDS
from newgame.narrate.grammar import expand
from newgame.narrate.rules import check


def test_streams_are_named_and_stable():
    assert seed_of("a", 1) == seed_of("a", 1) != seed_of("a", 2)
    assert stream(5, "x").random() == stream(5, "x").random()


def test_store_indexes_and_keeps_order():
    s = Store()
    a = s.new("place", type="lake")
    b = s.new("place", type="peak")
    s.set(a, "type", "peak")
    assert sorted(s.where("type", "peak")) == [a, b]
    assert s.where("type", "lake") == []
    assert Store.load(s.dump()).attrs(b) == s.attrs(b)


def test_known_keeps_sources_and_sure_facts():
    k = Known(4, 4)
    assert k.learn("town:0", "leader", "Aru", Source("seen", 3.0))
    assert not k.learn("town:0", "leader", "Bel", Source("told", 4.0, by="a trader", sure=False))
    assert k.get("town:0", "leader") == "Aru" and k.when("town:0", "leader").how == "seen"
    assert k.map.see(1, 1, BROAD, 2.0, height=10.0, biome=4, water=0, river=0)
    assert not k.map.see(1, 1, BROAD, 3.0, height=10.0, biome=4, water=0, river=0)


def test_rolls_read_as_degrees():
    assert degree_of(1, 20) < 3 and degree_of(20, -30) >= 3
    assert degree_of(5, -9) == EPIC_FAIL and degree_of(15, 12) == EPIC
    assert odds(5, 0, 5) == 0.95 and 0 < odds(2, 0, 15) < 0.95  # a 1 always fails
    assert need(3, 0, 10) == 4


def test_grammar_fills_symbols():
    rng = random.Random(1)
    assert expand("#x.a.cap# stands", {"x": ("owl",)}, rng) == "An owl stands"
    with pytest.raises(KeyError):
        expand("#nothing#", {}, rng)


def test_every_rule_is_sound():
    import newgame.data.lines  # noqa: F401

    assert check(WORDS) == []
