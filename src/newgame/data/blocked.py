"""Words a generated name must never be or contain (English and Italian), after a race came out as "Pedo"."""

WORDS = frozenset({
    "pedo", "pede", "ass", "anus", "anal", "tit", "tits", "fag", "gay", "dick", "cock", "cum", "poo", "pee", "piss", "fart",
    "nazi", "kkk", "rape", "slut", "whore", "porn", "sex", "sexy", "negro", "nig", "coon", "spic", "kike", "gook", "homo",
    "culo", "cul", "cazo", "figa", "fica", "pene", "tette", "troia", "zoccola", "merda", "frocio", "negra", "nego", "puta",
    "putt", "piscio", "scemo", "stronzo", "coglio", "pisello", "sega", "mona", "pirla", "kaka", "caca", "cacca", "shit", "fuk",
    "butt", "bum", "poop", "dildo", "anale", "pipi", "popo",
})
ROOTS = ("pedo", "nigg", "nazi", "fuck", "shit", "cunt", "rape", "whor", "slut", "porn", "dick", "cock", "fag",
         "cazz", "figa", "fica", "merd", "putt", "troi", "frocio", "stronz", "coglio", "pompin", "kkk", "sex", "piss",
         "tett", "culo", "fottu", "fott", "cum", "anal", "puta", "dild")

# Plain English words a made name must not be: "their" is no name for a beast.
ENGLISH = frozenset(["their", "there", "then", "than", "them", "this", "that", "thin", "thing", "what", "when", "whom", "whose", "which", "with", "were", "wear", "wore", "word", "work", "worm", "rain", "main", "pain", "gain", "vain", "lain", "hour", "four", "your", "sour", "tour", "pour", "noun", "loud", "cloud", "mouth", "south", "north", "thou", "shou", "chin", "chip", "ship", "shop", "shot", "shut", "than", "then", "they", "thee", "thaw", "thew", "both", "bath", "math", "moth", "moon", "noon", "soon", "boon", "book", "look", "took", "cook", "hook", "cool", "pool", "fool", "tool", "tooth", "booth", "heat", "beat", "seat", "meat", "neat", "feat", "team", "seam", "beam", "ream", "mean", "bean", "lean", "dean", "wean", "bone", "cone", "done", "gone", "lone", "none", "tone", "zone", "home", "dome", "come", "some", "mile", "file", "pile", "tile", "vile", "kite", "bite", "mite", "site", "rite", "wine", "mine", "fine", "line", "nine", "pine", "dine", "vine", "tine", "time", "lime", "dime", "road", "toad", "load", "goad", "boat", "coat", "goat", "moat", "oath", "both", "loaf", "foam", "roam", "wait", "bait", "gait", "main", "hail", "mail", "nail", "pail", "rail", "sail", "tail", "fail", "jail", "bail", "bear", "dear", "fear", "gear", "hear", "near", "pear", "rear", "sear", "tear", "year", "beer", "deer", "leer", "peer", "seer", "veer", "fire", "hire", "mire", "sire", "tire", "wire", "lord", "ford", "cord", "word", "hold", "bold", "cold", "fold", "gold", "mold", "sold", "told", "fish", "dish", "wish", "kith", "pith", "with", "myth", "moth", "lath", "path", "bath", "oath", "rose", "nose", "hose", "pose", "lose", "dose", "rise", "wise", "vise", "data", "deal", "heal", "real", "seal", "zeal", "veal", "mouse", "house", "louse", "rouse", "douse", "noise", "poise", "raise", "praise"])
