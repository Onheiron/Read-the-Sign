import itertools

import pytest

from read_the_sign import features
from read_the_sign.game import Game
from read_the_sign.profile import load_profile, title_bonuses
from read_the_sign.scenes import EndingScene, WorldScene
from read_the_sign.ship import AvatarScene, ShipScene, after_run, completion
from read_the_sign.world import World


@pytest.fixture(autouse=True)
def flags(monkeypatch):
    monkeypatch.setenv("READ_THE_SIGN_FEATURES", "ship,story,life,-arcs,-questgen,-saga")
    features.configure(None)
    yield
    monkeypatch.delenv("READ_THE_SIGN_FEATURES")
    features.configure(None)


def make_ship(tmp_path, out):
    seeds = itertools.count(100)
    ship = ShipScene(load_profile(tmp_path / "profile.json"), tmp_path / "profile.json", tmp_path / "current.json",
                     out.append, new_seed=lambda: next(seeds))
    game = Game(None, tmp_path / "current.json", read=lambda _p: "1", write=out.append, scene=ship,
                after_run=lambda st: after_run(ship, st))
    return ship, game


def choose(game, label_start):
    labels = [a.label for a in game.all_actions()]
    i = next(i for i, label in enumerate(labels) if label.startswith(label_start))
    game.read = lambda _p: str(i + 1)
    game.step()


def test_title_bonuses():
    assert title_bonuses("Keeper the Unseen") == {"Stealth": 2}
    assert title_bonuses("Herald Beastbane") == {"Presence": 1, "Vigor": 1}


def test_a_run_from_the_ship_and_back(tmp_path):
    out: list[str] = []
    _ship, game = make_ship(tmp_path, out)
    assert [a.label for a in game.all_actions()][-1].startswith("Leave the ship")
    choose(game, "Set course")
    assert isinstance(game.scene, AvatarScene)
    choose(game, "Grow a new avatar")
    choose(game, "Become")
    choose(game, "")  # first name
    assert isinstance(game.scene, WorldScene)
    assert game.state.avatar_id == "a1"
    assert (tmp_path / "current.json").exists()
    # finish the story at once
    world_scene = game.scene
    game.state.ending = "pending"
    game.scene = world_scene.resume()
    assert isinstance(game.scene, EndingScene)
    choose(game, "Silence")
    assert isinstance(game.scene, ShipScene)
    assert not (tmp_path / "current.json").exists()
    profile = load_profile(tmp_path / "profile.json")
    avatar = profile.avatars[0]
    assert avatar.titles and avatar.titles[0].startswith("Keeper")
    planet = profile.planets[0]
    assert planet.visits == 1 and planet.endings() == ["silence"]
    assert "signal" in planet.found["arcs"]

    # go back to the same planet wearing the same avatar: the story has moved on
    choose(game, f"Return to {planet.name}")
    choose(game, f"Wear {avatar.name}")
    assert isinstance(game.scene, WorldScene)
    assert game.scene.story.arc == "mourning"
    stats = game.scene.character.stats
    assert stats["Stealth"] >= avatar.stats["Stealth"] + 1


def test_resume_a_landing(tmp_path):
    out: list[str] = []
    _ship, game = make_ship(tmp_path, out)
    choose(game, "Set course")
    choose(game, "Grow a new avatar")
    choose(game, "Become")
    choose(game, "")
    choose(game, "Save and quit")
    _ship2, game2 = make_ship(tmp_path, out)
    assert next(a.label for a in game2.all_actions()).startswith("Resume the landing")
    choose(game2, "Resume")
    assert isinstance(game2.scene, WorldScene)


def test_completion_counts_up():
    w = World(2)
    done, total = completion(w, None)
    assert done == 0 and total > 15


def test_a_dead_body_is_lost_for_good(tmp_path):
    from read_the_sign.profile import body_signature
    from read_the_sign.scenes import CreationScene

    out: list[str] = []
    ship, game = make_ship(tmp_path, out)
    choose(game, "Set course")
    choose(game, "Grow a new avatar")
    choose(game, "Become")
    choose(game, "")
    state = game.state
    state.hp, state.over = 0, True
    after_run(ship, state)
    avatar = ship.profile.avatars[0]
    assert avatar.lost and body_signature(avatar.stats) in ship.profile.lost_bodies
    assert not any(a.label.startswith(f"Wear {avatar.name}") for a in AvatarScene(ship, state.build_seed).actions())
    # the cradle never grows that body again, even from the very same seeds
    world = World(state.build_seed)
    again = CreationScene(state, lambda _t: None, world, forbidden=set(ship.profile.lost_bodies))
    again.race = next(c.race for c in world.cultures if c.race.name == avatar.race)
    plain = CreationScene(state, lambda _t: None, world)
    plain.race = again.race
    assert [a.label for a in again.actions()] != [a.label for a in plain.actions()]


def test_the_avatar_screen_tells_each_body_and_its_people(tmp_path):
    out: list[str] = []
    ship, game = make_ship(tmp_path, out)
    choose(game, "Set course")
    choose(game, "Grow a new avatar")
    choose(game, "Become")
    choose(game, "")
    avatar = ship.profile.avatars[0]
    assert avatar.race_text.startswith(f"The {avatar.race} are")
    avatar.race_text = ""  # a body grown before the people's words were kept: found again on its planet
    text = AvatarScene(ship, game.state.build_seed).describe()
    assert f"{avatar.name}, one of the {avatar.race}: {avatar.character().looks()}" in text
    assert f"The {avatar.race} are" in text
