"""Feature flags.

Work in progress lands on main behind a flag that is off by default.
Override flags with the READ_THE_SIGN_FEATURES environment variable or
the --features option, as a comma-separated list: `world` turns a flag on,
`-world` turns it off.
"""

from __future__ import annotations

import os

DEFAULTS: dict[str, bool] = {
    # M1 vertical slice: generated planet, character creation, perception rolls.
    "world": True,
    # M2: grammar-based narration (grouped facts, distance bands)
    "narration2": True,
    # M2: day and night, weather, sleeping
    "time": True,
    # M2: fauna, a village, turn-based combat, cards
    "life": True,
    # M3: the quest graph, endings and titles
    "story": True,
    # M4: the ship between runs, persistent avatars and planets
    "ship": True,
    # M4: peoples with their own languages, simulated history, towns, roads, travellers, seasons
    "civ": True,
    "loot": True,  # M5: rolled tools and knowledge instead of cards from places and creatures
    "survival": True,  # M5: food and energy
    "peoples": True,  # M5: who lives where, what they look like, their ways; deeper descriptions
    "alien": True,  # M5: star systems, alien day and seasons, gravity, air, alien flora and fauna
    "landing": True,  # the cycle starts at the landing: MOVE (the descent), SOLVE (setting down), LOOT (the lander's stores)
    "hud": True,  # M10: a fixed screen with arrows and Enter, P pause, J journal, B backpack, E explain (only in a real terminal)
    "mind": True,  # M9: the mental map: guessed times, measured legs, being unsure where you are, places noted on the way
    "system": True,  # M11: a whole star system made at the first start; the ship scans planets for sites to land at
    "plan": True,  # M36: the land charted from orbit, places as marks to head for, ways planned with their hours, food and dangers
    "prep": True,
    "spoils": True,
    "signs": True,
    "forward": True,
    "matter": True,  # M43: materials have a body (form, size, weight): a job asks for the right one; haft, forge, break; plants that sting
    "sim": True,  # M42: the living world: every person and beast of the site lives hour by hour; the view and talk read it  # M37: hard requirements, things used by choice, preparing before a try, a price to push a failure through
    "arcs": True, "questgen": True, "cycle": True, "saga": True,  # first visits draw their story from the planet: the signal, a feud between peoples, a beast
}

_overrides: dict[str, bool] = {}


def parse(spec: str) -> dict[str, bool]:
    flags: dict[str, bool] = {}
    for item in spec.split(","):
        item = item.strip()
        if not item:
            continue
        on = not item.startswith("-")
        name = item.lstrip("+-")
        if name not in DEFAULTS:
            raise ValueError(f"Unknown feature flag: {name!r}")
        flags[name] = on
    return flags


def configure(spec: str | None) -> None:
    """Apply overrides from a spec string (on top of the environment)."""
    _overrides.clear()
    _overrides.update(parse(os.environ.get("READ_THE_SIGN_FEATURES", "")))
    if spec:
        _overrides.update(parse(spec))


def enabled(name: str) -> bool:
    if name not in DEFAULTS:
        raise KeyError(name)
    if name in _overrides:
        return _overrides[name]
    env = parse(os.environ.get("READ_THE_SIGN_FEATURES", ""))
    return env.get(name, DEFAULTS[name])
