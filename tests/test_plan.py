"""M36 the map and the trip (plan.py), M37 requirements and preparation (prep.py)."""

import pytest

from read_the_sign import clock, features, plan, prep, saga
from read_the_sign.cycle import challenge
from read_the_sign.fauna import generate_species
from read_the_sign.scenes import PaceScene, WorldScene, start_scene
from read_the_sign.state import RunState
from read_the_sign.world import World


@pytest.fixture(autouse=True)
def flags(monkeypatch):
    monkeypatch.setenv("READ_THE_SIGN_FEATURES", "cycle,saga,plan,prep,spoils,signs,forward")
    features.configure(None)
    yield
    monkeypatch.delenv("READ_THE_SIGN_FEATURES")
    features.configure(None)
    clock.use_planet(None)


def _ws(build=17):
    state = RunState(build_seed=build, event_seed=4)
    scene = start_scene(state, lambda _t: None)
    scene = scene.actions()[0].run() or scene
    ws = scene.actions()[0].run()
    assert isinstance(ws, WorldScene) and ws.saga is not None
    return ws


def test_the_land_is_charted_and_places_are_marks_to_head_for():
    ws = _ws()
    assert plan.charted(ws.state)
    marked = [lm for lm in ws.world.landmarks.values() if plan.orbit_only(ws.state, lm.pos)]
    assert marked and all(ws.located(lm.pos) for lm in marked)
    labels = [a.plain for a in ws._go_moves()]
    assert any("the scan marked" in lb for lb in labels)


def test_a_way_is_told_before_you_set_out():
    ws = _ws()
    lm = min((lm for lm in ws.world.landmarks.values() if lm.kind in ("village", "town", "ruin") and lm.pos != ws.pos),
             key=lambda lm: abs(lm.pos[0] - ws.pos[0]) + abs(lm.pos[1] - ws.pos[1]))
    path = ws._plan(lm.pos)
    text = PaceScene(ws, path, "there").describe()
    assert "The way:" in text and "Food: about" in text and ("Dangers you know of" in text or "No danger" in text)


def test_no_trying_anyway_and_things_are_chosen_not_found():
    world = World(17)
    s = saga.generate(world, generate_species(world), 51)
    for n in s.nodes.values():
        assert not any(w.anyway for w in n.ways) or any(s.nodes[c].part for w in n.ways for c in w.needs)
    ws = _ws()
    mat = next((n for n in ws.saga.saga.nodes.values() if n.material), None)
    if mat is None:
        return
    props = {p: 9 for p, _n in mat.key[1:]}
    ws.state.inventory.append({"id": "material", "name": "test stuff", "props": props, "rarity": "common"})
    ws.saga.check_pack(ws)
    assert mat.id not in ws.state.saga_cleared  # carrying it is not using it
    up, i = mat.serves[0]
    node = ws.saga.saga.nodes[up]
    ws.state.saga_cleared += [c for c in node.ways[i].needs if c != mat.id]
    ok, b, why = ws.saga.ready(node, node.ways[i], ws)
    assert ok and "test stuff" in why and b >= prep.fit([ws.state.inventory[-1]], mat.key[1:])
    ws.saga.using = [ws.state.inventory[-1]]
    ws.saga.resolve(node.id, i, 3, ws)
    assert mat.id in ws.state.saga_cleared and not any(it.get("name") == "test stuff" for it in ws.state.inventory)


def test_a_failure_bars_the_way_until_you_bring_more():
    ws = _ws()
    goal = ws.saga.saga.nodes[ws.saga.saga.goal]
    k = next(i for i, w in enumerate(goal.ways) if w.stat)
    ws.saga.tried_bonus = 0
    out = ws.saga.resolve(goal.id, k, 1, ws)
    assert "barred" in out[-1] and not ws.saga.way_closed(goal, k) and not ws.saga.lost()
    ws.state.saga_cleared += [c for c in goal.ways[k].needs]
    ok, _b, why = ws.saga.ready(goal, goal.ways[k], ws)
    if not ok:
        assert "bring more" in why
    ws.state.knowledge += [f"prep:{goal.id}:study", f"prep:{goal.id}:ask"]
    assert ws.saga.ready(goal, goal.ways[k], ws)[0]  # prepared, you bring more than when it failed


def test_a_try_says_the_number_it_needs_and_you_can_prepare():
    ws = _ws()
    goal = ws.saga.saga.nodes[ws.saga.saga.goal]
    for w in goal.ways:
        ws.state.saga_cleared += list(w.needs)
    ws.state.pos = list(goal.pos) if goal.pos else ws.state.pos
    enc = challenge(ws, goal)
    labels = [o.label for o in enc.options]
    assert any(lb.startswith("Prepare:") for lb in labels) or not any(o.stat for o in enc.options)
    assert prep.need(3, 0) == 9 and prep.need(5, 10) == 1


def test_loot_comes_from_what_you_did():
    from read_the_sign import spoils
    from read_the_sign.cycle import Encounter, Option

    ws = _ws()
    before = len(ws.state.pending_finds)
    ws._arrival_loot()
    assert len(ws.state.pending_finds) == before  # no find for reaching a place
    ford = Encounter("A ford", "", [], kind="river")
    talk = Encounter("Someone", "", [], kind="people")
    go = Option("Go", "Agility", lambda d: None)
    assert not spoils.after_solve(ford, go, 4)  # getting through is all a ford gives
    assert spoils.after_solve(talk, go, 3) and not spoils.after_solve(talk, go, 2)
    assert spoils.count(2) == 2 and spoils.count(4) == 4 and spoils.far(9.0) == 0.0
    assert set(spoils.kinds("large_creature", {"food": 1, "tool": 1, "discovery": 1})) == {"food", "material"}


def test_signs_watched_roads_and_wants():
    from read_the_sign import folk, signs

    ws = _ws()
    roads = signs.watched(ws.world, ws.state.event_seed)
    if roads:
        tile = next(iter(roads))
        assert signs.robbers(ws, tile, 0.01) > signs.robbers(ws, (-9, -9), 0.01)
        c = roads[tile]
        assert not signs.known(ws.state, c) and signs.learn(ws.state, c) and signs.known(ws.state, c)
    elder = next((p for p in folk.everyone(ws.world) if p.role == "elder"), None)
    if elder is None:
        return
    assert signs.gift(ws.state, elder) is None  # you do not know what they value yet
    signs.learn_want(ws.state, elder)
    ws.state.inventory.append({"id": "material", "name": "gift", "props": {elder.want: 8}, "rarity": "common"})
    assert signs.gift(ws.state, elder)["name"] == "gift"


def test_a_lot_of_it_takes_three_of_a_kind():
    from read_the_sign import prep

    leaf = lambda: {"id": "material", "name": "leaves", "props": {"cold": 7}}
    inv = [leaf(), leaf(), {"id": "material", "name": "ice", "props": {"cold": 9}}]
    assert prep.choices(inv, (("cold", 6),), 3) == []  # a handful will not do
    inv.append(leaf())
    got = prep.choices(inv, (("cold", 6),), 3)
    assert len(got) == 1 and len(got[0]) == 3 and prep.names(got[0]) == "3 leaves"


def test_failing_forward_position_help_and_allies():
    from read_the_sign import forward
    from read_the_sign.cycle import slope

    ws = _ws()
    play = ws.saga
    node = next(n for n in play.saga.nodes.values() if n.ways and n.id != play.saga.goal)
    assert forward.position(ws, play, node, 0) in ("controlled", "risky", "desperate")
    ws.state.hp = 1
    assert forward.position(ws, play, node, 0) == "desperate"  # a bad failure would kill you as you stand
    ws.state.hp = ws.character.hp_max
    said = forward.complication(ws, play, node, 0)
    if said:  # someone saw it and offers to show you how; their town is now known
        k = next(k for k in ws.state.knowledge if k.startswith(f"helper:{node.id}:0:"))
        pid = k.split(":", 3)[3]
        p = next(p for p in __import__("read_the_sign.folk", fromlist=["x"]).everyone(ws.world) if p.id == pid)
        ws.state.pos = list(p.pos)
        got = forward.helpers(ws)
        assert got and got[0][2].id == pid
        forward.show(ws, node, 0, p)
        assert forward.bonus(ws, play, node, 0)[0] >= forward.HELP
    labels = [o.label for o in slope(ws, tuple(ws.state.pos)).options]
    assert any("no roll" in lb for lb in labels)
