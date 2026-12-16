"""The player's avatar: race, stats, cards and derived values.

Stats (Carlo, 2026-12-16): 18 of them on a scale of five (very little, little, middling, quite, very), and every
avatar has the same total, so nobody is simply stronger: each is a different shape. With 18 stats from 1 to 5 summing
to 54 there are about 251 billion possible avatars. The race only leans the odds; the body you grow is rolled.
"""

from __future__ import annotations

import random
from dataclasses import asdict, dataclass, field

from .races import Race

STATS = ["Vigor", "Endurance", "Agility", "Stealth", "Perception", "Hearing", "Smell", "Instinct", "Intellect",
         "Memory", "Tongues", "Craft", "Presence", "Empathy", "Courage", "Calm", "Luck", "Attention"]
BASE = 3
LOW, HIGH = 1, 5
TOTAL = BASE * len(STATS)
LEVELS = {1: "very little", 2: "little", 3: "middling", 4: "quite a lot", 5: "a great deal"}
BASE_CHOICES = 3
BASE_OFFER_REROLLS = 3

# What each stat looks like in a body, from very little (1) to a great deal (5). Only the far ends are told.
LOOKS = {
    "Vigor": ("thin-armed and slight", "light in the shoulder", "heavy-shouldered", "built like a cart-ox"),
    "Endurance": ("quick to tire", "short of breath on a climb", "slow to tire", "tireless, with a deep chest"),
    "Agility": ("stiff and slow-jointed", "a little clumsy", "quick on the feet", "fast as a thrown stone"),
    "Stealth": ("loud in everything", "heavy-footed", "soft-footed", "silent as a shadow"),
    "Perception": ("short-sighted", "dim-eyed in poor light", "sharp-eyed", "with eyes that miss nothing"),
    "Hearing": ("half deaf", "dull of hearing", "with ears that turn at every sound", "able to hear a heart beat"),
    "Smell": ("with no nose to speak of", "dull of smell", "keen-nosed", "able to smell rain a day away"),
    "Instinct": ("blind to danger", "slow to sense trouble", "quick to sense trouble", "with a sixth sense for danger"),
    "Intellect": ("slow of thought", "plain-minded", "sharp-minded", "brilliant"),
    "Memory": ("forgetful", "vague about the past", "with a good memory", "never forgetting a face or a word"),
    "Tongues": ("deaf to other tongues", "slow with words", "quick with tongues", "able to pick up a language in a day"),
    "Craft": ("all thumbs", "awkward with tools", "clever with the hands", "able to make anything from anything"),
    "Presence": ("easy to overlook", "quiet in a crowd", "commanding", "with a voice that fills a hall"),
    "Empathy": ("cold to others", "hard to read people", "warm to others", "reading hearts like faces"),
    "Courage": ("timid", "careful to a fault", "bold", "fearless"),
    "Calm": ("hot-tempered", "restless", "steady", "calm as deep water"),
    "Luck": ("unlucky", "often unlucky", "lucky", "touched by luck"),
    "Attention": ("scatterbrained", "easily distracted", "patient and focused", "with a mind like a held breath"),
}


def roll_stats(race: Race | None, r: random.Random, moves: int = 12) -> dict[str, int]:
    """A body: start middling, then move points between stats, leaning on the race's tendencies. The total stays."""
    stats = {s: BASE for s in STATS}
    lean = race.modifiers if race is not None else {}

    def weight(s: str, up: bool) -> float:
        t = lean.get(s, 0)
        return max(0.2, 1 + (t if up else -t) * 1.2)

    for _ in range(moves):
        ups = [s for s in STATS if stats[s] < HIGH]
        downs = [s for s in STATS if stats[s] > LOW]
        a = r.choices(ups, [weight(s, True) for s in ups])[0]
        b = r.choices(downs, [weight(s, False) for s in downs])[0]
        if a != b:
            stats[a] += 1
            stats[b] -= 1
    return stats


def describe_body(stats: dict[str, int], k: int = 4) -> list[str]:
    """What the body shows: the stats furthest from middling, in words that match them."""
    far = sorted((s for s in STATS if stats.get(s, BASE) != BASE), key=lambda s: (-abs(stats[s] - BASE), STATS.index(s)))
    out = []
    for s in far[:k]:
        v = max(LOW, min(HIGH, stats[s]))
        out.append(LOOKS[s][{1: 0, 2: 1, 4: 2, 5: 3}[v]])
    return out


@dataclass
class Character:
    name: str
    race: str
    stats: dict[str, int]
    sight_bonus: int = 0
    hp_bonus: int = 0
    choices: int = BASE_CHOICES  # cards offered by a reward
    cards: list[dict] = field(default_factory=list)  # {"id", "rarity"}

    def __post_init__(self) -> None:
        for s in STATS:  # avatars grown before the 18 stats: the new ones are middling
            self.stats.setdefault(s, BASE)

    @classmethod
    def create(cls, name: str, race: Race, r: random.Random | None = None) -> Character:
        stats = roll_stats(race, r or random.Random(f"{name}/{race.name}"))
        return cls(name, race.name, stats, race.sight_bonus)

    @property
    def attention_max(self) -> int:
        return max(1, 2 + self.stats["Attention"])

    @property
    def hp_max(self) -> int:
        return 10 + self.stats["Vigor"] + self.stats["Endurance"] + self.hp_bonus

    def mod(self, stat: str) -> int:
        """How far a stat is from the base value."""
        return self.stats[stat] - BASE

    def looks(self) -> str:
        parts = describe_body(self.stats)
        if not parts:
            return "middling in everything"
        return ", ".join(parts[:-1]) + (" and " if len(parts) > 1 else "") + parts[-1]

    def sheet(self) -> list[str]:
        """The stats in words, grouped by level."""
        groups = [("Beyond measure", [s for s in STATS if self.stats[s] > HIGH])]
        groups += [(LEVELS[v].capitalize(), [s for s in STATS if self.stats[s] == v]) for v in range(HIGH, LOW - 1, -1)]
        groups.append(("Nothing at all", [s for s in STATS if self.stats[s] < LOW]))
        return [f"{label}: {', '.join(names)}" for label, names in groups if names]

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> Character:
        return cls(
            data["name"],
            data["race"],
            dict(data["stats"]),
            int(data.get("sight_bonus", 0)),
            int(data.get("hp_bonus", 0)),
            int(data.get("choices", BASE_CHOICES)),
            list(data.get("cards", [])),
        )
