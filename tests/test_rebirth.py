"""M32: rebirth modifiers, torn gear, the scout epoch."""

import random

from read_the_sign import needs, ship, system
from read_the_sign.profile import Avatar, Profile
from read_the_sign.state import RunState


def test_modifiers_change_needs_and_cost_stats():
    home = dict(needs.STANDARD)
    env = {"pressure": 0.2, "gases": {"O2": 0.3, "N2": 0.7}, "temp": -20.0, "gravity": 1.7, "liquid": "water", "life": 5,
           "shield": True, "band": "visible"}
    base = needs.check(home, env)
    assert {"thin", "cold", "heavy"} <= set(base)
    assert "thin" in needs.answers(home, env, "lungs")
    grown = needs.reborn(home, ["lungs", "bones"])
    assert "thin" not in needs.check(grown, env) and "heavy" not in needs.check(grown, env)
    st = RunState(build_seed=1, event_seed=1)
    st.home = grown
    assert needs.mod_costs(st) == {"Vigor": -1, "Agility": -1}


def test_presets_planet_first():
    p = Profile(presets={"all": ["hide"], "avatar:a1": ["lungs"], "planet:9:2": ["bones", "eyes"]})
    assert needs.preset(p, "a1", "9:2") == ["bones", "eyes"]
    assert needs.preset(p, "a1", "9:3") == ["lungs"]
    assert needs.preset(p, "a2", "9:3") == ["hide"]
    assert Profile.from_dict(p.to_dict()).presets == p.presets
    assert Avatar("a1", "X", "y", {}).home == ""


def test_torn_suit_leaks_and_mends():
    st = RunState(build_seed=1, event_seed=1)
    st.needs = ["thin"]
    st.inventory.append(needs.make("psuit"))
    r = random.Random(0)
    line = ""
    while not line:
        line = needs.tear(st, r)
    suit = st.inventory[0]
    assert suit["torn"] and needs.torn(st) == [suit]
    needs.tick(st, 2)
    assert suit["charge"] == needs.GEAR["psuit"][2] - 6
    needs.mend(suit)
    assert not needs.torn(st)


def test_travel_takes_days_of_the_epoch():
    sysm = system.system(4242)
    days = [ship.travel_days(sysm, -1, i, 0.0) for i in range(len(sysm.bodies))]
    assert all(d >= 3 for d in days)
    assert ship.travel_days(sysm, 2, 3, 10.0) >= 2
