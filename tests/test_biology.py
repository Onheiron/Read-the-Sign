"""M30 living biology (biology.py) and M31 a body's needs (needs.py)."""

from read_the_sign import biology, ecology, needs, survival, system
from read_the_sign.fauna import generate_species
from read_the_sign.flora import generate_flora
from read_the_sign.state import RunState
from read_the_sign.world import World


def _site(ref):
    sd, b, i = ref
    s = system.system(sd).bodies[b].sites[i]
    return s, World(s.seed, s)


def test_light_decides_leaves_and_what_stands_out():
    yellow = biology._light("yellow", "blue", False)
    assert "green" in yellow.leaves and yellow.band == "visible" and "red" in yellow.signal
    red = biology._light("red", "rose", False)
    assert "black" in red.leaves and red.band == "infrared" and red.eyes() == ("visible", "infrared")
    assert biology._light("blue", "deep blue", False).band == "ultraviolet"
    assert biology._light("yellow", "blue", True).band == "glow"


def test_a_world_of_life_made_for_its_star():
    _s, w = _site((18106, 2, 0))
    sp, fl = generate_species(w), generate_flora(w)
    eco = ecology.of(w, sp, fl)
    assert all(y.pollinator or not y.fruits for y in eco.years.values())
    carriers = {y.pollinator for y in eco.years.values()} - {"wind", "self", ""}
    assert carriers and all(eco.ways[c].visits for c in carriers)
    for a in sp:
        line = biology.animal_line(w, a, eco)
        assert line and line[0].isupper() and biology.ROLE[biology.senses(w, a, eco).role] in line
    assert any(biology.plant_line(w, p, eco, lambda a: a.name) for p in fl)
    st = RunState(build_seed=w.seed, event_seed=1)
    st.home = {"eyes": ["visible"]}
    assert not biology.can_see(w, st)  # a red sun's blooms lie past red
    st.inventory.append(needs.make("visor"))
    assert biology.can_see(w, st)


def test_a_body_needs_nothing_at_home_and_gear_elsewhere():
    for sd in (18106, 7300):
        for b in system.system(sd).bodies:
            for s in b.sites[:1]:
                assert needs.check(needs.home_of(b, s.heat), needs.env_of(World(s.seed, s))) == []
    _s, w = _site((18106, 2, 0))
    lack = needs.check(needs.STANDARD, needs.env_of(w))
    assert "air" in lack and needs.deadly(lack) <= 24
    for n in lack:
        assert needs.gear_for(n)


def test_gear_runs_down_the_lander_charges_it_and_nothing_hurts():
    _s, w = _site((18106, 2, 0))
    st = RunState(build_seed=w.seed, event_seed=1, hp=15)

    class Ship:
        def __init__(self) -> None:
            self.gear = {"rebreather": 1, "cell": 0}

    ship = Ship()

    needs.equip(st, dict(needs.STANDARD), w, ship)
    assert ship.gear["rebreather"] == 0 and needs.covered(st, "air")
    st.pos = [st.lander[0] + 3, st.lander[1]]
    mask = next(i for i in st.inventory if i["id"] == "rebreather")
    hp = st.hp
    survival.drain(st, 10)
    assert mask["charge"] == 26 and st.hp < hp  # the heat and the acid air still burn
    st.pos = list(st.lander)
    survival.drain(st, 1)
    assert mask["charge"] == needs.GEAR["rebreather"][2]
    st.pos = [st.lander[0] + 3, st.lander[1]]
    st.inventory.remove(mask)
    st.hp = 15
    survival.drain(st, 8)
    assert st.over and st.hp == 0
    back = RunState(build_seed=w.seed, event_seed=1, inventory=[needs.make("visor")])
    needs.stow(back, ship)
    assert ship.gear["visor"] == 1


def test_food_of_another_chemistry_feeds_little():
    st = RunState(build_seed=1, event_seed=1, food=0)
    st.needs = ["food"]
    assert survival.eat(st, 8) == 2 and survival.eat(st, 4, local=False) == 4
    st.inventory.append(needs.make("digester"))
    assert survival.eat(st, 4) == 4
