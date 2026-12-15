import random

import pytest

from read_the_sign import cards, features
from read_the_sign.character import Character
from read_the_sign.fauna import generate_species
from read_the_sign.game import Game
from read_the_sign.life import CardOfferScene, CombatScene
from read_the_sign.races import generate_races
from read_the_sign.scenes import WorldScene, start_scene
from read_the_sign.state import RunState
from read_the_sign.world import World


@pytest.fixture(autouse=True)
def life_on(monkeypatch):
    monkeypatch.setenv("READ_THE_SIGN_FEATURES", "life,-loot,-survival,-alien,-peoples")
    features.configure(None)
    yield
    monkeypatch.delenv("READ_THE_SIGN_FEATURES")
    features.configure(None)


def landed(tmp_path, seed=2, event=5):
    state = RunState(build_seed=seed, event_seed=event)
    out: list[str] = []
    scene = start_scene(state, out.append)
    scene = scene.actions()[0].run() or scene
    scene = scene.actions()[0].run()
    assert isinstance(scene, WorldScene)
    return state, scene, out


def test_species_and_village():
    w = World(2)
    species = generate_species(w)
    assert len(species) == 10
    assert all(s.biomes for s in species)
    assert w.village is not None and w.landmarks[w.village.pos].kind == "village"


def test_card_offer_rules():
    lang = World(1).language
    c = Character.create("A", generate_races(1, lang)[0])
    for seed in range(30):
        offer = cards.offer("rare", c, random.Random(seed))
        ids = [cid for cid, _ in offer]
        assert len(ids) == len(set(ids)) == c.choices
        assert any(r == "rare" for _, r in offer)
        assert all(cards.RARITIES.index(r) >= cards.RARITIES.index(cards.BY_ID[cid].min_rarity) for cid, r in offer)


def test_cards_apply_and_scale():
    lang = World(1).language
    c = Character.create("A", generate_races(1, lang)[0])
    vigor = c.stats["Vigor"]
    cards.apply(c, "strong_back", "epic")
    assert c.stats["Vigor"] == vigor + 4  # 1 x 3.5 rounded
    att = c.stats["Attention"]
    cards.apply(c, "berserker", "uncommon")
    assert c.stats["Attention"] == max(1, att - 1)
    assert len(c.cards) == 2


def test_village_gives_a_reward_once(tmp_path):
    state, scene, _ = landed(tmp_path)
    v = scene.world.village
    state.pos = list(v.pos)
    first = scene._arrive(1)
    assert isinstance(first, CardOfferScene)
    back = first.actions()[0].run()
    assert back is scene
    assert len(Character.from_dict(state.character).cards) == 1
    assert not isinstance(scene._arrive(1), CardOfferScene)


def test_fight_to_the_end(tmp_path):
    state, scene, out = landed(tmp_path)
    sp = max(scene.species.values(), key=lambda s: ["small", "medium", "large"].index(s.size))
    k = {"id": "c9", "species": sp.id, "pos": [state.pos[0] + 1, state.pos[1]], "hp": 20}
    state.creatures.append(k)
    fight = CombatScene(state, out.append, k, sp, scene, ambush=False)
    nxt = fight
    for _ in range(60):
        if state.over or nxt is not fight:
            break
        nxt = fight.actions()[0].run() or fight
    assert state.over or isinstance(nxt, CardOfferScene)


def test_random_play_with_life(tmp_path):
    for seed in range(5):
        state, scene, _ = landed(tmp_path, seed=seed, event=seed + 50)
        game = Game(state, tmp_path / "run.json", read=lambda _p: "1", write=lambda _s: None, scene=scene)
        r = random.Random(seed)
        for _ in range(300):
            if state.over:
                break
            actions = game.all_actions()[:-2]  # never save and quit
            nxt = r.choice(actions).run()
            if nxt is not None:
                game.scene = nxt
            game.scene.describe()
            assert state.hp >= 0
