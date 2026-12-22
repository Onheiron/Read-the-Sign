"""M30 living biology (Carlo, 2026-12-22): every creature is made for its own world.

The star's light decides what plants drink and so what colour their leaves are (green under a yellow sun, black under a red
one that gives little, gold or silver under white and blue suns that give too much); what wants to be seen (blooms, fruit)
wears the colour that stands out against the leaves and the sky, and the eyes of the beasts that carry pollen and eat fruit
see that colour as one of their peaks. Under a red sun that colour sits past red, where it is heat; under a blue one past
violet. A world with no light lives on the warmth of its rock and on what rots, and what wants to be seen glows.

The air decides the rest: a thick air carries low calls a long way and holds smells, a thin one is quiet and smells of
nothing; cold worlds have cold-blooded, slow beasts, rich oxygen makes them quick and hot; acid and ammonia make them
armoured or soft.

Played (`notice`, `stalk`, `can_see`): a beast that sees heat finds you at night, an eyeless one hears you (go softly),
a keen nose smells you in a thick air, a cold-blooded one is slow at dawn. Blooms you cannot see (your eyes were made for
another star: `state.home["eyes"]`, needs.py) are no help to you unless you wear a spectral visor. Plants whose pollen
nothing here carries set no fruit (`ecology.Year.pollinator`); scavengers come to what you kill.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

from . import marks, rng

# star colour -> (the band its light peaks in, leaf colours, why, colours that stand out, the band of those colours)
STARS = {
    "red": ("deep red", ["black", "blue-black", "violet-black", "dark purple"], "black, to drink every colour of a weak red light",
            ["heat-red", "deep crimson"], "infrared"),
    "orange": ("orange", ["purple", "indigo", "wine-dark", "violet"], "purple, to drink the orange light and let the rest go",
               ["gold", "yellow"], "visible"),
    "yellow": ("yellow-green", ["green", "grey-green", "olive", "deep green"], "green, giving back the colour they cannot use",
               ["red", "scarlet", "orange"], "visible"),
    "white": ("blue", ["gold", "yellow", "ochre", "amber"], "gold, shading themselves from too much blue light",
              ["blue", "violet"], "visible"),
    "blue": ("violet", ["silver", "bone-white", "pale blue", "mirror-grey"], "silver, mirrors against a light that would burn them",
             ["violet-white", "ultraviolet"], "ultraviolet"),
}
DARK = (["bone-white", "pale grey", "pink", "colourless"], "pale, as nothing here drinks light", ["glowing blue", "glowing green"], "glow")
BANDS = {"visible": "the colours you know", "infrared": "heat, past red", "ultraviolet": "past violet", "glow": "their own light"}
WIND = ("grass", "moss", "lichen", "reeds", "ferns", "fungi", "sponges", "mats")  # kinds that cast their pollen or spores on the air
ROT = ("fungi", "sponges")


@dataclass(frozen=True)
class Light:
    star: str
    peak: str  # the colour its light peaks in
    leaves: tuple[str, ...]  # the colours plants wear
    why: str
    signal: tuple[str, ...]  # the colours of what wants to be seen
    band: str  # where those colours sit (BANDS)
    sky: str
    dark: bool
    feeds: str  # what the plants live on: light, heat (of the rock)

    def eyes(self) -> tuple[str, ...]:
        """What the eyes of this world see: the colours of the day, and the band of what stands out."""
        return ("visible",) if self.band in ("visible", "glow") else ("visible", self.band)


def light_text(li: Light, mine: tuple[str, ...] = ("visible",)) -> str:
    """M32: the light of a world, for the encyclopedia: what it peaks in, why the plants wear what they wear, where the
    colours of what wants to be seen sit, and whether your eyes see them."""
    if li.dark:
        text = f"No sunlight reaches the life here: {li.why}. What wants to be seen shines with {BANDS[li.band]}."
    else:
        text = (f"The {li.star} light peaks in {li.peak}. The leaves are {' and '.join(li.leaves)}: {li.why}. "
                f"Blooms and fruit stand out in {', '.join(li.signal)}, against a {li.sky} sky ({BANDS[li.band]}).")
    if li.band not in ("visible", "glow"):
        text += " Your eyes see them." if li.band in mine else " Your eyes do not see those colours: a spectral visor would."
    return text


@lru_cache(maxsize=64)
def _light(star: str, sky: str, dark: bool) -> Light:
    if dark:
        leaves, why, signal, band = DARK
        return Light(star, "nothing", tuple(leaves), why, tuple(signal), band, sky, True, "heat")
    peak, leaves, why, signal, band = STARS.get(star, STARS["yellow"])
    signal = [s for s in signal if s.split("-")[0] not in sky] or signal  # what stands out against this sky
    return Light(star, peak, tuple(leaves), why, tuple(signal), band, sky, False, "light")


def of(world) -> Light | None:
    """The light a world's life is made for, or None (no planet, no past)."""
    p = getattr(world, "planet", None)
    g = getattr(p, "genesis", None) if p is not None else None
    if g is None:
        return None
    return _light(g.star, str(getattr(p, "sky", "")), "dark" in g.pressures or g.light < 0.15)


def of_genesis(g, sky: str = "") -> Light:
    return _light(g.star, sky, "dark" in g.pressures or g.light < 0.15)


def leaf_colours(g) -> list[str]:
    """For genesis.plant_look: the colours plants wear against their star."""
    return list(of_genesis(g).leaves)


# -- plants --
def wind_borne(p) -> bool:
    return any(w in p.kind for w in WIND) or p.layer in ("rock", "water") and "flower" not in p.form


def bloom(world, p) -> str:
    """The colour a plant's blooms and fruit wear to be seen, or "" (its pollen goes on the wind)."""
    li = of(world)
    if li is None or getattr(p, "crystal", False) or wind_borne(p):
        return ""
    return li.signal[p.index % len(li.signal)]


def feeds(world, p) -> str:
    li = of(world)
    if any(k in p.kind for k in ROT):
        return "rot"
    return li.feeds if li is not None else "light"


def plant_line(world, p, eco=None, name_animal=None) -> str:
    """What the encyclopedia says of how a plant lives: what it drinks, what colour that makes it, who it calls."""
    li = of(world)
    if li is None or getattr(p, "crystal", False):
        return ""
    food = {"rot": "It feeds on what rots, breaking the dead back down into the soil.",
            "heat": "It drinks no light: it lives on the warmth and the salts that seep up from the rock.",
            "light": f"Like the other plants here it is {li.why}."}[feeds(world, p)]
    b = bloom(world, p)
    if not b:
        return f"{food} Its pollen goes on the wind."
    seen = f" ({BANDS[li.band]})" if li.band in ("infrared", "ultraviolet") else ""
    y = eco.years.get(p.id) if eco is not None else None
    who = ""
    if y is not None and y.pollinator in eco.species and name_animal is not None:
        who = f" {marks.cap(name_animal(eco.species[y.pollinator]))} carry its pollen."
    elif y is not None and y.pollinator == "self":
        who = " Nothing here visits it; it sets seed by itself."
    elif y is not None and not y.pollinator:
        who = " Nothing that lives here carries its pollen: it flowers, and sets no fruit."
    return f"{food} Its blooms and fruit are {b}{seen}, to stand out against the {li.leaves[0]} of the leaves and the {li.sky} sky.{who}"


# -- beasts --
@dataclass(frozen=True)
class Senses:
    eyes: str  # day, heat, none, signal, wide, glow
    hearing: str  # far, ground, keen, plain
    smell: str  # keen, none, plain
    blood: str  # hot, warm, cold, slow
    breath: str  # how it takes its air
    role: str  # grazer, pollinator, hunter, apex, scavenger, machine


def role(world, sp, eco=None) -> str:
    if getattr(sp, "machine", False):
        return "machine"
    if sp.temperament == "aggressive":
        return "apex" if sp.size == "large" else "hunter"
    w = eco.ways.get(sp.id) if eco is not None else None
    if w is not None and w.visits:
        return "pollinator"
    if w is not None and ("carrion", "") in w.eats:
        return "scavenger"
    return "grazer"


@lru_cache(maxsize=512)
def _senses(seed: int, sid: str, body: str, size: str, temper: str, active: str, star: str, sky: str, dark: bool,
            pressure: float, o2: float, temp: float, liquid: str, kind: str) -> Senses:
    r = rng.stream(seed, "senses", sid)
    li = _light(star, sky, dark)
    if body == "eyeless" or dark and r.random() < 0.4:
        eyes = "none"
    elif dark:
        eyes = "glow"
    elif active == "night" and r.random() < {"red": 0.6, "orange": 0.35}.get(star, 0.15) + 0.2 * (temper == "aggressive"):
        eyes = "heat"
    elif kind == "pollinator" and li.band != "visible":
        eyes = "signal"
    elif body in ("many-eyed", "great-eyed"):
        eyes = "wide"
    else:
        eyes = "day"
    hearing = "ground" if pressure < 0.2 else "far" if pressure > 2.0 else "keen" if eyes == "none" or active == "night" else "plain"
    smell = "none" if pressure < 0.05 else "keen" if (temper == "aggressive" or eyes == "none") and pressure > 0.5 else "plain"
    blood = "slow" if temp < 200 else "cold" if temp < 265 or o2 < 0.05 else "hot" if o2 > 0.25 else "warm"
    if blood == "cold" and size == "large" and r.random() < 0.6:
        blood = "bulk"  # big enough to keep its own warmth
    breath = ("it takes in little air, through pores along its body" if pressure < 0.2
              else "it ferments its food and barely breathes" if o2 < 0.05
              else "it breathes deep, quick breaths of the rich air" if o2 > 0.25 else "it breathes as you do")
    if liquid in ("acid", "sulphur"):
        breath += "; its skin is armour against the acid"
    elif liquid in ("ammonia", "methane", "nitrogen"):
        breath += f"; its blood is cold {liquid}-water, not water"
    return Senses(eyes, hearing, smell, blood, breath, kind)


def senses(world, sp, eco=None) -> Senses:
    p = getattr(world, "planet", None)
    g = getattr(p, "genesis", None) if p is not None else None
    kind = role(world, sp, eco)
    if g is None:
        return Senses("day", "plain", "plain", "warm", "it breathes as you do", kind)
    li = of(world)
    return _senses(world.seed, sp.id, sp.body, sp.size, sp.temperament, sp.active, g.star, li.sky if li else "", li.dark if li else False,
                   round(g.pressure, 2), round(g.share("O2"), 2), round(g.temp), g.liquid, kind)


EYES = {"day": "it hunts by sight, and sees little in the dark", "heat": "it sees heat: in the dark a warm body shines to it",
        "none": "it has no eyes; it hears and feels its way", "signal": "its eyes see {band}, the colour of the blooms it visits",
        "wide": "its eyes see all round it", "glow": "its great eyes catch the faintest glow"}
HEARING = {"far": "its calls are low and carry a long way through the thick air", "ground": "it feels footfalls through the ground",
           "keen": "it hears the least sound", "plain": ""}
SMELL = {"keen": "it smells you long before it sees you", "none": "", "plain": ""}
BLOOD = {"slow": "it moves slowly, its blood near freezing", "bulk": "it is big enough to keep its warmth through the cold", "cold": "it is cold-blooded, and slow until the day warms it",
         "hot": "it is hot-blooded and quick", "warm": "it is warm-blooded"}
ROLE = {"grazer": "It grazes.", "pollinator": "It lives on the blooms, and carries their pollen.", "hunter": "It hunts.",
        "apex": "Nothing here hunts it.", "scavenger": "It eats what others kill.", "machine": "It eats nothing."}


def animal_line(world, sp, eco=None) -> str:
    """What the encyclopedia says of how a beast lives: what it is, how it senses, its blood and breath, where it stands."""
    s = senses(world, sp, eco)
    li = of(world)
    parts = [EYES[s.eyes].format(band=BANDS.get(li.band, "") if li else ""), HEARING[s.hearing], SMELL[s.smell], BLOOD[s.blood], s.breath]
    if s.role == "machine":
        parts = [EYES[s.eyes].format(band=""), "it has no blood and no breath"]
    return marks.cap("; ".join(x for x in parts if x)) + ". " + ROLE[s.role]


# -- in play --
def notice(world, sp, night: bool, pace: str, eco=None) -> float:
    """How much likelier (or not) a beast finds you as you pass, by how it senses and how you go."""
    s = senses(world, sp, eco)
    f = 1.0
    if s.eyes == "heat" and night:
        f *= 1.4  # the dark does not hide you
    elif s.eyes == "day" and night:
        f *= 0.7
    if s.eyes == "none" or s.hearing in ("keen", "ground"):
        f *= {"crawl": 0.5, "rush": 1.4}.get(pace, 1.0)  # it hears you, not sees you
    if s.smell == "keen":
        f *= 1.2
    if s.blood == "slow":
        f *= 0.6
    return f


def stalk(world, sp, period: str, eco=None) -> tuple[int, list[str]]:
    """What its senses do to a stalk: (bonus, reasons)."""
    s = senses(world, sp, eco)
    night = period in ("night", "dusk")
    n, why = 0, []
    if s.blood in ("cold", "slow") and period in ("dawn", "night"):
        n, why = n + 2, why + ["it is still slow with the cold"]
    if s.eyes == "heat" and night:
        n, why = n - 2, why + ["it sees your warmth in the dark"]
    elif s.eyes == "day" and night:
        n, why = n + 1, why + ["it sees little in the dark"]
    if s.eyes == "none":
        n, why = n + 1, why + ["it has no eyes: keep quiet and it will not know"]
    if s.smell == "keen":
        n, why = n - 1, why + ["it smells you coming"]
    return n, why


def my_eyes(state) -> tuple[str, ...]:
    """What your body's eyes see: those of the world it was grown for (needs.py), and every band with a spectral visor."""
    eyes = tuple((getattr(state, "home", None) or {}).get("eyes") or ("visible",))
    if any(i["id"] == "visor" and i.get("charge", 1) > 0 for i in state.inventory):
        return eyes + ("infrared", "ultraviolet")
    return eyes


def can_see(world, state) -> bool:
    """Can you see the colours of the blooms and fruit here?"""
    li = of(world)
    return li is None or li.band in ("visible", "glow") or li.band in my_eyes(state)


def unseen_line(world) -> str:
    li = of(world)
    return (f"The beasts here go from plant to plant as if called; whatever colour calls them lies {BANDS[li.band]}, "
            "where your eyes cannot follow." if li is not None else "")


def scavengers(scene, tile) -> str:
    """Scavengers that come to a kill, if any live round here: a line, or ""."""
    eco = getattr(scene, "eco", None)
    if eco is None:
        return ""
    for herd, sp, _pos in scene.herds_near(tile, 4):
        w = eco.ways.get(sp.id)
        if w is not None and ("carrion", "") in w.eats:
            return f"Before you are done, {cycle_plural(scene._creature_name(sp))} come to the smell of the kill and wait at a distance."
    return ""


def cycle_plural(name) -> str:
    from .cycle import plural

    return plural(name)
