"""M14: hands and materials (crafting.py, items.HANDS)."""

import pytest

from read_the_sign import crafting, cycle, features, items, materials, questgen
from read_the_sign.fauna import generate_species
from read_the_sign.flora import generate_flora
from read_the_sign.scenes import WorldScene, start_scene
from read_the_sign.state import RunState
from read_the_sign.world import World


@pytest.fixture(autouse=True)
def flags(monkeypatch):
    monkeypatch.setenv("READ_THE_SIGN_FEATURES", "-landing")
    features.configure(None)
    yield
    monkeypatch.delenv("READ_THE_SIGN_FEATURES")
    features.configure(None)


def land() -> WorldScene:
    state = RunState(build_seed=17, event_seed=4)
    scene = start_scene(state, lambda _t: None)
    scene = scene.actions()[0].run() or scene
    ws = scene.actions()[0].run()
    assert isinstance(ws, WorldScene)
    ws.state.inventory.clear()
    return ws


def mat(name: str, **props) -> dict:
    return {"id": "material", "mat": f"m:test:{name}", "name": name, "props": props, "rarity": "common", "uses": 1}


def test_thirty_properties_from_the_planet():
    assert len(materials.PROPS) == 30 == len(set(materials.PROPS))
    world = World(41)
    mats = materials.planet_materials(world.seed, generate_flora(world), generate_species(world)) + materials.ancient(world.seed)
    seen = {p for m in mats for p in m.props}
    assert seen <= set(materials.PROPS)
    assert {"magnetic", "conductive", "pigmented", "insulating", "oily"} <= seen  # the new ones really come up


def test_processes_change_qualities():
    cord = crafting.made(crafting.BY_PROCESS["twist"], mat("grass", fibrous=5, nutritious=3), None, 3)
    assert cord["props"]["fibrous"] == 7 and "nutritious" not in cord["props"] and cord["made"]
    essence = crafting.made(crafting.BY_PROCESS["distil"], mat("herb", healing=6, soft=4, bitter=3), None, 3)
    assert essence["props"]["healing"] == 9 and "soft" not in essence["props"]
    meal = crafting.made(crafting.BY_PROCESS["cook"], mat("root", nutritious=6, toxic=3), None, 3)
    assert meal["id"] == "food" and meal["safe"] and meal["food"] >= 5
    bad = crafting.made(crafting.BY_PROCESS["cook"], {**mat("pod", nutritious=4, toxic=8), "mat": "m:p3"}, None, 3)
    assert not bad["safe"] and bad["plant"] == "p3"  # still poison: eating it is eating the plant


def test_what_you_can_do_depends_on_fire_and_hands():
    ws = land()
    st = ws.state
    st.inventory += [mat("herb", healing=6, bitter=3), mat("root", nutritious=6)]
    keys = {c.key for c in crafting.possible(ws)}
    fire = bool(crafting.fire_here(ws))
    assert ("cook" in keys) == fire and "distil" not in keys
    vessel = items.make("vessel", "common")
    st.inventory += [vessel, items.make("firekit", "common")]
    assert "distil" not in {c.key for c in crafting.possible(ws)}  # a vessel in the pack is not a vessel in hand
    items.hold(st.inventory, vessel)
    keys = {c.key for c in crafting.possible(ws)}
    assert {"cook", "distil", "salve"} <= keys


def test_making_a_tool_uses_up_what_it_is_made_of():
    ws = land()
    st = ws.state
    glass, hard = mat("glass", sharp=7, brittle=4), mat("bone", hard=6, dense=4)
    st.inventory += [glass, hard]
    craft = next(c for c in crafting.possible(ws) if c.key == "blade")
    assert set(map(id, craft.used)) == {id(glass), id(hard)}
    enc = cycle.work(ws, [craft])
    enc.options[0].resolve(4)
    assert glass not in st.inventory and hard not in st.inventory
    assert any(i["id"] == "blade" for i in st.inventory)


def test_two_hands():
    inv = [items.make("blade", "common"), items.make("lantern", "common"), items.make("spyglass", "common")]
    assert items.bonus(inv, "spyglass") > 0  # in the pack, a free hand takes it up
    items.hold(inv, inv[0])
    items.hold(inv, inv[1])
    assert items.free_hands(inv) == 0 and items.bonus(inv, "spyglass") == 0
    back = items.hold(inv, inv[2])
    assert back is inv[0] and not inv[0].get("held") and items.in_hand(inv, "spyglass")
    assert items.bonus(inv + [items.make("boots", "common")], "boots") > 0  # worn, not held


def test_a_fight_takes_up_the_blade():
    from read_the_sign.life import CombatScene

    ws = land()
    blade = items.make("blade", "common")
    ws.state.inventory.append(blade)
    sp = next(iter(ws.species.values()))
    said = []
    CombatScene(ws.state, said.append, {"id": "c1", "species": sp.id, "hp": 9, "pos": list(ws.pos)}, sp, ws, ambush=False)
    assert blade.get("held") and any("take up" in s for s in said)


def test_held_tools_open_verbs():
    ws = land()
    st = ws.state
    lm = next(m for m in ws.world.landmarks.values() if m.kind == "ruin")
    from read_the_sign import depths

    assert depths.light(st.inventory)[1] == "in the dark"  # the lantern's work is down under the ruins now (M16)
    lantern = items.make("lantern", "common")
    st.inventory.append(lantern)
    items.hold(st.inventory, lantern)
    assert depths.light(st.inventory)[1] == "by lantern light"
    assert "lantern light" in depths.entry(ws, lm).options[0].label


def test_quests_ask_for_the_new_qualities_and_ruins_hold_them():
    wanted = set()
    for build in (3, 17, 41, 58, 77):
        world = World(build)
        f = questgen.Facts(world, generate_species(world))
        import random

        for pr in questgen.problems(f, random.Random(2)):
            for fx in pr.fixes:
                for n in fx.needs:
                    if n.key[0] == "have":
                        wanted |= {p for p, _v in n.key[1:]}
        if f.ancient:
            assert any(m.kind == "ancient" for m in f.materials)
    assert wanted & {"numbing", "insulating", "fermentable", "sweet", "dense", "conductive", "pigmented"}
