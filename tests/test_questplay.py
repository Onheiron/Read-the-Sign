import random

import pytest

from read_the_sign import clock, features, questplay
from read_the_sign.fauna import generate_species
from read_the_sign.scenes import WorldScene, start_scene
from read_the_sign.state import RunState
from read_the_sign.world import World


@pytest.fixture(autouse=True)
def flags(monkeypatch):
    monkeypatch.setenv("READ_THE_SIGN_FEATURES", "story,questgen,-saga")
    features.configure(None)
    yield
    monkeypatch.delenv("READ_THE_SIGN_FEATURES")
    features.configure(None)
    clock.use_planet(None)


def play_out(build: int, event: int, stat: int) -> RunState:
    world = World(build)
    state = RunState(build_seed=build, event_seed=event)
    play = questplay.Play(world, generate_species(world), state)
    r = random.Random(event)
    stats = dict.fromkeys(questplay.questgen.STATS, stat)
    for _ in range(500):
        if play.won() or play.lost():
            break
        play.attempt(play.ready()[0], stats, r)
    assert play.won() or play.lost()
    return state


def test_strong_avatar_wins_weak_one_can_lose():
    wins = [play_out(b, b * 7, 9) for b in (3, 11, 42)]
    assert all(questplay.Play(World(s.build_seed), generate_species(World(s.build_seed)), s).won() for s in wins)
    losses = 0
    for b in (5, 17, 23, 31, 64):
        s = play_out(b, b + 1, 0)
        losses += not questplay.Play(World(b), generate_species(World(b)), s).won()
    assert losses > 0


def test_landing_sets_goal_and_offers_quest_actions():
    state = RunState(build_seed=7, event_seed=9)
    scene = start_scene(state, lambda _t: None)
    scene = scene.actions()[0].run() or scene
    ws = scene.actions()[0].run()
    assert isinstance(ws, WorldScene) and ws.play is not None and ws.story is None
    assert any(line.startswith("Goal: ") for line in state.journal)
    assert ws.objectives()
