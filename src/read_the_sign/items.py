"""Loot: things you find, are given or learn, rolled with a rarity.

Two families. Tools are carried and help while you have them (a blade in a
fight, a rope on a cliff) or are used up (a salve, rations). Knowledge is
what people tell you or what you dig up: an old story, a piece of gossip,
the way to a place, which plants are safe to eat. Every source can give its
loot only once, so asking again does not replay the same scene.
"""

from __future__ import annotations

import random
from dataclasses import dataclass

from . import marks
from .cards import RARITIES, SCALE

QUALITY = ["worn", "plain", "sturdy", "fine", "masterwork", "fabled"]
PACK_SIZE = 6
FOOD_BAG = 6


@dataclass(frozen=True)
class ItemDef:
    id: str
    name: str
    kind: str  # tool (kept, passive), use (used up), food
    text: str  # what it does, {n} for the scaled amount
    base: float = 1.0  # the effect at common rarity
    uses: int = 0  # 0 = never wears out


ITEMS = [
    ItemDef("blade", "blade", "tool", "+{n} damage in a fight", 1.5),
    ItemDef("shield", "buckler", "tool", "blocks {n} damage from each hit", 1.0),
    ItemDef("rope", "coil of rope", "tool", "+{n}% on steep climbs", 12),
    ItemDef("lantern", "lantern", "tool", "+{n} sight at night", 1.0),
    ItemDef("spyglass", "spyglass", "tool", "+{n} sight by day", 1.0),
    ItemDef("bedroll", "bedroll", "tool", "+{n} energy when sleeping outdoors", 2.0),
    ItemDef("satchel", "satchel", "tool", "+{n} pack slots", 2.0),
    ItemDef("snare", "snare", "tool", "+{n}% to find food when foraging", 10),
    ItemDef("boots", "pair of walking boots", "tool", "-{n}% time on the way", 6),
    ItemDef("salve", "healing salve", "use", "heals {n} health", 4, uses=1),
    ItemDef("rations", "travel rations", "food", "+{n} food", 4, uses=2),
    ItemDef("tonic", "bitter tonic", "use", "+{n} energy", 3, uses=1),
]
BY_ID = {d.id: d for d in ITEMS}

# What each kind of place tends to give.
LOOT_TABLES = {
    "village": {"rations": 5, "salve": 2, "rope": 2, "lantern": 2, "bedroll": 2, "satchel": 2, "snare": 2, "tonic": 2},
    "ruin": {"blade": 4, "shield": 3, "spyglass": 2, "lantern": 2, "satchel": 1, "salve": 2, "tonic": 1},
    "traveller": {"rations": 4, "salve": 2, "tonic": 2, "rope": 1, "snare": 1},
    "wild": {"rope": 2, "salve": 2, "rations": 2, "lantern": 1, "blade": 1, "snare": 2, "satchel": 1, "tonic": 2},
}
# Rarity weights per source (common .. mythical).
RARITY_WEIGHTS = {
    "village": [55, 35, 10, 0, 0, 0],
    "ruin": [25, 40, 25, 8, 2, 0],
    "traveller": [65, 30, 5, 0, 0, 0],
    "wild": [70, 25, 5, 0, 0, 0],
}


def amount(item_id: str, rarity: str) -> int:
    return max(1, round(BY_ID[item_id].base * SCALE[RARITIES.index(rarity)]))


def make(item_id: str, rarity: str) -> dict:
    d = BY_ID[item_id]
    return {"id": item_id, "rarity": rarity, "uses": d.uses}


def roll_item(source: str, r: random.Random, luck: int = 0) -> dict:
    weights = RARITY_WEIGHTS[source]
    rarity = r.choices(RARITIES, weights=weights)[0]
    if luck > 0 and r.random() < 0.05 * luck:
        rarity = RARITIES[min(len(RARITIES) - 1, RARITIES.index(rarity) + 1)]
    table = LOOT_TABLES[source]
    item_id = r.choices(list(table), weights=list(table.values()))[0]
    return make(item_id, rarity)


def name(item: dict) -> str:
    if item["id"] == "material":  # a material is something the text can tell you more of (its qualities)
        return marks.Name(item["name"], "material", item.get("mat") or item["name"])
    if item["id"] == "food":  # food picked from a plant is that plant
        return marks.Name(item["name"], "plant", item["plant"]) if item.get("plant") else item["name"]
    d = BY_ID[item["id"]]
    return f"{QUALITY[RARITIES.index(item['rarity'])]} {d.name}"


def describe(item: dict) -> str:
    if item["id"] == "material":
        props = ", ".join(f"{p} {v}" for p, v in item["props"].items())
        return f"{name(item)} ({props})"
    if item["id"] == "food":
        return f"{name(item)} (+{item['food']} food{'' if item.get('safe') else ', unknown'})"
    d = BY_ID[item["id"]]
    left = f", {item['uses']} left" if d.uses else ""
    return f"{name(item)} ({d.text.format(n=amount(item['id'], item['rarity']))}{left})"


def bonus(inventory: list[dict], item_id: str) -> int:
    """The best amount among the tools of a kind you carry."""
    return max((amount(i["id"], i["rarity"]) for i in inventory if i["id"] == item_id), default=0)


def capacity(inventory: list[dict]) -> int:
    return PACK_SIZE + bonus(inventory, "satchel")


PLURAL = {"rations"}


def with_article(item: dict) -> str:
    n = name(item)
    if item["id"] == "material":
        return f"some {n}"
    if item["id"] in PLURAL:
        return f"some {n}"
    return f"{'an' if n[0] in 'aeiou' else 'a'} {n}"
