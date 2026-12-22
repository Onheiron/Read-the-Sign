"""M17 genesis: billions of years of a planet, cause by cause (Carlo, 2026-12-18: "miliardi di anni di evoluzione dei
pianeti... cause-effetto a molto lungo termine con linee evolutive in base a condizioni reali simulate").

Not a year-by-year timeline, but the chain a planet scientist would tell:

- The star: its colour gives its mass, its mass how long it shines (`LIFE`), and the system an age within that.
- The planet: what it formed from (`stuff`: iron-rich, rocky, icy, by where it formed against the frost line), whether its
  core is still molten (size, iron, age) and so whether it has a magnetic field to shield its air.
- The air: what its rocks and ices breathed out (`OUTGAS`), less what its gravity could not hold at its warmth (a light
  gas escapes a small hot world: `_holds`) and what the star's wind stripped without a field; then the greenhouse
  (`_surface_temp`), which may run away on a hot wet world (seas boil, CO₂ and acid clouds) or freeze its CO₂ out on a cold
  one, leaving nitrogen and methane.
- The liquid: whatever is liquid at its surface warmth and pressure among what it holds (`SOLVENTS`: water, ammonia,
  methane and ethane, sulphuric acid, liquid nitrogen, molten sulphur), and how much of it there is (the seas).
- Life: born in that liquid if there is energy and time (`CHEMISTRY`: carbon in water, carbon in ammonia, hydrocarbon
  life in methane, sulphur life in acid...), slower in the cold and in the dark; its stages (cells, mats, the air
  changed by light-eaters, many-celled bodies, the land, minds) each take an age; light-eaters change the air (oxygen
  on a water world), which may freeze the world over (the methane that kept it warm is gone).
- Eras (`Era`): what happened and when (Gyr ago), and what it did; impacts and freezes wipe lineages out and the
  survivors radiate.
- Lineages (`Lineage`): the great kins of animals, each born in an era in answer to a pressure of the world (`pressures`:
  heavy or light gravity, dense or thin air, dark, cold, heat, radiation, harsh seasons, a thick liquid) with the body
  that answer gave it. fauna.py draws every species from a lineage; flora.py draws the plants' colours from the star's
  light and their shapes from gravity, air and chemistry.

The game's warmth (0..1, as the world's climate map) is always measured against the planet's own liquid: 0 is where it
freezes, about 0.3 the edge of frost, 1 scorching for life made of it. climate.py turns it back into real degrees.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from functools import lru_cache

from . import rng

# colour: mass (suns), years of light it has (Gyr, about 10 · M^-2.5), its peak light (what plants do not want to waste)
STARS = {"red": (0.35, 13.8, "red"), "orange": (0.7, 13.8, "orange"), "yellow": (1.0, 10.0, "yellow"),
         "white": (1.5, 3.6, "white"), "blue": (2.2, 1.4, "blue")}

# gas: molar mass, what it is called, how strongly it warms (greenhouse per bar)
GASES = {
    "H2": (2, "hydrogen", 0.3), "He": (4, "helium", 0.0), "CH4": (16, "methane", 1.6), "NH3": (17, "ammonia", 1.2),
    "H2O": (18, "water vapour", 1.2), "N2": (28, "nitrogen", 0.05), "O2": (32, "oxygen", 0.0), "CO2": (44, "carbon dioxide", 0.7),
    "SO2": (64, "sulphur dioxide", 0.6), "Ar": (40, "argon", 0.0), "C2H6": (30, "ethane", 0.8),
}
# what a world's stuff breathes out at first: gas -> share
OUTGAS = {
    "iron": {"CO2": 0.55, "N2": 0.2, "H2O": 0.15, "SO2": 0.1},
    "rock": {"CO2": 0.45, "N2": 0.25, "H2O": 0.25, "SO2": 0.05},
    "ice": {"N2": 0.35, "CH4": 0.25, "NH3": 0.15, "H2O": 0.2, "CO2": 0.05},
}
# solvent: freezes (K), boils at 1 bar (K), what it needs in the air or the ground, what its seas look like, the word
SOLVENTS = {
    "water": (273, 373, "H2O", "water"),
    "ammonia": (195, 240, "NH3", "ammonia"),
    "methane": (91, 185, "CH4", "methane and ethane"),
    "acid": (283, 590, "SO2", "sulphuric acid"),
    "nitrogen": (63, 77, "N2", "liquid nitrogen"),
    "sulphur": (388, 718, "SO2", "molten sulphur"),
}
SEA_LOOK = {"water": "blue", "ammonia": "milky", "methane": "black, oily", "acid": "pale yellow", "nitrogen": "clear, smoking",
            "sulphur": "blood-red"}
# what life is made of in each liquid, how readily it starts, how fast it goes (cold chemistry is slow)
CHEMISTRY = {
    "water": ("carbon in water", 0.9, 1.0),
    "ammonia": ("carbon in ammonia", 0.55, 0.6),
    "methane": ("hydrocarbon life, its cells walled with nitrogen", 0.35, 0.3),
    "acid": ("sulphur life, armoured against its own acid", 0.3, 0.7),
    "sulphur": ("silicon and sulphur, slow as crystals", 0.12, 0.25),
    "nitrogen": ("a chemistry so cold it barely moves", 0.04, 0.08),
}
STAGES = ["none", "cells", "mats", "bodies", "land", "minds"]


@dataclass(frozen=True)
class Era:
    ago: float  # Gyr before now
    title: str
    text: str
    cause: str = ""  # what made it happen
    effect: str = ""  # what it did
    kind: str = ""  # formed, seas, impact, life, air, freeze, bloom, land, extinction, minds, ...
    seen: str = ""  # who can read it: "orbit" (the ship), "rocks" (strata, fossils), "folk" (what peoples remember)


@dataclass(frozen=True)
class Lineage:
    id: str
    name: str  # what science would call them: "the shell-backs"
    era: int  # index of the era they came out of
    home: str  # sea, land, air, burrow
    answer: str  # the pressure they answered: heavy, dark, cold...
    bodies: tuple[str, ...]  # body-plan words their species draw from
    coats: tuple[str, ...]
    why: str  # one sentence: how the world made them so
    extinct: bool = False


@dataclass(frozen=True)
class Genesis:
    age: float  # Gyr
    star: str
    stuff: str  # iron, rock, ice
    shield: bool  # a magnetic field
    volcanic: bool
    pressure: float  # bar at the surface
    gases: tuple[tuple[str, float], ...]  # the air: gas, share, most first
    temp: float  # mean surface temperature, K
    liquid: str  # "" (none) or a key of SOLVENTS
    sea: float  # share of the surface under it
    life: int  # index of STAGES reached
    chemistry: str  # what life is made of, or ""
    light: float  # how much of the star's light reaches the ground (0..1)
    eras: tuple[Era, ...] = ()
    lineages: tuple[Lineage, ...] = ()
    pressures: tuple[str, ...] = ()
    kind: str = ""  # the class shown on the bridge (KINDS)
    tech: int = 0  # M18: the level its minds stand at now (tech.LEVELS), their peak, their path (fire/growth), why they fell
    peak: int = 0
    path: str = ""
    fall: str = ""
    gone: str = ""  # M19: how the ones before died (mysteries.DEATHS), how far they had come, by which path; what moves there now
    gone_peak: int = 0
    gone_path: str = ""
    strange: str = ""

    # --- in words ------------------------------------------------------------
    @property
    def stage(self) -> str:
        return STAGES[self.life]

    def liquid_word(self) -> str:
        """What its seas are of, or "" (none)."""
        return SOLVENTS[self.liquid][3] if self.liquid else ""

    def air_words(self, n: int = 3) -> str:
        if self.pressure < 0.01:
            return "almost no air"
        parts = [f"{GASES[g][1]} {round(100 * s)}%" for g, s in self.gases[:n] if s >= 0.01]
        return ", ".join(parts)

    def main_gas(self) -> str:
        return GASES[self.gases[0][0]][1] if self.gases else ""

    def share(self, gas: str) -> float:
        return dict(self.gases).get(gas, 0.0)

    def celsius(self, warmth: float) -> float:
        """The game's warmth (0..1, against this planet's liquid) as real degrees."""
        lo, hi = SOLVENTS[self.liquid][:2] if self.liquid else (273, 373)
        if not self.liquid:  # a dry world: warmth is measured against its mean
            return self.temp - 273 + (warmth - 0.55) * 58
        return lo - 273 + (warmth - 0.293) * 58 * (hi - lo) / 100

    def summary(self) -> list[str]:
        """What the ship reads from orbit."""
        out = [f"Age {self.age:.1f} billion years. Formed of {STUFF_WORD[self.stuff]}"
               + ("; its molten core gives it a magnetic field." if self.shield else "; no magnetic field shields it.")]
        if self.pressure < 0.01:
            out.append("Almost no air: what it had, its weak pull or the star's wind took away.")
        else:
            out.append(f"Air at {self.pressure:.2g} bar: {self.air_words()}.")
        out.append(f"Mean surface {round(self.temp - 273)}°C." + (f" Seas of {self.liquid_word()} cover {round(100 * self.sea)}% of it." if self.liquid
                   else " Nothing stays liquid on its surface."))
        out.append({0: "No sign of life.", 1: f"Life: single cells, {self.chemistry}.", 2: f"Life: mats and films, {self.chemistry}.",
                    3: f"Life: many-celled, in its seas, {self.chemistry}.", 4: f"Life on its land, {self.chemistry}.",
                    5: f"Life, {self.chemistry}; and minds: peoples, cities."}[self.life])
        return out


STUFF_WORD = {"iron": "iron and rock, close to its star", "rock": "rock", "ice": "rock and ice, far out where ices froze"}
# what the bridge calls a world, its colour on the system map, and how the scanner sums it up
KINDS = {
    "garden": ("Mg", "a living world of seas, air and seasons"),
    "ocean": ("Mr", "a world of open sea, scattered with islands"),
    "jungle": ("Mf", "a hot, wet world, thick with life"),
    "desert": ("Ms", "a dry world, its life in a few wet places"),
    "tundra": ("Mt", "a cold world, its life hardy and slow"),
    "frozen": ("Mi", "an icebound world; its life clings to the thaw"),
    "hothouse": ("Mk", "a hothouse under acid clouds"),
    "methane": ("Ma", "a frozen world of methane seas under an orange haze"),
    "ammonia": ("Mb", "a cold world of ammonia seas"),
    "sulphur": ("Mk", "a world of fire and molten sulphur"),
    "barren": ("Mq", "a dead rock under a black sky"),
    "dust": ("Ms", "a dry, dead world under a pale sky"),
    "frost": ("Mi", "a frozen desert under a thin, cold sky"),
    "iceball": ("Mi", "a ball of ice with no air to speak of"),
}


# --- the simulation ----------------------------------------------------------------------------------------------------
def star_age(r, colour: str) -> float:
    lives = STARS[colour][1]
    return round(r.uniform(0.6, min(12.5, 0.92 * lives)), 1)


def _holds(gas: str, gravity: float, temp: float) -> float:
    """How much of a gas a world keeps over the ages (0..1): heavy gases stay, light ones leak from small hot worlds."""
    m = GASES[gas][0]
    grip = gravity * math.sqrt(m / 28) / math.sqrt(max(temp, 30) / 255)
    return max(0.0, min(1.0, (grip - 0.35) / 0.5))


def _surface_temp(t_eq: float, pressure: float, gases: dict[str, float]) -> float:
    """Earth's 33 K at 1 bar, Venus's 450 K at 90 bar of CO₂, Titan's few K: the warming saturates as the air thickens."""
    warm = sum(GASES[g][2] * s for g, s in gases.items())
    return t_eq + 0.78 * t_eq * math.sqrt(math.log1p(max(0.0, pressure))) * (0.15 + warm) if pressure > 0 else t_eq


def _liquid(temp: float, pressure: float, have: dict[str, float], stuff: str, volcanic: bool) -> str:
    """What is liquid at the surface, among what the world holds (the one that fits best)."""
    best, fit = "", 9.0
    for key, (lo, hi, need, _w) in SOLVENTS.items():
        hi_p = hi * (1 + 0.08 * math.log10(max(pressure, 0.01)))  # more pressure, a higher boiling point
        if pressure < 0.006 and key != "sulphur":
            continue  # no air: it boils off
        if not (lo <= temp <= hi_p):
            continue
        if key == "sulphur" and not volcanic:
            continue
        if have.get(need, 0) <= 0.0 and not (key == "water" and stuff == "ice"):
            continue
        mid = (lo + hi_p) / 2
        f = abs(temp - mid) / (hi_p - lo) - 0.2 * (key == "water")
        if f < fit:
            best, fit = key, f
    return best


def _norm(gases: dict[str, float]) -> dict[str, float]:
    total = sum(gases.values()) or 1.0
    return {g: s / total for g, s in gases.items() if s / total >= 0.001}


def _forming(seed: int, age: float, stuff: str, warmth: float, size: str, moons: int) -> Era:
    """How this world came together (Carlo, 2026-12-22: "every planet has the same story"): told from its own make and
    place, on a stream of its own so the planet itself stays as it was."""
    r = rng.stream(seed, "genesis-told", "forming")
    where = ("in the scorching inner disc, where only iron and rock could stand the heat" if stuff == "iron" else
             "out past the frost line, where water and ammonia froze into the dust" if stuff == "ice" else
             "in the middle of the young disc, among rock and dust")
    how = r.choice([
        "It grew fast, in a few million years, swallowing its neighbours one by one",
        "It grew slowly, a pebble at a time, the last of the worlds near it to finish",
        "It began as two worlds that circled each other and in the end ran together",
        "It was born further out and drifted in to where it circles now, pulled by the bigger worlds",
        "For an age a ring of rubble circled it, until the ring fell in" if moons == 0 else "Its moons grew out of the dust it left round itself",
    ])
    size_w = {"small": "a small world", "medium": "a world", "large": "a heavy world"}[size]
    title = {"iron": "The forming in the heat", "ice": "The forming in the cold", "rock": "The forming"}[stuff]
    return Era(age, title, f"Out of the dust round the young star came {size_w} of {STUFF_WORD[stuff].split(',')[0]}, {where}. {how}.",
               kind="formed", seen="orbit")


def _bombardment(seed: int, age: float, warmth: float, size: str, liquid: str, volcanic: bool) -> Era:
    """The stones that fell on it after its forming: heavy far out, light close in, scars kept or wiped away."""
    r = rng.stream(seed, "genesis-told", "bombardment")
    hail = (1.6 if warmth < 0.72 else 0.6 if warmth > 1.25 else 1.0) * r.uniform(0.5, 1.6)
    long = round(r.uniform(0.2, 0.8), 1)
    when_ = round(age - r.uniform(0.3, 0.9), 1)
    if hail > 1.4:
        title, text = "The hail from the outer dark", (f"For {long} billion years, ice and stone fell out of the cold beyond it; "
                                                         "craters lie on craters, and the biggest basins are older than any sea.")
    elif hail > 0.9:
        title, text = "The long bombardment", f"Stones left over from the forming fell for {long} billion years."
    elif hail > 0.6:
        title, text = "The rain of stones", f"A thinner rain of stones fell for {long} billion years, then stopped all at once."
    else:
        title, text = "A quiet youth", "Few stones fell on it once it was formed; its bigger neighbours swept its way clear."
    scars = ("its seas and its weather have worn the old craters down" if liquid else
             "its fire has poured new rock over the old craters" if volcanic else
             "nothing has worn them away: the oldest craters still show, sharp as the day they fell")
    if title != "A quiet youth":
        text += f" Since then {scars}."
    return Era(when_, title, text, kind="impact", seen="orbit")


@lru_cache(maxsize=32)
def make(seed: int, colour: str, age: float, warmth: float, size: str, gravity: float, moons: int, tilt: float) -> Genesis:
    """A planet's whole past, from its seed, its star (colour, the system's age), the light it gets (`warmth`, 1 as at
    home), its size and gravity, its moons and its tilt."""
    r = rng.stream(seed, "genesis")
    t_eq = 255 * warmth
    stuff = "iron" if warmth > 1.25 and r.random() < 0.6 else "ice" if warmth < 0.72 else "rock"
    core = {"small": 1.5, "medium": 7.0, "large": 13.0}[size] * (1.4 if stuff == "iron" else 0.8 if stuff == "ice" else 1.0)
    molten = age < core or moons >= 3 and r.random() < 0.5
    fld = molten and size != "small" or (molten and stuff == "iron")
    volcanic = molten and (stuff != "ice" or moons >= 2)
    eras: list[Era] = [_forming(seed, age, stuff, warmth, size, moons)]
    moon_born = moons >= 1 and r.random() < 0.5
    if moon_born:
        eras.append(Era(age - 0.05, "The great collision", "A world as big as a moon struck it; out of the wreck its first moon formed.",
                        cause="the crowded young system", effect="the planet's tilt, and its moon", kind="impact", seen="orbit"))
    # the first air, what it can hold, and what the star's wind takes without a field
    rich = {"small": 0.15, "medium": 1.0, "large": 3.2}[size] * {"iron": 0.8, "rock": 1.0, "ice": 2.2}[stuff] * r.uniform(0.6, 1.5)
    gases = {g: s * _holds(g, gravity, t_eq) for g, s in OUTGAS[stuff].items()}
    if size == "large" and t_eq < 200:
        gases["H2"] = 0.6 * _holds("H2", gravity * 1.6, t_eq)
    if not fld:
        for g in ("H2O", "NH3", "CH4", "H2"):
            if g in gases:
                gases[g] *= 0.3 if t_eq > 200 else 0.7
        rich *= 0.5 if t_eq > 200 else 0.85
    kept = sum(gases.values()) / max(1e-6, sum(OUTGAS[stuff].values()))
    pressure = rich * kept
    gases = _norm(gases)
    temp = _surface_temp(t_eq, pressure, gases)
    if pressure < 0.02:
        eras.append(Era(age - 0.6, "The air bled away", "Its pull was too weak to hold its first air, and the star's wind blew the rest off.",
                        cause="its small size" if size == "small" else "no magnetic field", effect="a bare, airless surface", kind="air", seen="orbit"))
        pressure = round(pressure * 0.05, 4)
        temp = t_eq
    # rain on rock draws carbon dioxide into stone (the slow thermostat of a wet world), and most water rains into seas
    if stuff != "ice" and 200 < t_eq < 292 and gases.get("H2O", 0) > 0.02 and pressure > 0.05:
        gases["CO2"] = gases.get("CO2", 0) * 0.03
        gases["SO2"] = gases.get("SO2", 0) * 0.1
        gases["H2O"] = min(gases["H2O"], 0.02)
        gases = _norm(gases)
        pressure *= 0.6
        temp = _surface_temp(t_eq, pressure, gases)
        eras.append(Era(round(age - 0.7, 1), "The rain that turned to stone", "Rain fell on the bare rock for an age and carried "
                        "the carbon of the air into the seas, where it settled as stone; the air cleared and the world cooled.",
                        cause="seas and rock", effect="an air of nitrogen, and a climate that stays mild", kind="air", seen="rocks"))
    # a runaway greenhouse on a hot wet world, or the CO₂ frozen out on a cold one
    if temp > 330 and gases.get("H2O", 0) > 0.05 and pressure > 0.2:
        pressure *= r.uniform(20, 60)
        gases.pop("H2O", None)
        gases["CO2"] = gases.get("CO2", 0) + 0.6
        gases["SO2"] = gases.get("SO2", 0) + 0.05
        gases = _norm(gases)
        temp = _surface_temp(t_eq, pressure, gases)
        eras.append(Era(round(age * 0.6, 1), "The seas boiled", "It was too close to its star: water vapour warmed it, the warmth raised more vapour, "
                        "until the seas boiled into the sky and the water was lost to space.", cause="the star's light and its own steam",
                        effect="a crushing air of carbon dioxide under clouds of acid", kind="air", seen="orbit"))
    if temp < 195 and gases.get("CO2", 0) > 0:
        gases["CO2"] *= 0.05
        gases = _norm(gases)
        temp = _surface_temp(t_eq, pressure, gases)
    liquid = _liquid(temp, pressure, gases, stuff, volcanic)
    if liquid == "water":  # most of it is in the seas; the seas take up the sulphur too
        gases["H2O"] = min(gases.get("H2O", 0.0), 0.02)
        gases["SO2"] = gases.get("SO2", 0.0) * 0.1
        gases = _norm(gases)
    if liquid:
        need = SOLVENTS[liquid][2]
        budget = gases.get(need, 0) * 2 + (0.6 if stuff == "ice" and liquid == "water" else 0) + (0.4 if liquid == "water" else 0.2)
        sea = round(max(0.08, min(0.88, budget * r.uniform(0.6, 1.2) * (0.7 if size == "small" else 1.0))), 2)
        eras.append(Era(round(age - 0.4, 1), f"The first seas of {SOLVENTS[liquid][3]}",
                        f"The world cooled enough for {SOLVENTS[liquid][3]} to rain out of its air and stand in its hollows.",
                        cause="the cooling crust and the air it breathed out", effect="seas", kind="seas", seen="orbit"))
    else:
        sea = 0.0
    eras.append(_bombardment(seed, age, warmth, size, liquid, volcanic))
    # light at the ground: clouds and haze of a thick air hold it back; a dim star gives little
    light = max(0.02, min(1.0, {"red": 0.45, "orange": 0.75, "yellow": 1.0, "white": 1.1, "blue": 1.2}[colour] / (1 + 0.15 * pressure)))
    if gases.get("CH4", 0) > 0.03 and pressure > 0.5:
        light *= 0.4  # an orange haze
    # life
    life, chem = 0, ""
    if liquid and age > 0.8:
        chem, start, speed = CHEMISTRY[liquid]
        if r.random() < start:
            energy = min(1.0, 0.35 + 0.65 * light) * (1.3 if volcanic else 1.0)
            pace = speed * energy
            born = age - r.uniform(0.3, 0.9)
            life = 1
            eras.append(Era(round(born, 1), "The first cells", f"In warm pores of the sea floor, chemistry in {SOLVENTS[liquid][3]} learned to copy itself.",
                            cause="the seas and the heat of the young crust", effect="life", kind="life", seen="rocks"))
            steps = []
            t = born
            for stage, dur, title, text in (
                (2, 0.7, "The mats", "Living films spread over the shallows and stained them; some learned to eat light."),
                (3, 1.4, "The first bodies", "Cells began to live together as one body, with parts that did different work."),
                (4, 0.6, "Onto the land", "Bodies crept out of the seas onto the shores and stayed."),
                (5, 1.1, "The minds", "One kin of the land began to make things, to speak, to remember."),
            ):
                need = dur / pace * r.uniform(0.8, 1.25)  # at the least: each stage waits on chance as well
                if t - need < 0.02:
                    break
                t -= need
                steps.append((stage, need, title, text))
            if steps and steps[-1][0] == 5:  # minds are young wherever they are: the stages took as long as the world had
                stretch = (born - r.uniform(0.0005, 0.003)) / sum(s[1] for s in steps)
                steps = [(st, d * stretch, ti, tx) for st, d, ti, tx in steps]
            t = born
            for stage, need, title, text in steps:
                t -= need
                life = stage
                eras.append(Era(round(t, 2) if t >= 0.05 else round(t, 5), title, text, kind={2: "mats", 3: "bloom", 4: "land", 5: "minds"}[stage],
                                seen="rocks" if stage < 5 else "folk"))
                if stage == 2 and liquid == "water" and light > 0.3:  # light-eaters fill the air with oxygen
                    o2 = 0.21 * r.uniform(0.6, 1.4)
                    gases["O2"] = o2
                    gases["CO2"] = gases.get("CO2", 0) * 0.02
                    gases.pop("CH4", None)
                    gases = _norm(gases)
                    oxy = round(t - r.uniform(0.2, 0.6), 1)
                    eras.append(Era(oxy, "The air changed", "The light-eaters breathed out oxygen until it rusted the seas and filled the sky.",
                                    cause="the mats", effect="an air of oxygen, and an end to the old methane", kind="air", seen="rocks"))
                    if r.random() < 0.6:
                        eras.append(Era(round(oxy - 0.15, 1), "The white world", "With the methane gone the world lost its blanket "
                                        "and froze from pole to pole; life held on at the vents and under the ice.",
                                        cause="the oxygen", effect="the first great dying; the cold-proof survived", kind="freeze", seen="rocks"))
                elif stage == 2 and liquid == "methane":
                    gases["H2"] = gases.get("H2", 0) * 0.2
                    gases = _norm(gases)
    temp = _surface_temp(t_eq, pressure, gases)
    if liquid == "water" and life >= 1 and temp < 276:  # frozen over: the volcanoes fill the air again until the ice lets go
        temp = r.uniform(277, 291)
        last = next((e.ago for e in eras if e.kind == "freeze"), None)
        eras.append(Era(round((last if last is not None else age * 0.4) - 0.1, 2), "The thaw",
                        "Under the ice the volcanoes kept breathing; the air thickened with their smoke for millions of years until "
                        "the ice let go, and the world has stayed just warm enough ever since.",
                        cause="the volcanoes' carbon, with no rain to draw it down", effect="the seas came back", kind="thaw", seen="rocks"))
    if liquid == "water" and life >= 3:
        temp = min(temp, 318)  # a living world keeps itself in its liquid's range
    if liquid and temp < SOLVENTS[liquid][0] - 2:  # cooler than it froze at: its seas are ice now
        eras.append(Era(round(age * 0.3, 1), "The seas froze", f"The world cooled until its seas of {SOLVENTS[liquid][3]} froze solid.",
                        cause="an air too thin to keep it warm", effect="a world of ice", kind="freeze", seen="orbit"))
        liquid, sea = "", 0.0
    elif liquid and temp > SOLVENTS[liquid][1] * (1 + 0.08 * math.log10(max(pressure, 0.01))) * 1.05:
        liquid, sea = "", 0.0  # boiled off
    for gas, freezes in (("H2O", 273), ("NH3", 195), ("CH4", 91), ("CO2", 195)):  # what freezes out of the air
        if temp < freezes and gases.get(gas, 0) > 0.01 and liquid != {"H2O": "water", "NH3": "ammonia", "CH4": "methane"}.get(gas):
            gases[gas] *= 0.05
            gases = _norm(gases)
    # the great dyings after many-celled life: impacts, freezes, poisoned air
    if life >= 3:
        bloom = next(e.ago for e in eras if e.kind == "bloom")
        for _ in range(r.randint(1, 3)):
            when = round(r.uniform(0.05, bloom * 0.9), 2)
            cause = r.choice(["a stone from the sky", "the volcanoes that would not stop", "a cold that came out of the poles",
                              "the seas that lost their breath"] if volcanic else ["a stone from the sky", "a cold that came out of the poles",
                                                                                  "the seas that lost their breath"])
            eras.append(Era(when, "A great dying", f"Most kins of life died out, killed by {cause}.", cause=cause,
                            effect="the survivors spread into the emptied world", kind="extinction", seen="rocks"))
    eras.sort(key=lambda e: -e.ago)
    pressures = tuple(_pressures(gravity, pressure, light, temp, liquid, tilt, fld, gases))
    lineages = _lineages(r, eras, pressures, life, liquid) if life >= 3 else ()
    gases_t = tuple(sorted(gases.items(), key=lambda kv: -kv[1]))
    civ = (0, 0, "", "")
    if life >= 5:  # how far the minds climbed, and whether they fell (tech.py): the last eras of the past
        from . import tech

        minds = next(e.ago for e in eras if e.kind == "minds")
        land = next((e.ago for e in eras if e.kind == "land"), minds)
        now, peak, path, fall, steps = tech.civilise(rng.stream(seed, "genesis", "civ"), minds, gases.get("O2", 0), stuff, volcanic,
                                                     land - minds, age > 0.8 * STARS[colour][1])
        civ = (now, peak, path, fall)
        eras += [Era(ago, title, text, cause=cause, effect=effect, kind=kind, seen="folk") for ago, title, text, cause, effect, kind in steps]
    dead = ("", 0, "", "")
    if life < 5:  # nobody now: maybe the ones before, maybe something that is not life (mysteries.py)
        from . import mysteries

        gone, gpeak, gpath, strange, more = mysteries.past(rng.stream(seed, "genesis", "dead"), age, temp, pressure, fld, volcanic, stuff)
        dead = (gone, gpeak, gpath, strange)
        eras += [Era(ago, title, text, cause=cause, effect=effect, kind=kind, seen=seen) for ago, title, text, cause, effect, kind, seen in more]
        eras.sort(key=lambda e: -e.ago)
    g = Genesis(round(age, 1), colour, stuff, fld, volcanic, round(pressure, 3), gases_t, round(temp, 1), liquid, sea, life, chem,
                round(light, 2), tuple(eras), lineages, pressures, "", *civ, *dead)
    return Genesis(**{**g.__dict__, "kind": _kind(g)})


def _kind(g: Genesis) -> str:
    if g.pressure < 0.02:
        return "iceball" if g.temp < 200 else "barren"
    if g.liquid == "acid" or (g.temp > 400 and g.pressure > 5):
        return "hothouse"
    if g.liquid == "sulphur":
        return "sulphur"
    if g.liquid == "methane":
        return "methane"
    if g.liquid == "ammonia":
        return "ammonia"
    if not g.liquid:
        return "dust" if g.temp > 273 else "frost"
    w = rel(g)  # Earth: 0.15
    if w < 0.02:
        return "frozen"
    if w < 0.08:
        return "tundra"
    if g.sea > 0.75:
        return "ocean"
    if w > 0.24 and g.sea > 0.4:
        return "jungle"
    if w > 0.24 or g.sea < 0.25:
        return "desert"
    return "garden"


def rel(g: Genesis) -> float:
    """The mean warmth against the liquid: 0 freezing, 1 boiling."""
    if not g.liquid:
        return 0.5
    lo, hi = SOLVENTS[g.liquid][:2]
    return (g.temp - lo) / (hi - lo)


def climate(g: Genesis) -> tuple[float, float, float, float]:
    """The planet as system.py's surface needs it: warmth at the equator and the poles (0..1 against the liquid), the
    wetness shift and the share under sea. A thick air spreads the warmth evenly."""
    mean = 0.293 + rel(g) * 100 / 58 if g.liquid else 0.55  # Earth: 15 °C, rel 0.15 -> 0.55
    mean = max(-0.2, min(1.15, mean))
    spread = 0.75 / (1 + 0.25 * g.pressure)
    eq, pole = mean + 0.42 * spread, mean - 0.58 * spread
    wet = max(-0.4, min(0.3, (g.sea - 0.45) * 0.7)) if g.liquid else -0.45
    return round(eq, 3), round(pole, 3), round(wet, 3), (g.sea if g.liquid else 0.02)


# --- what the world pressed on its life -----------------------------------------------------------------------------
def _pressures(gravity, pressure, light, temp, liquid, tilt, fld, gases):
    out = []
    if gravity > 1.25:
        out.append("heavy")
    elif gravity < 0.75:
        out.append("light")
    if pressure > 2.5:
        out.append("dense")
    elif pressure < 0.5:
        out.append("thin")
    if light < 0.35:
        out.append("dark")
    w = (temp - SOLVENTS[liquid][0]) / (SOLVENTS[liquid][1] - SOLVENTS[liquid][0]) if liquid else 0.5
    if w < 0.12:
        out.append("cold")
    elif w > 0.45:
        out.append("hot")
    if not fld:
        out.append("radiation")
    if tilt > 0.6:
        out.append("seasons")
    if liquid in ("methane", "sulphur", "nitrogen"):
        out.append("slow")
    if liquid == "acid":
        out.append("acid")
    if dict(gases).get("O2", 0) > 0.15:
        out.append("oxygen")
    return out


# what each pressure makes of a body: body-plan words, coats, and how it is said
ANSWERS = {
    "heavy": (["low-slung", "six-legged", "thick-legged", "squat"], ["black plates", "a hide like bark"],
              "its world's pull is heavy, so its kind stays low and spreads its weight on many legs"),
    "light": (["stilt-legged", "long-limbed", "gliding", "tall-necked"], ["pale feathers", "a fringe of fine hairs"],
              "its world pulls lightly, so its kind grew tall and long-limbed, and some of it glides"),
    "dense": (["floating", "fan-winged", "bladder-backed"], ["a skin of gas-bags", "wide, thin membranes"],
              "the air is thick enough to swim in, so its kind floats or rows through it"),
    "thin": (["barrel-chested", "slow-breathing", "broad-nostrilled"], ["a ribbed hide", "dense down"],
             "the air is thin, so its kind has deep chests and moves in bursts"),
    "dark": (["eyeless", "great-eyed", "glowing", "feeler-crowned"], ["pulsing lights along its sides", "a crown of feelers"],
             "little light reaches the ground, so its kind sees with feelers, heat and great pale eyes, or makes its own light"),
    "cold": (["round-bodied", "hunched", "thick-necked"], ["dense fur", "a blubber hide", "quills over down"],
             "its world is cold for its blood, so its kind is round and thickly wrapped"),
    "hot": (["fan-crested", "slender", "thin-limbed"], ["bare, ridged skin", "a crest of blood-vessels"],
            "its world runs hot, so its kind is thin and wears its blood near the skin to cool it"),
    "radiation": (["armoured", "shelled", "dome-backed"], ["mirror-bright bristles", "chitin plates", "a black shell"],
                  "no field shields the ground from the star's wind, so its kind wears armour that turns the burn"),
    "seasons": (["fat-tailed", "burrowing", "long-legged"], ["a coat that changes with the season", "grey fur"],
                "its seasons are harsh, so its kind stores fat, sleeps through the bad months, or walks far to the good ones"),
    "slow": (["jelly-skinned", "many-jointed", "tube-bodied"], ["wet, waxy skin", "shifting colours"],
             "its blood is a cold chemistry that moves slowly, so its kind is patient and soft"),
    "acid": (["glass-scaled", "plated", "spiral-shelled"], ["glass scales", "a crust of salts"],
             "its seas are acid, so its kind is sealed in glass and salt"),
    "oxygen": (["horned", "long-tailed", "fast"], ["striped hide", "copper scales"],
               "the air is rich, so its kind burns fast, runs fast and hunts"),
}
HOMES = {"sea": (["finned", "tube-bodied", "ring-mouthed"], "came out of the seas"),
         "land": (["four-legged", "six-legged", "long-tailed"], "walked the first shores"),
         "air": (["membrane-winged", "fan-winged", "floating"], "took to the air"),
         "burrow": (["spade-clawed", "eyeless", "blind-snouted"], "dug down and lived")}
AGE = {"bloom": "when the first bodies grew", "land": "when life first came ashore", "extinction": "after a great dying",
       "freeze": "after the white world", "thaw": "after the thaw"}
HOME_OF = {"sea": "of the deep", "land": "of the shores", "burrow": "under the ground", "air": "of the air"}
KIN_NAMES = {"heavy": "the low-walkers", "light": "the stilt-kin", "dense": "the floaters", "thin": "the deep-chests",
             "dark": "the feelers", "cold": "the wrapped", "hot": "the fan-crests", "radiation": "the shell-backs",
             "seasons": "the sleepers", "slow": "the soft ones", "acid": "the glass-skins", "oxygen": "the runners"}


def _lineages(r, eras, pressures, life, liquid) -> tuple[Lineage, ...]:
    """The great kins of animals: each came out of an era (the bloom, the land, a great dying) in answer to one of the
    world's pressures."""
    births = [i for i, e in enumerate(eras) if e.kind in ("bloom", "land", "extinction", "freeze")]
    asks = list(pressures) or ["oxygen"]
    r.shuffle(asks)
    out = []
    homes = ["sea", "land", "burrow", "air"] if life >= 4 else ["sea", "sea", "burrow"]
    used: set[str] = set()
    for k in range(min(len(asks), 5)):
        answer = asks[k]
        home = homes[k % len(homes)]
        if home == "air" and ("thin" in pressures or answer in ("heavy", "thin", "radiation")):
            home = "land"
        if home == "burrow" and answer in ("oxygen", "light", "dense", "hot"):
            home = "land"
        i = births[k % len(births)] if births else 0
        era = eras[i]
        bodies = tuple(dict.fromkeys(ANSWERS[answer][0] + HOMES[home][0]))
        coats = tuple(ANSWERS[answer][1])
        after = AGE.get(era.kind, "long ago")
        why = f"Its kin {HOMES[home][1]} {after}; {ANSWERS[answer][2]}."
        name = KIN_NAMES[answer] if home != "air" else "the wings" if answer != "dense" else "the floaters"
        if name in used:
            name = f"{name} {HOME_OF[home]}"
        used.add(name)
        extinct = k == 4 and any(e.kind == "extinction" for e in eras)
        out.append(Lineage(f"L{k}", name, i, home, answer, bodies, coats, why, extinct))
    return tuple(out)


def when(ago: float) -> str:
    """How long ago, in words."""
    if ago >= 1:
        return f"{ago:.1f} billion years ago"
    if ago >= 0.001:
        return f"{round(ago * 1000)} million years ago"
    if ago >= 0.000001:
        return f"{round(ago * 1_000_000)} thousand years ago"
    years = round(ago * 1e9, -2) if ago >= 1e-7 else round(ago * 1e9, -1)
    return f"{max(10, int(years))} years ago"


# the lands each kin lives in, by where it came from
HOME_LANDS = {"sea": ("beach", "swamp", "mangrove"), "burrow": ("badlands", "desert", "hills", "tundra", "savanna"),
              "air": (), "land": ()}


def of_world(world) -> Genesis | None:
    planet = getattr(world, "planet", None)
    return getattr(planet, "genesis", None) if planet is not None else None


def minds_kin(g: Genesis | None) -> Lineage | None:
    """The kin the peoples came of: the first of the land."""
    if g is None or g.life < 5:
        return None
    return next((lin for lin in g.lineages if lin.home == "land" and not lin.extinct), g.lineages[0] if g.lineages else None)


def era_note(e: Era) -> str:
    out = f"{when(e.ago).capitalize()}: {e.text}"
    if e.cause:
        out += f" What caused it: {e.cause}."
    if e.effect:
        out += f" What it left: {e.effect}."
    return out


def kin_of(g: Genesis | None, lineage_id: str) -> Lineage | None:
    return next((lin for lin in g.lineages if lin.id == lineage_id), None) if g is not None else None


def plant_look(g: Genesis | None):
    """What a world's plants are like: the colours they wear against their star's light, the shapes their world allows."""
    if g is None:
        return None
    from .biology import leaf_colours

    colours = leaf_colours(g)  # M30: what they drink of their star's light decides their colour (biology.py)
    if g.liquid == "methane":
        colours = ["amber", "ochre", "copper", "black"]
    forms = []
    if "heavy" in g.pressures:
        forms += ["umbrella fungi", "fan-trees", "moss-tufts", "crust-moss", "thorn-balls", "lichen plates"]
    if "light" in g.pressures:
        forms += ["crystal spires", "stalk-trees", "giant glass reeds", "feather-reeds", "spiral trunks"]
    if "dense" in g.pressures:
        forms += ["bladder-palms", "bubble-moss", "float-pads", "bladder-reeds", "pillar-sponges"]
    if g.liquid in ("acid", "sulphur"):
        forms += ["crystal spires", "giant glass reeds", "glass-lichen", "stone-flowers", "coral towers"]
    if "dark" in g.pressures:
        forms += ["umbrella fungi", "button-fungi", "pillar-sponges", "lantern-trees"]
    textures = ["glassy", "brittle", "knobbled"] if g.liquid in ("acid", "sulphur") else ["waxy", "rubbery", "slick"] \
        if g.liquid in ("methane", "ammonia") else []
    return colours, forms, textures


# --- what its past makes of a planet's sky, air, seas and weather (alien.make_planet) -----------------------------------
def sky_of(g: Genesis, r) -> str:
    """The sky's colour from its air: none is black; thin nitrogen is deep blue; a haze of methane is orange; acid clouds
    are yellow-white; a thick, clear air under a red or orange star scatters its light into rose and copper."""
    if g.pressure < 0.02:
        return "black, starry even by day"
    if g.share("CH4") > 0.03 and g.pressure > 0.3:
        return r.choice(["orange", "tawny", "rust-brown"])
    if g.share("SO2") > 0.03 or g.kind == "hothouse":
        return r.choice(["yellow-white", "sulphur-yellow", "milky white"])
    if g.share("NH3") > 0.03:
        return r.choice(["cream", "tawny", "pale ochre"])
    if g.pressure > 3:
        return r.choice(["milky white", "pale copper"])
    by_star = {"red": ["rose", "copper", "bruised purple"], "orange": ["pale green", "rose", "ochre"],
               "yellow": ["blue", "deep teal", "pale blue"], "white": ["deep blue", "violet", "deep teal"],
               "blue": ["violet", "deep violet", "ink-blue"]}[g.star]
    return r.choice(by_star) if g.pressure > 0.4 else "dark blue, almost black"


def smell_of(g: Genesis, r) -> str:
    if g.share("SO2") > 0.02:
        return "sulphur"
    if g.share("NH3") > 0.02:
        return "ammonia, sharp as smelling salts"
    if g.share("CH4") > 0.02:
        return r.choice(["marsh gas and cold tar", "nothing you know: cold and faintly sweet"])
    if g.share("O2") > 0.15:
        return r.choice(["ozone", "something like cinnamon", "wet chalk", "crushed pepper", "brine and iron"])
    if g.pressure < 0.05:
        return "nothing: the air is too thin to carry smells"
    return r.choice(["hot metal", "burnt sugar", "wet stone"])


def sea_of(g: Genesis) -> str:
    return SEA_LOOK.get(g.liquid, "dry")


def weather_of(g: Genesis, r) -> str:
    """The planet's own weather, from what its air can do: spores need life, ash needs volcanoes, sparks a thick air,
    beads of glass a hot one; a mist rises from any sea."""
    options = ["mist"] if g.liquid else []
    if g.life >= 2:
        options.append("spores")
    if g.volcanic:
        options.append("ash")
    if g.pressure > 1.5:
        options.append("static")
    if g.temp > 330 or g.liquid in ("acid", "sulphur"):
        options.append("glassrain")
    return r.choice(options or ["static"])
