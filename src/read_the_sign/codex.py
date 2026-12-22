"""The encyclopedia: what you have seen, what your body calls it, what you learned.

The first time you see a plant or an animal up close it is described in
full, and your avatar's people give you their word for it. From then on it
is called by that name, and what you already noticed is not repeated. Every
observation, and every name other peoples use, goes into the encyclopedia.
The land itself is described from the plants that cover it.
"""

from __future__ import annotations

import random

from . import marks, rng
from .flora import Plant, dominant
from .state import RunState

CANOPY = ("forest", "jungle", "taiga", "mangrove")
GROUND = ("grassland", "tundra", "swamp", "savanna")
SANDY = ("desert", "beach")
BARE = ("badlands", "glacier")  # bare rock or ice, a few plants in its cracks


cap = marks.cap  # capitalise what you read, marks or not


def plant_ref(codex, p: Plant) -> str:
    """A plant as the text names it, marked as that plant: by its name once you have a body that knows it, else by its
    look. The one place a plant's name is written in prose."""
    if codex is not None:
        return codex.ref(p)
    return marks.tag("plant", p.id, p.short())


class Codex:
    def __init__(self, state: RunState, world, flora: list[Plant]) -> None:
        self.state = state
        self.world = world
        self.flora = flora
        self.planet = world.planet
        race = (state.character or {}).get("race", "")
        culture = next((c for c in getattr(world, "cultures", []) if c.name == race), None)
        self.race = race or "your"
        self.language = culture.language if culture else world.language
        self.temp_at = None  # how warm a tile is now (set by the scene; climate.py)

    # --- entries -----------------------------------------------------------
    def known(self, key: str) -> bool:
        return key in self.state.codex

    def word(self, key: str) -> str:
        """Your people's word for a thing: the same every time, and never the word of another thing."""
        names = self.state.codex.setdefault("_names", {"title": "", "notes": []}).setdefault("words", {})
        if key in names:
            return names[key]
        taken = set(names.values())
        w = ""
        for i in range(12):
            w = self.language.word(rng.stream(self.language.seed, "codex", key, str(i)), 1, 2)
            if w not in taken and len(w) > 2:
                break
        names[key] = w
        return w

    def add(self, key: str, title: str, line: str) -> None:
        """An entry: its title is data (plain, it names the entry); its notes are prose and may carry marks."""
        entry = self.state.codex.setdefault(key, {"title": marks.plain(title), "notes": []})
        if line and line not in entry["notes"]:
            entry["notes"].append(line)

    def note(self, key: str, line: str) -> None:
        if key in self.state.codex and line not in self.state.codex[key]["notes"]:
            self.state.codex[key]["notes"].append(line)

    def lines(self) -> list[str]:
        out = []
        for key, entry in sorted(self.state.codex.items(), key=lambda kv: kv[1]["title"]):
            if key.startswith("_"):
                continue
            out.append(f"{entry['title']}: " + " ".join(entry["notes"]))
        return out

    # --- plants ------------------------------------------------------------
    def plant_name(self, p: Plant) -> str:
        return f"{self.word(p.id)} {p.kind}"

    def ref(self, p: Plant) -> str:
        """How a plant is called: by its name, which your body knows the moment you see it (Carlo: no naming scenes).

        Seeing it is enough to put it in the encyclopedia, with its look and what it does."""
        self.meet(p)
        return marks.tag("plant", p.id, self.plant_name(p))

    def meet(self, p: Plant) -> str | None:
        """The first sight of a plant goes into the encyclopedia. Nothing is said: you know what it is."""
        if self.known(p.id):
            return None
        name = self.plant_name(p)
        where = ", ".join(sorted(set(p.biomes)))
        from . import biology

        life = biology.plant_line(self.world, p, getattr(self.world, "_ecology", None),
                                  lambda a: marks.plural(marks.tag("animal", a.id, self.word(f"animal:{a.id}"))))  # M30
        self.add(p.id, cap(name), f"{cap(p.look())}; {p.trait}. Grows in: {where}." + (f" {life}" if life else ""))
        return None
        r = random.Random(f"{p.id}-{self.language.seed}")
        look = r.choice([f"Up close, these {p.look()} are strange: {p.trait}.",
                         f"You crouch by the {p.look()}. {cap(p.trait)}.",
                         f"The {p.look()} here are new to you; {p.trait}.",
                         f"You stop to look at the {p.look()}: {p.trait}.",
                         f"Nothing at home looked like these {p.look()}. {cap(p.trait)}."])
        naming = r.choice([f"The {self.race} word for them comes to you: {name}.",
                           f"Your body knows their name in the {self.race} tongue: {name}.",
                           f"A {self.race} word surfaces in your borrowed mind: {name}.",
                           f"The {self.race} call them {name}."])
        return f"{look} {naming}"

    def learn_eating(self, p: Plant, safe: bool) -> None:
        if not self.known(p.id):
            self.add(p.id, cap(self.plant_name(p)), f"{cap(p.look())}; {p.trait}.")
        self.note(p.id, "Good to eat." if safe else "Poison: never eat it.")

    def learn_local_name(self, p: Plant, people: str, local: str) -> None:
        if not self.known(p.id):
            self.add(p.id, cap(self.plant_name(p)), f"{cap(p.look())}; {p.trait}.")
        self.note(p.id, f"The {people} call it {local}.")

    # --- the land ------------------------------------------------------------
    def cover(self, tile: tuple[int, int]) -> tuple[Plant | None, Plant | None]:
        """The main plant and the one beneath or between it."""
        biome = self.world.biome_at(*tile)
        if biome in CANOPY:
            return dominant(self.world, self.flora, tile, "canopy"), dominant(self.world, self.flora, tile,
                                                                             "water" if biome == "mangrove" else "ground")
        if biome in BARE:
            return dominant(self.world, self.flora, tile, "rock" if biome == "glacier" else "shrub"), None
        if biome in GROUND:
            under = dominant(self.world, self.flora, tile, "water" if biome == "swamp" else "canopy" if biome == "savanna" else "shrub")
            return dominant(self.world, self.flora, tile, "ground"), under
        if biome in SANDY:
            return dominant(self.world, self.flora, tile, "shrub"), None
        if biome == "hills":
            return dominant(self.world, self.flora, tile, "ground"), dominant(self.world, self.flora, tile, "rock")
        if biome in ("mountain", "peak"):
            return dominant(self.world, self.flora, tile, "rock"), dominant(self.world, self.flora, tile, "rock", 1)
        return None, None

    def land_name(self, tile: tuple[int, int]) -> str:
        """What a stretch of land is told as: the id of the plant that covers it ("" if none)."""
        main, _ = self.cover(tile)
        return main.id if main is not None else ""

    def here(self, tile: tuple[int, int], r: random.Random, night: bool) -> list[str]:
        """Sentences for the ground you stand on."""
        biome = self.world.biome_at(*tile)
        main, under = self.cover(tile)
        pl = self.planet
        out: list[str] = []
        if night:
            if main:
                out.append(r.choice([f"The {self.ref(main)} are dark shapes around you.", f"You feel your way through {self.ref(main)} in the dark."]))
            return out
        warmth = self.temp_at(tile) if self.temp_at is not None else None
        frost = ", stiff with frost" if warmth is not None and warmth < 0 else ""
        if biome in CANOPY and main:
            mood = ", hot and dripping" if biome == "jungle" and (warmth is None or warmth > 24) else \
                f", their roots arched in {self.liquid('salt water')}" if biome == "mangrove" else frost
            out.append(r.choice([f"You stand among {self.ref(main)}{mood}.", f"{cap(self.ref(main))} crowd around you{mood}.",
                                 f"You walk under a roof of {self.ref(main)}{mood}."]))
        elif biome in GROUND and main:
            mood = f", floating on {self.liquid('black water')}" if biome == "swamp" else frost
            out.append(r.choice([f"{cap(self.ref(main))} cover the ground around you{mood}.", f"You wade through {self.ref(main)}{mood}.",
                                 f"A plain of {self.ref(main)} stretches around you{mood}."]))
        elif biome in BARE:
            among = f"; {self.ref(main)} crust the {'ridges' if biome == 'glacier' else 'banks'}" if main else ""
            if biome == "glacier":
                out.append(r.choice([f"You stand on old ice, blue in its cracks{among}.",
                                     f"Ice stretches all around you, ridged and groaning{among}."]))
            else:
                rock = f"{pl.rock if pl else 'red'} rock"
                out.append(r.choice([f"You stand among gullies of bare {rock}{among}.",
                                     f"Dry ravines of {rock} cut the ground all around you{among}."]))
        elif biome in SANDY:
            sand = pl.sand if pl else "sand"
            shore = f" at the edge of the {pl.sea if pl else 'grey'} sea" if biome == "beach" else ""
            among = f", among scattered {self.ref(main)}" if main else ""
            out.append(r.choice([f"You stand on {sand}{shore}{among}.", f"{cap(sand)} shifts under your feet{shore}{among}.",
                                 f"Wind drags {sand} across the ground{shore}{among}."]))
        elif biome in ("hills", "mountain", "peak"):
            high = {"hills": "a hillside", "mountain": "a mountainside", "peak": "a summit"}[biome]
            rock = f"{pl.rock} stone" if pl else "stone"
            patch = f" {self.ref(main)}" if main else ""
            out.append(r.choice([f"You stand on {high} of {rock}" + (f", patched with{patch}." if main else "."),
                                 f"{cap(rock)} breaks through the ground here" + (f", between clumps of{patch}." if main else "."),
                                 f"The ground tilts under you: {rock}, loose and sharp" + (f", with{patch} in the cracks." if main else ".")]))
        for p in (main, under):
            if p is not None:
                intro = self.meet(p)
                if intro:
                    out.append(intro)
                    break
        else:
            if under:
                out.append(r.choice([f"Between them grow {self.ref(under)}.", f"Here and there you see {self.ref(under)}."]))
        return out

    def liquid(self, water: str) -> str:
        """What stands in its pools and seas: water, or the planet's own liquid (genesis.py)."""
        pl = self.planet
        return water if pl is None or pl.liquid in ("", "water") else pl.liquid

    def far(self, kind: str, subject: str, tile: tuple[int, int] | None, here: bool, r: random.Random) -> tuple[str, bool] | None:
        """A noun phrase for land seen from afar, and whether it is singular."""
        pl = self.planet
        if kind == "land" and tile is not None:
            main, _ = self.cover(tile)
            if subject in SANDY:
                return (f"a stretch of {marks.tag('land', subject, pl.sand)}", True) if pl else None
            if subject in BARE:
                word = "a field of ice" if subject == "glacier" else f"{pl.rock if pl else 'red'} badlands"
                return marks.tag("land", subject, word), subject == "glacier"
            if main is None:
                return None
            if here:
                return f"more {self.ref(main)}", False
            word = "wood" if subject in CANOPY else "plain" if subject in GROUND else "stretch"
            return r.choice([(f"a {word} of {self.ref(main)}", True), (self.ref(main), False)])
        if pl and kind == "water" and subject in ("ocean", "lake"):
            sea = marks.tag("land", subject, "sea" if subject == "ocean" else "lake")
            of = f" of {pl.liquid}" if pl.liquid not in ("", "water") else ""
            if subject == "lake":
                return r.choice([f"a {pl.sea} {sea}{of}", f"a still {sea}{of}"]), True
            return r.choice([f"the {pl.sea} {sea}{of}", f"the {pl.sea} line of the {sea}"]), True
        if pl and kind == "relief":
            word = {"hills": "hills", "mountain": "mountains", "peak": "peak"}[subject]
            return (f"a lone {pl.rock} " if subject == "peak" else f"{pl.rock} ") + marks.tag("land", subject, word), subject == "peak"
        return None
