"""The tale of a run (chronicle.py): the game keeps a plain log of the run and the ship keeps it as a tale."""

from read_the_sign import chronicle, clock
from read_the_sign.game import Game
from read_the_sign.profile import Profile
from read_the_sign.scenes import start_scene
from read_the_sign.ship import LogScene, TaleScene, tale_label
from read_the_sign.state import RunState
from read_the_sign.system import seeds


def test_a_run_is_logged_and_told(tmp_path):
    b, site = seeds("424242:2:0")
    st = RunState(build_seed=b, site=site, event_seed=77)
    picks = iter(["1"] * 12 + ["999"])
    save = tmp_path / "current.json"
    chronicle.BUFFER.clear()
    g = Game(st, save, read=lambda _p: next(picks, "999"), write=lambda _t: None, scene=start_scene(st, lambda _t: None))
    try:
        for _ in range(12):
            g.step()
    finally:
        clock.use_planet(None)
    log = chronicle.log_path(save).read_text()
    assert "> 1" in log and "== " in log
    tale = chronicle.finish(save)
    assert tale and not chronicle.log_path(save).exists()
    assert " roll " not in tale and "  1. " not in tale


def test_the_ship_log_reads_tales_only_when_asked():
    class Ship:
        profile = Profile(tales=[{"avatar": "Hoykhop", "site": "Khina", "planet": "Osegu", "ending": "mended",
                                  "title": "Provider of Khina", "days": 15, "epoch": 40, "text": "THE END. Water came."}])
        write = staticmethod(lambda _t: None)

    log = LogScene(Ship())
    labels = [a.label for a in log.actions()]
    assert labels[1] == tale_label(Ship.profile.tales[0]) and "won as Provider of Khina" in labels[1]
    tale = log.actions()[1].run()
    assert isinstance(tale, TaleScene) and "Water came" in tale.describe()
