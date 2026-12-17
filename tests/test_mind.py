"""M9, the mental map (mind.py): times are guesses until walked; bearings can be lost and found again."""

import math

from read_the_sign import marks, mind
from read_the_sign.scenes import WorldScene, start_scene
from read_the_sign.state import RunState


def land(build: int, event: int) -> WorldScene:
    state = RunState(build_seed=build, event_seed=event)
    scene = start_scene(state, lambda _t: None)
    scene = scene.actions()[0].run() or scene
    ws = scene.actions()[0].run()
    assert isinstance(ws, WorldScene) and ws.cycle
    return ws


def test_unknown_ground_is_a_guess_and_walked_ground_is_known():
    ws = land(31, 5)
    target = min((lm for lm in ws.world.landmarks.values() if math.dist(lm.pos, ws.pos) > 4),
                 key=lambda lm: math.dist(lm.pos, ws.pos))
    path = ws._plan(target.pos)
    hours, exact = mind.guess(ws, path)
    assert not exact and hours > 0 and marks.plain(mind.say(hours, exact)).startswith("about")
    ws.learn_tiles(path, walked=True)
    hours, exact = mind.guess(ws, path)
    assert exact and not marks.plain(mind.say(hours, exact)).startswith("about")


def test_lost_bearings_are_found_on_a_road_or_a_known_way():
    ws = land(31, 5)
    ws.state.unsure, ws.state.last_sure = 2, "your lander"
    road = next(iter(ws.world.roads))
    lines = ws._bearings(road, set(), 0)
    assert ws.state.unsure == 0 and lines and "know where you are" in lines[0]
    assert "not sure" not in (mind.where(ws, "here") or "")


def test_places_are_known_only_once_seen_told_or_noted():
    ws = land(31, 5)
    far = max(ws.world.landmarks.values(), key=lambda lm: math.dist(lm.pos, ws.pos))
    assert not mind.knows_place(ws.state, far.pos)
    ws.state.knowledge.append(f"noted:{far.pos[0]},{far.pos[1]}")
    assert mind.knows_place(ws.state, far.pos)


def test_legs_are_kept_once_per_pair():
    ws = land(31, 5)
    mind.note_leg(ws.state, "A", "B", 5.0, True)
    mind.note_leg(ws.state, "B", "A", 4.0, False)
    assert len(ws.state.legs) == 1 and ws.state.legs[0]["how"] == "rough"
    assert "A" in mind.legs_text(ws.state)[0] or "B" in mind.legs_text(ws.state)[0]
