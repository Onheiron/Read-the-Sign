"""What living things are made of: the forms of plants and the bodies of beasts, as data."""

# form: (what they are called, the kinds of land they grow in, how they grow, what they bear)
PLANT_FORMS = {
    "tree": (("trees",), ("forest", "rainforest", "boreal", "savanna"), "canopy", ("pods", "nuts", "cones", "gourds")),
    "shrub": (("bushes", "shrubs"), ("scrub", "grassland", "savanna", "steppe", "forest", "tundra", "alpine", "shore"),
              "shrub", ("berries", "pods", "nuts")),
    "grass": (("grass", "tussocks"), ("grassland", "savanna", "steppe", "alpine", "tundra", "marsh", "shore"), "ground",
              ("seed heads",)),
    "reed": (("reeds", "rushes"), ("marsh", "shore", "lake"), "water", ("seed heads", "bulbs")),
    "vine": (("vines", "creepers"), ("rainforest", "forest"), "canopy", ("berries", "gourds", "pods")),
    "moss": (("moss", "mat"), ("tundra", "boreal", "rock", "alpine", "rainforest", "ice"), "ground", ("spore caps",)),
    "succulent": (("succulents", "spineplants"), ("desert", "scrub", "rock", "steppe"), "ground", ("bulbs", "berries")),
    "herb": (("herbs", "leafplants"), ("grassland", "forest", "alpine", "steppe", "savanna", "marsh"), "ground",
             ("seed heads", "berries", "bulbs")),
}

LEAVES = {
    "tree": ("broad", "needle-thin", "feathery", "waxy", "lacy", "fan-shaped"),
    "shrub": ("small hard", "waxy", "hairy", "thorned", "round"),
    "grass": ("blade", "wiry", "soft"),
    "reed": ("strap", "hollow", "sword-shaped"),
    "vine": ("broad", "heart-shaped", "hairy", "lacy"),
    "moss": ("fine", "crusted", "spongy"),
    "succulent": ("fleshy", "spined", "swollen"),
    "herb": ("soft", "frilled", "hairy", "fleshy", "lacy"),
}

# What colour leaves take under each star: they use the light the star gives most of.
LEAF_COLOUR = {
    "red": ("black", "deep purple", "dark red"),
    "orange": ("purple", "dark red", "bronze"),
    "yellow": ("green", "dark green", "yellow-green"),
    "white": ("gold", "yellow-green", "pale green"),
    "blue": ("silver", "blue-green", "pale grey"),
}

BLOOMS = ("small pale flowers", "cup-shaped flowers", "spikes of tiny flowers", "flowers that close by day",
          "heavy hanging flowers", "")

# Beasts -----------------------------------------------------------------------------------------
LEGS = ("four-legged", "six-legged", "two-legged", "many-legged", "long-bodied, legless")
COVER = ("furred", "scaled", "plated", "feathered", "bare-skinned", "shaggy")
FEATURE = ("long-necked", "horned", "crested", "long-tailed", "heavy-jawed", "tusked", "big-eyed", "striped", "spined")
SIZE_WORDS = {"small": "no bigger than a cat", "medium": "the size of a deer", "large": "as big as an ox"}
DIETS = {   # what it eats, where it lives, how many go together by size
    "grazer": (("grassland", "savanna", "steppe", "tundra", "alpine", "marsh", "shore"), {"small": (12, 40), "medium": (6, 20), "large": (3, 10)}),
    "browser": (("forest", "rainforest", "boreal", "scrub", "savanna"), {"small": (6, 18), "medium": (3, 10), "large": (2, 6)}),
    "hunter": (None, {"small": (2, 6), "medium": (1, 4), "large": (1, 2)}),
    "scavenger": (None, {"small": (3, 10), "medium": (2, 6), "large": (1, 3)}),
}
TEMPER = {"grazer": ("shy", "shy", "wary"), "browser": ("shy", "wary"), "hunter": ("bold", "wary"), "scavenger": ("wary", "bold")}
ACTIVE = ("day", "day", "night", "dusk")
# How many of each the land holds, and how many herds of each.
SPECIES = {"grazer": 5, "browser": 3, "hunter": 3, "scavenger": 2}
HERDS = {"small": 6, "medium": 4, "large": 3}
