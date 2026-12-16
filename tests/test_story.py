import random

import pytest

from read_the_sign import features, quest
from read_the_sign.fauna import generate_species
from read_the_sign.game import Game
from read_the_sign.life import CardOfferScene
from read_the_sign.scenes import EndingScene, WorldScene, start_scene
from read_the_sign.state import RunState
from read_the_sign.world import World


@pytest.fixture(autouse=True)
def story_on(monkeypatch):
    monkeypatch.setenv("READ_THE_SIGN_FEATURES", "story,life,-arcs,-questgen,-saga")
    features.configure(None)
    yield
    monkeypatch.delenv("READ_THE_SIGN_FEATURES")
    features.configure(None)


def test_graph_shape_and_reachability():
    for seed in range(8):
        w = World(seed)
        story = quest.generate(w, generate_species(w), 3)
        ids = [s.id for s in story.steps]
        assert ids[0] in ("arrive", "elder") and "spire" in ids
        reach = quest.reachable(w, w.start)
        assert story.spire in reach
        for s in story.steps:
            if s.trigger in ("reach", "search", "decipher", "talk", "read"):
                x, y = map(int, s.target.split(","))
                assert (x, y) in reach


def test_any_of_unlocks_with_two_fragments():
    w = World(2)
    story = quest.generate(w, generate_species(w), 3)
    state = RunState(build_seed=2, event_seed=3)
    state.quest_done = ["arrive", "elder", "fragment0"]
    assert "decipher" not in [s.id for s in quest.open_steps(story, state)]
    quest.on_event(story, state, "defeat", "guardian")
    assert "decipher" in [s.id for s in quest.open_steps(story, state)]
    assert ["large_creature", "quest:guardian"] in state.pending_rewards


def drain(scene):
    """Take the first card of every offer until we are back in the world."""
    while isinstance(scene, CardOfferScene):
        scene = scene.actions()[0].run()
    return scene


def test_whole_story_can_be_finished(tmp_path):
    state = RunState(build_seed=2, event_seed=3)
    out: list[str] = []
    scene = start_scene(state, out.append)
    scene = scene.actions()[0].run() or scene
    world_scene = scene.actions()[0].run()
    assert isinstance(world_scene, WorldScene)
    assert any(line.startswith("New goal") for line in out)
    story = world_scene.story

    def go(pos):
        state.pos = list(pos)
        return drain(world_scene._arrive(1) or world_scene)

    def target(sid):
        return tuple(map(int, story.by_id(sid).target.split(",")))

    go(target("arrive"))
    world_scene._talk()
    assert "elder" in state.quest_done
    drain(world_scene.resume())
    for sid in ("fragment0", "fragment1"):
        go(target(sid))
        for _ in range(40):
            if sid in state.quest_done:
                break
            world_scene._inspect()
        drain(world_scene.resume())
        assert sid in state.quest_done
    go(target("decipher"))
    for _ in range(40):
        if "decipher" in state.quest_done:
            break
        world_scene._inspect()
    assert "decipher" in state.quest_done
    drain(world_scene.resume())
    state.pos = list(story.spire)
    end = drain(world_scene._arrive(1))
    assert isinstance(end, EndingScene)
    end.actions()[1].run()
    assert state.over and state.ending == "silence" and state.title.startswith("Keeper")


def test_random_play_with_story(tmp_path):
    for seed in range(4):
        state = RunState(build_seed=seed, event_seed=seed + 9)
        scene = start_scene(state, lambda _s: None)
        scene = scene.actions()[0].run() or scene
        scene = scene.actions()[0].run()
        game = Game(state, tmp_path / "run.json", read=lambda _p: "1", write=lambda _s: None, scene=scene)
        r = random.Random(seed)
        for _ in range(300):
            if state.over:
                break
            nxt = r.choice(game.all_actions()[:-2]).run()
            if nxt is not None:
                game.scene = nxt
            game.scene.describe()


def test_events_before_a_step_unlocks_still_count():
    w = World(2)
    story = quest.generate(w, generate_species(w), 3)
    state = RunState(build_seed=2, event_seed=3)
    early = story.by_id("fragment0").target
    quest.on_event(story, state, "search", early)
    assert "fragment0" not in state.quest_done
    quest.on_event(story, state, "reach", story.by_id("arrive").target)
    quest.on_event(story, state, "talk", story.by_id("elder").target)
    assert "fragment0" in state.quest_done


def test_the_stone_must_be_read_with_the_fragments_in_hand():
    w = World(2)
    story = quest.generate(w, generate_species(w), 3)
    state = RunState(build_seed=2, event_seed=3)
    stone = story.by_id("decipher").target
    quest.on_event(story, state, "decipher", stone)
    state.quest_done += ["arrive", "elder", "fragment0", "fragment1"]
    quest.on_event(story, state, "reach", "0,0")
    assert "decipher" not in state.quest_done
    quest.on_event(story, state, "decipher", stone)
    assert "decipher" in state.quest_done
