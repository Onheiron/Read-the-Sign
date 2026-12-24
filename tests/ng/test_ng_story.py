"""Quests: a thousand made on many sites pass the validator; what the journal shows is only what you
were told; a quest is mended in the world's own terms."""

from __future__ import annotations

from newgame import world as worldgen
from newgame.game import Game
from newgame.play import quest as Q
from newgame.play.deeds import do
from newgame.story.quest import build, reach_from
from newgame.story.sweep import sweep
from newgame.story.troubles import find
from newgame.story.validate import problems


def test_a_thousand_quests_pass_the_validator():
    quests, distinct, bad, kinds, _ways = sweep(worldgen.build, range(1, 31))
    assert quests >= 1000
    assert distinct >= 500
    assert {k for k in bad if not k.startswith("no way could be cast")} == set(), bad
    assert set(kinds) == {"hunger", "fever", "beast", "theft", "feud", "relic", "wrong"}


def _quest(kind: str, seeds=range(1, 40)):
    for seed in seeds:
        g = Game(seed)
        for tr in find(g.world.sim):
            if tr.kind == kind:
                q = build(g.world, g.known, tr, "quest:0")
                if q is not None and not problems(g.world, g.known, q, reach_from(g.world)):
                    return g, q
    raise AssertionError(f"no {kind} quest on any site")


def _take_on(g: Game, q) -> None:
    do(g, "quest given", {"quest": q}, quest=q.id)
    from newgame.core.known import Source
    said = Source("told", g.world.hour, by=q.giver)
    for attr, value in (("kind", "quest"), ("trouble", q.kind), ("town", q.town), ("giver", q.giver),
                        ("status", "open"), ("given", g.world.hour)):
        g.known.learn(q.id, attr, value, said)
    Q.reveal(g, q.id, [s.id for s in q.steps.values() if s.needs == ((),)] + list(q.ways.values()), said)


def test_steps_tell_only_what_you_were_told():
    g, q = _quest("theft")
    _take_on(g, q)
    thief = q.trouble.roles["thief"]
    for sid in g.known.get(q.id, "steps"):
        roles = g.known.get(sid, "roles")
        assert thief not in roles.values(), (g.known.get(sid, "verb"), roles)
        assert "about" not in roles
    assert not g.known.get(thief, "name") or g.known.get(thief, "met")


def test_a_feud_is_mended_when_the_two_make_peace():
    g, q = _quest("feud")
    _take_on(g, q)
    st = g.world.store
    st.set("you", "x", st.get(q.town, "x"))
    st.set("you", "y", st.get(q.town, "y"))
    g.look()
    a, b = q.trouble.roles["a"], q.trouble.roles["b"]
    do(g, "persuaded", {"quest": q.id}, person=a, what="peace", to=q.town, a=a, b=b)
    beats = Q.update(g)
    assert q.status == "mended", [b.concept for b in beats]
    assert g.known.get(q.id, "status") == "mended"
    assert "mended" in " ".join(f"{b.concept}:{b.about.get('how')}" for b in beats)
