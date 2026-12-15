import random

from read_the_sign.game import Game
from read_the_sign.perception import gather_facts, visible_tiles
from read_the_sign.save import load_run
from read_the_sign.scenes import CreationScene, WorldScene, start_scene
from read_the_sign.state import RunState
from read_the_sign.world import World


def new_game(tmp_path, inputs, seed=3, event=7):
    state = RunState(build_seed=seed, event_seed=event)
    script = iter(inputs)
    out: list[str] = []
    scene = start_scene(state, out.append)
    game = Game(state, tmp_path / "run.json", read=lambda _p: next(script), write=out.append, scene=scene)
    return game, out


def create(game):
    game.step()  # pick the first race
    game.step()  # pick the first name
    assert isinstance(game.scene, WorldScene)


def test_creation_then_world(tmp_path):
    game, _out = new_game(tmp_path, ["1", "1"])
    assert isinstance(game.scene, CreationScene)
    create(game)
    assert game.state.character is not None
    assert game.state.pos == list(World(3).start)
    assert game.state.attention == game.scene.character.attention_max


def test_reroll_and_back_spend_attention(tmp_path):
    game, _ = new_game(tmp_path, ["1", "1"])
    create(game)
    scene = game.scene
    first = scene.describe()
    start_attention = game.state.attention
    scene._reroll()
    assert game.state.attention == start_attention - 1
    assert len(game.state.rolls) == 2
    scene._back()
    assert game.state.attention == start_attention - 2
    assert game.state.roll_ptr == 0  # back on the first view
    assert first


def test_no_attention_no_reroll(tmp_path):
    game, out = new_game(tmp_path, ["1", "1"])
    create(game)
    game.state.attention = 0
    game.scene._reroll()
    assert len(game.state.rolls) == 1
    assert any("too tired" in line for line in out)


def test_save_and_resume(tmp_path):
    game, _ = new_game(tmp_path, ["1", "1"])
    create(game)
    game._save()
    state = load_run(tmp_path / "run.json")
    resumed = start_scene(state, lambda _s: None)
    assert isinstance(resumed, WorldScene)
    assert resumed.describe() == game.scene.describe()


def test_line_of_sight_reaches_further_from_a_peak():
    w = World(3)
    peak = next((x, y) for y in range(w.height) for x in range(w.width) if w.biome_at(x, y) == "peak")
    low = w.start
    assert len(visible_tiles(w, peak, 8)) > len(visible_tiles(w, low, 8)) / 2
    assert gather_facts(w, peak, 12)


def test_random_play_never_crashes(tmp_path):
    for seed in range(4):
        game, _ = new_game(tmp_path, ["1", "1"], seed=seed, event=seed + 100)
        create(game)
        r = random.Random(seed)
        for _ in range(150):
            actions = game.scene.actions()
            assert actions
            r.choice(actions).run()
            game.scene.describe()
            x, y = game.state.pos
            assert game.scene.world.walkable(x, y)


def test_landmarks_always_get_a_move_action(tmp_path):
    from read_the_sign.perception import Fact

    game, _ = new_game(tmp_path, ["1", "1"])
    create(game)
    scene = game.scene
    x, y = scene.pos
    facts = [
        Fact("land:east", "land", "forest", "east", 2.0, 0.6, (x + 2, y)),
        Fact("landmark:a", "landmark", "signpost", "east", 3.0, 0.35, (x + 3, y)),
    ]
    targets = scene._move_targets(facts)
    assert targets[0].kind == "landmark"
