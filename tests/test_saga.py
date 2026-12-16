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
def test_saga_is_21_levels_forward_only(build):
    world = World(build)
    s = saga.generate(world, generate_species(world), build * 3)
    levels = {n.level for n in s.nodes.values()}
    assert levels == set(range(21))
    assert s.nodes[s.goal].level == 20 and s.nodes[s.goal].tier == "critical"
    for n in s.nodes.values():
        assert all(s.nodes[c].level == n.level + 1 for c in n.children)
        if n.level < 20:
            assert n.children
        if n.level > 0:
            assert any(n.id in p.children for p in s.nodes.values())
    assert all(n.twist for n in s.nodes.values() if n.tier == "critical")


def test_saga_in_a_run():
    state = RunState(build_seed=17, event_seed=4)
    scene = start_scene(state, lambda _t: None)
    scene = scene.actions()[0].run() or scene
    ws = scene.actions()[0].run()
    assert isinstance(ws, WorldScene) and ws.saga is not None and ws.play is None
    assert ws.objectives()[0].startswith("Stage 1 of 7")
    first = ws.saga.open_next()[0]
    r = __import__("random").Random(1)
    for _ in range(40):
        if state.saga_at or ws.saga.closed(first):
            break
        way = next(i for i in range(len(first.ways)) if not ws.saga.way_closed(first, i))
        ws.saga.resolve(first.id, way, r.randint(0, 4), ws)
    assert state.saga_at == first.id or ws.saga.closed(first)
