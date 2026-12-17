"""M10, the HUD: a fixed screen driven by keys (no terminal needed: keys are fed in, frames read back)."""

import pytest

from read_the_sign import game as game_mod
from read_the_sign.game import Game
from read_the_sign.hud import Hud
from read_the_sign.hud_panels import Backpack, Journal
from read_the_sign.scenes import start_scene
from read_the_sign.state import RunState
from read_the_sign.ui.term import parse


@pytest.fixture(autouse=True)
def _plain_text_after():
    yield
    game_mod.UI["hud"] = False


def start(tmp_path, build=4411, event=7203) -> tuple[Hud, Game]:
    hud = Hud(110, 34)
    state = RunState(build_seed=build, event_seed=event)
    g = Game(state, tmp_path / "run.json", scene=start_scene(state, hud.write))
    hud.start(g)
    return hud, g


def to_ground(hud: Hud, g: Game) -> None:
    """Enter through creation, the landing, its loot, until the world scene asks where to go."""
    from read_the_sign.scenes import WorldScene

    for _ in range(40):
        if isinstance(g.scene, WorldScene) and len(hud.pages) == 1:
            return
        hud.key("ENTER")
    raise AssertionError("never reached the ground")


def test_keys_are_parsed():
    assert parse("\x1b[A\x1b[B\r") == ["UP", "DOWN", "ENTER"]
    assert parse("\x1b[6~j") == ["PGDN", "j"]
    assert parse("\x1b") == ["ESC"]


def test_screen_has_a_frame_a_title_and_choices(tmp_path):
    hud, _g = start(tmp_path)
    text = hud.draw().text()
    assert text.startswith("╭") and "▸ " in text and "P pause" in text
    hud.key("DOWN")
    assert hud.sel == 1


def test_the_way_is_told_in_pages_by_phase(tmp_path):
    hud, g = start(tmp_path)
    to_ground(hud, g)
    first = hud.draw().text().splitlines()[0]
    assert "CHOOSE" in first
    assert "Save" not in hud.draw().text()  # saving lives in the pause menu
    hud.key("ENTER")  # where
    hud.key("ENTER")  # how
    phases = [p.phase for p in hud.pages]
    assert phases[0] == "MOVE" and "SOLVE" in phases or phases[-1] in ("SOLVE", "CHOOSE")


def test_pause_journal_backpack_and_explain(tmp_path):
    hud, g = start(tmp_path)
    to_ground(hud, g)
    hud.key("P")
    assert "Save and quit" in hud.draw().text()
    hud.key("ESC")
    hud.key("J")
    assert isinstance(hud.panels[-1], Journal)
    for _ in range(5):
        hud.key("RIGHT")
        assert "Journal" in hud.draw().text()
    hud.key("ESC")
    hud.key("B")
    assert isinstance(hud.panels[-1], Backpack) and "Backpack" in hud.draw().text()
    hud.key("ESC")
    assert not hud.panels
    hud.key("E")
    if hud.explain is not None:
        assert ">" in hud.draw().text()
        hud.key("ENTER")
        assert hud.panels
    else:
        assert hud.panels  # "nothing here you could say more about"


def test_quest_text_moves_to_the_journal(tmp_path):
    hud, g = start(tmp_path)
    to_ground(hud, g)
    assert "What you know" not in hud.draw().text()
    hud.key("J")
    while hud.panels[-1].tab != 2:
        hud.key("RIGHT")
    assert "GOAL" in hud.draw().text()


def test_enter_sent_as_cr_lf_is_one_key():
    assert parse("\r\n") == ["ENTER"]
    assert parse("\r\r") == ["ENTER", "ENTER"]


def test_words_of_the_text_are_coloured_by_kind(tmp_path):
    hud, _g = start(tmp_path)
    lines = ["Hills rise to the north, 3h away."]
    styles = {lines[0][a:b].lower(): st for a, b, st in hud._marks(lines)[0]}
    assert styles["north"] == "D" and styles["hills"] == "L" and styles["3h"] == "T"


def test_a_name_cut_over_two_lines_is_one_word():
    from read_the_sign.hud import _locate, _name_rx

    lines = ["more grass to the north, zeguu", "  trees to the southeast."]
    (parts, tag), = _locate(lines, [(_name_rx("zeguu trees"), "plant")])
    assert tag == "plant" and parts == [(0, 25, 30), (1, 2, 7)]


def test_full_reset_erases_every_save_and_closes(tmp_path, monkeypatch):
    monkeypatch.setenv("READ_THE_SIGN_SAVE_DIR", str(tmp_path / "saves"))
    saves = tmp_path / "saves"
    saves.mkdir()
    for name in ("profile.json", "current.json", "planet-12.json", "notes.txt"):
        (saves / name).write_text("{}")
    hud, g = start(tmp_path)
    hud.key("P")
    erase = next(i for i, (lab, _r) in enumerate(hud.panels[-1].items) if lab.startswith("Erase"))
    hud.panels[-1].sel = erase
    hud.key("ENTER")
    assert hud.panels[-1].items[0][0] == "No, go back"  # asks first, and "no" is where the cursor stands
    hud.key("DOWN")
    hud.key("ENTER")
    assert not g.running and sorted(p.name for p in saves.iterdir()) == ["notes.txt"]
