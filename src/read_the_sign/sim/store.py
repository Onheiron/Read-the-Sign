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
_BASE: dict[int, Path] = {}  # M45: event seed -> the site's world as this landing found it
folder: Path | None = None  # M45: where the ship keeps its sites' worlds (set by the ship)
EVERY = 24
DROP = ("world", "flora", "species", "teller", "_routes")


def sim_path(path: Path) -> Path:
    return path.with_name(path.stem + ".sim.pickle")


def base_path(path: Path) -> Path:
    return path.with_name(path.stem + ".base.sim.pickle")


def site_path(build_seed: int) -> Path | None:
    return folder / f"site-{build_seed}.sim.pickle" if folder is not None else None


def live(state, sim) -> None:
    _LIVE[state.event_seed] = sim


def remember(state, path: Path) -> None:
    _PATHS[state.event_seed] = Path(path)
    if base_path(Path(path)).is_file():
        _BASE[state.event_seed] = base_path(Path(path))


def save(state, path: Path) -> None:
    sim = _LIVE.get(state.event_seed)
    _PATHS[state.event_seed] = Path(path)
    if sim is None or sim.t - _KEPT.get(state.event_seed, -EVERY) < EVERY:
        return
    if _write(sim_path(path), {"seed": state.event_seed, "site": list(state.site or []), "sim": _keep(sim)}):
        _KEPT[state.event_seed] = sim.t


def _keep(sim) -> dict:
    return {k: v for k, v in sim.__dict__.items() if k not in DROP}


def _write(path: Path, data: dict) -> bool:
    try:
        tmp = path.with_suffix(".tmp")
        tmp.write_bytes(pickle.dumps(data, protocol=4))
        tmp.replace(path)
        return True
    except (OSError, pickle.PicklingError, TypeError, AttributeError):
        return False


def _read(path: Path | None) -> dict | None:
    if path is None or not path.is_file():
        return None
    try:
        return pickle.loads(path.read_bytes())
    except (OSError, pickle.UnpicklingError, EOFError, AttributeError, ImportError, ValueError):
        return None


def _rebuild(keep: dict, world, species, flora):
    from .engine import Sim

    sim = Sim.__new__(Sim)
    sim.__dict__.update(keep)
    sim.world, sim.flora, sim._routes = world, list(flora), {}
    sim.species = {s.id: s for s in species if s.id != "machine"}
    sim.defaults()
    return sim


def start(world, species, flora, event_seed: int):
    """The world of a landing as it begins: the site's own, taken up again (M45), or a new one from the seed."""
    from .engine import Sim

    data = _read(_BASE.get(event_seed))
    if data is not None and data.get("seed") == event_seed:
        return _rebuild(data["sim"], world, species, flora)
    return Sim(world, species, flora, event_seed)


def load(state, world, species, flora, acts: list):
    """The kept sim, if it belongs to this run and agrees with what you did; else None."""
    path = _PATHS.get(state.event_seed)
    data = _read(sim_path(path) if path is not None else None)
    if data is None:
        return None
    keep = data.get("sim", {})
    if (data.get("seed") != state.event_seed or data.get("site") != list(state.site or [])
            or keep.get("t", 1 << 30) - keep.get("base", 0) > state.turn):
        return None
    done = keep.get("acts", [])
    if [list(a) for a in acts[: len(done)]] != [list(a) for a in done] or any(a[0] < keep["t"] for a in acts[len(done):]):
        return None
    sim = _rebuild(keep, world, species, flora)
    sim.acts = [list(a) for a in acts]
    sim._done_acts = len(done)
    _KEPT[state.event_seed] = sim.t
    return sim


# ---------------------------------------------------------------------------------------------------- M45 between landings
def keep_site(state, world, epoch: float) -> None:
    """A landing is over: its site's world is kept for the next one (not when recalled: nothing of it stays)."""
    from .. import clock
    from . import years

    path = site_path(state.build_seed)
    if path is None or state.ending == "recalled" or world.planet is None or not world.cultures:
        return
    sim = _LIVE.get(state.event_seed)
    if sim is None:
        from ..fauna import generate_species
        from ..flora import generate_flora

        species, flora = generate_species(world), generate_flora(world)
        acts = [list(a) for a in (state.sim or {}).get("acts", [])]
        sim = load(state, world, species, flora, acts)
        if sim is None:
            if not acts and not (state.sim or {}).get("told"):
                return  # the living world never came into play
            sim = start(world, species, flora, state.event_seed)
            sim.acts = acts
    old = (clock._planet, clock._offset)
    offset = clock.year_offset(state.event_seed)
    clock.use_planet(world.planet, offset)
    try:
        sim.run(state.turn)
        years.depart(sim, state.avatar_id)
        from . import fame

        fame.record(folder, state, world, sim, epoch)  # M47: word of it goes to the planet's other sites
        sim.acts, sim._done_acts, sim.protected = [], 0, set()
        before = _read(path) or {}
        kept = dict(before.get("known", {}))  # M47: what each body knew of the folk here (sim/known.py)
        if state.avatar_id and state.folk_known:
            kept[state.avatar_id] = state.folk_known
        _write(path, {"epoch": epoch, "offset": offset, "sim": _keep(sim), "known": kept})
    finally:
        clock._planet, clock._offset = old
    _LIVE.pop(state.event_seed, None)


def advance(state, world, species, flora, epoch: float, run_path: Path) -> list[str]:
    """A landing begins on a site the ship has seen: its world is taken up where the last landing left it and lives
    through the days that went by (years.py). Kept as this landing's start (`base_path`); returns the news."""
    from .. import clock
    from . import fame, known, years

    data = _read(site_path(state.build_seed))
    _BASE.pop(state.event_seed, None)
    if world.planet is None or not world.cultures:
        return []
    if data is None:  # a site never landed on: only word of you from the planet's other sites can be waiting here
        if not fame.path_for(folder, list(state.site or [])) or not fame._load(fame.path_for(folder, list(state.site or []))):
            return []
        old = (clock._planet, clock._offset)
        clock.use_planet(world.planet, clock.year_offset(state.event_seed))
        try:
            from .engine import Sim

            sim = Sim(world, [s for s in species if s.id != "machine"], flora, state.event_seed)
            news = fame.spread(folder, state, world, sim, -1.0)
            if not news:
                return []
            years.arrive_as(sim, state.avatar_id)
        finally:
            clock._planet, clock._offset = old
        sim.base, sim.acts, sim._done_acts = sim.t, [], 0
        path = base_path(Path(run_path))
        if _write(path, {"seed": state.event_seed, "sim": _keep(sim)}):
            _BASE[state.event_seed] = path
        return news
    sim = _rebuild(data["sim"], world, [s for s in species if s.id != "machine"], flora)
    known.carried(state, data.get("known", {}).get(state.avatar_id, {}))  # M47: what this body knew here before
    old = (clock._planet, clock._offset)
    clock.use_planet(world.planet, data.get("offset", 0.0))
    try:
        early = years.reconcile(sim, world)
        alive = {p.id for p in sim.people.values() if p.alive}
        count, since = len(sim.people), sim.t
        years.pass_time(sim, max(0.0, epoch - data.get("epoch", epoch)))
        years.heirs(sim)
        news = years.digest(sim, state.avatar_id, alive, count, early, since)
        news += years.reconcile(sim, world)
        years.heirs(sim)
        news += fame.spread(folder, state, world, sim, data.get("epoch", 0.0))  # M47: word from the planet's other sites
        years.arrive_as(sim, state.avatar_id)
    finally:
        clock._planet, clock._offset = old
    sim.base, sim.seed, sim.acts, sim._done_acts = sim.t, state.event_seed, [], 0
    state.folk_names = years.folk_names(sim)
    path = base_path(Path(run_path))
    if _write(path, {"seed": state.event_seed, "sim": _keep(sim)}):
        _BASE[state.event_seed] = path
    return news


def drop(run_path: Path) -> None:
    """The run is over: what was kept of its world for loading goes."""
    for p in (sim_path(Path(run_path)), base_path(Path(run_path))):
        try:
            p.unlink()
        except OSError:
            pass
