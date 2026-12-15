"""The player's avatar: race, stats, cards and derived values."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field

from .races import Race

STATS = ["Vigor", "Agility", "Perception", "Intellect", "Presence", "Luck", "Attention", "Stealth"]
BASE = 3
BASE_CHOICES = 3
BASE_OFFER_REROLLS = 3


@dataclass
class Character:
    name: str
    race: str
    stats: dict[str, int]
    sight_bonus: int = 0
    hp_bonus: int = 0
    choices: int = BASE_CHOICES  # cards offered by a reward
    cards: list[dict] = field(default_factory=list)  # {"id", "rarity"}

    @classmethod
    def create(cls, name: str, race: Race) -> Character:
        stats = {s: max(1, BASE + race.modifiers.get(s, 0)) for s in STATS}
        return cls(name, race.name, stats, race.sight_bonus)

    @property
    def attention_max(self) -> int:
        return max(1, 2 + self.stats["Attention"])

    @property
    def hp_max(self) -> int:
        return 10 + 2 * self.stats["Vigor"] + self.hp_bonus

    def mod(self, stat: str) -> int:
        """How far a stat is from the base value."""
        return self.stats[stat] - BASE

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
