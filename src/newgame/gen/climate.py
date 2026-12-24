"""Warmth and weather at a tile and an hour."""

from __future__ import annotations

import math

from ..core.rng import stream
from .cosmos import Planet, day_index

WEATHERS = ("clear", "cloud", "rain", "storm", "fog", "snow")
BLOCK = 12.0         # hours over which the weather turns
REGION = 16          # tiles a weather covers


def _season_wave(planet: Planet, hour: float, start: float, latitude: float) -> float:
    year = (day_index(planet, hour, start) / planet.year_days) % 1.0
    return math.sin(2 * math.pi * year) * (1 if latitude >= 0 else -1)


def _raw_warmth(world, x: int, y: int, hour: float) -> float:
    planet = world.planet
    mean = float(world.land.temp[y, x])
    amp = planet.tilt / 23.0 * 13.0 * abs(math.sin(math.radians(world.latitude))) ** 0.7 + 1.0
    season = _season_wave(planet, hour, world.start, world.latitude)
    frac = day_index(planet, hour, world.start) % 1.0
    dry = 1.0 - float(world.land.wet[y, x])
    daily = (3.0 + 5.0 * dry) * (planet.day_hours / 24.0) ** 0.5
    return mean + amp * season + daily * math.cos(2 * math.pi * (frac - 0.6))


def warmth(world, x: int, y: int, hour: float) -> float:
    """°C in the open at this tile and hour."""
    t = _raw_warmth(world, x, y, hour)
    if weather(world, x, y, hour) in ("rain", "storm", "cloud", "snow"):
        t -= 1.5
    return round(t, 1)


def _drift(world, hour: float, region: tuple[int, int]) -> float:
    """A slow wander in [0, 1]: the weather changes over half a day, not from hour to hour."""
    t = (hour + world.start) / BLOCK
    i = int(t // 1)
    f = t - i
    f = f * f * (3 - 2 * f)
    a = stream(world.seed, "weather", i, *region).random()
    b = stream(world.seed, "weather", i + 1, *region).random()
    return a + (b - a) * f


def weather(world, x: int, y: int, hour: float) -> str:
    """clear, cloud, rain, storm, fog or snow."""
    r = _drift(world, hour, (x // REGION, y // REGION))
    wet = float(world.land.wet[y, x])
    cold = _raw_warmth(world, x, y, hour) < 0.5
    if r < 0.45 - 0.2 * wet:
        return "clear"
    if r < 0.78 - 0.1 * wet:
        return "cloud"
    if r < 0.83 and wet > 0.45 and int(world.land.relief[y, x]) <= 1:
        return "fog"
    if r < 0.96:
        return "snow" if cold else "rain"
    return "snow" if cold else "storm"
