"""Turning perceived facts into English prose, with templates and variation."""

from __future__ import annotations

import random

from .perception import Fact
from .world import World

HERE = {
    "grassland": ["You stand in open grassland, the stalks bending in the wind.", "Grass stretches around you, knee-high and rustling."],
    "forest": ["You stand among tall trees, the light green and broken.", "Trunks crowd around you and the air smells of resin."],
    "jungle": ["Thick jungle presses in on every side, loud with hidden life.", "Vines and broad leaves close over your head."],
    "taiga": ["Dark pines stand around you in silent ranks.", "You are deep among cold, needled trees."],
    "tundra": ["Frozen, treeless ground spreads around you.", "A bitter wind crosses the bare tundra."],
    "desert": ["Sand and baked stone surround you.", "The ground is dry and cracked under your boots."],
    "swamp": ["Your boots sink into soft, wet ground among reeds.", "Still black water and reeds surround you."],
    "beach": ["You stand on a pale beach, waves breaking nearby.", "Sand shifts under your feet at the edge of the sea."],
    "hills": ["You stand on a grassy hilltop with a wide view.", "The ground rolls away from the crest of a hill."],
    "mountain": ["You stand on a rocky mountainside, the air thin and cold.", "Bare rock and scree surround you high on the mountain."],
    "peak": ["You stand on a snow-covered summit, the world spread below.", "Wind howls across the icy peak where you stand."],
}
HERE_DETAIL = {
    "grassland": "Small blue flowers grow low between the stalks.",
    "forest": "Moss climbs the northern side of every trunk.",
    "jungle": "Something large moves in the canopy, then goes still.",
    "taiga": "Old needles muffle every sound.",
    "tundra": "Lichen paints the stones in rust and yellow.",
    "desert": "Faint tracks cross the sand and vanish.",
    "swamp": "Bubbles rise slowly from the dark water.",
    "beach": "Shells and dark weed mark the line of the tide.",
    "hills": "Old paths seem to wind between the slopes.",
    "mountain": "Far below, clouds drift between the ridges.",
    "peak": "Ice crystals glitter on every surface.",
}
LAND = {
    "grassland": "open grassland",
    "forest": "a stretch of forest",
    "jungle": "dense jungle",
    "taiga": "dark pine forest",
    "tundra": "bare tundra",
    "desert": "pale desert",
    "swamp": "marshland",
    "beach": "a strip of beach",
}
RELIEF = {"hills": "rolling hills", "mountain": "grey mountains", "peak": "a snow-capped peak"}
WATER = {"ocean": "the sea", "lake": "the still water of a lake"}
LANDMARK = {
    "ruin": "the broken walls of a ruin",
    "stone": "a lone standing stone",
    "signpost": "a weathered signpost",
    "village": "the roofs of a village",
    "town": "the walls of a town",
}
LANDMARK_HERE = {
    "ruin": "Broken walls rise around you: you stand inside an old ruin.",
    "stone": "A standing stone towers beside you, carved with worn marks.",
    "signpost": "A weathered signpost stands here, its arm carved with strange letters.",
    "village": "You stand among the houses of a village. Faces turn toward you.",
    "town": "You stand in the busy streets of a town. Nobody pays you much attention.",
}


def distance_words(d: float) -> str:
    if d <= 2.5:
        return "close by"
    if d <= 5:
        return "a short walk away"
    if d <= 9:
        return "in the distance"
    return "far off"


def short_name(f: Fact) -> str:
    """How an action refers to a fact."""
    if f.kind == "relief":
        return {"hills": "hills", "mountain": "mountains", "peak": "peak"}[f.subject]
    if f.kind == "water":
        return "sea" if f.subject == "ocean" else "lake"
    if f.kind == "land":
        return LAND.get(f.subject, f.subject).split()[-1]
    if f.kind == "river":
        return "river"
    if f.kind == "landmark":
        return {"ruin": "ruin", "stone": "standing stone", "signpost": "signpost", "village": "village", "town": "town"}[f.subject]
    if f.kind in ("creature", "traveller"):
        return f.data.get("short", "creature")
    if f.kind == "road":
        return "road"
    return f.subject


def _phrase(f: Fact, world: World) -> str:
    if f.kind == "relief":
        thing = RELIEF[f.subject]
    elif f.kind == "water":
        thing = WATER[f.subject]
    elif f.kind == "land":
        thing = LAND.get(f.subject, f.subject)
    elif f.kind == "river":
        thing = "a river"
    elif f.kind == "creature":
        thing = f.data["look"] if f.detailed or f.data.get("known") else f.data["vague"]
    elif f.kind == "road":
        thing = "a road"
    elif f.kind == "traveller":
        thing = f.data["look"]
    else:
        thing = LANDMARK[f.subject]
        if f.detailed and f.subject == "signpost":
            lm = world.landmarks.get(f.pos) if f.pos else None
            if lm and lm.points_to:
                thing += f", its arm pointing {world.direction_to(lm.pos, lm.points_to)}"
    if f.detailed and f.kind in ("relief", "land", "river"):
        thing = {"relief": "", "land": "", "river": "the bright line of "}[f.kind] + thing
    return thing


def _plural(f: Fact) -> bool:
    return f.kind == "relief" and f.subject in ("hills", "mountain")


def describe(facts: list[Fact], world: World, r: random.Random) -> str:
    sentences: list[str] = []
    for f in facts:
        if f.kind == "here":
            sentences.append(r.choice(HERE[f.subject]))
            if f.detailed:
                sentences.append(HERE_DETAIL[f.subject])
    for f in facts:
        if f.kind == "river_here":
            sentences.append("A river runs past your feet." if not f.detailed else "A cold, quick river runs past your feet.")
        elif f.kind == "landmark_here":
            sentences.append(LANDMARK_HERE[f.subject])

    far = [f for f in facts if f.direction]
    r.shuffle(far)
    for f in far:
        thing = _phrase(f, world)
        dist = distance_words(f.distance)
        form = r.randrange(3)
        if form == 0:
            sentences.append(f"To the {f.direction}, {dist}, you see {thing}.")
        elif form == 1:
            verb = "lie" if _plural(f) else "lies"
            sentences.append(f"{thing[0].upper()}{thing[1:]} {verb} {dist} to the {f.direction}.")
        else:
            be = "are" if _plural(f) else "is"
            sentences.append(f"{dist.capitalize()}, toward the {f.direction}, there {be} {thing}.")
    if not far:
        sentences.append("You can make out nothing further from here.")
    return " ".join(sentences)
