"""Word lists for the narrator. A list gives the grammar a choice."""

NOUN = {
    "sea": ("sea", "open water"),
    "lake": ("lake water", "still water"),
    "shore": ("shore", "strand", "shingle"),
    "marsh": ("marsh", "reed-bed", "fen"),
    "grassland": ("grassland", "open grass", "meadow"),
    "forest": ("woodland", "forest", "open woodland"),
    "rainforest": ("deep forest", "dripping forest", "tangled forest"),
    "savanna": ("tall grass dotted with trees", "savanna", "dry grassland with lone trees"),
    "scrub": ("scrub", "thorny scrub", "low brush"),
    "desert": ("bare sandy waste", "desert", "dry waste"),
    "steppe": ("steppe", "short dry grass", "wide grass"),
    "boreal": ("dark pinewood", "conifer forest", "evergreen forest"),
    "tundra": ("tundra", "moss-grown tundra", "bare tundra"),
    "alpine": ("high meadow", "thin turf", "stony upland grass"),
    "rock": ("bare rock", "scree", "broken stone"),
    "ice": ("ice", "snowfield", "glacier ice"),
    "heights": ("high ground", "uplands", "rising land"),
    "mountains": ("mountains", "high peaks", "a mountain wall"),
}

# Short names for the land, for choices.
SHORT = {
    "sea": "sea", "lake": "lake", "shore": "shore", "marsh": "marsh", "grassland": "grassland", "forest": "woodland",
    "rainforest": "forest", "savanna": "savanna", "scrub": "scrub", "desert": "desert", "steppe": "steppe",
    "boreal": "pinewood", "tundra": "tundra", "alpine": "high meadow", "rock": "rock", "ice": "ice",
}

RELIEF = {
    "flat": ("level", "flat"),
    "rolling": ("gently rolling", "rolling"),
    "hills": ("hilly", "steep, hilly"),
    "mountains": ("mountainous", "steep"),
    "high mountains": ("high and broken", "sheer"),
}

PERIOD = {"day": "the day", "dawn": "dawn", "dusk": "dusk", "night": "the night"}

WORDS: dict[str, object] = {
    "sees": ("you see", "you can make out", "there is"),
    "lies": ("lies", "stretches", "spreads"),
    "far": ("far off", "in the distance", "away"),
}
