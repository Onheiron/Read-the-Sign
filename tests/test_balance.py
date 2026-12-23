"""M35 balance: what a roll costs and what its odds say."""

import pytest

from read_the_sign import clock, cycle, features, items
from read_the_sign.scenes import WorldScene, start_scene
from read_the_sign.state import RunState


@pytest.fixture(autouse=True)
def flags(monkeypatch):
    monkeypatch.setenv("READ_THE_SIGN_FEATURES", "cycle")
    features.configure(None)
    yield
    monkeypatch.delenv("READ_THE_SIGN_FEATURES")
    features.configure(None)
    clock.use_planet(None)


def land() -> WorldScene:
    state = RunState(build_seed=2718, event_seed=8128)
    scene = start_scene(state, lambda _t: None)
    scene = scene.actions()[0].run() or scene
    ws = scene.actions()[0].run()
    assert isinstance(ws, WorldScene)
    return ws


def test_the_odds_count_what_gets_you_through():
    # degree 2 or better is getting through: margin >= -1 on d20 + 2*stat - 16
    assert cycle.chance_of_success(3, 0) == pytest.approx(12 / 20)
    assert cycle.degree(-8) == 1 and cycle.degree(-9) == 0


def test_a_light_mishap_does_not_kill_a_body_that_was_standing():
    ws = land()
    hp = ws.character.hp_max
    for now in range(hp // 4 + 1, hp + 1):
        ws.state.hp = now
        for t in range(20):
            ws.state.turn = t
            assert cycle.epic(ws, heavy=False) < now
    ws.state.hp = 1
    assert cycle.epic(ws, heavy=False) >= 1  # at the end of its strength it can still go down


def test_hunger_with_only_untried_food_offers_a_safe_test():
    ws = land()
    ws.state.inventory = [i for i in ws.state.inventory if i["id"] != "food"]
    p = next(x for x in ws.flora if x.food)
    ws.state.inventory.append({"id": "food", "name": p.look(), "plant": p.id, "food": p.food})
    enc = cycle.starving(ws, early=True)
    labels = [o.label for o in enc.options]
    assert enc.title == "Hungry" and any(lb.startswith("Test the") for lb in labels)
    assert any(o.stat is None and o.idle for o in enc.options)  # you may push on
    assert items.name(ws.state.inventory[-1])


def test_food_known_to_be_poison_is_never_offered_when_starving():
    ws = land()
    ws.state.inventory = [i for i in ws.state.inventory if i["id"] not in ("food", "rations")]
    bad, good = [x for x in ws.flora if x.food][:2]
    for p in (bad, good):
        ws.state.inventory.append({"id": "food", "name": p.look(), "plant": p.id, "food": p.food})
    ws.state.knowledge.append(f"poison:{bad.id}")
    labels = [o.label for o in cycle.starving(ws).options]
    assert not any(items.name(ws.state.inventory[0]) in lb for lb in labels)
    assert any(items.name(ws.state.inventory[1]) in lb for lb in labels)
