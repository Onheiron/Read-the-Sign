"""M28 the strange (strange.py)."""

import random

from read_the_sign import causes, changes, cycle, deeds, inquiry, items, questgen, saga, strange, titles
from read_the_sign.state import RunState


def test_every_kind_is_known_everywhere():
    for kind, (tag, *_rest) in strange.STORIES.items():
        assert kind in questgen.STORIES and kind in cycle.NODE_KIND and kind in causes.FAMILY and tag in titles.TAGS
    assert set(strange.ESCALATE) <= set(deeds.ESCALATE) and set(strange.GROWS) <= set(changes.GROWS)
    for lines in strange.GROWS.values():
        for line in lines:
            line.format(place="X", P="Y", thing="it")
    assert "masterwork" in items.BY_ID


def test_every_logic_has_a_right_answer_and_two_wrong():
    for kind, lines in strange.LOGIC.items():
        assert len(lines) >= 3 and kind in strange.WHAT and kind in strange.STUDY
        for said, rule, right, *wrong in lines:
            assert len(wrong) == 2 and right not in wrong and said and rule


class _Play:
    def __init__(self, ch):
        self.state = RunState(build_seed=1, event_seed=1)
        self.saga = type("S", (), {"problem": type("P", (), {"twist": {"choice": ch}, "key": ("speak", "X")})(), "nodes": {}})()

    def _opened(self, node, scene):
        return []


def test_a_talk_is_answered_line_by_line_and_a_wrong_answer_ends_it():
    ch = strange.talk_choice(random.Random(3), "crystal", (1, 1), "the singing crystal")
    assert len(ch["lines"]) == 3 and len(ch["clues"]) == 3
    play = _Play(ch)
    assert "nothing you found yet" in strange.board(play)[0]
    play.state.twist["clues"] = [0]
    right = next(o["label"] for o in ch["lines"][0]["options"] if o["key"] == "right")
    assert f"{right[0].lower() + right[1:]}: the clues point to it" in strange.board(play)[0]
    node = saga.Node(1, ("say", 0), "Answer it", "", None, 1, ways=[saga.Way(o["label"], "") for o in ch["lines"][0]["options"]])
    i = next(k for k, o in enumerate(ch["lines"][0]["options"]) if o["key"] == "right")
    assert inquiry.option(play, node, i)["key"] == "right"
    strange.say(play, node, i, None)
    assert 1 in play.state.saga_cleared and play.state.twist["said"] == [0] and not inquiry.decided(play)
    node2 = saga.Node(2, ("say", 1), "Answer it", "", None, 1, ways=[saga.Way(o["label"], "") for o in ch["lines"][1]["options"]])
    j = next(k for k, o in enumerate(ch["lines"][1]["options"]) if o["key"] != "right")
    strange.say(play, node2, j, None)
    assert inquiry.decided(play) and "2:0" in play.state.saga_closed_ways and inquiry.lost_line(play)


def test_what_a_landing_leaves_grows_into_the_next():
    pr = questgen.Problem(("revive", "k1"), "Bring the long-horn back to life", "", 1.0, [])
    assert strange.keep(pr) == {"kind": "revived", "name": "the long-horn"}
    assert strange.keep(questgen.Problem(("mutation", "T"), "", "", 1.0, [])) == {"kind": "changed"}
    assert strange.keep(questgen.Problem(("well", "T"), "", "", 1.0, [])) is None
