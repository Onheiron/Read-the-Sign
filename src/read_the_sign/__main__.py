"""Command line entry point: `read-the-sign` or `python -m read_the_sign`."""

from __future__ import annotations

import argparse
from pathlib import Path

from . import __version__, features, rng
from .game import Game
from .save import default_save_dir, load_run
from .state import RunState


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(prog="read-the-sign", description="A text-based sci-fantasy roguelite RPG.")
    p.add_argument("--seed", type=int, help="planet build seed (default: a new planet)")
    p.add_argument("--event-seed", type=int, help="event seed for this run (default: random)")
    p.add_argument("--load", type=Path, help="continue a saved run")
    p.add_argument("--save", type=Path, help="where to save this run")
    p.add_argument("--features", help="feature flags, e.g. world or -world")
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return p.parse_args(argv)


def use_hud() -> bool:
    """The HUD needs a real terminal; piped input (tests, scripts) keeps the plain text loop."""
    import sys

    return features.enabled("hud") and sys.stdin.isatty() and sys.stdout.isatty()


def ship_main() -> None:
    from .profile import load_profile
    from .ship import ShipScene, after_run

    save_dir = default_save_dir()
    hud = None
    if use_hud():
        from .hud import Hud

        hud = Hud()
    write = hud.write if hud else print
    ship = ShipScene(load_profile(save_dir / "profile.json"), save_dir / "profile.json", save_dir / "current.json", write)
    g = Game(None, save_dir / "current.json", scene=ship, after_run=lambda state: after_run(ship, state), write=write)
    if hud:
        hud.run(g)
    else:
        g.run()


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    features.configure(args.features)
    direct = args.load or args.seed is not None or args.event_seed is not None
    if features.enabled("ship") and features.enabled("world") and not direct:
        try:
            ship_main()
        except KeyboardInterrupt:
            print()
        return 0
    if args.load:
        state = load_run(args.load)
        save_path = args.save or args.load
    else:
        build_seed = args.seed if args.seed is not None else rng.new_seed()
        event_seed = args.event_seed if args.event_seed is not None else rng.new_seed()
        state = RunState(build_seed=build_seed, event_seed=event_seed)
        save_path = args.save or default_save_dir() / f"planet-{build_seed}.json"
    try:
        scene = None
        hud = None
        if use_hud():
            from .hud import Hud

            hud = Hud()
        write = hud.write if hud else print
        if features.enabled("world"):
            from .scenes import start_scene

            scene = start_scene(state, write)
        g = Game(state, save_path, scene=scene, write=write)
        if hud:
            hud.run(g)
        else:
            g.run()
    except KeyboardInterrupt:
        print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
