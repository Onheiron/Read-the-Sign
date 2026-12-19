"""M21: mounts, vehicles and fares, walked by the same journey."""

import pytest

from read_the_sign import cycle, system, tech, transport
from read_the_sign.scenes import PaceScene, start_scene
from read_the_sign.state import RunState
from read_the_sign.world import World


def _site(test):
    for sd in range(8500, 8530):
        for b in system.system(sd).bodies:
            for site in b.sites if b.peoples else []:
                w = World(site.seed, site)
                if any(test(c) for c in w.cultures):
                    return site
    pytest.skip("no such site in these systems")


def _ws(site):
    scene = start_scene(RunState(build_seed=site.seed, event_seed=7, site=site.ref), lambda _t: None)
    scene = scene.actions()[0].run() or scene
    ws = scene.actions()[0].run()
    ws.write = lambda *_a: None
    return ws


def _towns(ws):
    towns = [lm for lm in ws.world.landmarks.values() if lm.kind in ("village", "town") and lm.peoples]
    for a in towns:
        for b in towns:
            if a is not b and a.peoples[0] == b.peoples[0]:
                return a, b
    pytest.skip("no two towns of one people")


def test_a_fare_carries_you_from_town_to_town():
    ws = _ws(_site(lambda c: tech.level(c) >= 2 and tech.path_of(c) == "fire" and not tech.fallen(c)))
    a, b = _towns(ws)
    ws.state.pos = list(a.pos)
    path = cycle.route(ws.world, a.pos, b.pos)
    offered = transport.services(ws, path, b)
    assert "caravan" in offered or "airship" in offered or "train" in offered or not path
    ws.state.inventory.append({"id": "rope", "rarity": "common"})
    pace = PaceScene(ws, path, str(b.name))
    labels = [x.label for x in pace.actions()]
    assert any(any(w in lbl for w in ("caravan", "train", "airship", "coach", "cab")) for lbl in labels) or not offered
    if offered:
        walk = sum(cycle.tile_hours(ws.world, t) for t in path)
        fast = sum(cycle.tile_hours(ws.world, t) * transport.factor(ws, t, offered[-1]) for t in path)
        assert fast < walk
        assert transport.board(ws, offered[-1], str(b.name)) and not any(i["id"] == "rope" for i in ws.state.inventory)


def test_a_mount_and_a_vehicle():
    ws = _ws(_site(lambda c: tech.level(c) >= 2 and not tech.fallen(c)))
    steed = next((s for s in ws.species.values() if s.temperament != "aggressive" and s.size in ("medium", "large")), None)
    if steed is not None:
        ws.state.companion = steed.id
        enc = transport.break_in(ws)
        assert enc is not None
        enc.options[0].resolve(4)
        assert ws.state.mount == steed.id
        open_tile = next(t for t in ws.world.landmarks if ws.world.biome_at(*t) in transport.OPEN) if any(
            ws.world.biome_at(*t) in transport.OPEN for t in ws.world.landmarks) else None
        if open_tile:
            assert transport.factor(ws, open_tile, "ride") < 1
        assert transport.thrown(cycle.Events(ws)).options
    ws.state.vehicle = transport.vehicle("fire", "motorbike")
    road = next(iter(sorted(ws.world.roads)))
    assert transport.factor(ws, road, "drive") < 1
    enc = transport.breakdown(cycle.Events(ws))
    enc.options[0].resolve(0)
    assert ws.state.vehicle == {}
    st = RunState.from_dict({**ws.state.to_dict(), "mount": "x", "ride": 2, "vehicle": {"id": "glider"}, "drive": 1})
    assert st.ride == 2 and st.vehicle == {"id": "glider"} and st.drive == 1
