"""Play a run in the HUD with scripted keys and save the screens (text and HTML) for screenshots.

python tools/hud_shot.py BUILD EVENT OUT_DIR KEYS...   e.g. ENTER DOWN ENTER J
Every key after a "shot" key ("@") saves a screen: OUT_DIR/screen-N.html and .txt.
"""

from __future__ import annotations

import pathlib
import sys
import tempfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))

from read_the_sign.game import Game
from read_the_sign.hud import Hud
from read_the_sign.scenes import start_scene
from read_the_sign.state import RunState


def main() -> None:
    from read_the_sign.system import seeds

    (build, site), event, out = seeds(sys.argv[1]), int(sys.argv[2]), pathlib.Path(sys.argv[3])
    keys = sys.argv[4:]
    out.mkdir(parents=True, exist_ok=True)
    hud = Hud(110, 34)
    state = RunState(build_seed=build, event_seed=event, site=site)
    g = Game(state, pathlib.Path(tempfile.mkdtemp()) / "run.json", scene=start_scene(state, hud.write))
    hud.start(g)
    n = 0
    for k in keys:
        if k == "@":
            f = hud.draw()
            (out / f"screen-{n}.html").write_text(f.html())
            (out / f"screen-{n}.txt").write_text(f.text())
            n += 1
            continue
        hud.key(k)
        if not g.running:
            break


if __name__ == "__main__":
    main()
