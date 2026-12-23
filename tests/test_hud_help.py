"""M41 ready to play: the roll read off a label, settings kept, first-time hints, help, a confirm before a deadly choice."""

import pytest
from test_hud import start, to_ground

from read_the_sign import game as game_mod
from read_the_sign.game import Action
from read_the_sign.hud import HelpPanel, Menu
from read_the_sign.hud_help import Settings, risky
from read_the_sign.hud_side import choice_parts, roll_of
from read_the_sign.ui import frame


@pytest.fixture(autouse=True)
def _after():
    yield
    game_mod.UI["hud"] = False
    frame.PLAIN = False


def test_a_roll_is_read_off_its_label():
    lab = "Set the footings (4h, hard, ⚠ critical, desperate, limited effect) [Craft, ⚠ a bad failure could kill you, " \
          "with a rope, good odds] (9+ on the d20)"
    r = roll_of(lab)
    assert (r["stat"], r["odds"], r["need"], r["warn"]) == ("Craft", "good odds", "9", True)
    assert (r["position"], r["effect"], r["helps"]) == ("desperate", "limited", ["with a rope"])
    icon, _, line, pill = choice_parts(lab, True)
    assert icon == "▲" and "Craft · good · 9+" in pill[0] and "[" not in line.text
    assert risky(lab) and not risky("Walk to the village (2h)")


def test_settings_are_kept_and_hints_shown_once(tmp_path):
    s = Settings(tmp_path / "settings.json")
    s.toggle("colour")
    assert frame.PLAIN and not Settings(tmp_path / "settings.json").colour
    hud, g = start(tmp_path)
    to_ground(hud, g)
    hud.draw()
    assert hud.hint and "FIRST TIME" in hud.draw().text()
    shown = hud.hint
    hud.key("ENTER")
    assert shown in Settings(tmp_path / "settings.json").seen


def test_help_and_a_confirm_before_a_deadly_choice(tmp_path):
    hud, g = start(tmp_path)
    to_ground(hud, g)
    hud.key("H")
    assert isinstance(hud.panels[-1], HelpPanel) and "d20" in hud.draw().text()
    hud.key("ESC")
    done = []
    hud._maybe(Action("Climb it (2h; a fall could kill you as you are) [Agility, ⚠ a bad failure could kill you, even odds]",
                      lambda: done.append(1)))
    assert isinstance(hud.panels[-1], Menu) and not done
    hud.key("ESC")
