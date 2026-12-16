"""Titles: tags an avatar earns by mending a planet's problem, and keeps for good (Carlo, 2026-12-16).

A title is not a flat bonus: it helps where it makes sense. Each tag knows the kinds of trouble it is about and the
stats it leans on. It helps a little anywhere, more when both the kind and the stat fit, more again on the planet
where it was earned, and most with the people who gave it, who know your name.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass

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
    "pathfinder": ("Pathfinder", ("Instinct", "Memory", "Endurance"), {"wild", "river", "landing"}, "finding the way"),
}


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
    return Title(tag, f"{TAGS[tag][0]} of {place}", planet, people)


def bonus(titles: list[Title], stat: str | None, kind: str, planet: int, people: int | None = None) -> tuple[int, str]:
    """The best help any title gives here, and the title that gives it."""
    best, why = 0, ""
    for t in titles:
        _word, stats, kinds, _what = TAGS[t.tag]
        fits = (stat in stats) + (kind in kinds)
        if not fits:
            continue
        n = fits + (t.planet == planet)
        if people is not None and t.people == people and t.planet == planet:
            n += 2  # they know your name here
        if n > best:
            best, why = n, f"as {t.name}"
    return best, why
