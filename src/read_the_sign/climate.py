"""Warmth and light at a place and an hour (Carlo: frost in summer, open flowers under cloud: simulate it).

Everything the text says about cold, heat and light comes from here:
- warmth: the world's climate at the tile (latitude, the warm and cold air masses, altitude), the season
  (as harsh as the planet's tilt), the hour (sun up or down, sharper on dry ground, softened by cloud) and the weather;
- light: which suns are up (or the far sun lighting the night), dimmed by cloud, rain, fog, ash.
Plants answer to both: they open in bright warm light, half-close under grey skies, fold shut at night,
curl tight in frost and hang limp in great heat.
"""

from __future__ import annotations

import math

from . import clock

# how much of the sky's light gets through
SHADE = {"clear": 1.0, "cloudy": 0.45, "rain": 0.35, "snow": 0.4, "fog": 0.3, "sandstorm": 0.2,
         "spores": 0.6, "static": 0.8, "ash": 0.3, "glassrain": 0.5, "mist": 0.4}
WET = {"rain": -2.0, "snow": -4.0, "fog": -1.0, "glassrain": -1.0}


def season_swing(turn: int, event_seed: int = 0) -> float:
    """Degrees above (summer) or below (winter) the year's mean."""
    planet = clock._planet
    if planet is not None:
        # midsummer a quarter into the year, as the planet's own seasons
        y = planet.year(turn, clock._offset)
        return (3 + 12 * planet.tilt) * math.sin(2 * math.pi * y)
    return {"spring": 0.0, "summer": 9.0, "autumn": -2.0, "winter": -12.0}[clock.season(turn, event_seed)]


def light(turn: int, weather: str) -> float:
    """0 (dark) .. 1 (full sun, clear sky)."""
    period = clock.moment(turn).period
    planet = clock._planet
    sky = {"day": 1.0, "dawn": 0.35, "dusk": 0.35, "night": 0.02}[period]
    if planet is not None and period == "night" and planet.second_light(turn, clock._offset) is not None:
        sky = 0.25
    return sky * SHADE.get(weather, 0.7)


def temperature(world, pos: tuple[int, int], turn: int, weather: str, event_seed: int = 0) -> float:
    """Degrees, as your skin would guess them."""
    x, y = pos
    base = -17 + 58 * world.temp[y][x]  # the climate map already takes altitude off: 0.3 (tundra edge) ~ 0, 0.68 (desert, jungle) ~ 22
    biome = world.biome_at(x, y)
    swing = 6.0 * (1.8 if biome in ("desert", "tundra", "mountain", "peak") else 0.6 if biome in ("jungle", "swamp", "beach") else 1.0)
    swing *= 0.5 if SHADE.get(weather, 0.7) < 0.5 else 1.0  # clouds hold the night's warmth and the day's heat back
    sun = light(turn, "clear")  # how high the day is, whatever the clouds do
    day = swing * (2 * min(1.0, sun) - 1) if sun > 0.05 else -swing
    return base + season_swing(turn, event_seed) + day + WET.get(weather, 0.0)


def feel(t: float) -> str:
    """One word for the warmth: shown in the status line."""
    for limit, word in ((-10, "bitter cold"), (0, "freezing"), (8, "cold"), (15, "cool"), (23, "mild"), (31, "warm")):
        if t < limit:
            return word
    return "hot"


def plants(thing: str, lit: float, t: float) -> str:
    """How the plants around you answer to the light and the warmth."""
    if t < 0:
        return f"The {thing} have curled tight against the frost."
    if lit < 0.1:
        return f"The {thing} have folded shut for the night."
    if t > 32:
        return f"The {thing} hang limp in the heat."
    if lit < 0.5:
        return f"The {thing} are half-open under the grey light."
    return f"The {thing} have opened wide to the light."


def frosty(t: float) -> bool:
    return t < 0
