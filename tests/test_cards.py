"""The cards of what you know of a plant or a beast (hud_cards.py)."""

import pathlib
import tempfile

from read_the_sign import hud_cards, marks
from read_the_sign.game import Game
from read_the_sign.hud import Hud
from read_the_sign.scenes import start_scene
from read_the_sign.state import RunState


def _text(rows):
    return "\n".join("".join(t.text if hasattr(t, "text") else marks.plain(t) for t, _ in r) for r in rows)


def _run():
    hud = Hud(110, 34)
    st = RunState(build_seed=4004, event_seed=5497)
    g = Game(st, pathlib.Path(tempfile.mkdtemp()) / "r.json", scene=start_scene(st, hud.write))
    hud.start(g)
    for _ in range(60):
        hud.key("ENTER")
    return hud.world()


def test_a_plant_card_sets_its_land_apart_and_says_what_you_do_not_know():
    ws = _run()
    pid = next(k for k in ws.state.codex if k in {p.id for p in ws.flora})
    p = next(x for x in ws.flora if x.id == pid)
    text = _text(hud_cards.plant(ws, pid, 100))
    assert "GROWS IN" in text and all(b in text for b in p.biomes)
    if f"safe:{pid}" not in ws.state.knowledge and f"poison:{pid}" not in ws.state.knowledge:
        assert "UNTRIED" in text
    if f"lore:{pid}" not in ws.state.knowledge:
        assert "gather it, or ask a healer" in text
    ws.state.knowledge += [f"poison:{pid}", f"lore:{pid}"]
    text = _text(hud_cards.plant(ws, pid, 60))
    assert "POISON" in text and "▰" in text  # its qualities as bars once you know them


def test_an_animal_card_tells_its_senses_and_its_temper():
    ws = _run()
    key = next(k for k in ws.state.codex if k.startswith("animal:"))
    text = _text(hud_cards.animal(ws, key.split(":", 1)[1], 100))
    assert "SENSES" in text and "LIVES IN" in text
    assert any(w in text for w in ("DANGEROUS", "WARY", "SHY"))
