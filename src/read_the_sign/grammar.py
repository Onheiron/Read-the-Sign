"""Narration v2: a small grammar that turns perceived facts into prose.

Facts are grouped by what they are (the same mountains seen to the north
and the west are one sight), sorted into distance bands from near to far,
and each band becomes one sentence with a band opener, a verb that fits
the thing, and the directions joined naturally. Word choices vary with
the roll's random stream, so the same roll always reads the same.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field

from . import marks
from .narration import HERE_DETAIL, landmark_here
from .perception import Fact
from .world import DIRS, World

HERE = {
    "grassland": [
        "You stand in open grassland, the stalks bending in the wind.",
        "Grass stretches around you, knee-high and rustling.",
        "You are knee-deep in a sea of pale grass.",
        "Wind runs in long waves over the grass around you.",
    ],
    "forest": [
        "You stand among tall trees, the light green and broken.",
        "Trunks crowd around you and the air smells of resin.",
        "You are under a roof of leaves, in a cool green hush.",
        "Roots and fallen branches crowd the forest floor around you.",
    ],
    "jungle": [
        "Thick jungle presses in on every side, loud with hidden life.",
        "Vines and broad leaves close over your head.",
        "The air is hot and wet among giant leaves.",
    ],
    "taiga": [
        "Dark pines stand around you in silent ranks.",
        "You are deep among cold, needled trees.",
        "Snow lingers in the shade of the pines around you.",
    ],
    "tundra": [
        "Frozen, treeless ground spreads around you.",
        "A bitter wind crosses the bare tundra.",
        "The ground is hard and pale with frost.",
    ],
    "desert": [
        "Sand and baked stone surround you.",
        "The ground is dry and cracked under your boots.",
        "Heat shimmers over the sand around you.",
    ],
    "swamp": [
        "Your boots sink into soft, wet ground among reeds.",
        "Still black water and reeds surround you.",
        "The air is thick and smells of rot and mud.",
    ],
    "beach": [
        "You stand on a pale beach, waves breaking nearby.",
        "Sand shifts under your feet at the edge of the sea.",
        "Salt wind blows across the shore.",
    ],
    "hills": [
        "You stand on a grassy hilltop with a wide view.",
        "The ground rolls away from the crest of a hill.",
        "You stand on a windy rise between the hills.",
    ],
    "mountain": [
        "You stand on a rocky mountainside, the air thin and cold.",
        "Bare rock and scree surround you high on the mountain.",
        "You cling to a ledge of grey stone high above the land.",
    ],
    "peak": [
        "You stand on a snow-covered summit, the world spread below.",
        "Wind howls across the icy peak where you stand.",
    ],
}

HERE.update({
    "savanna": [
        "Tall dry grass spreads around you, a lone tree here and there.",
        "Heat hangs over yellow grass and scattered, flat-topped trees.",
        "The grass is waist-high and rasps in the hot wind.",
    ],
    "badlands": [
        "Bare gullies and red ridges surround you.",
        "The ground is cut into dry ravines and crumbling spurs.",
        "You stand among banded, wind-carved rock with nothing growing on it.",
    ],
    "mangrove": [
        "Trees stand on arched roots in brackish water around you.",
        "Roots tangle over grey mud and salt water.",
        "You wade between stilted roots; the water smells of salt and rot.",
    ],
    "glacier": [
        "Blue-white ice stretches around you, ridged and cracked.",
        "You stand on old ice that groans under your feet.",
        "Wind scours the ice around you into long, hard ripples.",
    ],
})

NIGHT_HERE = {
    "grassland": "Dark grass whispers around you.",
    "forest": "Black trunks stand all around you in the dark.",
    "jungle": "The jungle is loud and invisible around you.",
    "taiga": "The pines are a black wall around you.",
    "tundra": "The bare ground is pale and cold under the dark sky.",
    "desert": "The sand has turned cold around you.",
    "swamp": "Unseen water drips and gurgles around you.",
    "beach": "Waves hiss on the dark shore beside you.",
    "hills": "You stand on a dark hillside.",
    "mountain": "You stand on cold rock high on the mountain.",
    "peak": "You stand on the summit, wind roaring in the dark.",
    "savanna": "Dry grass rustles in the dark around you.",
    "badlands": "Dark ridges stand around you against the sky.",
    "mangrove": "Water laps among the roots in the dark.",
    "glacier": "The ice glows faintly under the night sky.",
}

# What a thing is called. A trailing "+" marks a plural noun.
NOUNS: dict[tuple[str, str], list[str]] = {
    ("relief", "hills"): ["rolling hills+", "low green hills+", "a line of hills"],
    ("relief", "mountain"): ["grey mountains+", "jagged mountains+", "a wall of mountains"],
    ("relief", "peak"): ["a snow-capped peak", "a white summit", "a lone, icy peak"],
    ("water", "ocean"): ["the sea", "the open sea", "the grey line of the sea"],
    ("water", "lake"): ["a lake", "a still lake", "a small mere"],
    ("land", "grassland"): ["open grassland", "a stretch of grass", "wide meadows+"],
    ("land", "forest"): ["forest", "a dark wood", "a line of trees"],
    ("land", "jungle"): ["dense jungle", "a green wall of jungle"],
    ("land", "taiga"): ["dark pine forest", "a sea of pines"],
    ("land", "tundra"): ["bare tundra", "frozen flats+"],
    ("land", "desert"): ["pale desert", "dunes+"],
    ("land", "swamp"): ["marshland", "reed beds and pools+"],
    ("land", "beach"): ["a strip of beach", "pale sand"],
    ("land", "savanna"): ["dry savanna", "tall yellow grass", "grassland dotted with trees"],
    ("land", "badlands"): ["broken badlands+", "red gullies+", "a maze of dry ravines"],
    ("land", "mangrove"): ["a mangrove thicket", "trees standing in the water+"],
    ("land", "glacier"): ["a field of ice", "a glacier", "blue-white ice"],
    ("river", "*"): ["a river", "a winding river", "the glint of a river"],
    ("landmark", "ruin"): ["the broken walls of a ruin+", "a ruin", "crumbling stonework"],
    ("landmark", "stone"): ["a lone standing stone", "a tall carved stone"],
    ("landmark", "signpost"): ["a weathered signpost", "a wooden signpost"],
    ("landmark", "village"): ["the roofs of a village+", "smoke rising from a village", "a village"],
    ("road", "road"): ["a road", "a dirt track", "a worn road"],
    ("landmark", "town"): ["the walls of a town+", "the towers of a town+", "a walled town"],
}
SAME_AS_HERE = {
    "grassland": "more grassland", "forest": "more forest", "jungle": "more jungle", "taiga": "more pines",
    "tundra": "more tundra", "desert": "more desert", "swamp": "more marsh", "beach": "more beach",
    "savanna": "more savanna", "badlands": "more badlands", "mangrove": "more mangrove", "glacier": "more ice",
}

VERBS = {
    "relief": (["rises", "stands"], ["rise", "stand", "loom"]),
    "water": (["glitters", "lies", "shines"], ["glitter", "lie"]),
    "land": (["spreads", "stretches", "lies"], ["spread", "stretch"]),
    "river": (["winds", "runs", "flows"], ["wind", "run"]),
    "landmark": (["stands", "waits"], ["stand"]),
    "road": (["runs", "winds", "leads away"], ["run"]),
    "traveller": (["moves along", "rests"], ["move along"]),
}

BANDS = [
    (2.5, ["Close by", "Around you", "Nearby"]),
    (6.0, ["A little further", "Beyond that", "A short walk away"]),
    (99.0, ["In the distance", "Far off", "On the horizon"]),
]
EMPTY = ["Nothing else stands out.", "You can make out nothing further from here.", "Beyond that, nothing catches your eye."]
ORDER = list(DIRS)


@dataclass
class Group:
    kind: str
    subject: str
    dirs: list[str] = field(default_factory=list)
    distance: float = 99.0
    salience: float = 0.0
    detailed: bool = False
    facts: list[Fact] = field(default_factory=list)
    name: str = ""  # what the land is told as (the plant that covers it), when that is not its biome


def join_dirs(dirs: list[str]) -> str:
    dirs = sorted(set(dirs), key=ORDER.index)
    if len(dirs) >= 5:
        return "all around"
    names = [f"the {marks.direction(d)}" for d in dirs]
    if len(names) == 1:
        return f"to {names[0]}"
    return "to " + ", ".join(names[:-1]) + " and " + names[-1]


def _noun(g: Group, here: str, world: World, r: random.Random, codex=None, here_name: str = "") -> tuple[str, bool]:
    """The noun phrase and whether it is singular ("more ..." only for the very land you stand in)."""
    same = g.kind == "land" and g.subject == here and g.name == here_name
    if codex is not None:
        alien = codex.far(g.kind, g.subject, g.facts[0].pos, same, r)
        if alien:
            return alien
    if same:
        return SAME_AS_HERE.get(here, "more of the same"), True
    key = (g.kind, "*" if g.kind == "river" else g.subject)
    choice = r.choice(NOUNS.get(key, [g.subject]))
    pos = g.facts[0].pos
    if pos is not None and getattr(world, "site", None) is not None:  # M20: the road and the town as their age made them
        from . import eras

        if g.kind == "road":
            choice = eras.road_noun(world, pos, r) or choice
        elif g.kind == "landmark" and pos in world.landmarks and eras.town_word(world.landmarks[pos], world) == "city":
            choice = r.choice(["the towers of a city+", "a city of glass and lights", "the sprawl of a city+"])
    if g.kind == "river":  # you know a river's name the moment you see it
        word = marks.tag("river", g.subject, choice.rstrip("+"))
    elif g.kind == "landmark" and pos is not None:
        word = marks.tag("place", f"{pos[0]},{pos[1]}", choice.rstrip("+"))
    else:
        word = marks.tag("land", g.subject, choice.rstrip("+"))
    return word, not choice.endswith("+")


def _creature_clause(g: Group) -> str:
    f = g.facts[0]
    known = f.data.get("known")
    noun = f.data["look"] if (g.detailed or known) else f.data["vague"]
    if f.data.get("named"):
        noun = f"a {f.data['name']}"  # you know what it is: its look is in the encyclopedia
    elif known:
        noun = f"{noun} (a {f.data['name']})"
    doing = f.data["doing"] if (g.detailed or known) else "moves"
    verb = f"is {doing}" if doing != "moves" else "moves"
    return f"{noun} {verb} {join_dirs(g.dirs)}"


def _traveller_clause(g: Group) -> str:
    f = g.facts[0]
    noun = f.data["look"] if (g.detailed or f.distance <= 5) else f.data["vague"]
    verb = "are" if noun.startswith(("figures", "pilgrims")) else "is"
    return f"{noun} {verb} {f.data['doing']} {join_dirs(g.dirs)}"


def _clause(g: Group, here: str, world: World, r: random.Random, codex=None, here_name: str = "") -> str:
    if g.kind == "creature":
        return _creature_clause(g)
    if g.kind == "traveller":
        return _traveller_clause(g)
    noun, singular = _noun(g, here, world, r, codex, here_name)
    lm = world.landmarks.get(g.facts[0].pos) if g.kind == "landmark" and g.facts[0].pos else None
    if lm is not None and lm.peoples:
        noun, singular = settlement_noun(lm, world, g.detailed), True
    verbs = VERBS[g.kind][0 if singular else 1]
    clause = f"{noun} {r.choice(verbs)} {join_dirs(g.dirs)}"
    if g.detailed:
        if g.kind == "landmark" and g.subject == "signpost":
            for f in g.facts:
                lm = world.landmarks.get(f.pos) if f.pos else None
                if lm and lm.points_to:
                    clause += f", its arm pointing {world.bearing(lm.pos, lm.points_to)}"
                    break
        elif g.kind == "relief" and g.subject != "hills":
            clause += ", streaked with snow" if g.subject == "peak" else (", their" if not singular else ", its") + " ridges sharp against the sky"
        elif g.kind == "river":
            clause += ", bright between its banks"
    return clause


def settlement_noun(lm, world: World, detailed: bool) -> str:
    """A village or town seen from afar: whose it is, and (seen well) how they build."""
    c = world.cultures[lm.peoples[0]]
    noun = f"a {lm.kind} of the {c.name}"
    if detailed:
        noun += f" with its {c.homes}"
    return noun


def settlement_here(lm, world: World, r: random.Random) -> str:
    """Standing in a village or town: who built it, who lives there, what they look like."""
    main = world.cultures[lm.peoples[0]]
    founders = world.cultures[lm.culture] if lm.culture is not None else main
    busy = "busy streets" if lm.kind == "town" else "lanes"
    from .eras import town_scene

    aged = town_scene(lm, world, r)  # M20: as their age built it
    text = aged or f"You stand in the {busy} of {lm.name}, among {main.homes}."
    from .fluids import town_line

    if (afloat := town_line(world, lm.pos)):  # M29: a town on the liquid, or under it
        text = afloat + " " + text
    if founders.index != main.index:
        text += f" The {founders.name} built it; the {main.name} rule it now."
    text += f" Most faces here are {main.name}: {main.look()}."
    from .tech import street

    if getattr(main, "pid", -1) >= 0 and not aged and (said := street(main, r)):  # M18: their streets show their age
        text += " " + said
    others = [world.cultures[p] for p in lm.peoples[1:] if p != main.index]
    if others:
        names = " and ".join(o.name for o in others)
        text += r.choice([f" {names} live here too, in a quarter of their own.", f" You also see {names} among the crowd."])
    return text


def group_facts(facts: list[Fact], name_of=None) -> list[Group]:
    """Facts told together: the same thing in several directions. `name_of(fact)` says what a fact is called when
    that is more than its kind and subject (land told by the plant that covers it): only facts told by the same name
    share a clause, so "woogaa reeds to the north and the west" is true of both."""
    groups: dict[tuple[str, str, str], Group] = {}
    for f in facts:
        if not f.direction:
            continue
        name = name_of(f) if name_of is not None else ""
        key = (f.kind, f.subject if f.kind not in ("landmark", "creature", "traveller") else f"{f.subject}:{f.id}", name)
        if f.kind == "river":
            key = ("river", f.subject, "")
        g = groups.setdefault(key, Group(f.kind, f.subject, name=name))
        g.dirs.append(f.direction)
        g.distance = min(g.distance, f.distance)
        g.salience = max(g.salience, f.salience)
        g.detailed = g.detailed or f.detailed
        g.facts.append(f)
    return list(groups.values())


def _sentence(opener: str, clauses: list[str]) -> str:
    if len(clauses) == 1:
        body = clauses[0]
    else:
        body = ", ".join(clauses[:-1]) + ", and " + clauses[-1]
    return f"{opener}, {body}."


def describe(
    facts: list[Fact], world: World, r: random.Random, extra: list[str] | None = None, period: str = "day",
    codex=None, pos: tuple[int, int] | None = None, settlement=None, mood: str = "",
) -> str:
    here_biome = next((f.subject for f in facts if f.kind == "here"), "")
    sentences: list[str] = []
    for f in facts:
        if f.kind == "here" and f.subject in ("ocean", "lake"):  # M29: out on the liquid (fluids.py)
            from .fluids import here_line

            if pos is not None and tuple(pos) in getattr(world, "afloat", {}):
                continue  # a town on it says so itself
            sentences.append(here_line(world, f.subject, r, period == "night"))
            continue
        if f.kind == "here":
            alien = codex.here(pos, r, period == "night") if codex is not None and pos is not None else []
            if alien:
                sentences += alien
                continue
            if period == "night":
                sentences.append(NIGHT_HERE[f.subject])
                continue
            sentences.append(r.choice(HERE[f.subject]))
            if f.detailed:
                sentences.append(HERE_DETAIL[f.subject])
    sentences += extra or []
    for f in facts:
        if f.kind == "river_here":
            n = f.subject or "a river"
            sentences.append(r.choice([f"The {n} runs past your feet." if f.subject else "A river runs past your feet.",
                                       f"You stand on the bank of the {n}." if f.subject else "You stand on the bank of a river.",
                                       f"The {n} murmurs beside you." if f.subject else "A river murmurs beside you."]))
        elif f.kind == "landmark_here":
            lm = world.landmarks.get(f.pos) if f.pos else None
            if settlement is not None and lm is not None:
                sentences.append(settlement(lm, r))
            else:
                sentences.append(settlement_here(lm, world, r) if lm is not None and lm.peoples else landmark_here(f.subject, f.pos))
        elif f.kind == "road_here":
            sentences.append(r.choice(["You stand on a road of packed earth.", "A road runs under your feet.", "You are on a worn road."]))
    if mood:  # M18: a line in the mood of the site (moods.py)
        sentences.append(mood)

    name_of = (lambda f: codex.land_name(f.pos) if f.kind == "land" and f.pos else "") if codex is not None else None
    here_name = codex.land_name(pos) if codex is not None and pos is not None else ""
    groups = group_facts(facts, name_of)
    if not groups:
        sentences.append(r.choice(EMPTY))
        return " ".join(sentences)
    lower = 0.0
    for limit, openers in BANDS:
        band = [g for g in groups if lower < g.distance <= limit]
        lower = limit
        if not band:
            continue
        band.sort(key=lambda g: -g.salience)
        clauses = [_clause(g, here_biome, world, r, codex, here_name) for g in band]
        opener = r.choice(openers)
        # at most three clauses a sentence, so it stays readable
        for i in range(0, len(clauses), 3):
            sentences.append(_sentence(opener if i == 0 else "Also", clauses[i : i + 3]))
    return " ".join(marks.cap(s) for s in sentences)
