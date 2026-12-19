"""M17: billions of years of a planet (genesis.py) and what they make of its sky, seas, plants, animals and finds."""

import random

import pytest

from read_the_sign import climate, clock, features, finds, genesis, hud_codex, system
from read_the_sign.fauna import generate_species
from read_the_sign.flora import generate_flora
from read_the_sign.genesis import SOLVENTS
from read_the_sign.state import RunState
from read_the_sign.world import World

SEEDS = (4242, 77, 9, 123, 555, 31337)


@pytest.fixture(autouse=True)
def flags(monkeypatch):
    monkeypatch.setenv("READ_THE_SIGN_FEATURES", "-landing")
    features.configure(None)
    yield
    monkeypatch.delenv("READ_THE_SIGN_FEATURES")
    features.configure(None)
    clock.use_planet(None)


def bodies():
    return [b for sd in SEEDS for b in system.system(sd).bodies]


def test_the_physics_holds():
    for b in bodies():
        g = b.genesis
        assert [e.ago for e in g.eras] == sorted((e.ago for e in g.eras), reverse=True)
        assert g.eras[0].kind == "formed" and g.eras[0].ago == g.age
        assert abs(sum(s for _g, s in g.gases) - 1) < 0.02 or g.pressure < 0.02
        if g.liquid:
            lo, hi, _need, _w = SOLVENTS[g.liquid]
            assert lo - 5 <= g.temp <= hi * 1.4, (g.liquid, g.temp)
            assert g.pressure >= 0.006 or g.liquid == "sulphur"
        if g.life:
            assert g.liquid  # life needs a liquid
        if g.life >= 5:
            minds = next(e for e in g.eras if e.kind == "minds")
            assert minds.ago < 0.01  # minds are young
        if g.pressure < 0.02:
            assert b.planet.sky.startswith("black")


def test_light_eaters_change_the_air_of_a_living_water_world():
    worlds = [b.genesis for b in bodies() if b.genesis.liquid == "water" and b.genesis.life >= 3 and b.genesis.light > 0.3]
    assert worlds
    assert sum(g.share("O2") > 0.1 for g in worlds) >= len(worlds) * 0.6
    assert all(any(e.kind == "air" for e in g.eras) for g in worlds)


def test_the_ship_picks_a_system_with_peoples_and_the_dead_worlds_have_no_sites():
    for sd in SEEDS:
        s = system.system(sd)
        assert sum(bool(b.peoples) for b in s.bodies) >= system.PEOPLED
        for b in s.bodies:
            assert bool(b.peoples) == (b.genesis.life >= 5)
            if b.sites and not b.peoples:  # M19: a dead world has sites only for what the ones before left, or what is strange
                assert b.genesis.gone or b.genesis.strange
            assert b.kind in genesis.KINDS


def test_animals_descend_from_kins_shaped_by_their_world():
    b = next(b for b in bodies() if b.peoples)
    w = World(b.sites[0].seed, b.sites[0])
    g = b.genesis
    kins = {lin.id: lin for lin in g.lineages}
    species = generate_species(w)
    assert species
    for sp in species:
        kin = kins[sp.kin]
        assert sp.body in kin.bodies and sp.coat in kin.coats
    for lin in g.lineages:
        assert lin.answer in g.pressures or g.pressures == ()
        assert genesis.ANSWERS[lin.answer][2] in lin.why


def test_plants_wear_their_stars_colours():
    for b in [b for b in bodies() if b.peoples][:4]:
        colours, _forms, _tex = genesis.plant_look(b.genesis)
        plants = generate_flora(World(b.sites[0].seed, b.sites[0]))
        assert sum(p.colour in colours for p in plants) >= len(plants) * 0.5


def test_heavy_worlds_breed_small_beasts_and_light_ones_tall():
    heavy = [b for b in bodies() if b.peoples and "heavy" in b.genesis.pressures]
    for b in heavy[:2]:
        sp = generate_species(World(b.sites[0].seed, b.sites[0]))
        assert sum(s.size == "small" for s in sp) >= sum(s.size == "large" for s in sp)


def test_the_skin_and_the_thermometer():
    g = genesis.make(1, "red", 6.0, 0.45, "medium", 1.0, 1, 0.3)
    assert g.liquid in ("methane", "ammonia", "nitrogen", "") and g.temp < 250
    if g.liquid == "methane":
        assert g.celsius(0.55) < -80  # mild for a body of methane is deep cold on a thermometer
    water = next(b for b in bodies() if b.sites and b.genesis.liquid == "water")
    w = World(water.sites[0].seed, water.sites[0])
    assert climate.real(w, 12.0) == 12.0


def test_fossils_in_the_rock_open_the_deep_past(monkeypatch):
    monkeypatch.setattr(finds, "PAST_CHANCE", 1.0)  # rare in play; here every find may show it
    from read_the_sign.scenes import start_scene

    b = next(b for b in system.system(4242).bodies if b.peoples)
    site = b.sites[0]
    state = RunState(build_seed=site.seed, event_seed=3, site=site.ref)
    scene = start_scene(state, lambda _t: None)
    scene = scene.actions()[0].run() or scene
    ws = scene.actions()[0].run()
    said = []
    ws.write = said.append
    known = hud_codex.entries(ws)["Deep past"]
    assert known and all(e.icons[0][0] == "◎" for e in known)  # the ship's view from orbit, from the start
    opts = finds._past(ws, "ruin", set())  # a ruin's cut stone shows the layers
    assert opts
    what, key, label = opts[0]
    finds.take(ws, {"kind": "discovery", "rarity": "common", "what": what, "key": key, "label": label})
    assert key in ws.state.knowledge and any("deep past" in line.lower() for line in ws.state.journal)
    assert any(e.key == key for e in hud_codex.entries(ws)["Deep past"])


def test_a_dead_world_is_told_from_orbit():
    from read_the_sign.ship import PlanetScene

    dead = next(b for sd in range(4242, 4300) for b in system.system(sd).bodies if not b.sites)

    text = PlanetScene.describe(type("P", (), {"body": dead, "scan": lambda self, site: None})())
    assert "No minds came out of its past" in text and "Age" in text


def test_genesis_is_deterministic():
    r = random.Random(0)
    for _ in range(5):
        args = (r.randint(1, 9999), r.choice(list(genesis.STARS)), round(r.uniform(1, 9), 1), round(r.uniform(0.5, 1.5), 2),
                r.choice(["small", "medium", "large"]), round(r.uniform(0.5, 1.6), 1), r.randint(0, 3), round(r.random(), 2))
        genesis.make.cache_clear()
        a = genesis.make(*args)
        genesis.make.cache_clear()
        assert genesis.make(*args) == a
