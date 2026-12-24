"""The peoples: how they look, what they hold sacred, what their hands make, how far they have come.

Plain data, read by gen.peoples and gen.history. A people's looks are seen; its customs are
seen when they happen or told; its craft and its homes follow the land round its first seat
and its age (stone, bronze, iron), which the history climbs as the land allows.
"""

BUILDS = ("tall and long-limbed", "short and broad", "slight and quick", "heavy-set and slow-moving",
          "lean, with long narrow faces", "small and round-faced")
SKINS = ("dark brown skin", "pale skin", "copper-red skin", "grey skin with a faint sheen of scale",
         "skin covered in fine down", "olive skin marked with whorls")
FEATURES = ("large dark eyes that hardly blink", "long ears that turn toward a sound", "a crest of stiff hair over the skull",
            "eyes that catch the light like an animal's", "hair worn in long braids, men and women alike",
            "three fingers and a thumb to each hand", "teeth filed to points", "faces painted white at the brow")
# what they wear, by how warm their land is
DRESS = {"cold": ("furs bound with cord", "thick felted coats"), "mild": ("woven tunics", "long wrapped cloth"),
         "hot": ("light wraps", "little but belts and beads")}

GREETINGS = ("touch brow to brow", "show both open hands", "bow from the waist and say the name of their house",
             "clasp forearms", "press a palm to their own chest, then to yours")
BURIALS = ("burn their dead on pyres", "bury their dead under the floor of the house", "give their dead to the river",
           "lay their dead on high stones for the wind", "bury their dead sitting up, facing the dawn")
# what they hold sacred: a kind of place of their land (or, failing that, the sky)
SACRED = ("spring", "peak", "falls", "lake", "cave", "fork", "mouth")

# crafts: what the land round their first seat lets them make well (need, the word)
CRAFTS = (
    ("river", "pottery"), ("grass", "weaving"), ("wood", "woodcarving"), ("hills", "stonework"),
    ("shore", "boat-building"), ("grazing", "leatherwork"),
)
# the ages they can reach, in order, and what the land must give for each
LEVELS = ("stone", "bronze", "iron")
NEEDS = {"bronze": ("hills",), "iron": ("hills", "wood")}
LEARN_AFTER = {"bronze": 60, "iron": 170}      # years since their first town before they can learn it
HOMES = {
    ("stone", "wood"): "lodges of bark and timber", ("stone", "grass"): "round huts of reed and mud",
    ("stone", "grazing"): "tents of stitched hide", ("stone", ""): "pit-houses roofed with turf",
    ("bronze", "wood"): "long timber halls", ("bronze", ""): "houses of sun-dried brick",
    ("iron", "hills"): "stone houses roofed with slate", ("iron", ""): "houses of fired brick with tiled roofs",
}
# the relics a people makes: what, of what craft or age, how it is called in a gloss
RELICS = (
    ("drum", ("leatherwork", "woodcarving"), "the great drum"),
    ("staff", ("woodcarving",), "the staff of the elders"),
    ("cloak", ("weaving",), "the cloak of the first mothers"),
    ("bowl", ("pottery",), "the bowl of the founding"),
    ("mask", ("woodcarving", "pottery"), "the mask of the dead"),
    ("stone", ("stonework",), "the speaking stone"),
    ("prow", ("boat-building",), "the carved prow"),
    ("bell", ("bronze", "iron"), "the bell"),
    ("crown", ("bronze", "iron"), "the crown of the elders"),
    ("blade", ("iron",), "the blade of the kings"),
)

# the ones who were here before: a people long gone, whose ruins are older than anyone's songs
GONE_RELICS = (("disc", "a disc of black glass that is warm to the touch"), ("ring", "a ring of a metal that never rusts"),
               ("tablet", "a tablet of fused stone covered in marks"), ("lamp", "a lamp with no place for a flame"))
GONE_LOOK = ("stones cut so close no blade goes between them", "walls carved all over in rows of little marks",
             "pillars of a glassy black stone", "low domes of fused earth")

# history: years it covers, a turn of it, and how likely each kind of deed is
YEARS = (220, 360)
TURN = 6
WEIGHTS = {"found": 3.0, "war": 1.6, "peace": 0.6, "abandon": 0.5, "rebuild": 1.2, "migrate": 0.7, "make": 0.8,
           "learn": 0.35}
NEAR = 34           # towns this far apart (tiles) are neighbours who can quarrel or wed
REACH = 30          # a people founds towns no further than this from one of its own
# why a war began, as the history rationalises it from the state of the two peoples
WAR_CAUSES = ("land", "revenge", "hunger", "insult", "relic")
# how the doers and those it was done to tell the same cause
REASONS = {
    "land": ("for the good land by the water, that was always theirs to farm", "to take land that was never theirs"),
    "revenge": ("to pay back the burning of their own town", "out of an old hatred, long after it should have been let go"),
    "hunger": ("because their children were starving and the others would not share", "to rob the granaries of a lean year"),
    "insult": ("because a bride promised to them was given to another", "over a slight that nobody now remembers"),
    "relic": ("to bring home what had been stolen from them", "to rob them of their most sacred thing"),
}

# what is left in a ruin: by the craft of those who lived there (as it was, and after a fire), their age, anyone's
THINGS = {
    "pottery": ("a shard of painted pot", "a pot blackened by fire"),
    "weaving": ("a loom weight of baked clay", "a scrap of charred cloth"),
    "woodcarving": ("a carved post-end, grey with age", "a charred carving of a face"),
    "stonework": ("a carved stone lintel", "a scorched lintel stone"),
    "boat-building": ("the rib of an old boat", "a burned boat-rib"),
    "leatherwork": ("a bone awl", "a bone awl among the ashes"),
}
LEVEL_THINGS = {"bronze": "a green bronze pin", "iron": "a rusted iron blade"}
COMMON_THINGS = ("a quern stone for grinding grain", "a broken bowl", "a child's clay toy")
GONE_THINGS = ("a shard of glassy black stone", "a bead of a metal you do not know",
               "a curved plate of something that is neither stone nor metal")
SEARCH_DC = 10      # searching a ruin (Perception)
