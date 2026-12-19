"""M20: the age of the nearest people shapes the land, its towns, its roads and what you are given."""

import random

import pytest

from read_the_sign import cycle, eras, system, tech
from read_the_sign.scenes import start_scene
from read_the_sign.state import RunState
from read_the_sign.world import World


def _advanced():
    for sd in range(8500, 8530):
        for b in system.system(sd).bodies:
            for site in b.sites if b.peoples else []:
                w = World(site.seed, site)
                if any(tech.level(c) >= 3 and tech.path_of(c) == "fire" and not tech.fallen(c) for c in w.cultures):
                    return site, w
    pytest.skip("no site of lightning in these systems")


def test_the_land_and_the_towns_show_their_age():
    _site, w = _advanced()
    r = random.Random(1)
    town = next(lm for lm in w.landmarks.values() if lm.kind in ("village", "town") and eras.level(w, lm.pos)[1] >= 3)
    assert eras.town_scene(town, w, r) and town.name in eras.town_scene(town, w, r)
    assert eras.gate(w, town)
    road = next(iter(sorted(w.roads)))
    if eras.level(w, road)[1] >= 2:
        assert eras.road_noun(w, road, r)
    item = eras.name_tool({"id": "lantern", "rarity": "common"}, w, town.pos)
    assert item.get("name") and item["name"] != "lantern"


def test_the_roads_of_an_age_have_their_own_events():
    site, _w = _advanced()
    state = RunState(build_seed=site.seed, event_seed=5, site=site.ref)
    scene = start_scene(state, lambda _t: None)
    scene = scene.actions()[0].run() or scene
    ws = scene.actions()[0].run()
    ws.write = lambda *_a: None
    ev = cycle.Events(ws)
    for kind in eras.EVENTS:
        enc = getattr(ev, kind)()
        assert enc.options and enc.text
        for opt in enc.options:
            for d in range(5):
                opt.resolve(d)
    lines = {eras.horizon(ws, random.Random(i), "day") for i in range(40)}
    assert len(lines - {""}) >= 1 or eras.level(ws.world, ws.pos)[1] < 2
