"""Living nature (M13, Carlo: "more nature, more properties, more interactions, super deep"): the planet's plants and
beasts as a web, made once from the world's seed.

- Who eats whom: a grazer eats a few plants of its lands, a hunter the beasts of its lands no bigger than it.
- Every beast has its ways: tracks, a call, the signs it leaves on its ground, a season when it breeds (and guards its
  young), and some herds move to other grounds for a season (`away`).
- Every plant has its year: when it blooms, when it fruits, whether it dies back in winter; and its uses, as the peoples
  know them (medicine, a dye, poison for the hunt, bait, fibre, fuel, timber, a rite), from what its material is.

What you learn of all this is knowledge (`signs:<species>`, `call:<species>`, `ways:<species>`, `uses:<plant>`), read on
the land as you go (scenes._spot), told by the folk whose role sees it (cycle._talk_to), and it pays: a beast whose tracks
you know is found, a plant in fruit feeds more, a poison or a bait in the pack helps a hunt, a beast fed what it eats may
follow you.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from . import marks, rng
from .flora import is_crystal
from .materials import of_plant

SEASONS = ("spring", "summer", "autumn", "winter")
TRACKS = {
    "six-legged": "rows of small six-toed prints", "long-necked": "deep hoofprints far apart", "armoured": "a dragged furrow between heavy prints",
    "spiny": "shed spines along the ground", "many-eyed": "neat paired prints", "long-tailed": "prints with the sweep of a tail between them",
    "hunched": "knuckle-prints", "slender": "light prints far apart", "horned": "bark gouged at shoulder height",
    "eyeless": "prints that wander, nosing at every stone", "translucent": "a faint slime that catches the light",
    "many-jointed": "rows of pinprick holes", "ring-mouthed": "round bites taken out of the leaves", "stilt-legged": "single deep holes, far apart",
    "fan-crested": "flattened stems where it danced", "glowing": "a dust that glows where it passed", "two-headed": "double tracks side by side",
    "tube-bodied": "a smooth groove through the ground", "jelly-skinned": "a wet trail drying in the sun", "spiral-shelled": "spiral scrapes on the rocks",
    "floating": "no prints at all, only stripped treetops",
}
CALLS = {"small": ["a dry chirring", "a thin whistle", "a quick run of clicks", "a soft trill"],
         "medium": ["a low hoot", "a sharp bark", "a hollow drumming", "a long wail"],
         "large": ["a deep boom", "a rumble you feel in your chest", "a slow groan", "a roar that rolls over the land"]}
MARKS = {"aggressive": "scratched trunks and old bones", "wary": "dung heaps at the edge of its ground",
         "skittish": "nibbled stems and droppings"}
# what a plant is used for, from its material: (use, the property, how strong, how people say it)
USES = [("medicine", "healing", 5, "brew it for wounds and fevers"), ("poison", "toxic", 6, "dip their arrows and blades in it"),
        ("bait", "scented", 5, "use it as bait: beasts come to its smell"), ("fibre", "fibrous", 5, "twist it into cord"),
        ("fuel", "flammable", 6, "burn it through the cold months"), ("timber", "hard", 6, "build with it"),
        ("rite", "glowing", 5, "burn it at their rites"), ("dye", "absorbent", 4, "stain their cloth with it")]


@dataclass
class Ways:
    """A beast's ways."""
    species: str
    eats: list[tuple[str, str]] = field(default_factory=list)  # ("plant", id) or ("animal", id)
    eaten_by: list[str] = field(default_factory=list)
    breeds: str = "spring"
    away: str = ""  # the season its herds spend on other grounds ("" if they stay)
    track: str = ""
    call: str = ""
    sign: str = ""
    visits: list[str] = field(default_factory=list)  # M30 (biology.py): the plants whose blooms it visits and pollinates


@dataclass
class Year:
    """A plant's year and uses."""
    plant: str
    blooms: str
    fruits: str
    dies_back: bool  # gone above ground in winter
    uses: list[tuple[str, str]] = field(default_factory=list)  # (use, how people say it)
    pollinator: str = ""  # M30: the beast that carries its pollen ("wind" if the air does); none here = it sets no fruit


class Ecology:
    def __init__(self, world, species, flora) -> None:
        self.world = world
        self.species = {s.id: s for s in species if s.id != "machine"}
        self.flora = {p.id: p for p in flora}
        self.ways: dict[str, Ways] = {}
        self.years: dict[str, Year] = {}
        for s in self.species.values():
            r = rng.stream(world.seed, "ecology", s.id)
            w = Ways(s.id, breeds=r.choice(SEASONS[:3]), track=TRACKS.get(s.body, "prints you do not know"),
                     call=r.choice(CALLS[s.size]), sign=MARKS[s.temperament])
            w.away = away_season(world, s)
            self.ways[s.id] = w
        size = {"small": 0, "medium": 1, "large": 2}
        for s in self.species.values():
            w = self.ways[s.id]
            if getattr(s, "machine", False):  # M19: a machine eats nothing, and nothing eats it
                continue
            if s.temperament == "aggressive":
                prey = sorted(o.id for o in self.species.values() if o.id != s.id and o.temperament != "aggressive" and not getattr(o, "machine", False)
                              and set(o.biomes) & set(s.biomes) and size[o.size] <= size[s.size])
                w.eats = [("animal", o) for o in prey[:3]]
                for o in prey[:3]:
                    self.ways[o].eaten_by.append(s.id)
            else:
                r = rng.stream(world.seed, "ecology", s.id, "diet")
                plants = sorted(p.id for p in self.flora.values() if set(p.biomes) & set(s.biomes))
                r.shuffle(plants)
                w.eats = [("plant", p) for p in sorted(plants[:2])]
                if s.size == "medium" and s.temperament == "wary" and r.random() < 0.4:  # M30: it eats what hunters leave
                    w.eats.append(("carrion", ""))
        for p in self.flora.values():
            r = rng.stream(world.seed, "ecology", p.id)
            blooms = r.choice(("spring", "spring", "summer"))
            fruits = "summer" if blooms == "spring" else "autumn"
            m = of_plant(world.seed, p)
            uses = [(u, say) for u, prop, n, say in USES if m.props.get(prop, 0) >= n]
            if not p.edible and m.props.get("toxic", 0) < 6 and m.props.get("scented", 0) >= 3 and "rite" not in [u for u, _s in uses]:
                uses.append(("rite", "chew it at their rites, for visions"))
            if is_crystal(p):  # M19: stone that grows keeps no seasons
                self.years[p.id] = Year(p.id, "", "", False, uses[:3])
                continue
            self.years[p.id] = Year(p.id, blooms, fruits, p.layer in ("ground", "shrub") and r.random() < 0.5, uses[:3])
        self._pollinate(world)

    def _pollinate(self, world) -> None:
        """M30 (biology.py): small beasts that graze by day and see the colour of the blooms carry their pollen; a plant
        whose blooms nothing here visits flowers and sets no fruit. Wind-borne plants need nobody."""
        from . import biology

        if biology.of(world) is None:
            return
        carriers = sorted(s.id for s in self.species.values() if (s.size == "small" or s.size == "medium" and s.temperament == "skittish")
                          and s.temperament != "aggressive" and not getattr(s, "machine", False) and s.body != "eyeless")
        for p in sorted(self.flora.values(), key=lambda q: q.index):
            y = self.years[p.id]
            if not biology.bloom(world, p):
                y.pollinator = "wind"
                continue
            near = [c for c in carriers if set(self.species[c].biomes) & set(p.biomes) and len(self.ways[c].visits) < 8]
            if not near and p.index % 3 == 0:  # some set seed by themselves
                y.pollinator = "self"
            elif near:
                c = near[p.index % len(near)]
                y.pollinator = c
                self.ways[c].visits.append(p.id)
            else:
                y.fruits = ""

    # -- the year --
    def plant_now(self, pid: str, season: str) -> str:
        """"in bloom", "in fruit", "died back", or "" (nothing to see)."""
        y = self.years.get(pid)
        if y is None:
            return ""
        if season == "winter" and y.dies_back:
            return "died back"
        return "in bloom" if season == y.blooms else "in fruit" if y.fruits and season == y.fruits else ""

    def breeding(self, sid: str, season: str) -> bool:
        w = self.ways.get(sid)
        return w is not None and w.breeds == season

    def away(self, sid: str, season: str) -> bool:
        w = self.ways.get(sid)
        return w is not None and w.away == season

    # -- in words --
    def eats_text(self, sid: str, name_plant, name_animal) -> str:
        w = self.ways.get(sid)
        if w is None or not w.eats:
            return ""
        things = [name_plant(self.flora[i]) if k == "plant" else "what hunters leave" if k == "carrion" else name_animal(self.species[i])
                  for k, i in w.eats]
        if w.visits:
            things.append("the nectar of " + _and([name_plant(self.flora[i]) for i in w.visits]))
        return "It eats " + _and(things) + "."

    def uses_text(self, pid: str, people: str = "the peoples here") -> str:
        y = self.years.get(pid)
        if y is None or not y.uses:
            return "Nobody here has a use for it that you know of."
        return f"{marks.cap(people)} " + "; they ".join(say for _u, say in y.uses) + "."

    def year_text(self, pid: str) -> str:
        y = self.years[pid]
        back = " It dies back in winter." if y.dies_back else ""
        if not y.fruits:
            return f"It blooms in {y.blooms}, but sets no fruit.{back}"
        return f"It blooms in {y.blooms} and fruits in {y.fruits}.{back}"

    def ways_text(self, sid: str) -> str:
        w = self.ways[sid]
        away = f" Its herds go to other grounds in {w.away}." if w.away else ""
        return f"It leaves {w.track}; its call is {w.call}; its ground is marked by {w.sign}. It breeds in {w.breeds}.{away}"

    def used_for(self, pid: str) -> list[str]:
        y = self.years.get(pid)
        return [u for u, _s in y.uses] if y else []


def away_season(world, s) -> str:
    """The season a beast's herds spend on other grounds, or "" if they stay (big grazers of more than one land, half of them)."""
    r = rng.stream(world.seed, "ecology", s.id, "away")
    if s.temperament == "aggressive" or s.size == "small" or len(s.biomes) < 2 or r.random() >= 0.5:
        return ""
    return "winter" if r.random() < 0.7 else "summer"


def away_home(world, s, herd_id: str, home) -> tuple[int, int]:
    """Where a herd that moves spends its other season: the same kind of land, a long day's walk away."""
    r = rng.stream(world.seed, "ecology", herd_id, "away")
    tiles = sorted(t for t in ((x, y) for y in range(world.height) for x in range(world.width))
                   if world.walkable(*t) and world.biome_at(*t) in s.biomes and 8 <= math.dist(t, home) <= 16)
    return r.choice(tiles) if tiles else home


def _and(xs: list[str]) -> str:
    return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " and " + xs[-1]


def of(world, species, flora) -> Ecology:
    """One web per world (cached on it)."""
    eco = getattr(world, "_ecology", None)
    if eco is None:
        eco = world._ecology = Ecology(world, species, flora)
    return eco
