import pytest

from read_the_sign import clock, features, saga
from read_the_sign.fauna import generate_species
from read_the_sign.scenes import WorldScene, start_scene
from read_the_sign.state import RunState
from read_the_sign.world import World


@pytest.fixture(autouse=True)
def flags(monkeypatch):
    monkeypatch.setenv("READ_THE_SIGN_FEATURES", "cycle,saga")
    features.configure(None)
    yield
    monkeypatch.delenv("READ_THE_SIGN_FEATURES")
    features.configure(None)
    clock.use_planet(None)


@pytest.mark.parametrize("build", [3, 17, 58])
def test_the_quest_is_the_tree_of_what_the_goal_needs(build):
    world = World(build)
    s = saga.generate(world, generate_species(world), build * 3)
    goal = s.nodes[s.goal]
    assert goal.depth == 0 and goal.ways and goal.ways[-1].anyway
    for n in s.nodes.values():
        assert n.depth <= saga.DEPTH + 1 and len([w for w in n.ways if not w.anyway and not w.root]) <= saga.WAYS
        if n.id != s.goal and n.key[0] != "cause":  # a cause is there to tell you why
            assert n.serves and n.purpose.startswith("to ")  # every step is there for a way that needs it
        if n.material:
            assert not n.ways and n.pos is None
        for w in n.ways:
            assert all(c in s.nodes for c in w.needs) and saga.difficulty(w.dc) in ("easy", "fair", "hard", "very hard")
    texts = [n.text for n in s.nodes.values() if n.material]
    assert len(texts) == len(set(texts))  # one step for one kind of thing


def _ws():
    state = RunState(build_seed=17, event_seed=4)
    scene = start_scene(state, lambda _t: None)
    scene = scene.actions()[0].run() or scene
    ws = scene.actions()[0].run()
    assert isinstance(ws, WorldScene) and ws.saga is not None and ws.play is None
    return ws


def test_a_failure_closes_the_way_and_says_what_is_left():
    ws = _ws()
    goal = ws.saga.saga.nodes[ws.saga.saga.goal]
    assert ws.saga.critical(goal, 0) is False or len(goal.ways) == 1
    out = ws.saga.resolve(goal.id, 0, 1, ws)
    assert out[0].startswith("You try to") and ws.saga.way_closed(goal, 0)
    assert "other way" in out[-1] or "last way" in out[-1]
    for i in range(1, len(goal.ways)):  # close every way: the last one is critical, and then the quest is lost
        if not ws.saga.way_closed(goal, i):
            if all(ws.saga.way_closed(goal, j) for j in range(len(goal.ways)) if j != i):
                assert ws.saga.critical(goal, i)
            ws.saga.resolve(goal.id, i, 1, ws)
    assert ws.saga.lost() and not ws.saga.won()


def test_anything_that_fits_solves_a_material_step():
    for build, event in ((1157, 1012), (17, 4), (58, 9), (3, 21)):
        state = RunState(build_seed=build, event_seed=event)
        scene = start_scene(state, lambda _t: None)
        scene = scene.actions()[0].run() or scene
        ws = scene.actions()[0].run()
        node = next((n for n in ws.saga.open_next() if n.material), None)
        if node is not None:
            break
    assert node is not None and node.pos is None and node.text.startswith("Find something")
    props = {p: n + 1 for p, n in node.key[1:]}
    ws.state.inventory.append({"id": "material", "name": "odd stuff", "props": props, "uses": 1})
    lines = ws.saga.check_pack(ws)
    assert node.id in ws.state.saga_cleared and any("odd stuff" in line and line.startswith("Done") for line in lines)
