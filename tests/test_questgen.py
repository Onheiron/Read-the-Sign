import math

from read_the_sign import fluids, questgen
from read_the_sign.fauna import generate_species
from read_the_sign.quest import reachable
from read_the_sign.world import World


def build(seed: int, event: int):
    w = World(seed)
    return w, questgen.generate(w, generate_species(w), event)


def _by_boat(w, start):
    """Where you can get to on foot or, M29, over the liquid in a hull."""
    seen, todo = {start}, [start]
    while todo:
        cur = todo.pop()
        for n in w.neighbours(*cur):
            if n not in seen and (w.walkable(*n) or fluids.wet(w, n)):
                seen.add(n)
                todo.append(n)
    return seen


def test_quests_are_real_graphs_on_many_planets():
    for seed in range(25):
        w, q = build(seed, seed * 31 + 7)
        reach = reachable(w, w.start) | _by_boat(w, w.start)
        assert len(q.whats) >= 5, seed
        assert math.isfinite(q.cost()) and q.cost() >= 2, seed
        for what in q.whats.values():
            assert what.hows, (seed, what.text)  # every WHAT can be tried at least one way
        for how in q.hows.values():
            if how.act.pos is not None:
                assert tuple(how.act.pos) in reach, (seed, how.text)
            for b in how.buts:
                assert b.circular or b.what in q.whats


def test_same_seeds_same_quest_new_seeds_new_quest():
    _w, a = build(4, 10)
    _w, b = build(4, 10)
    assert questgen.render(a) == questgen.render(b)
    texts = {questgen.render(build(4, e)[1])[1] for e in range(8)}
    assert len(texts) > 1


def test_shared_whats_are_one_node():
    for seed in range(10):
        _w, q = build(seed, 3)
        keys = [w.key for w in q.whats.values()]
        assert len(keys) == len(set(keys))


def test_checks_can_lose_the_run():
    results = set()
    for seed in range(12):
        _w, q = build(seed, 5)
        for trial in range(6):
            won, _log = questgen.simulate(q, {s: 3 for s in questgen.APPROACH.values()}, trial)
            results.add(won)
    assert results == {True, False}
