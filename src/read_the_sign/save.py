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


def save_run(state: RunState, path: Path) -> None:
    """Write the run atomically: a crash mid-write never leaves half a save."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    payload = {"version": SAVE_VERSION, "run": state.to_dict()}
    tmp.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    tmp.replace(path)


def load_run(path: Path) -> RunState:
    payload = json.loads(path.read_text(encoding="utf-8"))
    version = payload.get("version")
    if version != SAVE_VERSION:
        raise ValueError(f"Unsupported save version: {version!r}")
    return RunState.from_dict(payload["run"])
