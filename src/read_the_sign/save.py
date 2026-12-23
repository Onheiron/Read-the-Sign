"""Saving and loading runs as JSON files."""

from __future__ import annotations

import json
import os
from pathlib import Path

from .state import RunState

SAVE_VERSION = 1


def default_save_dir() -> Path:
    env = os.environ.get("READ_THE_SIGN_SAVE_DIR")
    if env:
        return Path(env)
    return Path.home() / ".read-the-sign" / "saves"


def erase_all(folder: Path, also: Path | None = None) -> int:
    """A full reset: remove every file the game writes in its save folder (the ship's profile, the run in progress,
    planet runs), and `also` (a run saved elsewhere). Nothing else is touched. Returns how many files went."""
    gone = 0
    paths = []
    if folder.is_dir():
        paths += [p for p in folder.iterdir() if p.is_file() and (p.name in ("profile.json", "current.json", "settings.json")
                  or (p.name.startswith("planet-") and p.suffix == ".json") or p.name.endswith((".json.tmp", ".tale.log", ".sim.pickle")))]
    if also is not None and also.is_file() and also not in paths:
        paths.append(also)
    for p in paths:
        p.unlink()
        gone += 1
    return gone


def save_run(state: RunState, path: Path) -> None:
    """Write the run atomically: a crash mid-write never leaves half a save."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    payload = {"version": SAVE_VERSION, "run": state.to_dict()}
    tmp.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    tmp.replace(path)
    from .sim import store

    store.save(state, path)  # M44: the living world, at most once a game day


def load_run(path: Path) -> RunState:
    payload = json.loads(path.read_text(encoding="utf-8"))
    version = payload.get("version")
    if version != SAVE_VERSION:
        raise ValueError(f"Unsupported save version: {version!r}")
    state = RunState.from_dict(payload["run"])
    from .sim import store

    store.remember(state, path)  # M44: where its living world is kept
    return state
