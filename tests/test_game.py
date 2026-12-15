from read_the_sign.game import Game
from read_the_sign.save import load_run
from read_the_sign.state import RunState


def play(state, inputs, save_path):
    script = iter(inputs)
    out = []
    game = Game(state, save_path, read=lambda _prompt: next(script), write=out.append)
    game.run()
    return game, out


def test_walk_look_and_quit(tmp_path):
    path = tmp_path / "run.json"
    game, out = play(RunState(build_seed=1, event_seed=2), ["1", "2", "x", "4"], path)
    assert game.state.turn == 1
    assert game.state.rerolls_used == 1
    assert any("Choose a number" in line for line in out)
    assert load_run(path) == game.state


def test_description_is_reproducible(tmp_path):
    a = Game(RunState(build_seed=1, event_seed=5), tmp_path / "a.json")
    b = Game(RunState(build_seed=1, event_seed=5), tmp_path / "b.json")
    assert a.describe() == b.describe()


def test_end_of_input_saves_and_quits(tmp_path):
    path = tmp_path / "run.json"

    def read(_prompt):
        raise EOFError

    game = Game(RunState(build_seed=1, event_seed=2), path, read=read, write=lambda _s: None)
    game.run()
    assert path.exists()


def test_every_action_autosaves(tmp_path):
    path = tmp_path / "run.json"
    game = Game(RunState(build_seed=1, event_seed=2), path, read=lambda _p: "1", write=lambda _t: None)
    game.step()  # walk on, without choosing Save
    assert load_run(path).turn == 1
