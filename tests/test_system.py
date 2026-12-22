import itertools

from read_the_sign import flora
from read_the_sign.fauna import generate_species
from read_the_sign.game import Game
from read_the_sign.hud import play
from read_the_sign.profile import Avatar, PlanetRecord, Profile
from read_the_sign.scenes import WorldScene
from read_the_sign.ship import AvatarScene, PlanetScene, ShipScene, after_run
from read_the_sign.system import KINDS, PEOPLED, PLANETS, SHAPES, site_of, system, world_for
from read_the_sign.world import World


def test_a_star_system_has_seven_planets_each_with_peoples_and_sites():
    s = system(4242)
    assert len(s.bodies) == PLANETS
    assert len({str(b.name) for b in s.bodies}) == PLANETS
    assert all(b.kind in KINDS for b in s.bodies)
    orbits = [b.orbit for b in s.bodies]
    assert orbits == sorted(orbits)
    assert sum(bool(b.peoples) for b in s.bodies) >= PEOPLED  # the ship chose a system with minds on two worlds at least
    for b in s.bodies:
        if b.genesis.life < 5:  # no minds came out of its past: nobody to help there; sites only for what is left or strange (M19)
            assert not b.peoples and (bool(b.sites) == bool(b.genesis.gone or b.genesis.strange))
            continue
        assert 2 <= len(b.peoples) <= 4
        assert 1 <= len(b.sites) <= 5
        names = [str(site.name) for site in b.sites]
        assert len(set(names)) == len(names) and all(len(n) >= 4 for n in names)
        for site in b.sites:
            assert site.shape in SHAPES
            assert 1 <= len(site.peoples) <= 3 and set(site.peoples) <= {p.index for p in b.peoples}
    assert system(4242) is s  # made once


def test_a_site_builds_its_own_land_with_the_planets_peoples_plants_and_animals():
    s = system(77)
    body = max(s.bodies, key=lambda b: len(b.sites))
    a, b = body.sites[0], body.sites[1]
    wa, wb = World(a.seed, a), World(b.seed, b)
    assert wa.name == a.name and wa.planet is body.planet
    assert [c.pid for c in wa.cultures] == list(a.peoples)
    shared = set(a.peoples) & set(b.peoples)
    for p in shared:  # a people is the same wherever you meet it
        ca = next(c for c in wa.cultures if c.pid == p)
        cb = next(c for c in wb.cultures if c.pid == p)
        assert str(ca.name) == str(cb.name) and ca.craft == cb.craft
    pool = {p.index for p in flora._generate(body.seed, tuple(sorted({x for bs in flora.LAYER_BIOMES.values() for x in bs})), 2)}
    plants = flora.generate_flora(wa)
    assert plants and {p.index for p in plants} <= pool
    land = {x for row in wa.biome for x in row}
    assert all(set(p.biomes) & land for p in plants)
    species = generate_species(wa)
    assert species and all(set(sp.biomes) & land for sp in species)


def make_ship(tmp_path, out, profile=None):
    seeds = itertools.count(500)
    ship = ShipScene(profile or Profile(), tmp_path / "profile.json", tmp_path / "current.json", out.append,
                     new_seed=lambda: next(seeds))
    game = Game(None, tmp_path / "current.json", read=lambda _p: "1", write=out.append, scene=ship,
                after_run=lambda st: after_run(ship, st))
    return ship, game


def choose(game, label_start):
    labels = [a.label for a in game.all_actions()]
    i = next(i for i, label in enumerate(labels) if label.startswith(label_start))
    game.read = lambda _p: str(i + 1)
    game.step()


def test_the_first_start_makes_the_system_and_leaves_the_lone_islands_behind(tmp_path):
    old = Profile(avatars=[Avatar("a1", "Ka", "Oru", {"Vigor": 3})], planets=[PlanetRecord(9, "Old")])
    ship, _game = make_ship(tmp_path, [], old)
    assert ship.system is not None and old.system_seed
    assert old.planets == [] and old.avatars  # living avatars stay aboard
    assert ship.actions()[0].label.startswith("Set course for")
    assert ship.describe().count("\n") >= PLANETS


def test_from_the_bridge_to_a_site_and_back_aboard(tmp_path):
    out: list[str] = []
    ship, game = make_ship(tmp_path, out)
    peopled = next(b for b in ship.system.bodies if b.peoples)
    choose(game, f"Set course for {peopled.name}")
    from read_the_sign import space

    while isinstance(game.scene, (space.VoyageScene, space.TraderScene)):  # M33: the crossing and what happens on it
        labels = [a.label for a in game.all_actions()]
        calm = ("Come into orbit", "Wave", "Fly on", "Leave it", "Ignore", "Done", "Pay", "Work on")
        choose(game, next((c for c in calm if any(label.startswith(c) for label in labels)), labels[0]))
    assert isinstance(game.scene, PlanetScene)
    crossing = ship.profile.days  # M32: the way there took days of the scout epoch
    assert crossing >= 2 and ship.profile.at == peopled.index and ship.profile.fuel < 100
    body = game.scene.body
    assert "help is needed" in game.scene.describe()
    choose(game, "Land at")
    assert isinstance(game.scene, AvatarScene) and game.scene.site is body.sites[0]
    site = game.scene.site
    first = game.scene._state().event_seed
    choose(game, "Grow a new avatar")
    choose(game, "Become")
    choose(game, "")
    assert isinstance(game.scene, WorldScene)
    st = game.state
    assert st.site == site.ref and st.build_seed == site.seed and site_of(st.site) is site
    assert world_for(st).name == site.name
    st.turn = 48
    st.ending = "failed"
    st.over = True
    back = after_run(ship, st)
    assert back is ship
    rec = ship.profile.planet(site.seed)
    assert rec is not None and rec.planet == body.ref and rec.visits == 1
    assert ship.profile.days == crossing + 2 and rec.left == ship.profile.days
    assert AvatarScene(ship, site.seed, site)._state().event_seed != first  # a new adventure at the next landing


def test_the_bridge_and_the_scan_draw_their_maps(tmp_path):
    ship, game = make_ship(tmp_path, [])
    b = next(b for b in ship.system.bodies if b.sites)
    h = play(game, ["DOWN"] * b.index, 110, 34)
    text = h.draw().text()
    assert "THE BRIDGE" in text and "PLANETS" in text and text.count(str(b.name)) >= 3  # list, card, label on the map
    assert "✶" in text
    h.key("ENTER")
    from read_the_sign import space

    if isinstance(game.scene, space.VoyageScene):  # M33: a quiet crossing, then the orbit
        game.scene.events = []
        h.key("ENTER")
    assert isinstance(game.scene, PlanetScene)
    text = h.draw().text()
    assert "IN ORBIT ABOVE" in text and "SITES" in text and "~" in text or "*" in text
    assert str(b.sites[0].name) in text


def test_the_sites_bring_new_lands_and_every_table_knows_them():
    from read_the_sign import civ, finds, grammar, hud_map, narration, ship

    seen: set[str] = set()
    for seed in (11, 3333):
        for b in system(seed).bodies:
            for s in b.sites:
                seen |= {x for row in World(s.seed, s).biome for x in row}
            seen |= {x for row in b.surface.biome for x in row}
    assert {"glacier", "savanna", "badlands", "mangrove"} <= seen
    land = seen - {"ocean", "lake", "hills", "mountain", "peak"}
    for table in (hud_map.LAND, grammar.HERE, grammar.NIGHT_HERE, narration.HERE, narration.HERE_DETAIL, finds.BIOME_TIER,
                  ship.BIOME_WORDS):
        assert land <= set(table), land - set(table)
    assert land - {"beach"} <= set(civ.ROAD_COST)
    assert all(("land", b) in grammar.NOUNS for b in land)


def test_the_ship_remembers_a_site_and_tells_the_planets_other_sites(tmp_path):
    from read_the_sign.state import RunState

    ship, _game = make_ship(tmp_path, [])
    body = next(b for b in ship.system.bodies if b.peoples and len(b.sites) >= 2)
    a, b = body.sites[0], body.sites[1]
    avatar = ship.profile.new_avatar(type("C", (), {"name": "Oru", "race": "Kesh", "stats": {"Vigor": 3}, "sight_bonus": 0})())
    st = RunState(build_seed=a.seed, event_seed=1, site=a.ref, avatar_id=avatar.id, turn=72, ending="mended",
                  map_seen=[5, 6], map_walked=[7], codex={"place:3,4": {"title": "X"}},
                  settled={"key": "well|X", "news": "The well of X runs clean again."})
    after_run(ship, st)
    again = AvatarScene(ship, a.seed, a)._state()
    assert set(again.map_seen) == {5, 6, 7} and "noted:3,4" in again.knowledge
    told = " ".join(again.planet_news)
    assert "Oru mended what was broken here, after 4 days." in told and "runs clean again" in told and "charts" in told
    elsewhere = AvatarScene(ship, b.seed, b)._state()
    assert any(n.startswith(f"Word from {a.name}: the well of X") for n in elsewhere.planet_news)
    assert not elsewhere.map_seen  # charts are of the land they saw
