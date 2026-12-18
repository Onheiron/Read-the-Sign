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


_planet = None  # the alien planet whose day the clock follows (flag "alien"), or None for 24-hour days


_offset = 0.0  # where in the planet's year this visit begins


def use_planet(planet, offset: float = 0.0) -> None:
    """Make the clock follow a planet's own sky (branch by abstraction for the "alien" flag)."""
    global _planet, _offset
    _planet, _offset = planet, offset


def year_offset(event_seed: int) -> float:
    return rng.stream(event_seed, "season").randrange(4) / 4 + 0.02


def day_length() -> int:
    return _planet.day_hours if _planet is not None else 24


@dataclass(frozen=True)
class Moment:
    day: int
    hour: int
    length: int = 24
    light: str = ""  # the planet's own light, when its sky decides it

    @property
    def period(self) -> str:
        if self.light:
            return self.light
        f = self.hour / self.length * 24  # the same shape of day, stretched to the planet's length
        if 5 <= f < 7:
            return "dawn"
        if 7 <= f < 18:
            return "day"
        if 18 <= f < 20:
            return "dusk"
        return "night"

    def label(self) -> str:
        if self.length != 24:
            return f"Day {self.day}, hour {self.hour} of {self.length}"
        return f"Day {self.day}, {self.hour:02d}:00"


def moment(turn: int) -> Moment:
    length = day_length()
    total = round(START_HOUR * length / 24) + turn
    light = _planet.period(turn, _offset) if _planet is not None else ""
    return Moment(total // length + 1, total % length, length, light)


def hours_until(turn: int, hour: int) -> int:
    """Hours until a time of day, given on a 24-hour clock and stretched to the planet's day."""
    length = day_length()
    if _planet is not None:
        # sleep until the sky says so: the main sun rising (6) or full day (8)
        want = "dawn" if hour < 7 else "day"
        for h in range(1, 2 * length):
            p = _planet.period(turn + h, _offset)
            if p == want and _planet.period(turn + h - 1, _offset) != want:
                return h
        return length
    target = round(hour * length / 24)
    now = moment(turn).hour
    return (target - now) % length or length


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
    if _planet is not None:
        return _planet.season(turn, _offset)
    offset = rng.stream(event_seed, "season").randrange(4)
    m = moment(turn)
    return SEASONS[((m.day - 1) // SEASON_DAYS + offset) % 4]


def weather(world: World, pos: tuple[int, int], event_seed: int, turn: int) -> str:
    x, y = pos
    block = (START_HOUR + turn) // WEATHER_HOURS
    r = rng.stream(event_seed, "weather", str(block), str(x // 16), str(y // 16))
    t, m = world.temp[y][x], world.moist[y][x]
    from . import features

    if features.enabled("civ"):
        t += SEASON_TEMP[season(turn, event_seed)] * (0.3 + 1.4 * _planet.tilt if _planet is not None else 1)
    biome = world.biome_at(x, y)
    options = {"clear": 4.0, "cloudy": 2.5}
    if m > 0.45:
        options["rain" if t > 0.3 else "snow"] = 1.5 + 2 * m
    if biome in ("swamp", "beach", "lake", "mangrove") or m > 0.65:
        options["fog"] = 1.2
    if biome in ("desert", "badlands"):
        options["sandstorm"] = 1.0
        options.pop("rain", None)
    if t < 0.25:
        options["snow"] = options.get("snow", 0) + 1.5
    if _planet is not None:
        from .alien import ALIEN_WEATHER

        options[_planet.weather] = ALIEN_WEATHER[_planet.weather][1] * 0.6
    names = list(options)
    return r.choices(names, weights=[options[n] for n in names])[0]


SIGHT_PENALTY = {
    "night": 3, "dusk": 1, "dawn": 1, "day": 0,
    "clear": 0, "cloudy": 0, "rain": 1, "snow": 2, "fog": 3, "sandstorm": 4,
    "spores": 1, "static": 0, "ash": 2, "glassrain": 1, "mist": 2,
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
