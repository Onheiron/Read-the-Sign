import json
import threading
import urllib.request
from http.server import ThreadingHTTPServer

import pytest

from read_the_sign import clock, inspector
from read_the_sign.save import save_run
from read_the_sign.scenes import start_scene
from read_the_sign.state import RunState


@pytest.fixture(autouse=True)
def reset_clock():
    yield
    clock.use_planet(None)


def started_run() -> RunState:
    state = RunState(build_seed=11, event_seed=5)
    scene = start_scene(state, lambda _t: None)
    scene = scene.actions()[0].run() or scene  # pick a people
    scene.actions()[0].run()  # pick a name: the avatar lands
    return state


def test_snapshot_has_everything():
    state = started_run()
    data = inspector.snapshot(state)
    m = data["map"]
    assert len(m["biome"]) == m["w"] * m["h"] == len(m["plants"])
    assert data["player"]["pos"] == state.pos
    assert len(data["languages"]) == 3
    for lang in data["languages"]:
        assert all(p["id"] in lang["own"] for p in data["plants"])
        assert all(f"animal:{s['id']}" in lang["own"] for s in data["species"] if s["id"] != "machine")
    assert sum(lang["avatar"] for lang in data["languages"]) == 1
    assert data["story"]["engine"] == "questgen" and data["story"]["whats"] and data["story"]["hows"]
    json.dumps(data)  # plain data only


def test_translate_uses_the_game_lexicon():
    state = started_run()
    from read_the_sign.world import World

    words = inspector.translate(state, 1, "The ruin, north!")
    assert [w["en"] for w in words] == ["the", "ruin", "north"]
    assert words[1]["word"] == World(11).cultures[1].language.word_for("ruin")


def test_sky_follows_the_planet():
    state = started_run()
    sky = inspector.sky(state, 0)
    assert sky is not None and sky["stars"] and len(sky["hours"]) > 0
    later = inspector.sky(state, 5)
    assert later["day_share"] != sky["day_share"]
    assert len(sky["year"]) > 0 and all(0 < d["light_hours"] for d in sky["year"])


def test_server_answers(tmp_path):
    state = started_run()
    save = tmp_path / "current.json"
    save_run(state, save)
    server = ThreadingHTTPServer(("127.0.0.1", 0), inspector.handler(inspector.Inspector(save, None)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_address[1]}"
    try:
        assert b"inspector" in urllib.request.urlopen(base + "/").read()
        snap = json.loads(urllib.request.urlopen(base + "/api/snapshot").read())
        assert snap["world"]["build_seed"] == "11"
        words = json.loads(urllib.request.urlopen(base + "/api/translate?people=0&text=sun").read())
        assert words[0]["en"] == "sun"
    finally:
        server.shutdown()
