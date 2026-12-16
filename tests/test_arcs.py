import pytest

from read_the_sign import clock, features, quest
from read_the_sign.fauna import generate_species
from read_the_sign.life import CardOfferScene
from read_the_sign.scenes import EndingScene, WorldScene, start_scene
from read_the_sign.state import RunState
from read_the_sign.world import World


@pytest.fixture(autouse=True)
def flags(monkeypatch):
    monkeypatch.setenv("READ_THE_SIGN_FEATURES", "story,life,arcs,-questgen,-saga")
    features.configure(None)
    yield
    monkeypatch.delenv("READ_THE_SIGN_FEATURES")
    features.configure(None)
    clock.use_planet(None)


def find(arc: str) -> tuple[int, int]:
    """A planet and an event seed whose first visit tells this story."""
    for seed in range(60):
        w = World(seed)
        sp = generate_species(w)
        for event in range(12):
            if quest.generate(w, sp, event).arc == arc:
                return seed, event
    raise AssertionError(arc)


def test_first_visits_tell_different_stories():
    arcs = set()
    for seed in range(6):
        w = World(seed)
        arcs |= {quest.generate(w, generate_species(w), e).arc for e in range(12)}
    assert {"signal", "feud", "beast"} <= arcs


def test_without_the_flag_the_first_visit_is_the_signal(monkeypatch):
    monkeypatch.setenv("READ_THE_SIGN_FEATURES", "story,life,-arcs,-questgen,-saga")
    features.configure(None)
    w = World(3)
    assert {quest.generate(w, generate_species(w), e).arc for e in range(6)} == {"signal"}


def drain(scene):
    while isinstance(scene, CardOfferScene):
        scene = scene.actions()[0].run()
    return scene


def land(arc):
    seed, event = find(arc)
    state = RunState(build_seed=seed, event_seed=event)
    scene = start_scene(state, lambda _t: None)
    scene = scene.actions()[0].run() or scene
    ws = scene.actions()[0].run()
    assert isinstance(ws, WorldScene) and ws.story.arc == arc
    return state, ws


def go(state, ws, pos):
    state.pos = list(pos)
    return drain(ws._arrive(1) or ws)


def at(step):
    return tuple(map(int, step.target.split(",")))


@pytest.mark.parametrize("arc", ["feud", "beast"])
def test_new_stories_can_be_finished(arc):
    state, ws = land(arc)
    story = ws.story
    go(state, ws, at(story.by_id("arrive")))
    ws._talk()
    assert "elder" in state.quest_done
    drain(ws.resume())
    if arc == "feud":
        go(state, ws, at(story.by_id("ashes")))
        for _ in range(60):
            if "ashes" in state.quest_done:
                break
            ws._inspect()
        drain(ws.resume())
        go(state, ws, at(story.by_id("rival")))
        ws._talk()
        assert {"ashes", "rival"} <= set(state.quest_done)
    else:
        if any(s.id == "tracks" for s in story.steps):
            go(state, ws, at(story.by_id("tracks")))
            ws._talk()
            assert "tracks" in state.quest_done
        drain(ws.resume())
        lair = story.spawns[0]["pos"]
        go(state, ws, lair)
        beast = next(k for k in state.creatures if k["id"] == "beast")
        ws.notify("defeat", beast["id"])  # the fight itself is tested elsewhere
        assert "beast" in state.quest_done
    drain(ws.resume())
    state.pos = list(story.spire)
    end = drain(ws._arrive(1))
    assert isinstance(end, EndingScene)
    assert end.header() == f"[{story.stage}]"
    end.actions()[-1].run() if len(end.actions()) < len(story.choices) else end.actions()[0].run()
    assert state.over and state.title


def test_the_last_step_does_not_count_an_old_visit():
    state, ws = land("feud")
    go(state, ws, at(ws.story.by_id("arrive")))
    ws._talk()
    state.quest_done += ["ashes", "rival"]
    ws.notify("talk", "0,0")  # any event: the final step must not complete from the first arrival
    assert "spire" not in state.quest_done
