import math
import random
import re

import pytest

from read_the_sign import clock, cycle, features, survival
from read_the_sign.fauna import generate_species
from read_the_sign.scenes import WorldScene, start_scene
from read_the_sign.state import RunState
from read_the_sign.world import DIRS, World


@pytest.fixture(autouse=True)
def flags(monkeypatch):
    monkeypatch.setenv("READ_THE_SIGN_FEATURES", "cycle")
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


def test_herds_live_in_their_biomes_and_stay_put():
    world = World(31)
    species = generate_species(world)
    herds = cycle.place_fauna(world, species)
    assert herds and herds == cycle.place_fauna(world, species)
    by_id = {s.id: s for s in species}
    for h in herds:
        assert world.biome_at(*h.home) in by_id[h.species].biomes
        assert math.dist(cycle.herd_pos(world, h, 50), h.home) <= 2.5


def test_route_reaches_far_places():
    world = World(31)
    far = max((lm for lm in world.landmarks.values()), key=lambda lm: math.dist(lm.pos, world.start))
    path = cycle.route(world, world.start, far.pos)
    assert path and path[-1] == far.pos
    assert all(world.walkable(*t) for t in path)
    assert all(math.dist(a, b) < 1.5 for a, b in zip([world.start, *path], path))


def test_degrees():
    assert [cycle.degree(m) for m in (-9, -4, 0, 5, 9)] == [0, 1, 2, 3, 4]
    assert cycle.chance_of_success(7, 4) > cycle.chance_of_success(2, 0)


def test_one_move_walks_the_whole_way():
    ws = land(31, 5)
    st = ws.state
    target = min((lm for lm in ws.world.landmarks.values() if math.dist(lm.pos, ws.pos) > 6),
                 key=lambda lm: math.dist(lm.pos, ws.pos))
    path = ws._plan(target.pos)
    assert len(path) > 3
    before = st.turn
    how = ws._travel(target.pos, target.name)()
    assert [a.label.split(" ")[0] for a in how.actions()][:6] == ["Rush", "Walk", "Stroll", "Forage", "Hunt", "Crawl"]
    how.actions()[1].run()  # walk
    walked = st.turn - before
    assert walked >= 1
    if tuple(st.pos) == target.pos:
        assert walked >= cycle.hours(ws.world, path) - 1
    else:  # stopped on the way by an event or by tiredness, somewhere on the path
        assert tuple(st.pos) in path


def test_every_event_can_be_solved():
    ws = land(31, 5)
    ws.state.turn = 40
    ev = ws.events
    river = ws.world.rivers[0]
    encs = [ev.robbers(), ev.travellers(), ev.trap(), ev.lost(), ev.weather(), ev.sickness(), ev.glint(), ev.ford(river)]
    for enc in encs:
        scene = cycle.EncounterScene(ws.state, lambda _t: None, ws, enc)
        assert scene.actions()
        for o in enc.options:
            for d in range(5):
                o.resolve(d)
        ws.state.hp, ws.state.over = 10, False


def test_auto_eat_wastes_little_and_skips_unknown_food():
    from read_the_sign import pack

    st = RunState(build_seed=1, event_seed=1)
    st.food = 3
    st.inventory = [{"id": "food", "name": "big", "food": 9, "safe": True, "uses": 1},
                    {"id": "food", "name": "fits", "food": 6, "safe": True, "uses": 1},
                    {"id": "food", "name": "odd", "food": 7, "safe": False, "uses": 1}]
    lines = pack.auto_eat(st)
    assert st.food == 9 and [i["name"] for i in st.inventory] == ["big", "odd"] and lines
    st.food = 1
    st.inventory = [{"id": "food", "name": "odd", "food": 7, "safe": False, "uses": 1}]
    pack.auto_eat(st)
    assert st.food == 1 and st.inventory


def test_body_giving_out_is_an_event():
    ws = land(31, 5)
    st = ws.state
    st.turn = 40
    st.inventory = [{"id": "food", "name": "odd berries", "food": 4, "safe": False, "uses": 1}]
    hungry = cycle.starving(ws)
    assert any(o.label.startswith("Taste the odd berries") for o in hungry.options)
    tired = cycle.exhausted(ws)
    before = st.energy = 1
    tired.options[0].resolve(2)
    assert st.energy > before


def test_ways_you_know_are_faster():
    ws = land(31, 5)
    st = ws.state
    target = min((lm for lm in ws.world.landmarks.values() if math.dist(lm.pos, ws.pos) > 8),
                 key=lambda lm: math.dist(lm.pos, ws.pos))
    path = ws._plan(target.pos)
    first = ws._hours(path)
    ws.learn_tiles(path, walked=True)
    again = ws._hours(ws._plan(target.pos))
    assert again < first
    st.inventory.append({"id": "boots", "rarity": "rare", "uses": 0})
    assert ws._hours(ws._plan(target.pos)) < again
    assert st.map_walked and ws.knows_tile(path[-1]) == "walked"


def test_a_signpost_teaches_its_road():
    ws = land(31, 5)
    sign = next((lm for lm in ws.world.landmarks.values() if lm.kind == "signpost" and lm.points_to), None)
    if sign is None:
        pytest.skip("no signpost on this planet")
    assert ws.learn_road(sign.pos, sign.points_to) > 0
    assert ws.knows_tile(sign.points_to) == "walked"


def test_every_turn_is_a_place_to_go():
    ws = land(57, 12)
    menus = ("Open your pack", "Read your encyclopedia", "Check yourself")
    for a in ws.actions():
        assert a.label.lstrip("↑↗→↘↓↙←↖· ").startswith(("Go to", "Go deeper", "Go back", "Walk", "Reach", "Climb", "Enter", "Stay here", "Wander", "Strike out", "Follow the road", "⟲ Look around again") + menus), a.label
    assert all(n.pos is not None for n in ws.saga.saga.nodes.values() if n.key[0] != "have")  # what you carry has no place


def test_finds_hold_only_what_was_described():
    from read_the_sign import finds, rng

    ws = land(57, 12)
    named = {p.id for p in ws.described_plants()}
    for i in range(30):
        for opt in finds.build(ws, ws.find_source(), "rare", rng.stream(1, "t", str(i))):
            assert opt["kind"] != "tool"  # nobody leaves tools out in the wild
            if opt["kind"] == "food" and "plant" in opt["item"]:
                assert opt["item"]["plant"] in named
            if opt["kind"] == "material":
                assert opt["item"]["mat"].split(":")[1] in named
            if opt["kind"] == "discovery":
                assert opt["what"] == "lore" and opt["key"][5:] in named


def test_the_landing_is_a_whole_cycle(monkeypatch):
    from read_the_sign.finds import FindScene

    monkeypatch.setitem(features.DEFAULTS, "landing", True)
    out: list[str] = []
    state = RunState(build_seed=44, event_seed=9)
    scene = start_scene(state, out.append)
    scene = scene.actions()[0].run() or scene
    enc = scene.actions()[0].run()
    assert isinstance(enc, cycle.EncounterScene) and "\n== MOVE ==" in out and "SOLVE" in enc.header()
    loot = enc.actions()[0].run()
    assert isinstance(loot, FindScene) and "LOOT" in loot.header()
    ws = loot.actions()[0].run()
    assert isinstance(ws, WorldScene) and "CHOOSE" in ws.header()


def test_every_solve_ends_in_loot():
    from read_the_sign.finds import FindScene

    ws = land(57, 12)
    enc = cycle.EncounterScene(ws.state, ws.write, ws, cycle.exhausted(ws))
    nxt = enc.actions()[0].run()  # just sleep: still something to take
    assert isinstance(nxt, FindScene)


def test_solve_comes_in_two_steps():
    ws = land(57, 12)
    ws.state.food = 4  # hungry out in the wild: you may look for food
    enc = cycle.place_encounter(ws)
    labels = [o.label for o in enc.options]
    assert "Look for food" in labels
    assert not any("sleep" in lab.lower() or "inn" in lab for lab in labels)  # Carlo: sleeping and eating are never choices
    assert all(o.stat is None for o in enc.options)  # step 1 is a choice, not a roll
    step2 = cycle.EncounterScene(ws.state, ws.write, ws, enc).actions()[labels.index("Look for food")].run()
    assert isinstance(step2, cycle.EncounterScene) and any(o.stat for o in step2.enc.options)


def test_a_step_done_says_what_it_opens():
    for build, event in ((57, 12), (17, 4), (58, 9), (3, 21), (41, 7)):
        ws = land(build, event)
        step = next((n for n in ws.saga.open_next() if not n.material and not n.cause and n.id != ws.saga.saga.goal), None)
        if step is not None:
            break
    assert step is not None
    out = ws.saga.resolve(step.id, 0, 4, ws)
    assert step.id in ws.state.saga_cleared
    assert any(line.startswith(("Now you can", "One thing less before you can")) for line in out)


def test_an_epic_failure_can_kill():
    ws = land(57, 12)
    enc = cycle.exhausted(ws)
    sleep = next(o for o in enc.options if o.label.startswith("Lie down"))
    assert sleep.stat is not None  # sleeping in the open is a roll too
    ws.state.hp = ws.character.hp_max
    sleep.resolve(0)
    assert 0 < ws.state.hp < ws.character.hp_max - 3  # at full health you live, badly hurt
    ws.state.hp = ws.character.hp_max // 2
    sleep.resolve(0)
    assert ws.state.over and ws.state.hp == 0  # hurt already, it kills you
    assert all(o.stat for o in cycle.landing(ws).options)  # no safe landing either


def test_starving_with_nothing_gained_goes_on_weaker():
    ws = land(41, 7)
    ws.state.food = 0
    ws.state.inventory = [i for i in ws.state.inventory if i["id"] not in ("food", "rations")]
    enc = cycle.starving(ws)
    forage = next(o for o in enc.options if o.label.startswith("Forage"))
    forage.resolve(1)  # found nothing: M32, you go on and the hunger eats your health hour by hour
    assert not ws.state.over and ws.state.hp > 0
    survival.drain(ws.state, 4 * (ws.state.hp + 1))
    assert ws.state.hp <= 0


def test_an_epic_success_foraging_never_eats_poison():
    ws = land(41, 7)
    ws.state.food = 0
    ws.state.inventory = [i for i in ws.state.inventory if i["id"] not in ("food", "rations")]
    poison = [p for p in ws.flora if not p.edible]
    ws.described_plants = lambda: poison[:2]
    hp = ws.state.hp
    enc = cycle.starving(ws)
    forage = next(o for o in enc.options if o.label.startswith("Forage"))
    forage.resolve(4)
    assert not ws.state.over and ws.state.hp == hp and ws.state.food == 2
    assert f"poison:{poison[0].id}" in ws.state.knowledge
    ws.state.food = 0
    ws.described_plants = list  # nothing to try at all: a success still digs something up
    next(o for o in cycle.starving(ws).options if o.label.startswith("Forage")).resolve(3)
    assert not ws.state.over and ws.state.food == 1


def test_a_hunt_gone_wrong_is_a_fight_not_a_death_sentence():
    from read_the_sign.life import CombatScene

    ws = land(41, 7)
    sp = next(iter(ws.species.values()))
    enc = cycle.hunt(ws, {"id": "q1", "species": sp.id}, "quarry")
    hp = ws.state.hp
    nxt = enc.options[0].resolve(0)
    assert isinstance(nxt, CombatScene) and nxt.creature["id"] == "q1"
    assert any(k["id"] == "q1" for k in ws.state.creatures) or ws.state.over
    assert ws.state.hp > 0 or hp <= 7  # it strikes first, but one blow is all it gets before you can act
    assert any(a.label.startswith("Drive it off") for a in nxt.actions())


def test_camps_by_the_road_feed_and_rest_you():
    ws = land(41, 7)
    world = ws.world
    assert all(p in world.roads and world.biome_at(*p) in ("grassland", "forest", "beach", "hills") for p in world.camps)
    spot = next(iter(world.camps)) if world.camps else next(lm.pos for lm in world.landmarks.values() if lm.kind in ("village", "town"))
    wild = next((x, y) for y in range(world.height) for x in range(world.width)
                if world.walkable(x, y) and not ws._rest_spot((x, y)))
    town = next(lm.pos for lm in world.landmarks.values() if lm.kind in ("village", "town"))
    ws.state.character["stats"]["Endurance"] = 3
    # the way ends in the wild: you sleep until rested
    ws.state.food, ws.state.energy = 2, 2
    line, hours = ws._wayside(spot, [spot, wild], [2.0, 40.0], 0)
    assert ws.state.food == 10 and ws.state.energy == 10 and hours == 9 and "eat and sleep" in line
    # the way ends in a village close by: you sleep only what gets you there
    ws.state.food, ws.state.energy = 10, 1
    line, hours = ws._wayside(spot, [spot, town], [2.0, 8.0], 0)
    assert hours == 3 and ws.state.energy == 4 and "sleep, then go on" in line
    # enough strength for the rest of the way: no stop
    ws.state.energy = 10
    assert ws._wayside(spot, [spot, town], [2.0, 8.0], 0) is None


def test_a_steep_slope_is_a_solve():
    ws = land(41, 7)
    tile = ws.pos
    enc = cycle.slope(ws, tile)
    assert [o.stat for o in enc.options] == ["Agility", "Perception"]
    enc.options[1].resolve(2)
    assert f"{tile[0]},{tile[1]}" in ws.state.blocked and ws.tile_factor(tile) > 10


def test_the_body_fades_after_its_days():
    from read_the_sign import survival

    ws = land(41, 7)
    ws.state.turn = survival.LIFESPAN * 24
    ws.describe()
    assert ws.state.over and ws.state.ending == "faded"


def test_how_you_go_changes_the_trip():
    times = {}
    for pace in ("rush", "walk", "crawl"):
        ws = land(31, 5)
        target = min((lm for lm in ws.world.landmarks.values() if math.dist(lm.pos, ws.pos) > 6),
                     key=lambda lm: math.dist(lm.pos, ws.pos))
        how = ws._travel(target.pos, target.name)()
        label = next(a.label for a in how.actions() if a.label.lower().startswith(pace))
        num, unit = re.search(r"([\d.]+) ?(h|days)", label.split("(")[1]).groups()  # "14h" or "about 14h" (mind.py guesses)
        times[pace] = float(num) * (100 if unit == "days" else 1)
    assert times["rush"] < times["walk"] < times["crawl"]


def test_foraging_takes_one_of_each_plant():
    ws = land(31, 5)
    st = ws.state
    tile = next((x, y) for y in range(ws.world.height) for x in range(ws.world.width)
                if len(cycle.growing(ws.world, ws.flora, (x, y))) >= 2)
    st.inventory = []
    picked: set[str] = set()
    ws._pick_food(tile, "forage", picked)
    ws._pick_food(tile, "forage", picked)
    plants = [i["plant"] for i in st.inventory if i["id"] == "food"]
    assert len(plants) >= 2 and len(plants) == len(set(plants))


def test_what_is_in_sight_is_always_seen_and_every_move_has_its_arrow():
    from read_the_sign import mind, perception

    ws = land(57, 12)
    facts = ws._facts()
    kept = {i.rstrip("+") for i in perception.roll(facts, ws.character, ws._radius(), random.Random(1))}
    assert all(f.id in kept for f in facts if f.kind in perception.TERRAIN)
    moves = [a.label for a in ws._go_moves()]
    assert moves and all(m[:1] in "↑↗→↘↓↙←↖" for m in moves if not m.startswith("Strike out"))
    # a quest place you were only told of is not a place to go: you know which way, not where
    for n in ws.saga.open_next() if ws.saga else []:
        if n.pos and not ws.located(n.pos):
            mind.hear(ws.state, n.pos, ws.pos)
            assert "you do not know where" in ws.where_text(n.pos)
            assert not any(f"Go to {ws.place_label(n.pos)}" in m for m in moves)


@pytest.mark.parametrize("build,event", [(57, 12), (4332, 7910), (6524, 1763)])
def test_moves_name_only_what_the_description_told(build, event):
    """Carlo: "where did those vines come from?". A move toward a direction goes where the description told of that way,
    by the name it told; a way it told nothing of is walked without naming anything."""
    from read_the_sign import marks
    from read_the_sign.scenes import ARROWS

    ws = land(build, event)
    told_text = ws.view()
    told = {key for _a, _b, kind, key in marks.spans(told_text)[1] if kind == "plant"}
    moves = ws._go_moves()
    for a in moves:
        named = [key for _a, _b, kind, key in marks.spans(a.label)[1] if kind == "plant"]
        assert set(named) <= told, (a.plain, marks.plain(told_text))
    arrows = {a.plain[:1] for a in moves}
    for d, arrow in ARROWS.items():
        dx, dy = DIRS[d]
        near = [(ws.pos[0] + k * dx, ws.pos[1] + k * dy) for k in (1, 2)]
        if any(ws.world.walkable(*t) for t in near):  # land within a short walk that way: there is a move that way
            assert arrow in arrows, d


def test_a_roll_at_a_stone_tells_what_happened():
    ws = land(52, 9)
    lm = next(iter(ws.world.landmarks.values()))
    said: list[str] = []
    ws.write = said.append
    enc = cycle.stone_riddle(ws, lm)
    recall, guesses = enc.options[0], [o for o in enc.options[1:] if o.label.startswith("Say")]
    assert recall.stat == "Memory" and all(o.stat is None for o in guesses)  # picking a word is no roll
    finds = len(ws.state.pending_finds)
    recall.resolve(4)  # an epic success says the right word, and the stone opens
    assert "slab slides aside" in said[-1] and len(ws.state.pending_finds) == finds + 1
    recall.resolve(0)  # an epic failure says a wrong one
    assert "crack runs across" in said[-1]


def test_on_a_road_you_can_follow_it_both_ways():
    from read_the_sign import marks
    from read_the_sign.perception import visible_tiles
    from read_the_sign.scenes import ARROWS

    ws = land(77, 78)
    p = next(t for w in ws.world.road_ways for t in w[2:-2] if t not in ws.world.landmarks)
    ws.state.pos = list(p)
    ws._new_roll()
    follow = [a for a in ws._go_moves() if "Follow the road" in a.label]
    assert len(follow) >= 2  # both ways (more at a crossroads)
    sight = visible_tiles(ws.world, ws.pos, ws._radius())
    for tiles in ws.world.road_ahead(ws.pos, sight):
        assert all(t in ws.world.roads and t in sight for t in tiles)  # the road, as far as you see it
        d = next(k for k, v in DIRS.items() if (p[0] + v[0], p[1] + v[1]) == tiles[0])
        assert any(marks.plain(a.label).startswith(f"{ARROWS[d]} Follow the road {d}") for a in follow)
