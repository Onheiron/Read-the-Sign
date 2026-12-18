"""M12: why things are wrong (causes.py) and who knows it (folk.py)."""

import pytest

from read_the_sign import causes, clock, cycle, features, folk, marks, questgen
from read_the_sign.fauna import generate_species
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
    clock.use_planet(None)


def land(build: int, event: int) -> WorldScene:
    state = RunState(build_seed=build, event_seed=event)
    scene = start_scene(state, lambda _t: None)
    scene = scene.actions()[0].run() or scene
    ws = scene.actions()[0].run()
    assert isinstance(ws, WorldScene) and ws.cycle
    return ws


def with_chain():
    for build, event in ((3, 9), (17, 4), (41, 7), (58, 9), (57, 12), (11, 5), (23, 8), (77, 3)):
        ws = land(build, event)
        if ws.saga.links() and any(lk.knower for lk in ws.saga.links()):
            return ws
    pytest.skip("no chain on these seeds")


def test_every_settlement_has_its_folk_and_they_stay_the_same():
    world = World(17)
    towns = [lm for lm in world.landmarks.values() if lm.kind in ("village", "town")]
    assert towns
    for lm in towns:
        here = folk.at(world, lm.pos)
        assert here and here[0].role == "elder"
        assert len({p.name for p in here}) == len(here)
        assert [p.name for p in here] == [p.name for p in folk.town_folk(World(17), lm)]
        for p in here:
            assert p.role in folk.ROLES and p.temper in folk.TEMPERS and marks.plain(p.label()).startswith(str(p.name))


@pytest.mark.parametrize("build", [3, 17, 41, 58])
def test_causes_are_made_of_the_world_and_can_be_found_out(build):
    world = World(build)
    q = questgen.generate(world, generate_species(world), build * 5)
    reach = set(questgen.Facts(world, generate_species(world)).reach)
    for i, lk in enumerate(q.problem.chain):
        assert lk.question.endswith("?") and lk.text and lk.short
        assert lk.pos is None or lk.pos in reach
        assert lk.knower is None or lk.knower.pos in reach
        cause = next(w for w in q.whats.values() if w.key == ("cause", i))
        assert cause.why == lk.text and cause.hows
        roots = [h for h in q.hows.values() if h.root == i + 1]
        assert len(roots) == (lk.fix is not None)
        for h in roots:  # a way at the root needs the cause known first
            assert h.id in q.whats[q.root].hows and any(b.what == cause.id for b in h.buts)


def test_a_way_at_the_root_is_hidden_until_you_know_why():
    ws = with_chain()
    play = ws.saga
    goal = play.saga.nodes[play.saga.goal]
    roots = [i for i, w in enumerate(goal.ways) if w.root]
    if not roots:
        pytest.skip("this chain has no way at the root")
    i = roots[0]
    assert play.hidden(goal, goal.ways[i]) and play.way_label(goal, i) != goal.ways[i].text
    node = play.cause_node(goal.ways[i].root - 1)
    out = play.resolve(node.id, 0, 3, ws)
    assert out[0].startswith("Now you know why") and any("at the root" in line for line in out)
    assert not play.hidden(goal, goal.ways[i]) and play.way_label(goal, i) == goal.ways[i].text
    assert any(n.startswith("Why:") for n in ws.state.quest_notes)
    ok, _bonus, why = play.ready(goal, goal.ways[0], ws)  # knowing why makes the other ways easier
    assert not ok or "you know why" in why


def test_the_one_who_knows_tells_you_when_you_ask():
    ws = with_chain()
    play = ws.saga
    lk = next(lk for lk in play.links() if lk.knower)
    i = play.links().index(lk)
    ws.state.pos = list(lk.knower.pos)
    assert lk.knower in cycle._folk_here(ws)
    said: list[str] = []
    ws.write = said.append
    cycle._talk_to(ws, lk.knower)(3)
    assert play.done(play.cause_node(i)) and any("Now you know why" in s for s in said)
    assert f"folk:{lk.knower.id}" in ws.state.codex


def test_others_believe_something_and_point_to_who_knows():
    ws = with_chain()
    play = ws.saga
    lk = next(lk for lk in play.links() if lk.knower)
    other = next(p for p in folk.everyone(ws.world) if all(x.knower is None or x.knower.id != p.id for x in play.links()))
    import random

    said = causes.belief(ws.world, other, play.saga.problem, play.links(), random.Random(1))
    assert said.startswith('"') and str(lk.knower.name) in marks.plain(said)


def test_mending_at_the_root_is_remembered():
    ws = with_chain()
    play = ws.saga
    goal = play.saga.nodes[play.saga.goal]
    roots = [i for i, w in enumerate(goal.ways) if w.root]
    if not roots:
        pytest.skip("this chain has no way at the root")
    i = roots[0]
    play.learn(play.cause_node(goal.ways[i].root - 1), ws)
    said: list[str] = []
    ws.write = said.append
    play.resolve(goal.id, i, 3, ws)
    ws._saga_check()
    assert ws.state.saga_root == goal.ways[i].root and ws.state.ending == "mended"
    assert any("root of it" in s for s in said) and "root" in ws.state.settled["news"]
