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


def test_a_failure_says_what_happened_and_moves_the_problem():
    from read_the_sign import features

    state = RunState(build_seed=17, event_seed=4)
    scene = start_scene(state, lambda _t: None)
    scene = scene.actions()[0].run() or scene
    ws = scene.actions()[0].run()
    if not features.enabled("saga"):
        return
    wild = [n for n in ws.saga.saga.nodes.values() if n.key[0] not in ("trust", "have") and n.pos not in ws.world.landmarks and n.level < 20]
    node = wild[0]
    ws.state.pos = list(node.pos)
    before = node.pos
    out = ws.saga.resolve(node.id, 0, 1, ws)
    assert out[0].startswith("You try to") and "It fails" not in " ".join(out)
    assert node.pos != before and state.saga_moved and not ws.saga.way_closed(node, 0)  # a setback, not the end
    assert "You could try again at" in out[-1]
    out = ws.saga.resolve(node.id, 0, 0, ws)
    assert ws.saga.way_closed(node, 0) and any(line.startswith("You will not try that again") for line in out)


def test_anything_that_fits_solves_a_material_step():
    state = RunState(build_seed=1157, event_seed=1012)
    scene = start_scene(state, lambda _t: None)
    scene = scene.actions()[0].run() or scene
    ws = scene.actions()[0].run()
    node = next(n for n in ws.saga.open_next() if n.key[0] == "have")
    assert node.pos is None and node.text.startswith("Find something")
    props = {p: n + 1 for p, n in node.key[1:]}
    ws.state.inventory.append({"id": "material", "name": "odd stuff", "props": props, "uses": 1})
    lines = ws.saga.check_pack(ws)
    assert node.id in ws.state.saga_cleared and any("odd stuff" in line and "done" in line for line in lines)
