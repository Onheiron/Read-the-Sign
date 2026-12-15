"""Procedural races for a planet: a name, a look, and stat modifiers."""

from __future__ import annotations

from dataclasses import dataclass, field

from . import rng
from .lang import Language

BODIES = [
    "tall and spindly, with long jointed fingers",
    "short and broad, with skin like river stone",
    "lithe and furred, with tufted ears",
    "heavy-shelled, with a slow and patient gait",
    "lightly feathered, with bright round eyes",
    "pale and hairless, with faintly glowing veins",
    "scaled in dull green, with a ridge along the spine",
]

# (trait description, stat bonuses, extra sight radius)
TRAITS = [
    ("keen-eyed", {"Perception": 2}, 2),
    ("tough and tireless", {"Vigor": 2}, 0),
    ("quick on their feet", {"Agility": 2}, 0),
    ("silent-footed", {"Stealth": 2}, 0),
    ("sharp-minded", {"Intellect": 2}, 0),
    ("warm and persuasive", {"Presence": 2}, 0),
    ("strangely lucky", {"Luck": 2}, 0),
    ("patient and watchful", {"Attention": 2}, 0),
]

WEAKNESSES = [
    ("frail", "Vigor"),
    ("clumsy", "Agility"),
    ("short-sighted", "Perception"),
    ("easily distracted", "Attention"),
    ("loud", "Stealth"),
    ("blunt", "Presence"),
]


@dataclass
class Race:
    name: str
    body: str
    traits: list[str]
    weakness: str
    modifiers: dict[str, int] = field(default_factory=dict)
    sight_bonus: int = 0

    def description(self) -> str:
        return f"The {self.name} are {self.body}. They are {self.traits[0]}, {self.traits[1]}, but {self.weakness}."


def generate_races(seed: int, language: Language, count: int = 3, languages: list[Language] | None = None) -> list[Race]:
    r = rng.stream(seed, "races")
    bodies = r.sample(BODIES, k=count)
    trait_pool = r.sample(TRAITS, k=2 * count)  # no two peoples share a trait
    used_weak: set[str] = set()
    races = []
    for i in range(count):
        traits = trait_pool[2 * i : 2 * i + 2]
        mods: dict[str, int] = {}
        sight = 0
        for _, bonus, extra in traits:
            for stat, v in bonus.items():
                mods[stat] = mods.get(stat, 0) + v
            sight += extra
        weak_options = [w for w in WEAKNESSES if w[1] not in mods and w[0] not in used_weak]
        weak_word, weak_stat = r.choice(weak_options or [w for w in WEAKNESSES if w[1] not in mods])
        used_weak.add(weak_word)
        mods[weak_stat] = mods.get(weak_stat, 0) - 1
        races.append(
            Race(
                name=(languages[i] if languages else language).name(r, 2, 3),
                body=bodies[i],
                traits=[t[0] for t in traits],
                weakness=weak_word,
                modifiers=mods,
                sight_bonus=sight,
            )
        )
    return races
