"""Titles: tags an avatar earns by mending a planet's problem, and keeps for good (Carlo, 2026-12-16).

M15 (Carlo: "about 40 titles, tied to precise deeds, the ugly ones too: Traitor, Poison-eater"): besides the title a
mended problem gives, deeds.py hands out titles for what you did (`DEEDS`: slew a great beast, tamed one, ate poison
and lived, robbed a stranger, lied to a trial...). A dark title (`BAD`) still helps where it fits, but the people who
saw it do not forget: rolls with them are harder, and harder still with the very people you wronged.

A title is not a flat bonus: it helps where it makes sense. Each tag knows the kinds of trouble it is about and the
stats it leans on. It helps a little anywhere, more when both the kind and the stat fit, more again on the planet
where it was earned, and most with the people who gave it, who know your name.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass

from . import fluids, marks, people, perils, strange, twists, works

# tag: (title word, the stats it leans on, the kinds of SOLVE it is about, what it is good for)
TAGS = {
    "healer": ("Healer", ("Empathy", "Craft", "Intellect", "Calm"), {"sick", "food"}, "sickness, poison, the hurt"),
    "beastbane": ("Beastbane", ("Courage", "Vigor", "Agility", "Instinct"), {"beast"}, "beasts and hunting"),
    "warden": ("Warden", ("Endurance", "Calm", "Instinct"), {"weather", "sleep", "wild"}, "cold, storms, nights out"),
    "provider": ("Provider", ("Smell", "Instinct", "Endurance"), {"food", "wild", "beast"}, "finding food"),
    "bellwright": ("Bellwright", ("Craft", "Hearing"), {"build", "lore"}, "making things, sounds"),
    "bridgewright": ("Bridgewright", ("Craft", "Vigor", "Endurance"), {"river", "build"}, "rivers and building"),
    "builder": ("Builder", ("Craft", "Vigor"), {"build", "ruin"}, "building and old walls"),
    "delver": ("Delver", ("Perception", "Hearing", "Courage", "Memory"), {"ruin", "lore"}, "ruins and the Ancients"),
    "peacemaker": ("Peacemaker", ("Presence", "Empathy", "Tongues", "Calm"), {"people"}, "talking to peoples"),
    "lorekeeper": ("Lorekeeper", ("Memory", "Tongues", "Intellect"), {"lore", "people"}, "tongues, stones, old words"),
    "lightbringer": ("Lightbringer", ("Craft", "Presence", "Courage"), {"weather", "people", "ruin"}, "the dark and the fearful"),
    "machinist": ("Machinist", ("Intellect", "Craft", "Calm", "Courage"), {"build", "ruin", "lore"}, "engines, and what they do"),
    "seeker": ("Seeker", ("Perception", "Intellect", "Calm", "Hearing"), {"lore", "wild", "ruin"}, "strange things, and what they are"),
    "prospector": ("Prospector", ("Endurance", "Craft", "Perception"), {"wild", "build"}, "finding and digging out what is useful"),
    "pathfinder": ("Pathfinder", ("Instinct", "Memory", "Endurance"), {"wild", "river", "landing"}, "finding the way"),
    # earned by deeds (deeds.py)
    "slayer": ("Slayer", ("Vigor", "Courage"), {"beast"}, "great beasts"),
    "champion": ("Champion", ("Vigor", "Calm", "Courage"), {"people", "beast"}, "contests and trials of strength"),
    "hunter": ("Hunter", ("Instinct", "Stealth", "Agility"), {"beast", "food"}, "the hunt"),
    "beastfriend": ("Beastfriend", ("Empathy", "Calm"), {"beast"}, "beasts that do not hunt you"),
    "poisoneater": ("Poison-eater", ("Endurance", "Smell"), {"sick", "food"}, "poison and strange food"),
    "unbroken": ("Unbroken", ("Endurance", "Courage"), {"beast", "weather", "sick", "wild"}, "the worst of luck"),
    "wanderer": ("Wanderer", ("Endurance", "Instinct"), {"wild", "landing"}, "long roads"),
    "mapmaker": ("Mapmaker", ("Memory", "Perception"), {"wild", "lore"}, "finding places"),
    "maker": ("Maker", ("Craft", "Agility"), {"build"}, "working materials"),
    "toolwright": ("Toolwright", ("Craft", "Intellect"), {"build", "ruin"}, "making tools"),
    "brewer": ("Brewer", ("Smell", "Intellect"), {"sick", "food", "build"}, "brews and essences"),
    "friend": ("Friend", ("Presence", "Empathy"), {"people"}, "the people who call you friend"),
    "helper": ("Helper", ("Empathy", "Calm"), {"people", "sick"}, "those in need"),
    "guest": ("Guest", ("Empathy", "Memory"), {"people"}, "rites and customs"),
    "silvertongue": ("Silver-tongue", ("Presence", "Tongues"), {"people"}, "talking your way out"),
    "nightwalker": ("Nightwalker", ("Stealth", "Perception"), {"wild", "beast"}, "the dark on the road"),
    "sleeper": ("Sleeper", ("Calm", "Endurance"), {"sleep", "weather"}, "nights out"),
    "dreamer": ("Dreamer", ("Instinct", "Memory"), {"lore", "sleep"}, "what dreams tell"),
    "feverborn": ("Fever-born", ("Endurance", "Calm"), {"sick"}, "fevers"),
    "rootseeker": ("Rootseeker", ("Intellect", "Perception"), {"lore", "people"}, "asking why"),
    "listener": ("Listener", ("Hearing", "Empathy"), {"people"}, "getting people to talk"),
    "swift": ("Swift", ("Agility", "Perception"), {"people", "wild"}, "the chase"),
    "forager": ("Forager", ("Smell", "Perception"), {"food", "wild"}, "knowing what is safe"),
    "scholar": ("Scholar", ("Intellect", "Memory", "Tongues"), {"lore"}, "stones and tongues"),
    # dark titles: they help where they fit, but those who know them hold them against you
    "thief": ("Thief", ("Stealth", "Agility"), {"wild"}, "taking what is not yours"),
    "liar": ("Liar", ("Tongues", "Presence"), {"people"}, "lying"),
    "runner": ("Runner", ("Agility",), {"beast"}, "running away"),
    "butcher": ("Butcher", ("Vigor",), {"beast"}, "killing"),
    "oathbreaker": ("Oathbreaker", ("Calm",), set(), "nothing: those you failed remember"),
    "outcast": ("Outcast", ("Stealth",), {"wild"}, "living on the edges"),
}
TAGS.update(perils.TAGS)  # Carlo (2026-12-19): the perils' titles (perils.py)
TAGS.update(twists.TAGS)  # M23: Guardian, Tracker
TAGS.update(works.TAGS)  # M25: Merchant, Defender
TAGS.update(people.TAGS)  # M27: Envoy, Go-between, Advocate, Mask
TAGS.update(strange.TAGS)  # M28: Speaker, Trickster, Keeper, Master, Teacher
TAGS.update(fluids.TAGS)  # M29: Navigator
BAD = {"thief", "liar", "runner", "butcher", "oathbreaker", "outcast"}


@dataclass
class Title:
    tag: str
    name: str  # "Healer of Wigayve"
    planet: int
    people: int | None = None

    def label(self) -> str:
        return f"{self.name} (helps with {TAGS[self.tag][3]})"

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> Title:
        return cls(data["tag"], data["name"], int(data["planet"]), data.get("people"))


def make(tag: str, place: str, planet: int, people: int | None) -> Title:
    return Title(tag, f"{TAGS[tag][0]} of {marks.plain(str(place))}", planet, people)  # data never holds marks


def bonus(titles: list[Title], stat: str | None, kind: str, planet: int, people: int | None = None) -> tuple[int, str]:
    """The best help any title gives here, and the title that gives it; less the worst a dark title costs you among
    those who know it (any people of its planet, most the people you wronged)."""
    best, why = 0, ""
    worst, shame = 0, ""
    for t in titles:
        if t.tag not in TAGS:
            continue
        _word, stats, kinds, _what = TAGS[t.tag]
        if t.tag in BAD and t.planet == planet and (kind == "people" or people is not None):
            n = -2 if people is not None and t.people == people else -1
            if n < worst:
                worst, shame = n, f"known as {t.name}"
        fits = (stat in stats) + (kind in kinds)
        if not fits:
            continue
        n = fits + (t.planet == planet)
        if t.tag not in BAD and people is not None and t.people == people and t.planet == planet:
            n += 2  # they know your name here
        if n > best:
            best, why = n, f"as {t.name}"
    return best + worst, ", ".join(w for w in (why, shame) if w)
