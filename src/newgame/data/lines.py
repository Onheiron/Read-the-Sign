"""What the narrator can say, as rules. Most specific wins; the first of each list is the fallback."""

from ..narrate.rules import Rule, concept, rules

concept("landing", "star", "day", "moons", "gravity")
rules(
    "landing",
    ({}, "The lander settles. The hatch opens on a #star# sun's light, on air that smells of nothing you know."),
    ({"star": "red"}, ("The lander settles. Outside, a swollen red sun hangs low and the light is the colour of embers.",
                       "The hatch opens under a red sun; everything it lights looks warm and dim at once.")),
    ({"star": "blue"}, "The lander settles. A small fierce blue sun stands overhead and every shadow is sharp."),
    ({"star": "white"}, "The lander settles under a white sun, too bright to glance at."),
    ({"star": "orange"}, "The lander settles. The light is amber, as if the whole day were late afternoon."),
    ({"star": "yellow"}, "The lander settles under a yellow sun, in light that would pass for home."),
)

concept("here", "noun", "relief", "biome", "river", "by", "period")
rules(
    "here",
    ({}, ("You stand on #noun#, the land #relief# about you.", "Around you is #noun#, #relief# ground.")),
    ({"biome": "forest"}, ("You are among trees: #noun#, the ground #relief# underfoot.",
                           "Trees close round you; the #noun# goes on as far as you can see in it.")),
    ({"biome": "rainforest"}, ("Wet green presses in on every side. The #noun# drips and hums.",)),
    ({"biome": "boreal"}, ("You stand under close-set evergreens; the ground is soft with needles.",)),
    ({"biome": "marsh"}, ("Your boots sink: this is #noun#, water standing between the tussocks.",)),
    ({"biome": "shore"}, ("You are on the #noun#, the water's edge a few steps off.",)),
    ({"biome": "desert"}, ("Sand and stone, #relief#, and nothing growing taller than your ankle.",)),
    ({"biome": "ice"}, ("Ice underfoot, ridged and grey, and wind across it.",)),
    ({"biome": "rock"}, ("You stand on #noun#, the slope #relief# under you.",)),
    ({"relief": ("mountains", "high mountains")}, ("The land here is #relief#: #noun# on steep ground.",)),
    ({"river": "great"}, ("A broad river slides past beside you, too wide to shout across.",)),
    ({"river": "river"}, ("A river runs beside you through the #noun#.",)),
    ({"river": "stream"}, ("A stream runs beside you through the #noun#.",)),
    ({"by": "sea"}, ("The sea is right beside you, beyond the #noun#.",)),
    ({"by": "lake"}, ("A lake lies at your side, past the #noun#.",)),
)

concept("land", "noun", "cls", "where", "band")
rules(
    "land",
    ({}, ("#noun.cap# #lies# #where#.", "#where.cap#, #noun#.")),
    ({"band": "far"}, ("#far.cap#, #where#, #noun#.", "Far off #where# lies #noun#.")),
    ({"cls": "mountains"}, ("Mountains stand #where#, blue with distance.", "#where.cap# the land climbs into mountains.")),
    ({"cls": "heights"}, ("The land rises #where#.", "#where.cap# there is high ground.")),
    ({"cls": "sea"}, ("The sea lies #where#.", "#where.cap#, the flat line of the sea.")),
    ({"cls": "sea", "band": "near"}, ("The sea is close #where#.",)),
    ({"cls": "lake"}, ("Still water lies #where#.",)),
)

concept("river", "size", "course", "close")
rules(
    "river",
    ({}, ("A #size# runs #course#.",)),
    ({"close": "yes"}, ("A #size# passes close by, running #course#.",)),
)

concept("place", "type", "size", "where", "band", "drop")
rules(
    "place",
    ({}, "#where.cap# there is something worth a look."),
    ({"type": "peak"}, ("#where.cap#, a peak stands above the rest.", "A peak rises #where#.")),
    ({"type": "peak", "size": "great"}, ("#where.cap# a great peak stands against the sky, snow on its shoulders.",
                                          "A great peak dominates the sky #where#.")),
    ({"type": "lake"}, ("A lake shines #where#.", "Water glints #where#: a lake.")),
    ({"type": "lake", "size": "great"}, ("A great lake spreads #where#, its far shore lost in haze.",)),
    ({"type": "spring"}, ("Water wells up out of the ground here: a spring, the start of a stream.",)),
    ({"type": "fork"}, ("Two rivers meet #where#.",)),
    ({"type": "mouth"}, ("#where.cap#, a river opens into the sea.",)),
    ({"type": "falls"}, ("Water falls #where#; you can hear it from here.", "A waterfall drops #where#.")),
    ({"type": "cave"}, ("There is a cave mouth in the slope #where#, dark and cold.",)),
)

concept("sky", "what", "value", "period", "weather")
rules(
    "sky",
    ({}, "The sky changes."),
    ({"what": "period", "value": "dawn"}, ("Dawn comes up, grey, then coloured.", "The sky pales in the east.")),
    ({"what": "period", "value": "day"}, ("Full day now.",)),
    ({"what": "period", "value": "dusk"}, ("The light goes long and low: dusk.", "Dusk comes on.")),
    ({"what": "period", "value": "night"}, ("Night falls.", "It is dark now.")),
    ({"what": "weather", "value": "clear"}, ("The sky is clear.", "The clouds break up; the sky is clear.")),
    ({"what": "weather", "value": "cloud"}, ("Clouds drift over.", "The sky has closed over, flat and grey.",
                                             "Cloud comes across the sky.")),
    ({"what": "weather", "value": "rain"}, ("Rain is falling.", "It begins to rain.")),
    ({"what": "weather", "value": "storm"}, ("A storm breaks: wind and hard rain.",)),
    ({"what": "weather", "value": "fog"}, ("Fog has come down; you can hardly see.",)),
    ({"what": "weather", "value": "snow"}, ("Snow is falling.",)),
    ({"what": "season"}, ("It is #value# here.",)),
    ({"what": "warmth"}, ("The air is #value#.",)),
    ({"what": "moons", "value": "up"}, ("A moon is up.", "A moon has risen.")),
)

concept("at", "type", "size", "drop")
rules(
    "at",
    ({}, "You are there."),
    ({"type": "peak"}, ("You stand on the summit. The land falls away on every side.",
                        "You come out on the top; there is nothing higher near.")),
    ({"type": "peak", "size": "great"}, ("You stand on the summit of the great peak, cold wind across it, the land spread below.",)),
    ({"type": "lake"}, ("You stand at the lake's edge. The water laps at the stones.",
                        "You come down to the lake. Its surface moves with the wind.")),
    ({"type": "spring"}, ("Here the water comes up out of the ground, cold and clear, and runs off as a stream.",)),
    ({"type": "fork"}, ("You stand where two rivers run together into one.",)),
    ({"type": "mouth"}, ("You stand where the river spreads out into the sea, fresh water and salt meeting.",)),
    ({"type": "falls"}, ("You stand by the falls. The water drops past you and the noise fills everything.",)),
    ({"type": "cave"}, ("You stand at the cave mouth. Cold air breathes out of the dark.",)),
)

concept("unchanged")
rules("unchanged", ({}, ("Nothing has changed.", "All is as it was.")))

concept("trip.start", "dest", "hours", "kind")
rules(
    "trip.start",
    ({}, ("You set out for #dest#.", "You make for #dest#.")),
    ({"kind": "go"}, ("You head for #dest#.", "You walk on toward #dest#.")),
)

concept("trip.step", "what", "noun", "time", "where", "size")
rules(
    "trip.step",
    ({}, "#time#: you go on."),
    ({"what": "enter"}, ("#time#: you come into #noun#.",)),
    ({"what": "cross"}, ("#time#: you wade across a #size#.",)),
    ({"what": "swim"}, ("#time#: the river is deep; you swim it, and the current carries you down.",)),
    ({"what": "climb"}, ("#time#: a long climb.",)),
    ({"what": "sight"}, ("#time#: #noun# comes into sight #where#.",)),
    ({"what": "dark"}, ("#time#: the light is gone. You will not find your way in the dark; you stop.",
                        "#time#: night comes down and you can no longer see the ground. You stop.")),
)

concept("trip.end", "dest", "hours", "arrived", "kind")
rules(
    "trip.end",
    ({}, "You stop after #hours#."),
    ({"arrived": "yes"}, ("You reach #dest# after #hours#.",)),
    ({"arrived": "yes", "kind": "go"}, ("After #hours# you stop and look about.", "#hours# on, you stop.")),
)

concept("wait", "hours", "period")
rules("wait", ({}, ("You wait #hours#.",)), ({"period": "night"}, ("You sleep through #hours# of dark.",)))

concept("look", "found")
rules(
    "look",
    ({}, "You take your time and look about."),
    ({"found": "no"}, ("You look about carefully and see nothing you had not seen.",)),
)

__all__ = ["Rule"]
