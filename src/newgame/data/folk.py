"""The folk: how good land is to live on, and the trades people follow."""

# How much a kind of land feeds the people who farm and herd round it.
FERTILE = {
    "grassland": 3.0, "savanna": 2.4, "forest": 2.0, "steppe": 2.0, "shore": 1.6, "scrub": 1.0, "rainforest": 1.4,
    "boreal": 1.0, "marsh": 0.6, "tundra": 0.4, "alpine": 0.5, "desert": 0.1, "rock": 0.0, "ice": 0.0,
}
# Where a town cannot stand.
NO_TOWN = ("sea", "lake", "rock", "ice", "marsh", "desert")

# trade: (share of the working folk, what it needs round the town)
TRADES = {
    "farmer": (0.45, "fields"),
    "herder": (0.12, "grazing"),
    "hunter": (0.07, "game"),
    "gatherer": (0.08, ""),
    "fisher": (0.08, "water"),
    "crafter": (0.10, ""),
    "trader": (0.04, "road"),
    "healer": (0.03, ""),
}
GROWN = 15          # the age a child takes up a trade
OLD = 62            # the age folk leave hard work to the young
