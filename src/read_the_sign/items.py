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
    # M14: made by hand (crafting.py)
    ItemDef("vessel", "sealed vessel", "tool", "in hand, lets you boil things down and collect sap; +{n} on distilling", 1.0),
    ItemDef("firekit", "fire kit", "tool", "lets you make a fire anywhere; +{n} warmth sleeping out", 1.0),
    ItemDef("compass", "lodestone needle", "tool", "-{n}% chance to lose your way", 15),
    # M27: dressed as one of them (people.py)
    ItemDef("garb", "garb", "tool", "worn in their towns, you may pass for one of them; +{n} on passing unseen", 2.0),
    # M28: a work of your own hands (strange.py)
    ItemDef("masterwork", "masterwork", "tool", "folk know a master's hand: +{n} on rolls with any people", 0.6),
    # M31: gear for a body on a world it was not made for (needs.py): worn, it runs on a charge the lander renews
    ItemDef("rebreather", "rebreather", "tool", "a mask and tanks that make air your body can breathe; 36h on a charge", 1.0),
    ItemDef("psuit", "pressure suit", "tool", "a sealed, pressed suit for air too thin to hold your blood in; 48h on a charge", 1.0),
    ItemDef("shell", "pressure shell", "tool", "a rigid hull you wear against air heavy enough to crush you; 36h on a charge", 1.0),
    ItemDef("sealed", "sealed suit", "tool", "a skin of film over yours, against air that burns; 60h on a charge", 1.0),
    ItemDef("thermal", "thermal suit", "tool", "a heated suit for a cold your body was not made for; 72h on a charge", 1.0),
    ItemDef("cooling", "cooling suit", "tool", "a suit of cold veins for a heat your body was not made for; 48h on a charge", 1.0),
    ItemDef("exo", "exo-frame", "tool", "struts along your limbs that carry the weight of a heavy world; 72h on a charge", 1.0),
    ItemDef("radcloak", "radiation cloak", "tool", "a lead-threaded cloak for a world whose sky does not shield it; 120h on a charge", 1.0),
    ItemDef("visor", "spectral visor", "tool", "lenses that show you the colours of another star; 120h on a charge", 1.0),
    ItemDef("digester", "digester", "tool", "a gut-pump that makes food of another chemistry something you can live on; 120h on a charge", 1.0),
    ItemDef("cell", "spare cell", "use", "charges one piece of gear again, anywhere", 1.0, 1),
    # M29: what carries you over the liquid or through the air (fluids.py): one fit for this world's liquid, or air thick enough
    ItemDef("coracle", "coracle", "tool", "a hull you carry: it takes you over water or ammonia; +{n} on squalls", 1.0),
    ItemDef("skiff", "insulated skiff", "tool", "a hull you carry, lined against the cold: it floats on the frozen seas; +{n} on squalls", 1.0),
    ItemDef("glasshull", "glass hull", "tool", "a hull you carry that acid cannot eat; +{n} on squalls", 1.0),
    ItemDef("float", "gas float", "tool", "a bladder of lifting gas: it takes you through thick air; +{n} on gusts", 1.0),
    ItemDef("balloon", "balloon", "tool", "an envelope and a basket: it takes you through thick air, high and steady; +{n} on gusts", 1.5),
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
    return f"{QUALITY[RARITIES.index(item['rarity'])]} {item.get('name') or d.name}"  # M18: a tool keeps the name its makers gave it


def describe(item: dict) -> str:
    if item["id"] == "material":
        props = ", ".join(f"{p} {v}" for p, v in item["props"].items())
        return f"{name(item)} ({props})"
    if item["id"] == "food":
        return f"{name(item)} (+{item['food']} food{'' if item.get('safe') else ', unknown'})"
    d = BY_ID[item["id"]]
    left = f", {item['uses']} left" if d.uses else ""
    return f"{name(item)} ({d.text.format(n=amount(item['id'], item['rarity']))}{left})"


# M14 hands: what you hold you hold in one hand, and you have two. Worn and packed things (boots, satchel, rope, a
# snare...) need none. A tool held works; a tool in the pack works too while a hand is free to take it up when it is
# needed (a blade when a beast comes at you, a lantern when night falls). With both hands full, it stays in the pack.
HANDS = 2
HELD = {"blade", "shield", "lantern", "spyglass", "vessel"}


def held(inventory: list[dict]) -> list[dict]:
    return [i for i in inventory if i.get("held")]


def free_hands(inventory: list[dict]) -> int:
    return HANDS - len(held(inventory))


def hold(inventory: list[dict], item: dict) -> dict | None:
    """Take a thing in hand; with both hands full, the one held longest goes back in the pack (returned)."""
    if item["id"] not in HELD or item.get("held"):
        return None
    out = None
    if free_hands(inventory) <= 0:
        out = held(inventory)[0]
        out.pop("held", None)
    item["held"] = True
    return out


def put_away(item: dict) -> None:
    item.pop("held", None)


def in_hand(inventory: list[dict], item_id: str) -> dict | None:
    return next((i for i in held(inventory) if i["id"] == item_id), None)


def bonus(inventory: list[dict], item_id: str) -> int:
    """The best amount among the tools of a kind you carry and can use: a thing for the hand only while it is in your
    hand or a hand is free to take it up."""
    mine = [i for i in inventory if i["id"] == item_id]
    if item_id in HELD and free_hands(inventory) <= 0:
        mine = [i for i in mine if i.get("held")]
    return max((amount(i["id"], i["rarity"]) for i in mine), default=0)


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
