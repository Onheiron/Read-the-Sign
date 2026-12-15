"""Cards: rewards with a rarity, offers of a few cards, one kept.

Modelled on Birds vs Bats: six rarities, an effect written for the common
card and scaled for rarer ones, one card of the reward's rarity guaranteed
in every offer, the others rolled from a table, no repeats in an offer.
"""

from __future__ import annotations

import random
from dataclasses import dataclass

from .character import Character

RARITIES = ["common", "uncommon", "rare", "epic", "legendary", "mythical"]
SCALE = [1, 1.6, 2.4, 3.5, 5, 7]

# Rarity weights for a reward from each source.
SOURCES = {
    "small_creature": [75, 20, 5, 0, 0, 0],
    "medium_creature": [55, 30, 12, 3, 0, 0],
    "large_creature": [25, 40, 25, 8, 2, 0],
    "ruin": [20, 40, 28, 10, 2, 0],
    "village": [40, 45, 15, 0, 0, 0],
}

# The other cards of an offer, by the reward's rarity (as in Birds vs Bats).
OTHER_SLOTS = {
    "common": [80, 18, 2, 0, 0, 0],
    "uncommon": [55, 35, 9, 1, 0, 0],
    "rare": [4, 55, 33, 8, 0, 0],
    "epic": [0, 30, 50, 18, 2, 0],
    "legendary": [0, 0, 45, 45, 10, 0],
    "mythical": [0, 0, 15, 45, 35, 5],
}


@dataclass(frozen=True)
class CardDef:
    id: str
    name: str
    kind: str  # stat, rule, cursed
    text: str  # with {n} for the scaled amount
    min_rarity: str = "common"
    stat: str | None = None
    drawback: tuple[str, int] | None = None  # cursed cards: (stat, minus at common)


CARDS = [
    CardDef("strong_back", "Strong Back", "stat", "+{n} Vigor", stat="Vigor"),
    CardDef("light_step", "Light Step", "stat", "+{n} Agility", stat="Agility"),
    CardDef("far_sight", "Far Sight", "stat", "+{n} Perception", stat="Perception"),
    CardDef("scholar", "Scholar", "stat", "+{n} Intellect", stat="Intellect"),
    CardDef("silver_tongue", "Silver Tongue", "stat", "+{n} Presence", stat="Presence"),
    CardDef("four_leaf", "Four-Leaf", "stat", "+{n} Luck", stat="Luck"),
    CardDef("steady_mind", "Steady Mind", "stat", "+{n} Attention", stat="Attention"),
    CardDef("shadow", "Shadow", "stat", "+{n} Stealth", stat="Stealth"),
    CardDef("eagle_eye", "Eagle Eye", "rule", "+{n} sight radius", "uncommon"),
    CardDef("tough_hide", "Tough Hide", "rule", "+{n} max health", "uncommon"),
    CardDef("second_look", "Second Look", "rule", "+1 offer reroll this run", "rare"),
    CardDef("wider_choice", "Wider Choice", "rule", "+1 card in every offer", "epic"),
    CardDef("berserker", "Berserker", "cursed", "+{n} Vigor, but -{m} Attention", "uncommon", "Vigor", ("Attention", 1)),
    CardDef("gambler", "Gambler", "cursed", "+{n} Luck, but -{m} Perception", "rare", "Luck", ("Perception", 1)),
]
BY_ID = {c.id: c for c in CARDS}


def amount(card: CardDef, rarity: str) -> int:
    base = {"stat": 1, "rule": 1, "cursed": 2}[card.kind]
    if card.id == "tough_hide":
        base = 3
    return max(1, round(base * SCALE[RARITIES.index(rarity)]))


def drawback_amount(card: CardDef, rarity: str) -> int:
    assert card.drawback
    return max(1, round(card.drawback[1] * SCALE[RARITIES.index(rarity)] / 2))


def describe_card(card_id: str, rarity: str) -> str:
    card = BY_ID[card_id]
    m = drawback_amount(card, rarity) if card.drawback else 0
    mark = " [cursed]" if card.kind == "cursed" else ""
    return f"{card.name} ({rarity}){mark}: {card.text.format(n=amount(card, rarity), m=m)}"


def _allowed(card: CardDef, rarity: str, character: Character) -> bool:
    if RARITIES.index(rarity) < RARITIES.index(card.min_rarity):
        return False
    return not (card.id == "wider_choice" and character.choices >= 6)


def roll_reward(source: str, r: random.Random, luck: int = 0) -> str:
    rarity = r.choices(RARITIES, weights=SOURCES[source])[0]
    if luck > 0 and r.random() < 0.04 * luck and rarity != "legendary":
        rarity = RARITIES[min(RARITIES.index(rarity) + 1, 4)]  # luck never makes a mythical
    return rarity


def offer(rarity: str, character: Character, r: random.Random) -> list[tuple[str, str]]:
    """The cards offered by a reward: (card id, rarity), rarest first, no repeats."""
    picked: list[tuple[str, str]] = []

    def take(rar: str) -> None:
        pool = [c for c in CARDS if _allowed(c, rar, character) and c.id not in {p[0] for p in picked}]
        if pool:
            picked.append((r.choice(pool).id, rar))

    take(rarity)
    attempts = 0
    while len(picked) < character.choices and attempts < 50:
        attempts += 1
        take(r.choices(RARITIES, weights=OTHER_SLOTS[rarity])[0])
    picked.sort(key=lambda p: -RARITIES.index(p[1]))
    return picked


def apply(character: Character, card_id: str, rarity: str) -> dict:
    """Apply a card to the character. Returns state-level effects (like offer rerolls)."""
    card = BY_ID[card_id]
    n = amount(card, rarity)
    effects: dict = {}
    if card.stat:
        character.stats[card.stat] += n
    if card.drawback:
        stat, _ = card.drawback
        character.stats[stat] = max(1, character.stats[stat] - drawback_amount(card, rarity))
    if card.id == "eagle_eye":
        character.sight_bonus += n
    elif card.id == "tough_hide":
        character.hp_bonus += n
        effects["heal"] = n
    elif card.id == "second_look":
        effects["offer_rerolls"] = 1
    elif card.id == "wider_choice":
        character.choices = min(6, character.choices + 1)
    character.cards.append({"id": card_id, "rarity": rarity})
    return effects
