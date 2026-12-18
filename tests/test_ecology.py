"""M13: living nature (ecology.py): the web, the ways of beasts, the year of plants, and what you do with them."""

import pytest

from read_the_sign import clock, cycle, ecology, features, folk, questgen
from read_the_sign.fauna import generate_species
from read_the_sign.flora import generate_flora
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


@pytest.mark.parametrize("build", [3, 17, 41])
def test_the_web_is_made_of_the_land(build):
    world = World(build)
    species, flora = generate_species(world), generate_flora(world)
    eco = ecology.Ecology(world, species, flora)
    by = {s.id: s for s in species}
    sizes = {"small": 0, "medium": 1, "large": 2}
    for s in species:
        w = eco.ways[s.id]
        assert w.track and w.call and w.sign and w.breeds in ecology.SEASONS
        for kind, i in w.eats:
            if kind == "animal":  # a hunter eats beasts of its own lands, no bigger than it
                o = by[i]
                assert s.temperament == "aggressive" and set(o.biomes) & set(s.biomes) and sizes[o.size] <= sizes[s.size]
                assert s.id in eco.ways[i].eaten_by
            else:
                assert set(eco.flora[i].biomes) & set(s.biomes)
        assert not w.away or (s.temperament != "aggressive" and s.size != "small")
    for p in flora:
        y = eco.years[p.id]
        assert y.blooms != y.fruits and eco.plant_now(p.id, y.blooms) == "in bloom"
        assert eco.plant_now(p.id, "winter") == ("died back" if y.dies_back else "")
    assert ecology.of(world, species, flora) is ecology.of(world, species, flora)


def test_herds_that_move_live_elsewhere_in_their_season():
    for build in (3, 17, 41, 58, 77):
        world = World(build)
        herds = [h for h in cycle.place_fauna(world, generate_species(world)) if h.away is not None]
        if herds:
            break
    h = herds[0]
    assert cycle.herd_ground(h, h.season) == h.away and cycle.herd_ground(h, "") == h.home
    other = next(s for s in ecology.SEASONS if s != h.season)
    assert cycle.herd_ground(h, other) == h.home
    assert abs(cycle.herd_pos(world, h, 40, h.season)[0] - h.away[0]) <= 3


def test_reading_signs_finds_the_den_and_teaches_the_ways():
    ws = land(17, 4)
    h = next(h for h in ws.herds if not h.away)
    ws.character.stats["Perception"] = 5
    ws.character.stats["Smell"] = 5
    out = []
    for turn in range(60, 200, 7):  # walk across its ground now and then: sooner or later you read it
        ws.state.turn = turn
        out = ws._signs(cycle.herd_ground(h, ws.season()), {}, ws.season())
        if f"den:{h.species}" in ws.state.knowledge:
            break
    assert f"den:{h.species}" in ws.state.knowledge and f"signs:{h.species}" in ws.state.knowledge
    assert any("ground of" in line for line in out)
    assert ws.located(cycle.herd_ground(h, ws.season()))


def test_folk_teach_what_their_role_sees():
    ws = land(17, 4)
    healers = [p for p in folk.everyone(ws.world) if p.role == "healer"]
    hunters = [p for p in folk.everyone(ws.world) if p.role == "hunter"]
    taught = [line for p in healers[:4] + hunters[:4] for line in cycle.teach(ws, p)]
    assert taught
    assert any(k.startswith(("uses:", "signs:")) for k in ws.state.knowledge)


def test_a_plant_in_fruit_feeds_more_and_one_died_back_cannot_be_gathered():
    ws = land(17, 4)
    eco = ws.eco
    p = next(p for p in ws.flora if p.edible)
    y = eco.years[p.id]
    ws.state.turn = next(t for t in range(0, 24 * 5000, 24) if _at(ws, t) == y.fruits)
    said = []
    ws.write = said.append
    before = len(ws.state.inventory)
    cycle.gather(ws, p).options[0].resolve(3)
    assert any("heavy with fruit" in s for s in said) and len(ws.state.inventory) > before
    assert ws.state.inventory[-1]["props"].get("nutritious", 0) >= 2


def test_feed_a_beast_what_it_eats_and_it_follows_you():
    ws = land(17, 4)
    eco = ws.eco
    sp = next(s for s in ws.species.values() if s.id in eco.ways and s.temperament != "aggressive"
              and any(k == "plant" for k, _i in eco.ways[s.id].eats))
    pid = next(i for k, i in eco.ways[sp.id].eats if k == "plant")
    item = {"id": "material", "mat": f"m:{pid}", "name": "stems", "props": {"fibrous": 3}, "rarity": "common", "uses": 1}
    ws.state.inventory.append(item)
    assert cycle._food_for(ws, sp.id) is item
    c = {"id": "c9", "species": sp.id, "pos": list(ws.pos), "hp": 6}
    cycle.tame(ws, c, "beast", sp, item).options[0].resolve(3)
    assert ws.state.companion == sp.id and item not in ws.state.inventory
    assert cycle.companion_size(ws) == sp.size


def test_nature_out_of_balance_makes_quests():
    kinds = set()
    for build in (3, 17, 41, 58, 77, 11, 23):
        world = World(build)
        f = questgen.Facts(world, generate_species(world))
        import random

        for pr in questgen.problems(f, random.Random(1)):
            kinds.add(pr.key[0])
            if pr.key[0] == "swarm":  # a small beast whose hunter is gone
                sp = next(s for s in f.species if s.id == pr.key[1])
                assert sp.size == "small" and f.eco.ways[sp.id].eaten_by
    assert "swarm" in kinds


def _at(ws, turn):
    ws.state.turn = turn
    return ws.season()
