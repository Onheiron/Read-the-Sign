"""M44 the living world kept beside the save (Carlo's plan: "load fast"): rebuilding a 60-day site from its seed takes a few
seconds, so the sim is pickled next to the run (`<save>.sim.pickle`) at most once a game day, and the next load starts from it
and runs on only the hours since. What you did (`Sim.acts`) must agree with the save's; otherwise the world is rebuilt.

`save(state, path)` is called by `save.save_run`; `remember(state, path)` by `save.load_run`; `load(state, world, species, flora)`
by `play.of`. Nothing of the world itself is pickled (its map, beasts and plants are rebuilt by the game anyway)."""

from __future__ import annotations

import pickle
from pathlib import Path

_LIVE: dict[int, object] = {}  # event seed -> the sim playing now
_PATHS: dict[int, Path] = {}  # event seed -> the save it belongs to
_KEPT: dict[int, int] = {}  # event seed -> the hour it was last pickled at
EVERY = 24
DROP = ("world", "flora", "species", "teller", "_routes")


def sim_path(path: Path) -> Path:
    return path.with_name(path.stem + ".sim.pickle")


def live(state, sim) -> None:
    _LIVE[state.event_seed] = sim


def remember(state, path: Path) -> None:
    _PATHS[state.event_seed] = Path(path)


def save(state, path: Path) -> None:
    sim = _LIVE.get(state.event_seed)
    _PATHS[state.event_seed] = Path(path)
    if sim is None or sim.t - _KEPT.get(state.event_seed, -EVERY) < EVERY:
        return
    keep = {k: v for k, v in sim.__dict__.items() if k not in DROP}
    try:
        tmp = sim_path(path).with_suffix(".tmp")
        tmp.write_bytes(pickle.dumps({"seed": state.event_seed, "site": list(state.site or []), "sim": keep}, protocol=4))
        tmp.replace(sim_path(path))
        _KEPT[state.event_seed] = sim.t
    except (OSError, pickle.PicklingError, TypeError, AttributeError):
        pass


def load(state, world, species, flora, acts: list):
    """The kept sim, if it belongs to this run and agrees with what you did; else None."""
    from .engine import Sim

    path = _PATHS.get(state.event_seed)
    if path is None or not sim_path(path).is_file():
        return None
    try:
        data = pickle.loads(sim_path(path).read_bytes())
    except (OSError, pickle.UnpicklingError, EOFError, AttributeError, ImportError, ValueError):
        return None
    keep = data.get("sim", {})
    if data.get("seed") != state.event_seed or data.get("site") != list(state.site or []) or keep.get("t", 1 << 30) > state.turn:
        return None
    done = keep.get("acts", [])
    if [list(a) for a in acts[: len(done)]] != [list(a) for a in done] or any(a[0] < keep["t"] for a in acts[len(done):]):
        return None
    sim = Sim.__new__(Sim)
    sim.__dict__.update(keep)
    sim.world, sim.flora, sim._routes = world, list(flora), {}
    sim.species = {s.id: s for s in species if s.id != "machine"}
    sim.acts = [list(a) for a in acts]
    sim._done_acts = len(done)
    _KEPT[state.event_seed] = sim.t
    return sim
