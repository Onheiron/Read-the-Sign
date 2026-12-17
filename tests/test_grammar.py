import random

import pytest

from read_the_sign import features, grammar, marks
from read_the_sign.perception import Fact
from read_the_sign.world import World


@pytest.fixture(autouse=True)
def earthlike(monkeypatch):
    """These tests read the plain (non-alien) word tables."""
    monkeypatch.setenv("READ_THE_SIGN_FEATURES", "-alien")
    features.configure(None)
    yield
    monkeypatch.delenv("READ_THE_SIGN_FEATURES")
    features.configure(None)


def facts():
    return [
        Fact("here", "here", "grassland"),
        Fact("relief:north", "relief", "mountain", "north", 4.0, 0.8, (0, 0)),
        Fact("relief:west", "relief", "mountain", "west", 5.0, 0.8, (0, 0)),
        Fact("water:south", "water", "ocean", "south", 9.0, 0.8, (0, 0)),
        Fact("land:east", "land", "grassland", "east", 2.0, 0.6, (0, 0)),
    ]


def test_join_dirs():
    text = grammar.join_dirs(["west", "north"])
    assert marks.plain(text) == "to the north and the west"
    plain, found = marks.spans(text)
    assert [(plain[a:b], kind, key) for a, b, kind, key in found] == [
        ("north", "direction", "north"), ("west", "direction", "west")]
    assert marks.plain(grammar.join_dirs(["north"])) == "to the north"
    assert grammar.join_dirs(["north", "east", "south", "west", "northeast"]) == "all around"


def test_same_thing_in_two_directions_is_one_clause():
    groups = grammar.group_facts(facts())
    mountains = [g for g in groups if g.subject == "mountain"]
    assert len(mountains) == 1
    assert sorted(mountains[0].dirs) == ["north", "west"]


def test_near_comes_before_far():
    text = grammar.describe(facts(), World(1), random.Random(0))
    assert text.index("more grassland") < text.index("mountains") < text.index("sea")


def test_same_roll_reads_the_same():
    w = World(1)
    assert grammar.describe(facts(), w, random.Random(4)) == grammar.describe(facts(), w, random.Random(4))


def test_verbs_agree():
    for seed in range(40):
        text = grammar.describe(facts(), World(1), random.Random(seed))
        for bad in ("grey mountains rises", "jagged mountains stands", "rolling hills rises", "a wall of mountains rise ", "flats spreads"):
            assert bad not in text
