"""The star, the planet and its moons, and the sky they make at any hour.

The sky is geometry: the sun's height from the hour, the season and the latitude; moons
from their own periods, lit by their phase.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from ..core.rng import stream

STARS = (  # colour, luminosity (suns), weight
    ("red", 0.06, 3),
    ("orange", 0.4, 4),
    ("yellow", 1.0, 4),
    ("white", 3.5, 2),
    ("blue", 14.0, 1),
)


@dataclass(frozen=True)
class Moon:
    size: str           # small, middling, large
    period: float       # local days from full to full
    phase0: float       # 0 new .. 0.5 full


@dataclass(frozen=True)
class Planet:
    star: str
    luminosity: float
    orbit_au: float
    year_days: float    # local days
    day_hours: float
    tilt: float         # degrees
    radius_km: float
    gravity: float      # g
    mean_temp: float    # °C at the sea, the world over
    moons: tuple[Moon, ...]


def make_planet(seed: int) -> Planet:
    rng = stream(seed, "cosmos")
    colour, lum, _ = rng.choices(STARS, weights=[s[2] for s in STARS])[0]
    lum *= rng.uniform(0.7, 1.4)
    mean_temp = rng.uniform(-2.0, 22.0)
    orbit = (255.0 * lum ** 0.25 / (mean_temp + 273.15 - 33.0)) ** 2
    mass = lum ** (1 / 3.5)
    day_hours = round(rng.uniform(16, 40), 1)
    year_days = 365.25 * math.sqrt(orbit ** 3 / mass) * 24 / day_hours
    radius = rng.uniform(4200, 8500)
    gravity = round(radius / 6371 * rng.uniform(0.85, 1.15), 2)
    moons = tuple(
        Moon(rng.choice(("small", "small", "middling", "large")), rng.uniform(6, 50), rng.random())
        for _ in range(rng.choice((0, 1, 1, 2, 2, 3)))
    )
    return Planet(colour, round(lum, 3), round(orbit, 3), round(year_days, 1), day_hours,
                  round(rng.uniform(0, 38), 1), round(radius), gravity, round(mean_temp, 1), moons)


@dataclass(frozen=True)
class Sky:
    sun: float                       # degrees above the horizon
    rising: bool
    period: str                      # night, dawn, day, dusk
    season: str                      # spring, summer, autumn, winter (or "" on an upright world)
    moons: tuple[tuple[float, float], ...]   # (degrees above the horizon, how much is lit) per moon
    light: float                     # 0 dark .. 1 full day

    @property
    def dark(self) -> bool:
        return self.light < 0.15


def day_index(planet: Planet, hour: float, start: float) -> float:
    return (start + hour) / planet.day_hours


def sky_at(planet: Planet, latitude: float, hour: float, start: float) -> Sky:
    """The sky ``hour`` hours after the landing; ``start`` is the landing's hour in the planet's count."""
    d = day_index(planet, hour, start)
    year = (d / planet.year_days) % 1.0
    decl = math.radians(planet.tilt) * math.sin(2 * math.pi * year)
    lat = math.radians(latitude)
    frac = d % 1.0
    hour_angle = 2 * math.pi * frac - math.pi
    sun = math.degrees(math.asin(math.sin(lat) * math.sin(decl) + math.cos(lat) * math.cos(decl) * math.cos(hour_angle)))
    rising = frac < 0.5
    if sun > 6:
        period = "day"
    elif sun > -8:
        period = "dawn" if rising else "dusk"
    else:
        period = "night"
    season = ""
    if planet.tilt >= 8:
        north = math.sin(2 * math.pi * year) * (1 if latitude >= 0 else -1)
        east = math.cos(2 * math.pi * year) * (1 if latitude >= 0 else -1)
        if north > 0.5:
            season = "summer"
        elif north < -0.5:
            season = "winter"
        else:
            season = "spring" if east > 0 else "autumn"
    moons = []
    moonlight = 0.0
    for m in planet.moons:
        phase = (d / m.period + m.phase0) % 1.0
        lit = (1 - math.cos(2 * math.pi * phase)) / 2
        ha = hour_angle - 2 * math.pi * phase
        el = math.degrees(math.asin(math.cos(lat) * math.cos(ha) * 0.98 + math.sin(lat) * math.sin(decl) * 0.2))
        moons.append((round(el, 1), round(lit, 2)))
        if el > 0:
            moonlight += lit * {"small": 0.04, "middling": 0.07, "large": 0.12}[m.size]
    if sun > 6:
        light = min(1.0, 0.55 + sun / 40)
    elif sun > -8:
        light = 0.12 + (sun + 8) / 14 * 0.43
    else:
        light = 0.0
    light = max(light, min(moonlight, 0.3))
    return Sky(round(sun, 1), rising, period, season, tuple(moons), round(light, 3))
