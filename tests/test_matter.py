"""M43 matter that behaves like matter: size, weight, form; jobs; hafting, forging, breaking; plants that fight bare hands."""

from types import SimpleNamespace

from read_the_sign import features, matter, prep


def _on(monkeypatch):
    monkeypatch.setitem(features.DEFAULTS, "matter", True)


def mat(name, **props):
    return {"id": "material", "mat": f"m:{name}", "name": name, "props": props, "rarity": "common", "uses": 1}


def test_a_tiny_sharp_thing_will_not_dig(monkeypatch):
    _on(monkeypatch)
    teeth = mat("ring-mouthed gub teeth", sharp=7, hard=5)
    teeth["body"] = {"form": "tooth", "size": 1, "kg": 0.01}
    plate = mat("plate of Ancient metal", hard=7, dense=7)
    plate["body"] = {"form": "plate", "size": 5, "kg": 9.0}
    pick = mat("pick of chitin on a bone haft", hard=6, sharp=5)
    pick["body"] = {"form": "tool", "size": 3, "kg": 1.2}
    job = matter.job_of("Find something hard and sharp, to dig a new well upstream", [("hard", 4), ("sharp", 4)])
    assert job == "tool"
    assert "prick" in matter.unfit(teeth, job)
    assert "heavy" in matter.unfit(plate, job)
    assert matter.unfit(pick, job) == ""
    got = prep.choices([teeth, plate, pick], [("hard", 4), ("sharp", 4)], 1, job)
    assert got == [[pick]]


def test_a_handful_of_leaves_will_not_cover_it(monkeypatch):
    _on(monkeypatch)
    leaf = mat("teal moss leaves", waterproof=6)
    leaf["body"] = {"form": "leaf", "size": 2, "kg": 0.02}
    hide = mat("six-legged hide", waterproof=5, soft=4)
    hide["body"] = {"form": "sheet", "size": 5, "kg": 4.0}
    assert matter.job_of("Find something waterproof, to patch the roof of the granary") == "cover"
    assert matter.unfit(leaf, "cover") and not matter.unfit(hide, "cover")


def test_bodies_are_read_from_what_a_thing_is():
    b = matter.body(mat("spiny thoa spines", sharp=6))
    assert b["form"] == "spine" and b["size"] <= 2
    assert matter.body(mat("plate of Ancient metal", hard=7, dense=7))["kg"] >= 9


def test_a_head_is_hafted_into_a_tool(monkeypatch):
    _on(monkeypatch)
    claw = mat("spade-clawed vok claws", sharp=6, hard=5)
    claw["body"] = {"form": "claw", "size": 3, "kg": 0.2}
    bone = mat("long-legged vok long bones", hard=5, dense=3)
    sinew = mat("thin-limbed vok sinew", fibrous=5, elastic=5)
    st = SimpleNamespace(inventory=[claw, bone, sinew])
    scene = SimpleNamespace(state=st, world=SimpleNamespace(landmarks={}, camps=()), pos=(0, 0), saga=None)
    work = [c for c in matter.crafts(scene) if c.key == "haft"]
    assert work
    tool = work[0].result(3)
    assert matter.unfit(tool, "tool") == "" and tool["props"]["sharp"] >= 5


def test_a_stinging_plant_hurts_bare_hands():
    p = SimpleNamespace(trait="their spines glow at dusk", texture="hairy")
    assert matter.guard(p, {}) == "prick"
    assert matter.guard(SimpleNamespace(trait="their leaves hum", texture="velvety"), {}) == ""
