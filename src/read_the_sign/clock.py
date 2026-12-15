"""Time of day and weather.

One turn is one hour; a run starts at 08:00 on day 1. Weather changes
every six hours, drawn from the event seed and the local climate.
"""

from __future__ import annotations

from dataclasses import dataclass

from . import rng
from .world import World

START_HOUR = 8
WEATHER_HOURS = 6


@dataclass(frozen=True)
class Moment:
    day: int
    hour: int

    @property
    def period(self) -> str:
        if 5 <= self.hour < 7:
            return "dawn"
        if 7 <= self.hour < 18:
            return "day"
        if 18 <= self.hour < 20:
            return "dusk"
        return "night"

    def label(self) -> str:
        return f"Day {self.day}, {self.hour:02d}:00"


def moment(turn: int) -> Moment:
    total = START_HOUR + turn
    return Moment(total // 24 + 1, total % 24)


def hours_until(turn: int, hour: int) -> int:
    now = moment(turn).hour
    return (hour - now) % 24 or 24


SEASONS = ["spring", "summer", "autumn", "winter"]
SEASON_DAYS = 10
SEASON_TEMP = {"spring": 0.0, "summer": 0.15, "autumn": -0.05, "winter": -0.25}
SEASON_LINES = {
    "spring": ["New green shoots are everywhere.", "The air smells of rain and growing things."],
    "summer": ["The heat of high summer hangs over the land.", "Insects drone in the summer air."],
    "autumn": ["The leaves are turning red and gold.", "An autumn chill is in the air."],
    "winter": ["It is deep winter.", "Frost clings to every surface."],
}


def season(turn: int, event_seed: int) -> str:
    """Each run lands in a season of its own; a season lasts ten days."""
    offset = rng.stream(event_seed, "season").randrange(4)
    return SEASONS[((START_HOUR + turn) // 24 // SEASON_DAYS + offset) % 4]


def weather(world: World, pos: tuple[int, int], event_seed: int, turn: int) -> str:
    x, y = pos
    block = (START_HOUR + turn) // WEATHER_HOURS
    r = rng.stream(event_seed, "weather", str(block), str(x // 16), str(y // 16))
    t, m = world.temp[y][x], world.moist[y][x]
    from . import features

    if features.enabled("civ"):
        t += SEASON_TEMP[season(turn, event_seed)]
    biome = world.biome_at(x, y)
    options = {"clear": 4.0, "cloudy": 2.5}
    if m > 0.45:
        options["rain" if t > 0.3 else "snow"] = 1.5 + 2 * m
    if biome in ("swamp", "beach", "lake") or m > 0.65:
        options["fog"] = 1.2
    if biome == "desert":
        options["sandstorm"] = 1.0
        options.pop("rain", None)
    if t < 0.25:
        options["snow"] = options.get("snow", 0) + 1.5
    names = list(options)
    return r.choices(names, weights=[options[n] for n in names])[0]


SIGHT_PENALTY = {
    "night": 3, "dusk": 1, "dawn": 1, "day": 0,
    "clear": 0, "cloudy": 0, "rain": 1, "snow": 2, "fog": 3, "sandstorm": 4,
}

SKY = {
    ("day", "clear"): ["The sky is clear and bright.", "The sun is warm on your face."],
    ("day", "cloudy"): ["Clouds hang low and grey.", "The light is flat under a cloudy sky."],
    ("day", "rain"): ["Rain falls steadily.", "A cold rain drums on the ground."],
    ("day", "snow"): ["Snow is falling.", "Flakes of snow drift down around you."],
    ("day", "fog"): ["Fog clings to everything.", "A thick fog swallows the land."],
    ("day", "sandstorm"): ["Sand whips through the air, stinging your eyes."],
    ("dawn", "*"): ["Dawn is breaking.", "The first light creeps over the land."],
    ("dusk", "*"): ["The light is failing.", "The sun is going down."],
    ("night", "clear"): ["It is night. Stars burn overhead.", "Night has fallen, and a strange moon is up."],
    ("night", "*"): ["It is a dark night.", "Night has fallen; you can barely see."],
}


def sky_sentence(period: str, weather_name: str, r) -> str:
    lines = SKY.get((period, weather_name)) or SKY.get((period, "*")) or SKY[("day", "cloudy")]
    text = r.choice(lines)
    if period in ("dawn", "dusk", "night") and weather_name in ("rain", "snow", "fog", "sandstorm"):
        text += " " + SKY[("day", weather_name)][0]
    return text
