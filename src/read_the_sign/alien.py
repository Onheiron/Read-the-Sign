"""The alien planet: its star system, sky, air, gravity and what covers the land.

Everything comes from the build seed, so a planet keeps its suns, its
colours and its smells from visit to visit. A planet can have up to three
suns, each crossing the sky on its own period: when the periods do not
divide each other the pattern of light almost never repeats, and one sun
can set while another rises. The planet's day is the period of its
brightest sun; the year and the tilt decide how long and how harsh the
seasons are.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field

from . import marks, rng

STAR_TYPES = [
    # colour, light word, brightness, weight
    ("red", "ember-red", 0.55, 3),
    ("orange", "amber", 0.75, 3),
    ("yellow", "golden", 0.9, 2),
    ("white", "white", 1.0, 2),
    ("blue", "blue-white", 1.1, 1),
]
SKY_COLOURS = ["pale green", "violet", "copper", "milky white", "deep teal", "rose", "bruised purple", "ochre"]
SMELLS = ["ozone", "hot metal", "something like cinnamon", "sulphur", "wet chalk", "burnt sugar", "brine and iron", "crushed pepper"]
SOUNDS = ["a low hum that never stops", "far-off clicks and chimes", "a whistling in the air", "a crackle like distant fire",
          "a deep, slow throb from underground", "nothing at all, a silence that presses on your ears"]
PALETTE = ["violet", "rust-red", "bone-white", "teal", "amber", "black", "silver", "indigo", "ochre", "blue", "scarlet", "grey-green"]
TREES = ["stalk-trees", "umbrella fungi", "crystal spires", "coral towers", "bladder-palms", "fan-trees", "rib-trees",
         "spiral trunks", "glass reeds as tall as houses", "pillar-sponges"]
GROUND = ["filaments", "moss-tufts", "bead-grass", "ribbon-weed", "lichen plates", "feather-reeds", "jelly-moss", "wire-grass"]
SANDS = ["violet sand", "black glass grit", "a white salt crust", "red dust", "grey ash", "pale, glittering sand"]
ROCKS = ["black glassy", "red", "pale chalky", "blue-grey", "rust-streaked", "banded"]
SEAS = ["violet", "black", "milky green", "copper", "ink-blue", "silver"]
ALIEN_WEATHER = {
    "spores": ("Clouds of drifting spores glitter in the air.", 2),
    "static": ("The air crackles; sparks jump between the plants.", 1),
    "ash": ("Fine ash sifts down from a hazy sky.", 2),
    "glassrain": ("A rain of tiny glass beads patters on the ground.", 1),
    "mist": ("A sour, coloured mist rolls low over the ground.", 3),
}
SEASONS = ["spring", "summer", "autumn", "winter"]
TALL = ("forest", "jungle", "taiga", "mangrove")
LOW = ("grassland", "tundra", "swamp", "savanna")
SANDY = ("desert", "beach", "badlands")


@dataclass(frozen=True)
class Star:
    """A sun. Where it stands in the sky comes from the planet's spin and the orbits.

    kind "primary": the sun the planet circles; its noon is the planet's noon.
    kind "close": the other half of a tight pair the planet circles together. The two
    suns stay close in the sky, swinging a little ahead and behind each other as they
    orbit, so one rises or sets a little before the other.
    kind "wide": a far companion. Seen from the planet it moves against the primary
    once a year, so its rising drifts around the clock: for part of the year it is up
    by day, for part of the year it lights the night and there is no true darkness.
    """

    name: str
    colour: str
    light: str
    brightness: float
    kind: str = "primary"
    swing: float = 0.0  # close pair: how far ahead/behind, as a share of the day
    orbit_days: float = 1.0  # close pair: days for the two suns to circle each other
    phase: float = 0.0

    def __post_init__(self) -> None:
        object.__setattr__(self, "name", marks.Name(self.name, "sky", str(self.name)))

    def noon_shift(self, days: float, year: float) -> float:
        if self.kind == "close":
            return self.swing * math.sin(2 * math.pi * (days / self.orbit_days + self.phase))
        if self.kind in ("wide", "hole"):
            return (year + self.phase) % 1.0
        return 0.0

    def sun(self) -> str:
        if self.kind == "hole":
            return f"the black star {self.name}"
        if self.kind == "wide":
            return f"the far sun {self.name}"
        return f"the {self.light} sun {self.name}"


@dataclass(frozen=True)
class Moon:
    name: str
    colour: str
    month_days: float
    phase: float

    def __post_init__(self) -> None:
        object.__setattr__(self, "name", marks.Name(self.name, "sky", str(self.name)))


def _from_noon(f: float, shift: float) -> float:
    """Distance of a body from its highest point, as a share of the day (-0.5..0.5)."""
    return ((f - 0.5 - shift + 0.5) % 1.0) - 0.5


@dataclass(frozen=True)
class Planet:
    stars: tuple[Star, ...]
    moons: tuple[Moon, ...]
    day_hours: int
    year_days: int
    tilt: float  # 0 = no seasons and days always as long as nights; 1 = harsh seasons, long summer days
    gravity: float  # 1.0 = what your old body was used to
    air: str  # thin, normal, thick
    sky: str
    smell: str
    sound: str
    sand: str
    rock: str
    sea: str
    weather: str  # this planet's own kind of weather
    liquid: str = "water"  # what its seas, rivers and rain are (genesis.SOLVENTS word)
    genesis: object = field(default=None, compare=False, repr=False)  # its whole past (genesis.Genesis), on a system's planet
    hole: object = field(default=None, compare=False, repr=False)  # a black hole far out in the system (Star of kind "hole"): no light

    @property
    def rain(self) -> str:
        if not self.liquid:
            return "Dust blows over everything."
        return "Rain falls, warm and faintly oily." if self.liquid == "water" else f"A rain of {self.liquid} falls, slow and heavy."

    # --- time and light --------------------------------------------------
    @property
    def start(self) -> int:
        """Landing is a third of the way into the planet's day, like 08:00 at home."""
        return round(self.day_hours * 8 / 24)

    def days(self, turn: float) -> float:
        return (self.start + turn) / self.day_hours

    def year(self, turn: float, offset: float = 0.0) -> float:
        return (self.days(turn) / self.year_days + offset) % 1.0

    def season(self, turn: float, offset: float = 0.0) -> str:
        """Midsummer is a quarter into the year, when the days are longest."""
        return SEASONS[int(((self.year(turn, offset) + 0.125) % 1.0) * 4)]

    def half_day(self, turn: float, offset: float = 0.0) -> float:
        """How long the main sun stays up, as a share of the day either side of noon."""
        return 0.25 + 0.08 * self.tilt * math.sin(2 * math.pi * self.year(turn, offset))

    def up(self, star: Star, turn: float, offset: float = 0.0) -> bool:
        f = self.days(turn) % 1.0
        return abs(_from_noon(f, star.noon_shift(self.days(turn), self.year(turn, offset)))) < self.half_day(turn, offset)

    def period(self, turn: float, offset: float = 0.0) -> str:
        f = self.days(turn + 0.5) % 1.0
        x = _from_noon(f, 0.0)
        w = self.half_day(turn + 0.5, offset)
        if abs(x) < w - 0.03:
            return "day"
        if abs(x) < w + 0.04:
            return "dawn" if x < 0 else "dusk"
        return "night"

    def suns_up(self, turn: int, offset: float = 0.0) -> list[Star]:
        return [s for s in self.stars if self.up(s, turn + 0.5, offset)]

    def hole_up(self, turn: int, offset: float = 0.0) -> bool:
        return self.hole is not None and self.up(self.hole, turn + 0.5, offset)

    def moons_up(self, turn: int) -> list[Moon]:
        d = self.days(turn + 0.5)
        return [m for m in self.moons if abs(_from_noon(d % 1.0, (d / m.month_days + m.phase) % 1.0)) < 0.25]

    def changes(self, turn: int, offset: float = 0.0) -> list[str]:
        """Lesser suns that rose or set during the last hour (the main sun has dawn and dusk)."""
        out = []
        for s in self.stars[1:]:
            before, now = self.up(s, turn - 0.5, offset), self.up(s, turn + 0.5, offset)
            if before != now:
                if s.kind == "close":
                    main = self.stars[0].name
                    when = "just behind" if self.up(self.stars[0], turn + 0.5, offset) != now else "just ahead of"
                    out.append(f"{cap(s.sun())} {'rises' if now else 'sets'}, {when} {main}.")
                else:
                    out.append(f"{cap(s.sun())} {'rises' if now else 'sets'}: a point of light too bright to look at.")
        return out

    def second_light(self, turn: int, offset: float = 0.0) -> Star | None:
        """A far sun lighting the night: no true darkness while it is up."""
        if self.period(turn, offset) != "night":
            return None
        return next((s for s in self.stars[1:] if s.kind == "wide" and self.up(s, turn + 0.5, offset)), None)

    def sky_sentence(self, period: str, weather: str, turn: int, r: random.Random, offset: float = 0.0) -> str:
        parts = list(self.changes(turn, offset))
        main = self.stars[0]
        if weather in ALIEN_WEATHER:
            parts.append(ALIEN_WEATHER[weather][0])
        if period == "day":
            up = self.suns_up(turn, offset)
            if weather in ("cloudy", "rain", "snow", "fog", "sandstorm"):
                parts.append(r.choice([f"The {self.sky} sky is hidden behind cloud.", f"{cap(main.sun())} is a smear behind the clouds."]))
                if weather != "cloudy":
                    parts.append({"rain": self.rain, "snow": "Snow falls, tinted the colour of the sky." if self.liquid == "water"
                                  else f"A snow of frozen {self.liquid} falls, tinted the colour of the sky.",
                                  "fog": "A thick fog swallows the land.", "sandstorm": "Grit whips through the air."}[weather])
            elif len(up) > 1:
                names = " and ".join(s.sun() for s in up)
                parts.append(f"{cap(names)} are up in the {self.sky} sky, and every shape casts {len(up)} shadows.")
            else:
                parts.append(r.choice([f"{cap(main.sun())} hangs in a {self.sky} sky.",
                                       f"{cap(main.light)} light from {main.name} lies over everything."]))
        elif period in ("dawn", "dusk"):
            word = "rising" if period == "dawn" else "setting"
            parts.append(f"{cap(main.sun())} is {word}, and the {self.sky} sky burns at the edges.")
        else:
            second = self.second_light(turn, offset)
            if second:
                parts.append(f"It is night, but {second.sun()} is up: the land lies in a {second.light} half-light.")
            else:
                moons = self.moons_up(turn)
                if moons and weather in ("clear", "cloudy"):
                    names = " and ".join(f"the {m.colour} moon {m.name}" for m in moons)
                    parts.append(f"It is night. {cap(names)} {'is' if len(moons) == 1 else 'are'} up.")
                else:
                    parts.append(r.choice(["It is a black night, without a moon.", "Night has fallen; you can barely see."]))
            if self.hole_up(turn, offset) and weather in ("clear", "cloudy"):  # a hole in the sky, ringed with fire
                parts.append(r.choice([f"Low in the sky hangs {self.hole.sun()}: a round of nothing in a ring of fire, the stars round it bent out of place.",
                                       f"Where {self.hole.sun()} stands, the stars are pulled into arcs round a black eye.",
                                       f"{cap(self.hole.sun())} is up: a thin ring of light round a dark that swallows everything behind it."]))
        return " ".join(parts)

    def air_sentence(self, r: random.Random) -> str:
        options = [f"The air smells of {self.smell}.", f"All around there is {self.sound}."]
        if self.gravity > 1.25:
            options.append("Your limbs feel heavy; every step costs more than it should.")
        elif self.gravity < 0.75:
            options.append("Each step lifts you a little too far, as if the ground does not want you.")
        if self.air == "thin":
            options.append("The air is thin; you breathe fast and shallow.")
        elif self.air == "thick":
            options.append("The air is thick and warm, almost a liquid in your lungs.")
        return r.choice(options)

    def summary(self) -> list[str]:
        """What the ship's scanners say before landing."""
        main = self.stars[0]
        lines = [f"Sun: {main.name}, {main.light}."]
        for st in self.stars[1:]:
            if st.kind == "close":
                lines.append(f"{st.name}, {st.light}, circles {main.name} every {st.orbit_days:.0f} days: the two rise and set "
                             "almost together, one a little ahead of the other.")
            else:
                lines.append(f"{st.name}, a far {st.light} sun, drifts around the sky once a year: for part of the year "
                             "it lights the night.")
        if self.hole is not None:
            lines.append(f"{self.hole.name}, a black hole, circles far out: a ring of fire round nothing. It gives no light, but it bends "
                         "the stars round it, and near it time runs slow.")
        lines.append(f"A day lasts {self.day_hours} hours; a year, {self.year_days} days. "
                     + ("The axis is steep: long summer days, long winter nights." if self.tilt > 0.6 else
                        "The axis is nearly upright: the seasons are mild." if self.tilt < 0.25 else "The seasons are moderate."))
        if self.moons:
            lines.append("Moons: " + ", ".join(f"{m.name} ({m.colour})" for m in self.moons) + ".")
        g = "heavy" if self.gravity > 1.25 else "light" if self.gravity < 0.75 else "close to what you know"
        lines.append(f"Gravity {self.gravity:.1f}, {g}. The air is {self.air}; the sky is {self.sky}.")
        return lines


cap = marks.cap


VOWEL_RUNS = {a + b + c for a in "aeiouy" for b in "aeiouy" for c in "aeiouy"}  # "Shaeaeae": no planet is called that


def namer(r: random.Random, language, syllables: tuple[int, int] = (1, 2), shortest: int = 0):
    """A maker of names in `language`, never the same twice (and never shorter than `shortest` letters, when it can)."""
    used: set[str] = set()

    def fresh_name() -> str:
        for _ in range(20):
            n = language.name(r, *syllables)
            if n not in used and len(n) >= shortest and (not shortest or len(set(n.lower())) * 2 > len(n)
                                                         and not any(n.lower()[i:i + 3] in VOWEL_RUNS for i in range(len(n)))):
                break
        used.add(n)
        return n

    return fresh_name


def make_stars(r: random.Random, fresh_name) -> tuple[Star, ...]:
    """A sun, maybe with a close twin and a far companion."""
    system = r.choices(["single", "close", "wide", "close+wide"], weights=[4, 3, 3, 1])[0]

    def make_star(kind: str) -> Star:
        colour, light, bright, _w = r.choices(STAR_TYPES, weights=[t[3] for t in STAR_TYPES])[0]
        if kind == "primary":
            return Star(fresh_name(), colour, light, bright)
        if kind == "close":
            return Star(fresh_name(), colour, light, bright * 0.8, "close", swing=r.uniform(0.015, 0.05),
                        orbit_days=r.uniform(3, 14), phase=r.random())
        return Star(fresh_name(), colour, light, 0.25, "wide", phase=r.random())

    stars = [make_star("primary")]
    if "close" in system:
        stars.append(make_star("close"))
    if "wide" in system:
        stars.append(make_star("wide"))
    return tuple(stars)


HOLE_CHANCE = 0.07  # Carlo (2026-12-19): now and then a system has a black hole


def make_hole(r: random.Random, language) -> Star | None:
    """A black hole far out in a system, rarely: its own stream and its own name, so the rest of a system stays as it was."""
    if r.random() >= HOLE_CHANCE:
        return None
    return Star(namer(r, language, (2, 3), 5)(), "black", "no", 0.0, "hole", phase=r.random())


def make_planet(r: random.Random, stars: tuple[Star, ...], fresh_name, moons: int | None = None, year_days: int | None = None,
                gravity: float | None = None, air: str | None = None, past=None, tilt: float | None = None, hole=None) -> Planet:
    """A planet under `stars`; what a star system fixes (moons, year, gravity, air) can be given. With `past`
    (genesis.Genesis) its sky, smell, seas, rocks and weather are those its history made."""
    day = r.randint(16, 40)
    count = r.choices([0, 1, 2, 3], weights=[2, 4, 3, 1])[0] if moons is None else moons
    made = tuple(Moon(fresh_name(), r.choice(["white", "red", "green", "blue", "gold", "pale"]), r.uniform(5, 30), r.random())
                 for _ in range(count))
    weather = r.choice(list(ALIEN_WEATHER))
    rolled_tilt = r.random()
    if past is not None:
        from . import genesis

        sky, smell, sea, weather = genesis.sky_of(past, r), genesis.smell_of(past, r), genesis.sea_of(past), genesis.weather_of(past, r)
        return Planet(stars=stars, moons=made, day_hours=day, year_days=year_days or 30, tilt=rolled_tilt if tilt is None else tilt,
                      gravity=gravity or 1.0, air=air or "normal", sky=sky, smell=smell, sound=r.choice(SOUNDS), sand=r.choice(SANDS),
                      rock=r.choice(ROCKS), sea=sea, weather=weather, liquid=past.liquid_word(), genesis=past, hole=hole)
    return Planet(
        stars=stars,
        moons=made,
        day_hours=day,
        year_days=r.randint(16, 60) if year_days is None else year_days,
        tilt=rolled_tilt,
        gravity=round(r.uniform(0.5, 1.7), 1) if gravity is None else gravity,
        air=r.choices(["thin", "normal", "thick"], weights=[2, 3, 2])[0] if air is None else air,
        sky=r.choice(SKY_COLOURS),
        smell=r.choice(SMELLS),
        sound=r.choice(SOUNDS),
        sand=r.choice(SANDS),
        rock=r.choice(ROCKS),
        sea=r.choice(SEAS),
        weather=weather,
    )


def generate(seed: int, language) -> Planet:
    """A lone planet of its own system (the island worlds before the star system, flag `system` off)."""
    r = rng.stream(seed, "alien")
    fresh_name = namer(r, language)
    day = r.randint(16, 40)
    stars = make_stars(r, fresh_name)
    moons = r.choices([0, 1, 2, 3], weights=[2, 4, 3, 1])[0]
    made = tuple(Moon(fresh_name(), r.choice(["white", "red", "green", "blue", "gold", "pale"]), r.uniform(5, 30), r.random())
                 for _ in range(moons))
    weather = r.choice(list(ALIEN_WEATHER))
    return Planet(
        stars=stars, moons=made, day_hours=day, year_days=r.randint(16, 60), tilt=r.random(),
        gravity=round(r.uniform(0.5, 1.7), 1), air=r.choices(["thin", "normal", "thick"], weights=[2, 3, 2])[0],
        sky=r.choice(SKY_COLOURS), smell=r.choice(SMELLS), sound=r.choice(SOUNDS), sand=r.choice(SANDS), rock=r.choice(ROCKS),
        sea=r.choice(SEAS), weather=weather,
    )
