import random

import pytest

from read_the_sign import features, items, pack, survival
from read_the_sign.character import Character
from read_the_sign.flora import generate_flora
from read_the_sign.game import Game
from read_the_sign.races import generate_races
from read_the_sign.scenes import WorldScene, start_scene
from read_the_sign.state import RunState
from read_the_sign.world import World


@pytest.fixture(autouse=True)
def flags(monkeypatch):
    monkeypatch.setenv("READ_THE_SIGN_FEATURES", "loot,survival")
    features.configure(None)
    yield
    monkeypatch.delenv("READ_THE_SIGN_FEATURES")
    features.configure(None)


def state_with_character():
    w = World(3)
    race = generate_races(1, w.language)[0]
    return RunState(build_seed=3, event_seed=7, character=Character.create("Tess", race).to_dict(), pos=list(w.start))


def test_new_body_is_weaker_for_the_first_days():
    st = state_with_character()
    base = Character.from_dict(st.character)
    assert survival.effective(st).stats["Vigor"] == max(1, base.stats["Vigor"] - 2)
    st.turn = 24 * 5
    assert survival.effective(st).stats == base.stats
    st.turn = 0
    st.reputation = 1  # back on a planet you know: the body settles in a day
    st.turn = 24
    assert survival.effective(st, 1).stats == base.stats


def test_hunger_and_tiredness_drain_and_starving_hurts():
    st = state_with_character()
    st.character["stats"]["Endurance"] = 3  # a middling body: 1 energy every 3 hours
    st.hp = 20
    lines = survival.drain(st, 24)
    assert st.food == 4 and st.energy == 2
    assert any("tired" in line or "exhausted" in line for line in lines)
    survival.drain(st, 24)
    assert st.food == 0 and st.hp < 20
    slept = state_with_character()
    survival.drain(slept, 8, sleeping=True)
    assert slept.energy == 10 and slept.food >= 9


def test_items_scale_with_rarity_and_fill_the_pack():
    assert items.amount("blade", "common") < items.amount("blade", "epic")
    st = state_with_character()
    out = []
    for _ in range(items.PACK_SIZE):
        assert pack.add_item(st, out.append, items.make("rope", "common"))
    assert not pack.add_item(st, out.append, items.make("rope", "common"))
    st.inventory.append(items.make("satchel", "common"))
    assert items.capacity(st.inventory) > items.PACK_SIZE
    r = random.Random(1)
    assert all(items.roll_item("ruin", r)["id"] in items.LOOT_TABLES["ruin"] for _ in range(50))


def test_eating_poison_teaches_you():
    w = World(3)
    flora = generate_flora(w)
    bad = next(p for p in flora if not p.edible)
    st = state_with_character()
    st.hp = 20
    st.inventory.append(pack.food_from_plant(bad, st))
    out = []
    scene = pack.PackScene(st, out.append, None, flora)
    scene.actions()[0].run()
    assert st.hp == 20 - bad.harm
    assert f"poison:{bad.id}" in st.knowledge and not st.inventory


def test_landing_gives_rations_and_talk_gives_knowledge_once_a_day(tmp_path):
    st = RunState(build_seed=3, event_seed=7)
    out = []
    game = Game(st, tmp_path / "run.json", read=lambda _p: "1", write=out.append, scene=start_scene(st, out.append))
    game.step()
    game.step()
    scene = game.scene
    assert isinstance(scene, WorldScene)
    assert st.inventory and st.inventory[0]["id"] == "rations"
    assert any("Open your pack" == a.label for a in scene.actions())
    town = next(lm for lm in scene.world.landmarks.values() if lm.kind in ("village", "town"))
    st.pos = list(town.pos)
    st.claimed.append(f"village:{town.pos}")
    st.rolls = []
    scene._new_roll()
    from read_the_sign import cycle

    def talk():
        enc = cycle.place_encounter(scene)
        talk = [o for o in enc.options if o.label.startswith("Talk to the")]
        return talk and [o for o in talk[0].resolve(0).enc.options if o.label.startswith("Ask for news")]

    assert talk()
    known = len(st.knowledge)
    talk()[0].resolve(2)
    assert len(st.knowledge) > known
    assert not talk()


def test_a_find_offers_choices_like_an_egg(tmp_path):
    from read_the_sign import finds
    from read_the_sign.cards import RARITIES

    st = RunState(build_seed=3, event_seed=7)
    out = []
    game = Game(st, tmp_path / "run.json", read=lambda _p: "1", write=out.append, scene=start_scene(st, out.append))
    game.step()
    game.step()
    scene = game.scene
    for rarity in ("common", "rare", "legendary"):
        opts = finds.build(scene, "wild", rarity, random.Random(rarity))
        assert len(opts) >= 2
        assert opts[0]["rarity"] == rarity or RARITIES.index(opts[0]["rarity"]) > RARITIES.index(rarity)
        assert [RARITIES.index(o["rarity"]) for o in opts] == sorted((RARITIES.index(o["rarity"]) for o in opts), reverse=True)
        assert len({finds.describe(o) for o in opts}) == len(opts)
    scene.queue_find("ruin", "test-find", "A test.")
    find = scene.resume()
    assert isinstance(find, finds.FindScene)
    labels = [a.label for a in find.actions()]
    assert any(label.startswith("Roll again") for label in labels) and any(label.startswith("Leave it") for label in labels)
    before = len(st.inventory) + len(st.knowledge)
    find.actions()[0].run()
    assert len(st.inventory) + len(st.knowledge) > before
