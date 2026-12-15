"""The player's avatar: race, stats and derived values."""

from __future__ import annotations

from dataclasses import asdict, dataclass

from .races import Race

STATS = ["Vigor", "Agility", "Perception", "Intellect", "Presence", "Luck", "Attention", "Stealth"]
BASE = 3


@dataclass
class Character:
    name: str
    race: str
    stats: dict[str, int]
    sight_bonus: int = 0

    @classmethod
    def create(cls, name: str, race: Race) -> Character:
        stats = {s: max(1, BASE + race.modifiers.get(s, 0)) for s in STATS}
        return cls(name, race.name, stats, race.sight_bonus)

    @property
    def attention_max(self) -> int:
        return 2 + self.stats["Attention"]

    def mod(self, stat: str) -> int:
        """How far a stat is from the base value."""
        return self.stats[stat] - BASE

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> Character:
        return cls(data["name"], data["race"], dict(data["stats"]), int(data.get("sight_bonus", 0)))
