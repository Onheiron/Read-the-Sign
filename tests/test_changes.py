"""M16: a world that changes (changes.py: the site keeps it; the trouble grows) and the depths under the ruins (depths.py)."""

import math

import pytest

from read_the_sign import changes, clock, cycle, depths, features, folk, items, questgen
from read_the_sign.fauna import generate_species
from read_the_sign.profile import PlanetRecord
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


def land(build=17, event=4, **kw) -> WorldScene:
    state = RunState(build_seed=build, event_seed=event, **kw)
    scene = start_scene(state, lambda _t: None)
    scene = scene.actions()[0].run() or scene
    ws = scene.actions()[0].run()
    assert isinstance(ws, WorldScene)
    return ws


def towns(world):
    return sorted((lm for lm in world.landmarks.values() if lm.kind in ("village", "town")), key=lambda lm: lm.pos)


def test_a_town_left_to_hunger_falls_to_ruin_and_its_people_move():
    world = World(17)
    t = towns(world)[0]
    p = t.peoples[0] if t.peoples else t.culture
    rec = PlanetRecord(17, str(world.name))
    st = RunState(build_seed=17, event_seed=1, ending="failed", settled={"key": f"famine|{t.name!s}", "people": p})
    news = changes.record(rec, st, world)
    assert rec.changes[0]["kind"] == "emptied" and "stands empty" in news[0]
    after = changes.apply(World(17), rec.changes)
    lm = after.landmarks[t.pos]
    assert lm.kind == "ruin" and not lm.ancient and "left empty" in lm.story
    assert all(person.pos != t.pos for person in folk.everyone(after))  # nobody lives there now
    assert any(p in (o.peoples or ()) for o in towns(after) if o.pos != t.pos)  # they went somewhere
    f = questgen.Facts(after, generate_species(after))
    assert t.pos not in [x.pos for x in f.towns] and t.pos in [s.pos for s in f.fallen]
    changes.record(rec, st, world)
    assert len(rec.changes) == 1  # kept once


def test_a_rebuilt_ruin_and_a_war():
    world = World(17)
    fallen = next((s for s in world.settlements if s.fallen is not None), None)
    if fallen is not None:
        after = changes.apply(World(17), [{"kind": "rebuilt", "pos": list(fallen.pos)}])
        assert after.landmarks[fallen.pos].kind == "village"
    a, b = 0, 1
    rec = PlanetRecord(17, str(world.name))
    st = RunState(build_seed=17, event_seed=1, ending="failed", settled={"key": f"feud|{a}|{b}", "people": [a, b]})
    changes.record(rec, st, world)
    if rec.changes:
        ch = rec.changes[0]
        assert ch["kind"] == "burned" and ch["by"] in (a, b)
        after = changes.apply(World(17), rec.changes)
        assert after.landmarks[tuple(ch["pos"])].kind == "ruin" and "war" in after.landmarks[tuple(ch["pos"])].story


def test_marsh_drained_or_mired():
    world = World(17)
    t = towns(world)[0]
    x, y = t.pos
    near = [(i, j) for j in range(y - 2, y + 3) for i in range(x - 2, x + 3) if world.inside(i, j) and (i, j) != t.pos]
    world.biome[near[0][1]][near[0][0]] = "swamp"
    changes.apply(world, [{"kind": "drained", "pos": [x, y]}])
    assert world.biome[near[0][1]][near[0][0]] == "grassland"
    world.biome[near[1][1]][near[1][0]] = "grassland"
    changes.apply(world, [{"kind": "mired", "pos": [x, y]}])
    assert world.biome[near[1][1]][near[1][0]] == "swamp"


def test_beasts_cleared_or_breeding():
    world = World(17)
    species = generate_species(world)
    herds = cycle.place_fauna(world, species)
    h = herds[0]
    pos = list(h.home)
    world.changes = [{"kind": "cleared", "pos": pos, "species": h.species}]
    assert not any(x.species == h.species and math.dist(x.home, h.home) <= 8 for x in cycle.place_fauna(world, species))
    world.changes = [{"kind": "grown", "pos": pos, "species": h.species}]
    assert sum(x.species == h.species for x in cycle.place_fauna(world, species)) == sum(x.species == h.species for x in herds) + 1


def test_a_run_lands_on_the_changed_land_and_keeps_it():
    world = World(17)
    t = towns(world)[-1]
    ws = land(site_changes=[{"kind": "emptied", "pos": list(t.pos)}])
    assert ws.world.landmarks[t.pos].kind == "ruin"
    data = ws.state.to_dict()
    back = RunState.from_dict(data)
    assert back.site_changes == ws.state.site_changes and back.depths == {}


def test_the_trouble_grows_while_you_walk():
    ws = land()
    play = ws.saga
    assert play is not None
    goal = play.saga.nodes[play.saga.goal]
    way = goal.ways[0]
    assert play.dc(goal, way) == way.dc
    ws.state.turn = 24 * changes.DAYS * 2 + 3
    ws.state.twist["start"] = ws.state.turn  # a quest with a deadline would be lost by now (twists.py)
    assert changes.pressure(ws.state) == 2 and play.dc(goal, way) == way.dc + 2
    said = changes.grows(play, ws.state)
    assert len(said) == 2 and all(s.startswith("Word on the road") for s in said)
    assert changes.grows(play, ws.state) == []  # told once per stage
    ws.state.turn = 24 * changes.DAYS * 10
    assert changes.pressure(ws.state) == changes.STAGES


def test_ruins_go_down():
    world = World(17)
    ancient = next(lm for lm in world.landmarks.values() if lm.kind == "ruin" and lm.ancient)
    rooms = depths.plan(world, ancient)
    assert 4 <= len(rooms) <= 7 and rooms[0] == "stair" and rooms[-1] == "vault"
    assert depths.plan(world, ancient) == rooms
    flooded = depths.plan(world, ancient, "flooded")
    assert flooded.count("flooded") >= rooms.count("flooded")
    fallen = next((lm for lm in world.landmarks.values() if lm.kind == "ruin" and not lm.ancient), None)
    if fallen is not None:
        cellar = depths.plan(world, fallen)
        assert 2 <= len(cellar) <= 3 and cellar[-1] == "store"


def test_down_one_room_at_a_time_and_the_vault():
    ws = land()
    st = ws.state
    st.inventory.clear()
    lm = next(m for m in ws.world.landmarks.values() if m.kind == "ruin" and m.ancient)
    enc = depths.entry(ws, lm)
    assert "in the dark" in enc.options[0].label and enc.options[-1].idle
    rooms = depths.plan(ws.world, lm, depths._trouble_here(ws, lm))
    first = depths.room(ws, lm, rooms, 0)
    labels = [o.label for o in first.options]
    assert any(lb.startswith("Climb down") for lb in labels) and any(lb.startswith("Search") for lb in labels)
    rope = items.make("rope", "common")
    st.inventory.append(rope)
    assert "with your rope" in depths.room(ws, lm, rooms, 0).options[0].label
    nxt = first.options[0].resolve(4)  # a clean climb: the next room
    assert nxt is not None and st.depths[depths.key(lm)] == 1
    vault = depths.room(ws, lm, rooms, len(rooms) - 1)
    read = next(o for o in vault.options if o.label.startswith("Read"))
    read.resolve(3)
    assert "ancient-word" in st.knowledge
    again = depths.entry(ws, lm)
    assert any("straight back down" in o.label for o in again.options)


def test_lost_below_always_gets_out():
    ws = land()
    lm = next(m for m in ws.world.landmarks.values() if m.kind == "ruin" and m.ancient)
    rooms = depths.plan(ws.world, lm)
    enc = depths.lost(ws, lm, rooms, 1, tried=(0, 1, 2))
    assert len(enc.options) == 1 and enc.options[0].stat is None
    turn = ws.state.turn
    assert enc.options[0].resolve(0) is None and ws.state.turn == turn + 12


def test_place_offers_the_way_down():
    ws = land()
    lm = next(m for m in ws.world.landmarks.values() if m.kind == "ruin")
    ws.state.pos = list(lm.pos)
    enc = cycle.place_encounter(ws)
    assert enc is not None and any(o.label.startswith("Go down under") for o in enc.options)


def test_the_map_shows_the_way_down_while_you_are_below():
    from read_the_sign.hud_map import MapView
    from read_the_sign.ui.frame import Frame

    ws = land()
    lm = next(m for m in ws.world.landmarks.values() if m.kind == "ruin" and m.ancient)
    rooms = depths.plan(ws.world, lm, depths._trouble_here(ws, lm))
    depths.room(ws, lm, rooms, 1)
    assert ws.state.below["room"] == 1
    rows = depths.map_rows(ws)
    assert rows[2][0] == "@" and rows[-1][0] == "?"
    f = Frame(80, 30)
    MapView().draw(f, 0, 0, 80, 30, ws)
    assert "Under the ruin" in f.text()
    depths.lost(ws, lm, rooms, 1)
    assert "lost" in depths.map_rows(ws)[2][1]
    ws.describe()
    assert ws.state.below == {}
