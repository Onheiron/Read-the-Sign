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
from dataclasses import dataclass

from . import rng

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
TALL = ("forest", "jungle", "taiga")
LOW = ("grassland", "tundra", "swamp")
SANDY = ("desert", "beach")


@dataclass(frozen=True)
class Star:
    name: str
    colour: str
    light: str
    brightness: float
    period: int  # hours from one rise to the next
    phase: float  # where in its cycle it starts, 0..1

    def up(self, hour: float) -> bool:
        return math.sin(2 * math.pi * (hour / self.period + self.phase)) > 0

    def sun(self) -> str:
        return f"the {self.light} sun {self.name}"


@dataclass(frozen=True)
class Moon:
    name: str
    colour: str
    period: int
    phase: float

    def up(self, hour: float) -> bool:
        return math.sin(2 * math.pi * (hour / self.period + self.phase)) > 0.2


@dataclass(frozen=True)
class Planet:
    stars: tuple[Star, ...]
    moons: tuple[Moon, ...]
    day_hours: int
    year_days: int
    tilt: float  # 0 = no seasons, 1 = harsh seasons
    gravity: float  # 1.0 = what your old body was used to
    air: str  # thin, normal, thick
    sky: str
    smell: str
    sound: str
    palette: tuple[str, ...]
    tree: str
    ground: str
    sand: str
    rock: str
    sea: str
    weather: str  # this planet's own kind of weather

    # --- light -----------------------------------------------------------
    @property
    def start(self) -> int:
        """Landing is a third of the way into the planet's day, like 08:00 at home."""
        return round(self.day_hours * 8 / 24)

    def suns_up(self, turn: int) -> list[Star]:
        h = turn + self.start + 0.5
        return [s for s in self.stars if s.up(h)]

    def changes(self, turn: int) -> list[str]:
        """Suns that rose or set during the last hour."""
        out = []
        h = turn + self.start
        for s in self.stars[1:]:
            before, now = s.up(h - 0.5), s.up(h + 0.5)
            if before != now:
                out.append(f"{cap(s.sun())} {'rises' if now else 'sets'}.")
        return out

    def second_light(self, turn: int) -> Star | None:
        """A lesser sun lighting the sky while the main one is down."""
        h = turn + self.start + 0.5
        if self.stars[0].up(h):
            return None
        return next((s for s in self.stars[1:] if s.up(h)), None)

    def sky_sentence(self, period: str, weather: str, turn: int, r: random.Random) -> str:
        parts = list(self.changes(turn))
        main = self.stars[0]
        if weather in ALIEN_WEATHER:
            parts.append(ALIEN_WEATHER[weather][0])
        if period == "day":
            up = self.suns_up(turn)
            if weather in ("cloudy", "rain", "snow", "fog", "sandstorm"):
                parts.append(r.choice([f"The {self.sky} sky is hidden behind cloud.", f"{cap(main.sun())} is a smear behind the clouds."]))
                if weather != "cloudy":
                    parts.append({"rain": "Rain falls, warm and faintly oily.", "snow": "Snow falls, tinted the colour of the sky.",
                                  "fog": "A thick fog swallows the land.", "sandstorm": "Grit whips through the air."}[weather])
            elif len(up) > 1:
                names = " and ".join(s.sun() for s in up)
                parts.append(f"{names[0].upper() + names[1:]} share the {self.sky} sky, and every shape casts {len(up)} shadows.")
            else:
                parts.append(r.choice([f"{cap(main.sun())} hangs in a {self.sky} sky.",
                                       f"{cap(main.light)} light from {main.name} lies over everything."]))
        elif period in ("dawn", "dusk"):
            word = "rising" if period == "dawn" else "setting"
            parts.append(f"{cap(main.sun())} is {word}, and the {self.sky} sky burns at the edges.")
        else:
            second = self.second_light(turn)
            if second:
                parts.append(f"{cap(main.sun())} is down, but {second.sun()} is still up: the land lies in {second.light} half-light.")
            else:
                moons = [m for m in self.moons if m.up(turn + self.start + 0.5)]
                if moons and weather in ("clear", "cloudy"):
                    names = " and ".join(f"the {m.colour} moon {m.name}" for m in moons)
                    parts.append(f"It is night. {names[0].upper() + names[1:]} {'is' if len(moons) == 1 else 'are'} up.")
                else:
                    parts.append(r.choice(["It is a black night, without a moon.", "Night has fallen; you can barely see."]))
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

    # --- land ------------------------------------------------------------
    def colour(self, biome: str) -> str:
        return self.palette[sum(map(ord, biome)) % len(self.palette)]

    def here(self, biome: str, r: random.Random) -> str | None:
        c = self.colour(biome)
        if biome in TALL:
            mood = {"forest": "", "jungle": " hung with dripping vines", "taiga": " rimed with frost"}[biome]
            return r.choice([f"You stand among {c} {self.tree}{mood}.",
                             f"{cap(c)} {self.tree}{mood} crowd around you, blotting out the sky.",
                             f"You walk under a roof of {c} {self.tree}{mood}, in a coloured gloom."])
        if biome in LOW:
            mood = {"grassland": "", "tundra": ", stiff with frost", "swamp": " floating on black water"}[biome]
            return r.choice([f"{cap(c)} {self.ground}{mood} cover the ground around you.",
                             f"You wade through {c} {self.ground}{mood}.",
                             f"A plain of {c} {self.ground}{mood} stretches around you."])
        if biome in SANDY:
            shore = " at the edge of the " + self.sea + " sea" if biome == "beach" else ""
            return r.choice([f"You stand on {self.sand}{shore}.", f"{cap(self.sand)} shifts under your feet{shore}."])
        if biome in ("hills", "mountain", "peak"):
            high = {"hills": "a hilltop", "mountain": "a mountainside", "peak": "a summit"}[biome]
            return f"You stand on {high} of {self.rock} stone, patched with {self.colour('hills')} {self.ground}."
        return None

    def night(self, biome: str) -> str | None:
        if biome in TALL:
            return f"The {self.tree} are black shapes around you; some of them glow faintly."
        if biome in LOW:
            return f"The {self.ground} rustle unseen around you in the dark."
        return None

    def detail(self, biome: str) -> str | None:
        if biome in TALL or biome in LOW:
            return f"Up close, the {self.tree if biome in TALL else self.ground} pulse slowly, as if breathing."
        return None

    def noun(self, kind: str, subject: str, r: random.Random) -> str | None:
        """An alien noun phrase for land and water seen from afar ("+" marks a plural)."""
        if kind == "land":
            c = self.colour(subject)
            if subject in TALL:
                return r.choice([f"a wood of {c} {self.tree}", f"{c} {self.tree}+"])
            if subject in LOW:
                return r.choice([f"a plain of {c} {self.ground}", f"{c} {self.ground}+"])
            if subject in SANDY:
                return f"a stretch of {self.sand}"
        if kind == "water" and subject == "ocean":
            return r.choice([f"the {self.sea} sea", f"the {self.sea} line of the sea"])
        if kind == "relief":
            return {"hills": f"{self.rock} hills+", "mountain": f"{self.rock} mountains+", "peak": f"a lone {self.rock} peak"}[subject]
        return None

    def same(self, biome: str) -> str | None:
        """More of the land you stand in; always a plural."""
        if biome in TALL:
            return f"more {self.tree}"
        if biome in LOW:
            return f"more {self.ground}"
        return None

    def season_line(self, season: str, r: random.Random) -> str:
        c = self.colour("grassland")
        lines = {
            "spring": [f"New {c} {self.ground} are uncurling everywhere.", f"The {self.tree} are swelling with sap."],
            "summer": ["The heat of the long summer hangs over the land.", f"The {self.ground} have opened wide to the light."],
            "autumn": [f"The {self.tree} are shedding husks that crunch underfoot.", "The air is full of drifting seed-threads."],
            "winter": [f"The {self.ground} have curled tight against the cold.", "Frost forms strange, branching patterns on every surface."],
        }
        return r.choice(lines[season])

    def summary(self) -> list[str]:
        """What the ship's scanners say before landing."""
        suns = ", ".join(f"{s.name} ({s.light})" for s in self.stars)
        lines = [f"Suns: {suns}." + (" Their cycles do not line up: the light will never repeat the same way." if len(self.stars) > 1 else "")]
        lines.append(f"A day here lasts {self.day_hours} hours; a year, {self.year_days} days.")
        if self.moons:
            lines.append("Moons: " + ", ".join(f"{m.name} ({m.colour})" for m in self.moons) + ".")
        g = "heavy" if self.gravity > 1.25 else "light" if self.gravity < 0.75 else "close to what you know"
        lines.append(f"Gravity {self.gravity:.1f}, {g}. The air is {self.air}; the sky is {self.sky}.")
        return lines


def cap(text: str) -> str:
    return text[0].upper() + text[1:]


def generate(seed: int, language) -> Planet:
    r = rng.stream(seed, "alien")
    used: set[str] = set()

    def fresh_name() -> str:
        for _ in range(20):
            n = language.name(r, 1, 2)
            if n not in used:
                break
        used.add(n)
        return n

    n_stars = r.choices([1, 2, 3], weights=[5, 4, 2])[0]
    day = r.randint(16, 40)
    stars = []
    for i in range(n_stars):
        colour, light, bright, _w = r.choices(STAR_TYPES, weights=[t[3] for t in STAR_TYPES])[0]
        # companions get periods that do not divide the main one, so the pattern runs for a very long time
        period = day if i == 0 else int(day * r.uniform(0.55, 2.6)) + r.choice([1, 3, 7])
        stars.append(Star(fresh_name(), colour, light, bright * (1 if i == 0 else 0.7), period,
                          -0.25 if i == 0 else r.random()))  # the main sun is up from a quarter to three quarters of the day
    moons = tuple(Moon(fresh_name(), r.choice(["white", "red", "green", "blue", "gold", "pale"]),
                       r.randint(day + 3, day * 3), r.random()) for _ in range(r.choices([0, 1, 2, 3], weights=[2, 4, 3, 1])[0]))
    palette = tuple(r.sample(PALETTE, k=4))
    weather = r.choice(list(ALIEN_WEATHER))
    return Planet(
        stars=tuple(stars),
        moons=moons,
        day_hours=day,
        year_days=r.randint(16, 60),
        tilt=r.random(),
        gravity=round(r.uniform(0.5, 1.7), 1),
        air=r.choices(["thin", "normal", "thick"], weights=[2, 3, 2])[0],
        sky=r.choice(SKY_COLOURS),
        smell=r.choice(SMELLS),
        sound=r.choice(SOUNDS),
        palette=palette,
        tree=r.choice(TREES),
        ground=r.choice(GROUND),
        sand=r.choice(SANDS),
        rock=r.choice(ROCKS),
        sea=r.choice(SEAS),
        weather=weather,
    )
