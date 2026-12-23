"""M41: play a run through the HUD itself, as a person would see it, and save a screen of each new kind of moment.

python tools/hud_play.py SYSTEM:PLANET:SITE EVENT OUT_DIR [MAX_KEYS]
A simple player picks with the keys (quest steps first, the best odds, walking on); every screen is drawn, so a crash
or a broken layout shows. The first time a phase, a hint or a panel comes up, OUT_DIR/NN-name.html and .txt are saved
(screenshots with Playwright). Also opens the journal's Quest, the help and the settings once.
"""

from __future__ import annotations

import pathlib
import random
import re
import sys
import tempfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))

from read_the_sign import marks
from read_the_sign.game import Game
from read_the_sign.hud import Hud
from read_the_sign.scenes import start_scene
from read_the_sign.state import RunState

RANK = {"sure": 0, "good odds": 1, "even odds": 2, "poor odds": 3}


def pick(hud: Hud, r: random.Random) -> int:
    labels = [marks.plain(lab) for lab, _ in hud.choices()]
    if labels == ["Continue"]:
        return 0
    scene = type(hud.game.scene).__name__
    quest = hud._quest_labels()

    def first(*words):
        return next((i for i, lab in enumerate(labels) if lab.startswith(words)), None)

    st = hud.game.state
    if scene == "PaceScene":
        return first("Walk") if first("Walk") is not None else 0
    if scene == "FindScene":
        return first("Take") if first("Take") is not None else 0
    rolled = [(RANK.get(m.group(1), 9), i) for i, lab in enumerate(labels)
              if (m := re.search(r", ([a-z ]+odds|sure)\]", lab))]
    for i, lab in enumerate(labels):
        if lab in quest or lab.startswith("Ask ") and "show you how" in lab:
            return i
    if rolled:
        best = min(rolled)
        if best[0] <= 2 or scene not in ("WorldScene",):
            return best[1]
    if scene == "WorldScene":
        go = first("Set out", "Make for", "Go where")
        if st is not None and st.hp * 2 < hud.world().character.hp_max:
            go = first("Go back to your lander") if first("Go back to your lander") is not None else go
        if go is not None and r.random() < 0.7:
            return go
        moves = [i for i, lab in enumerate(labels) if lab[:1] in "←↑→↓↖↗↘↙"]
        return r.choice(moves) if moves else 0
    leave = first("Leave", "Walk on", "Move on", "Back")
    return leave if leave is not None and r.random() < 0.3 else 0


def main() -> None:
    from read_the_sign.system import seeds

    (build, site), event, out = seeds(sys.argv[1]), int(sys.argv[2]), pathlib.Path(sys.argv[3])
    most = int(sys.argv[4]) if len(sys.argv) > 4 else 1500
    out.mkdir(parents=True, exist_ok=True)
    tmp = pathlib.Path(tempfile.mkdtemp())
    hud = Hud(120, 36)
    state = RunState(build_seed=build, event_seed=event, site=site)
    g = Game(state, tmp / "run.json", scene=start_scene(state, hud.write))
    hud.start(g)
    r = random.Random(event)
    seen: set[str] = set()
    n = 0

    def shot(name: str) -> None:
        nonlocal n
        f = hud.draw()
        (out / f"{n:02d}-{name}.html").write_text(f.html())
        (out / f"{n:02d}-{name}.txt").write_text(f.text())
        n += 1

    extras = {"journal": ["J"], "help": ["H"], "settings": ["P", "DOWN", "DOWN", "DOWN", "DOWN"]}
    for step in range(most):
        if not g.running or state.over:
            break
        f = hud.draw()
        phase = hud.page().phase or hud.phase
        names = [f"hint-{hud.hint}"] if hud.hint else []
        names.append(f"phase-{phase or 'none'}")
        if any("on the d20" in marks.plain(lab) and ("risky" in marks.plain(lab) or "controlled" in marks.plain(lab)
                                                      or "desperate" in marks.plain(lab)) for lab, _ in hud.choices()):
            names.append("quest-try")
        if any(w in f.text() for w in ("is telling", "half empty", "tells you:", "says: \"")):  # M42: the living world on screen
            names.append("living")
        for word, name in (("Tend the sick", "tend"), ("Give food to the granary", "give"), ("to walk with you", "companion"),
                           ("Steal food", "steal"), ("Rob ", "rob"), ("knows your face", "face")):  # M44, M45
            if word in f.text():
                names.append(name)
        for name in names:
            if name not in seen:
                seen.add(name)
                shot(name)
        if step > 60 and extras and phase == "CHOOSE":
            name, keys = extras.popitem()
            if name == "settings":
                keys = ["P"] + ["DOWN"] * next(i for i, (lab, _) in enumerate(hud.pause().items) if lab == "Settings")
            for k in keys:
                hud.key(k)
            if name == "settings":
                hud.key("ENTER")
            shot(name)
            while hud.panels:
                hud.key("ESC")
            continue
        assert f.text()
        i = pick(hud, r)
        hud.sel = i
        hud.key("ENTER")
        while hud.panels and type(hud.panels[-1]).__name__ == "Menu" and hud.panels[-1].title == "Are you sure?":
            shot("confirm") if "confirm" not in seen else None
            seen.add("confirm")
            hud.key("DOWN")
            hud.key("ENTER")
        while hud.panels:
            if "note" not in seen:
                seen.add("note")
                shot("note")
            hud.key("ENTER")
    shot("last")
    print(f"{step} keys, {n} screens, over={state.over} day={state.turn // 24}")


if __name__ == "__main__":
    main()
