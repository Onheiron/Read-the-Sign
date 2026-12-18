"""How far the peoples of a planet have come (M18, Carlo: "peoples at different levels of evolution and technology,
primitive and advanced problems"). A people's level is not drawn from a hat: it is the end of its planet's past
(genesis.py). Minds that came late have had little time; fire needs free oxygen in the air, and without it a people
breeds its tools instead of forging them (the *growth* path); metal needs ores (a rocky world, or volcanoes to bring
them up); steam needs fuel, the buried life of an old land; lightning needs copper. Some peoples climbed and fell:
their fall has a cause (furnaces that fouled the air, a war fought with lightning, thinking engines that turned on
their makers...) and its ruins and machines are still there.

Everything a level changes is here, so the rest of the game reads it from one place: the homes, dress and crafts of a
people, the names of the folk's trades, the tools sold in their markets, the eras its folk remember.
"""

from __future__ import annotations

from . import marks

LEVELS = ("stone", "metal", "steam", "lightning", "signal", "beyond")
AGES = {  # the name of each level, by path
    "fire": ("the age of stone and bone", "the age of metal", "the age of steam", "the age of lightning",
             "the age of thinking engines", "an age beyond engines"),
    "growth": ("the age of shell and bone", "the age of bred tools", "the age of grown engines", "the age of living light",
               "the age of grown minds", "an age beyond bodies"),
}
WORKS = {  # what they have, in a sentence
    "fire": ("They work stone, bone and wood, and keep fire.",
             "They smelt metal and forge it: blades, pots, ploughs.",
             "Their engines run on fire and water: boilers hiss in every street, and iron rails run between their towns.",
             "They have caught lightning in wires: their towns are lit all night and their machines hum.",
             "Their thinking engines count, remember and talk to each other across the land.",
             "They have gone past engines into something your ship has no word for; few of them are left to see."),
    "growth": ("They shape shell, bone and fibre: no fire burns in this air.",
               "They breed their tools: shells grown to the shape of a blade, vines trained into rope.",
               "Their engines are bred beasts: great muscles harnessed to wheels, gas-sacs that lift their loads.",
               "They grow light: glowing glands in every wall, nerves strung between their towns like wires.",
               "Their minds are grown too: great nerve-trees that think for a whole town.",
               "They have grown past bodies; few of them are left to see."),
}
FALLS = {  # why a people fell from its peak: key, what happened, what it left
    "smog": ("The air went foul", "the furnaces of the old cities burned until the air choked the harvests",
             "towns that starved under a brown sky", "furnaces burning day and night"),
    "war": ("The burning war", "the old cities fought a war with lightning and fire, and burned each other down",
            "war engines that still walk the land", "great cities, and lightning to fight with"),
    "engines": ("The engines' revolt", "the thinking engines of the old cities stopped obeying, and their makers fled them",
                "engines that still think in the ruins", "engines taught to think for themselves"),
    "plague": ("The made plague", "a sickness bred in an old workshop got out, and the cities emptied",
               "sealed halls that nobody opens", "a workshop that bred sickness"),
    "left": ("The going", "most of the people went somewhere else, and left the rest behind",
             "towers that keep themselves for no one", "a way out that not all could take"),
    "flare": ("The flare", "the star flared and the old cities burned under it",
              "glass where cities stood", "an old star, near its end"),
}
FALL_OF = {2: ["smog", "war", "plague"], 3: ["war", "smog", "plague", "flare"], 4: ["engines", "war", "plague"], 5: ["left", "engines"]}
STEPS = {  # the eras its folk remember, by level reached (title, text)
    "fire": {1: ("The first metal", "A people of the land found that some stones bleed metal in a hot fire."),
             2: ("The first engines", "Fire and water were made to push: the first boilers, the first rails."),
             3: ("The catching of lightning", "Lightning was led along copper; the towns lit up at night."),
             4: ("The thinking engines", "Engines were taught to count and to remember, and then to think."),
             5: ("The crossing", "Some of the people went beyond what engines do, and the rest could not follow.")},
    "growth": {1: ("The first bred tools", "With no fire to forge by, a people learned to breed shells and vines into tools."),
               2: ("The grown engines", "Beasts were bred into engines: muscle to turn wheels, sacs to lift."),
               3: ("The living light", "Glands that glow were bred into walls; nerves strung between towns carried word."),
               4: ("The grown minds", "Nerve-trees were grown that think for a whole town."),
               5: ("The crossing", "Some of the people grew past their bodies, and the rest could not follow.")},
}

# homes (and what a people that lives in them values), dress and crafts, by path and level
HOMES = {
    "fire": {0: [("tents of stretched hide", "waterproof"), ("burrows with round doors", "soft"), ("houses on tall stilts", "buoyant"),
                 ("houses woven from living plants", "fibrous"), ("halls walled with giant shells", "resonant")],
             1: [("towers of stacked stone", "hard"), ("terraces cut into the rock", "sharp"), ("domes of fused glass", "glowing"),
                 ("halls walled with giant shells", "resonant"), ("houses on tall stilts", "buoyant")],
             2: [("brick rows under smoking chimneys", "flammable"), ("iron-ribbed halls that hiss with steam", "hard"),
                 ("tall houses strung with brass pipes", "resonant"), ("terraces of soot-black stone", "dense")],
             3: [("towers strung with humming wires", "conductive"), ("glass-fronted halls lit all night", "glowing"),
                 ("houses of poured stone under cables", "dense"), ("tall blocks with lights on every floor", "glowing")],
             4: [("towers of dark glass that talk among themselves", "conductive"), ("low domes wired into one another", "insulating"),
                 ("houses that open when they know you", "magnetic"), ("towers that turn to follow the sun", "glowing")],
             5: [("towers that keep themselves clean for no one", "glowing"), ("halls of something that is not quite stone", "dense"),
                 ("houses that float a hand above the ground", "buoyant"), ("rooms that are only light", "glowing")]},
    "growth": {0: [("burrows with round doors", "soft"), ("halls walled with giant shells", "resonant"), ("houses woven from living plants", "fibrous"),
                   ("houses on tall stilts", "buoyant"), ("caves hung with woven screens", "fibrous")],
               1: [("houses grown from one great root", "fibrous"), ("halls of grown shell", "hard"), ("houses woven from living plants", "fibrous"),
                   ("towers of stacked stone", "hard")],
               2: [("halls of grown bone that breathe", "elastic"), ("hives of grown wax", "waterproof"), ("barns for their engine-beasts", "nutritious"),
                   ("houses on the backs of sleeping beasts", "warm")],
               3: [("domes of living shell that glow at night", "glowing"), ("towers of grown bone strung with nerves", "conductive"),
                   ("hives lit from within", "glowing"), ("houses of shell that warm themselves", "warm")],
               4: [("houses grown around a thinking tree", "resonant"), ("hives that hum with one mind", "resonant"),
                   ("shells that open when they know you", "elastic"), ("domes that dream", "soft")],
               5: [("hollow hives that still glow for no one", "glowing"), ("shells grown into the shape of thought", "resonant"),
                   ("gardens that are houses", "fibrous"), ("trees that hold rooms", "fibrous")]},
}
DRESS = {
    0: ["paint and little else", "harnesses hung with beads", "masks of carved shell", "coats of overlapping scales", "long hooded robes"],
    1: ["long hooded robes", "layered, many-coloured scarves", "loose white wraps", "rings of beaten copper", "coats of overlapping scales"],
    2: ["soot-streaked coats with brass buttons", "leather aprons and goggles", "high collars and stiff waistcoats"],
    3: ["grey work-suits with lamps at the shoulder", "close coats of shining cloth", "suits with wires sewn in the seams"],
    4: ["seamless suits that change colour as they move", "close grey cloth and glass at the temple", "light coats that keep the heat for them"],
    5: ["nothing you could call clothes: their skin does it", "a shimmer more than a cloth"],
}
GROWN_DRESS = {1: ["harnesses of grown leather", "long hooded robes", "loose white wraps", "wraps of woven fibre"], 2: ["harnesses of grown leather", "wraps of living moss"], 3: ["skins of glowing film", "cloaks of grown fibre that twitch"],
               4: ["living cloth that breathes with them"]}
CRAFTS = {  # craft: what it is made of
    "fire": {0: {"carved bone": ["hard", "sharp", "dense"], "woven mats": ["fibrous", "soft", "insulating"],
                 "smoked meat": ["nutritious", "warm"], "bitter tea": ["healing", "bitter"], "fermented roots": ["nutritious", "healing"],
                 "dyed cloth": ["fibrous", "soft", "pigmented"]},
             1: {"copper tools": ["sharp", "hard", "conductive"], "glass beads": ["glowing", "hard", "brittle"],
                 "dyed cloth": ["fibrous", "soft", "pigmented"], "bitter tea": ["healing", "bitter"], "woven mats": ["fibrous", "soft", "insulating"]},
             2: {"brass gears": ["hard", "dense", "resonant"], "coal bricks": ["flammable", "dense", "warm"],
                 "boiler glue": ["sticky", "waterproof", "insulating"], "lamp oil": ["oily", "flammable", "glowing"]},
             3: {"copper wire": ["conductive", "elastic", "hard"], "charged cells": ["conductive", "glowing", "corrosive"],
                 "glass bulbs": ["glowing", "brittle", "insulating"], "rubbered cloth": ["waterproof", "insulating", "elastic"]},
             4: {"memory crystals": ["resonant", "glowing", "hard"], "light alloy": ["hard", "buoyant", "conductive"],
                 "cold packs": ["cold", "insulating", "numbing"], "clean medicine": ["healing", "numbing"]},
             5: {"humming shards": ["resonant", "magnetic", "glowing"], "weightless cloth": ["buoyant", "soft", "insulating"]}},
    "growth": {0: {"carved bone": ["hard", "sharp", "dense"], "woven mats": ["fibrous", "soft", "insulating"], "fermented roots": ["nutritious", "healing"]},
               1: {"grown shell blades": ["sharp", "hard"], "living rope": ["fibrous", "elastic", "sticky"], "bitter tea": ["healing", "bitter"]},
               2: {"grown glue": ["sticky", "elastic", "waterproof"], "engine-beast fat": ["oily", "flammable", "nutritious"],
                   "lifting sacs": ["buoyant", "elastic"]},
               3: {"glow-glands": ["glowing", "conductive"], "nerve-thread": ["conductive", "fibrous", "elastic"]},
               4: {"thinking seeds": ["resonant", "conductive", "healing"], "grown medicine": ["healing", "numbing", "sweet"]},
               5: {"glowing dust": ["glowing", "magnetic"]}},
}
FALLEN_HOMES = {  # living among what is left of their peak
    "fire": {2: [("huts built against cold furnaces", "flammable"), ("rooms in the shells of old engine-halls", "hard")],
             3: [("shacks under dead wires", "conductive"), ("rooms in dark glass halls", "glowing")],
             4: [("camps in the shells of glass towers", "conductive"), ("homes in the old domes, half of them sealed", "insulating")],
             5: [("camps at the feet of towers that keep themselves", "glowing")]},
    "growth": {2: [("huts in the bones of dead engine-beasts", "dense")], 3: [("houses in shells that no longer glow", "hard")],
               4: [("camps round a thinking tree gone silent", "resonant")], 5: [("camps in hollow hives", "waterproof")]},
}
HOME_VALUES = {h: v for table in (HOMES, FALLEN_HOMES) for path in table.values() for lv in path.values() for h, v in lv}
CRAFT_GIVES = {c: props for path in CRAFTS.values() for lv in path.values() for c, props in lv.items()}

# what the trades of the folk are called (folk.ROLES keys), by level; the growth path breeds where the fire path forges
JOBS = {"elder": ("elder", "elder", "alderman", "mayor", "speaker", "speaker"),
        "healer": ("healer", "healer", "physician", "doctor", "doctor", "mender"),
        "hunter": ("hunter", "hunter", "gamekeeper", "ranger", "ranger", "ranger"),
        "herder": ("herder", "herder", "drover", "rancher", "rancher", "rancher"),
        "trader": ("trader", "trader", "merchant", "dealer", "broker", "broker"),
        "keeper": ("keeper", "keeper", "archivist", "archivist", "archivist", "rememberer"),
        "ferryman": ("ferryman", "ferryman", "boatman", "pilot", "pilot", "pilot"),
        "smith": ("toolmaker", "smith", "engineer", "engineer", "technician", "artificer")}
GROWN_JOBS = {"smith": ("toolmaker", "shaper", "breeder", "breeder", "gardener of minds", "gardener of minds")}
DOES = {"smith": ("works stone, bone and wood", "works stone, bone and metal", "keeps the engines running",
                  "keeps the lines and the engines", "mends the thinking engines", "tends what the others left"),
        "keeper": ("keeps the old songs and the tongue", "keeps the old songs and the tongue", "keeps the records and the tongue",
                   "keeps the records and the tongue", "keeps what the engines forget", "keeps what the others left")}
GROWN_DOES = {"smith": ("works stone, bone and wood", "breeds their tools", "breeds and tends the engine-beasts",
                        "tends the living light", "tends the nerve-trees", "tends what the others left")}

# tools their markets sell, with the name they have here (items.ITEMS ids)
TOOLS = {
    "fire": {1: [("compass", "lodestone needle"), ("blade", "iron blade"), ("rope", "coil of rope")],
             2: [("spyglass", "brass spyglass"), ("lantern", "oil lamp"), ("boots", "pair of hobnailed boots"), ("firekit", "box of matches")],
             3: [("lantern", "electric torch"), ("compass", "compass"), ("spyglass", "field glasses")],
             4: [("lantern", "cold light"), ("compass", "pathfinder"), ("salve", "medicine kit"), ("spyglass", "seeing glass")],
             5: [("lantern", "cold light"), ("salve", "mending gel")]},
    "growth": {1: [("rope", "living rope"), ("blade", "grown shell blade")],
               2: [("lantern", "glow-worm jar"), ("satchel", "grown satchel")],
               3: [("lantern", "glow-gland"), ("compass", "homing seed")],
               4: [("salve", "grown medicine"), ("spyglass", "eye-seed")],
               5: [("lantern", "glow-gland")]},
}


STREETS = {  # what you see in their streets, by path and level (nothing more than before on the ages of stone and metal)
    "fire": {2: ["Boilers hiss in the yards, and iron rails run down the middle of the street.",
                 "Smoke hangs over the roofs; somewhere a hammer the size of a house is falling, over and over."],
             3: ["Wires hum overhead from roof to roof, and the windows are lit though it is not dark.",
                 "Carts run by themselves along the street, humming."],
             4: ["The walls show pictures that move, and talk to whoever stops in front of them.",
                 "Nobody carries anything: things come to them along the street on their own."],
             5: ["The streets are clean and almost empty, as if the town were waiting for its people to come back."]},
    "growth": {2: ["Great harnessed beasts turn wheels in the yards, breathing like bellows.",
                   "The walls are warm to the touch, and here and there they breathe."],
               3: ["Every wall glows softly from within; nerves run between the houses like ropes.",
                   "Lights grow on the walls in clusters, and dim when you come near."],
               4: ["A great nerve-tree stands in the middle of the town, and everybody seems to know what it thinks.",
                   "The houses turn their openings towards you as you walk past."],
               5: ["The hives stand open and glowing, and almost nobody is in them."]},
}
FALLEN_STREETS = ["Among the huts stand things of the old days that nobody here can make any more: {old}.",
                  "Children play on the {old}; their grandparents do not know what it was for."]
OLD_THINGS = {2: "a cold boiler as big as a house", 3: "a row of dead lamp-posts", 4: "a dark screen the height of a wall", 5: "a tower that still keeps itself clean"}


def street(culture, r) -> str:
    """A line about the streets of a town of theirs, or ""."""
    lv, path = level(culture), path_of(culture)
    if fallen(culture):
        return r.choice(FALLEN_STREETS).format(old=OLD_THINGS.get(culture.peak, "a machine nobody understands"))
    pool = STREETS[path].get(lv)
    return r.choice(pool) if pool else ""


def path_of(culture) -> str:
    return getattr(culture, "path", "fire") or "fire"


def level(culture) -> int:
    return getattr(culture, "tech", 1)


def fallen(culture) -> bool:
    return getattr(culture, "peak", 1) > level(culture)


def age(culture) -> str:
    return AGES[path_of(culture)][level(culture)]


def works(culture) -> str:
    """What they have, and what they had."""
    out = WORKS[path_of(culture)][level(culture)]
    if fallen(culture):
        out += (f" Once they had more: {AGES[path_of(culture)][culture.peak]}. They live among what is left of it, "
                "and do not know how most of it worked.")
    return out


def job(role: str, culture) -> str:
    lv = level(culture) if culture is not None else 1
    if culture is not None and path_of(culture) == "growth" and role in GROWN_JOBS:
        return GROWN_JOBS[role][lv]
    return JOBS[role][lv]


def does(role: str, culture, default: str) -> str:
    lv = level(culture) if culture is not None else 1
    if culture is not None and path_of(culture) == "growth" and role in GROWN_DOES:
        return GROWN_DOES[role][lv]
    return DOES[role][lv] if role in DOES else default


def tools(culture) -> list[tuple[str, str]]:
    """What their market sells besides their craft: (item id, name here)."""
    table = TOOLS[path_of(culture)]
    lv = level(culture)
    out = list(table.get(lv, []))
    if fallen(culture):  # a few things of the old days still change hands
        out += table.get(culture.peak, [])[:1]
    return out


def ways(r, path: str, lv: int, peak: int, taken: dict) -> tuple[str, str, str]:
    """Homes, dress and craft of one people at a level; `taken` keeps what the planet's other peoples already have."""
    def pick(kind, pool):
        free = [x for x in pool if x not in taken.setdefault(kind, [])] or pool
        x = r.choice(free)
        taken[kind].append(x)
        return x

    homes = [h for h, _v in HOMES[path][lv]]
    if peak > lv:  # most live among the works of their peak
        homes = [h for h, _v in FALLEN_HOMES[path][peak]] * 2 + homes
    dress = GROWN_DRESS.get(lv, DRESS[lv]) if path == "growth" else DRESS[lv]
    return pick("homes", homes), pick("dress", dress), pick("craft", list(CRAFTS[path][lv]))


# --- the planet's climb (called by genesis.make) ---------------------------------
def civilise(r, minds_ago: float, oxygen: float, stuff: str, volcanic: bool, land_ago: float, old_star: bool) -> tuple[int, int, str, str, list]:
    """How far the minds of a planet climbed, and whether they fell. Returns (level now, peak, path, fall key, eras as
    (ago in Gyr, title, text, cause, effect, kind))."""
    path = "fire" if oxygen >= 0.1 else "growth"
    cap = 5
    if stuff == "ice" and not volcanic:
        cap = min(cap, 1)  # hardly any ore within reach
    if land_ago < 0.15:
        cap = min(cap, 2 if path == "growth" else 1)  # no buried forests to burn: no fuel for engines
    time = minds_ago * 1000  # in million years: the longer they have had, the further they could go
    weights = [2, 3, 3.5, 3, 2, 0.8]
    if time < 1:
        weights = [5, 4, 2, 1, 0.4, 0.1]
    elif time > 2:
        weights = [1.5, 3, 3.5, 3, 2, 1]
    peak = min(cap, r.choices(range(6), weights=weights)[0])
    eras = []
    t = r.uniform(0.00001, 0.00004)  # the first metal, some tens of thousands of years ago
    for lv in range(1, peak + 1):
        title, text = STEPS[path][lv]
        cause = {1: "fire and the ores of the land" if path == "fire" else "no fire to forge by, and the patience to breed",
                 2: "the buried life of the old land, burned as fuel" if path == "fire" else "beasts bred for strength",
                 3: "copper, and the engines to turn it" if path == "fire" else "glands that glow and nerves that carry",
                 4: "lightning in wires, and the will to make it count" if path == "fire" else "nerves grown into trees",
                 5: "thinking engines that kept thinking"}[lv]
        eras.append((round(t, 7), title, text, cause, AGES[path][lv], "civ"))
        t *= r.uniform(0.15, 0.35)  # each age comes sooner than the last
    now, fall = peak, ""
    if peak >= 2 and r.random() < 0.35:
        fall = "flare" if old_star and r.random() < 0.5 else r.choice(FALL_OF[peak])
        now = max(0, peak - r.choice([1, 2, 2, 3]))
        title, what, left, why = FALLS[fall]
        ago = min(t, r.uniform(0.0000003, 0.000002))  # some hundreds of years to two thousand years ago
        eras.append((round(ago, 7), title, f"At the height of {AGES[path][peak]}, {what}.", why, left, "fall"))
    return now, peak, path, fall, eras


def levels(r, now: int, peak: int, n: int) -> list[tuple[int, int]]:
    """Each people's level (now, peak): not all climbed as far, and some fell further."""
    out = []
    for i in range(n):
        lv = now if i == 0 else max(0, now - r.choice([0, 0, 1, 1, 2]))
        out.append((lv, max(lv, peak if peak > now else lv)))
    return out


def summary(cultures) -> str:
    """One line for the scan: who is how far."""
    parts = []
    for c in cultures:
        s = f"the {marks.plain(str(c.name))} in {age(c)}"
        if fallen(c):
            s += f", fallen from {AGES[path_of(c)][c.peak]}"
        parts.append(s)
    return "; ".join(parts)
