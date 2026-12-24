"""Quests as data: the strategies that answer each trouble, and what each kind of step asks.

A strategy is a list of symbols done in order; a tuple of symbols in it can be done in any order
(each starts from what came before, and what follows waits on all of them). After Doran and Parberry: ``<learn F>`` and ``<have I>``
are expanded by the story's grammar against what you already know and carry (nothing to do
if you do); the rest are steps you do yourself, written ``verb object role``. Each symbol is a
rule declared with its kind (story/kinds); roles in a strategy (``sick``, ``donor``, ``cure``...)
are cast from the trouble and from the world.
"""

# trouble -> strategies (name: symbols)
STRATEGIES = {
    "hunger": {
        "plenty": ("<learn plenty>", "persuade send donor_elder", "await food"),
        "hunt": ("<learn ground game>", "show game"),
    },
    "fever": {
        "cure": ("<learn cure>", "<have cure>", "give cure sick"),
        "healer": ("<meet healer>", "persuade come healer", "await healer"),
    },
    "beast": {
        "slay": ("<learn ground beast>", "face beast"),
        "lure": (("<learn ground beast>", "<have meat prey>"), "lure beast"),
    },
    "theft": {
        "witness": ("<learn thief>", "accuse thief"),
        "make good": ("<have food loss>", "give food house"),
    },
    "feud": {
        "between": (("<learn side a>", "<learn side b>", "<have want b>"), "give want b", "persuade peace a"),
        "elder": (("<learn side a>", "<learn side b>"), "persuade judge elder"),
    },
    "relic": {
        "dig": ("<learn whereabouts relic>", "<have relic>", "give relic giver"),
        "ask back": ("<learn whereabouts relic>", "persuade return holder_elder", "give relic giver"),
        "take": ("<learn whereabouts relic>", "take relic", "give relic giver"),
    },
    "wrong": {
        "amends": (("<learn telling deed doer>", "<learn telling deed wronged>"), "persuade amends doer_elder"),
        "stone": (("<learn telling deed doer>", "<learn telling deed wronged>"), "carve deed"),
    },
}

# step verb -> the stat it is rolled with and its difficulty (no stat: no roll), and hours it takes
STEPS = {
    "meet": ("", 0, 1.0),
    "ask": ("", 0, 1.0),
    "gather": ("", 0, 2.0),
    "hunt": ("Agility", 11, 3.0),
    "give": ("", 0, 1.0),
    "persuade": ("Presence", 12, 1.0),
    "face": ("Courage", 13, 2.0),
    "lure": ("Calm", 11, 3.0),
    "show": ("", 0, 1.0),
    "accuse": ("", 0, 1.0),
    "await": ("", 0, 0.0),
    "search": ("Perception", 10, 2.0),
    "take": ("Stealth", 14, 2.0),
    "carve": ("Craft", 12, 4.0),
}
# persuading: who, to do what -> stat and difficulty
PERSUADE = {
    "send": ("Presence", 12),
    "come": ("Empathy", 11),
    "peace": ("Presence", 13),
    "judge": ("Presence", 12),
    "return": ("Presence", 14),
    "amends": ("Presence", 13),
}
BEAST_DC = {"small": 10, "medium": 13, "large": 16}
HUNT_DC = {"small": 12, "medium": 11, "large": 13}

# who knows what (a fact's knowers are cast from these trades, nearest first)
KNOWERS = {
    "plenty": ("trader", "elder"),
    "cure": ("healer",),
    "ground": ("hunter", "herder"),
    "whereabouts": ("elder", "old", "crafter", "trader", "healer", "farmer"),
    "telling": ("old", "elder", "healer", "crafter", "farmer", "herder", "trader"),
}
WRONG_YEARS = 120       # a burning or a taking this recent is still a wrong
WRONG_FEEL = -0.6       # a people that feels this ill of another still holds it
AMENDS = 0.5            # how much two peoples' feeling mends when amends are made or a stone of mourning cut
RELIC_WARMTH = 30       # what folk think the better of you for their relic home, their wrong owned
FAVOUR = 0.35       # a knower asks something of you first
GIFT = 3            # bringing someone what they value helps persuade them
GOAL_DAYS = 6.0     # a granary that holds this many days is no longer a hunger
PLENTY_DAYS = 12.0  # a town with this much can spare food
HELPINGS = 3        # what one gathering of a plant gives
HEALTH = 10         # how much harm your body can take
