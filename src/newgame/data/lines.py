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

concept("place", "type", "size", "where", "band", "drop", "fate", "look")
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
    ({"type": "village"}, ("#where.cap#, roofs: a village, smoke going up from it.", "A village lies #where#.")),
    ({"type": "town"}, ("#where.cap# there is a town, many roofs close together.",)),
    ({"type": "ruin"}, ("#where.cap# stand walls with no roofs: a ruin.",)),
    ({"type": "ruin", "fate": "burned"}, ("#where.cap#, blackened walls without roofs: a town that burned.",
                                          "#where.cap# there are the black shells of houses, long burned out.")),
    ({"type": "ruin", "fate": "left"}, ("#where.cap#, walls stand empty in the weeds: a town nobody lives in now.",
                                        "#where.cap# there are houses with their roofs fallen in and no smoke over them.")),
    ({"type": "ruin", "fate": "old"}, ("#where.cap# there are ruins of a kind you have not seen elsewhere: #look#.",
                                       "#where.cap#, something old: #look#.")),
    ({"type": "stone"}, ("#where.cap# a standing stone rises alone.", "A standing stone stands #where#, taller than a man.")),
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

concept("at", "type", "size", "drop", "fate", "look")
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
    ({"type": "ruin"}, ("You walk among the fallen houses.",)),
    ({"type": "ruin", "fate": "burned"}, ("You walk among the burned houses. The walls are black to the height of a man and grass grows in the hearths.",
                                          "Charred beams lie where the roofs fell. Whatever happened here, it happened by fire.")),
    ({"type": "ruin", "fate": "left"}, ("You walk the empty lanes. The roofs have fallen in; the doors stand open on nothing.",
                                        "Nobody has lived here for a long time. There is no mark of fire: they simply went.")),
    ({"type": "ruin", "fate": "old"}, ("You stand among the ruins of whoever was here before: #look#. Nothing in it is like what folk build here now.",)),
    ({"type": "stone"}, ("You stand at the foot of the stone. Its face is cut with rows of marks, worn but clear.",
                         "The stone is taller than you; someone set it here on purpose and cut words into it.")),
)

concept("search", "name", "maker", "relic", "fate")
rules(
    "search",
    ({}, ("You turn over the rubble and find #name#.", "Among the fallen stones you find #name#.")),
    ({"maker": lambda v: bool(v)}, ("You turn over the rubble and find #name#, of the kind the #maker# make.",
                                    "Among the fallen stones you find #name#: #maker# work, by the look of it.")),
    ({"relic": "yes"}, ("Under the fallen stones, wrapped in what was once cloth, lies #name#. This was no common thing: someone made it with great care, and others kept it.",)),
)
concept("search.none", "fate")
rules("search.none", ({}, ("You search a long while and find nothing more.", "There is nothing more here that you can find.")))

concept("people.first", "name", "build", "skin", "feature", "dress", "homes")
rules(
    "people.first",
    ({}, ("The folk here are #build#. They have #skin# and #feature#. They wear #dress# and live in #homes#. They call themselves the #name#.",
          "They call themselves the #name#: #build#, with #skin# and #feature#. They go in #dress#; their homes are #homes#.")),
)
concept("people.again", "name")
rules("people.again", ({}, ("The folk here are #name# too.", "#name# live here, as in the other town.")))
concept("people.among", "name", "build", "skin", "known")
rules(
    "people.among",
    ({}, ("Not everyone here is of one people: some are #build#, and have #skin#.",)),
    ({"known": "yes"}, ("Some of the folk here are #name#.", "There are #name# living here too, among the others.")),
)
concept("craft", "craft", "name")
rules(
    "craft",
    ({}, ("You see what their hands make.",)),
    ({"craft": "pottery"}, ("Kilns smoke between the houses; pots are drying in rows. They are potters.",)),
    ({"craft": "weaving"}, ("Looms stand in the doorways and bright cloth hangs to dry: they weave.",)),
    ({"craft": "woodcarving"}, ("Every doorpost is carved, faces and beasts one over another: they work wood.",)),
    ({"craft": "stonework"}, ("The walls are of cut stone, fitted close; you hear chisels: they work stone.",)),
    ({"craft": "boat-building"}, ("Hulls lie keel-up on trestles: they build boats.",)),
    ({"craft": "leatherwork"}, ("Hides are stretched on frames everywhere: they work leather.",)),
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

concept("plant", "name", "form", "noun", "leaf", "colour", "bloom", "bears", "layer")
rules(
    "plant",
    ({}, ("You see #name# #noun# for the first time: #leaf# leaves, #colour#, bearing #bears#.",)),
    ({"form": "tree"}, ("Among the trees are #name# #noun#, tall, with #leaf# #colour# leaves and #bears# hanging under them.",
                        "#name.cap# #noun# stand over the rest: #colour# crowns of #leaf# leaves, heavy with #bears#.")),
    ({"form": "tree", "bloom": lambda b: b != "none"}, ("#name.cap# #noun# rise here, #colour#-leaved, hung with #bloom#.",)),
    ({"form": "grass"}, ("The ground is covered in #name# #noun#, #leaf# and #colour#, gone to #bears#.",)),
    ({"form": "reed"}, ("#name.cap# #noun# stand in the wet, #colour# and #leaf#-leaved.",)),
    ({"form": "moss"}, ("A #colour# #name# #noun# covers the ground, #leaf# underfoot.",)),
    ({"form": "vine"}, ("#name.cap# #noun# hang from the branches, #leaf#-leaved, #colour#, with #bears#.",)),
    ({"form": "succulent"}, ("Squat #name# #noun# grow among the stones, #leaf# and #colour#.",)),
    ({"form": "shrub"}, ("#name.cap# #noun# grow in clumps, #leaf#-leaved and #colour#, with #bears# among the leaves.",)),
    ({"form": "herb"}, ("Low #name# #noun# spread over the ground, #leaf# and #colour#.",)),
)

concept("herd", "name", "many", "lone", "where", "size", "legs", "cover", "feature", "first", "band")
rules(
    "herd",
    ({}, ("#many.cap# #name# #where#.", "#where.cap#, #many# #name#.")),
    ({"lone": "yes"}, ("A lone #name# #where#.", "#where.cap#, one #name#, alone.")),
    ({"first": "yes"}, ("#where.cap#, #many# beasts: #legs#, #cover#, #feature#, #size#. #name.cap#, they are called.",
                        "#many.cap# beasts #where#, #legs# and #cover#, #feature#, #size#: #name#.")),
    ({"first": "yes", "lone": "yes"}, ("#where.cap# a single beast: #legs#, #cover#, #feature#, #size#. A #name#.",)),
)

concept("folk", "children", "working", "about", "sick", "out", "quiet", "period")
rules(
    "folk",
    ({}, ("A few folk go about their business.",)),
    ({"quiet": "yes"}, ("The houses are quiet; hardly anyone is about.",)),
    ({"quiet": "yes", "period": "night"}, ("The town sleeps. A dog-like thing barks somewhere, then stops.",
                                           "Everyone is asleep; only a light or two shows.")),
    ({"working": lambda w: w != "no"}, ("#working.cap# folk are at work in the lanes and yards.",)),
    ({"working": lambda w: w != "no", "children": "yes"}, ("#working.cap# folk are at work; children run between the houses.",)),
    ({"about": lambda w: w != "no", "out": "yes"}, ("#about.cap# folk are about the houses; the rest are out working the land.",)),
    ({"about": lambda w: w != "no", "period": "dusk"}, ("Folk are coming together as the light goes, #about# of them, talking.",)),
    ({"sick": lambda w: w != "no"}, ("There is sickness here: you see #sick# lying abed through open doors.",)),
)

concept("town", "name", "type", "size", "first")
rules(
    "town",
    ({}, ("You walk into #name#.",)),
    ({"first": "yes"}, ("You walk in among the houses. Someone calls out the name of the place to you: #name#.",
                        "This is #name#, a #type#, they tell you, staring at your suit.")),
    ({"first": "yes", "type": "town"}, ("You come into #name#, a town of many houses; folk turn to watch you pass.",)),
    ({"first": "no"}, ("You are back in #name#.", "#name# again.")),
)

concept("talk", "who", "name", "trade", "family", "first")
rules(
    "talk",
    ({}, ("You speak with #name# again.",)),
    ({"first": "yes"}, ("You go up to #who#. #name# of the house of #family#, they say; a #trade#.",
                        "#who.cap# looks you over, then gives a name: #name#, a #trade# of the #family# house.")),
    ({"first": "yes", "trade": "elder"}, ("#who.cap# is the elder here: #name# of the #family# house.",)),
    ({"first": "yes", "trade": "old"}, ("#who.cap# takes your hand in both of theirs: #name#, of the #family# house.",)),
)

concept("talk.gone", "who")
rules("talk.gone", ({}, ("#who.cap# has gone off before you can speak to them.",)))

concept("tale.none", "name")
rules("tale.none", ({}, ("#name# has nothing to tell you that you have not heard.", "#name# shrugs: nothing new.")))

concept("tale", "verb", "who", "whom", "where", "here", "when", "count", "many", "you", "teller", "place", "fromhere")
rules(
    "tale",
    ({}, ("#teller# tells you that #who# #verb# #where#, #when#.",)),
    ({"verb": "fell ill"}, ("#teller# tells you #who# has fallen ill #where#, #when#.",)),
    ({"verb": "fell ill", "here": "yes"}, ("#teller# says #who# took a fever #when#; they keep away from that house.",)),
    ({"verb": "recovered"}, ("#teller# says #who# is up again after the fever.",)),
    ({"verb": "died"}, ("#teller# tells you #who# died #when#, #where#.", "#who.cap# is dead, #teller# says: #when#.")),
    ({"verb": "died", "here": "yes"}, ("#teller# lowers their voice: #who# died #when#. They buried them by the houses.",)),
    ({"verb": "born"}, ("#teller# says #who# had a child #when#, #where#.",)),
    ({"verb": "beast struck"}, ("A beast came out of the wild #where# #when#, #teller# says: #who# took #whom#.",
                                "#teller# says #who# struck at #whom# #where#, #when#.")),
    ({"verb": "beast struck", "whom": "the flock"}, ("#teller# says #who# got in among the flock #where# #when#, and #many# of the beasts are gone.",)),
    ({"verb": "beast killed"}, ("#teller# says #who# killed #whom# #where#, #when#; they will not go out alone now.",)),
    ({"verb": "hunted"}, ("#teller# says #who# brought down #whom# #when#; there was meat for all the house.",)),
    ({"verb": "theft"}, ("Someone's stores were robbed #where# #when#, #teller# says: #many# meals' worth gone from #whom#. #who.cap# did it, they say.",)),
    ({"verb": "theft", "who": "someone"}, ("#teller# says the stores of #whom# were robbed #where# #when#; nobody saw who.",)),
    ({"verb": "quarrel"}, ("#teller# says #who# and #whom# had words #where#, #when#.",)),
    ({"verb": "fight"}, ("#teller# says #who# and #whom# came to blows #where#, #when#.",)),
    ({"verb": "short of food"}, ("#teller# says the granary #where# is nearly empty; #who# told them so #when#.",)),
    ({"verb": "starving"}, ("#teller# says folk are starving #where#.",)),
    ({"verb": "blight"}, ("#teller# says a blight is on the fields #where#; the crop is spoiling.",)),
    ({"verb": "trader came"}, ("#teller# says #who# came in from #whom# #when#, with goods.",)),
    ({"verb": "trader came", "here": "no"}, ("#teller# says #who# from #whom# went through #place# #when#, trading.",)),
    ({"verb": "trader came", "here": "no", "fromhere": "yes"}, ("#teller# says #who# went off with goods to #place#; they were there #when#.",)),
    ({"verb": "stranger came"}, ("#teller# has heard a stranger walked into #where# #when#.",)),
    ({"verb": "gave food"}, ("#teller# says #who# gave food to the stores #where#, #when#.",)),
    ({"verb": "sent food"}, ("#teller# says #who# came in from #whom# with food for the granary #where#, #when#.",)),
    ({"verb": "healer came"}, ("#teller# says #who#, a healer from #whom#, came to tend the sick #where#, #when#.",)),
    ({"verb": "cured"}, ("#teller# says #who# broke the fever of #whom# #where#, #when#, with some plant.",)),
    ({"verb": "beast slain"}, ("#teller# says #who# killed one of the #whom# #where#, #when#, and the rest went off.",)),
    ({"verb": "beast driven off"}, ("#teller# says #who# led the #whom# away from #where#, #when#.",)),
    ({"verb": "judged"}, ("#teller# says #who# was shown to be the thief #where#, #when#, before the elder.",)),
    ({"verb": "made peace"}, ("#teller# says #who# and #whom# made it up #where#, #when#.",)),
    ({"verb": "showed the herd"}, ("#teller# says #who# showed the hunters #where# where the #whom# graze.",)),
    ({"verb": "stranger came", "here": "yes"}, ("#teller# looks at you: the whole place knows a stranger came in #when#.",)),
    ({"verb": "relic home"}, ("#teller# says #who# brought #whom# back to #where# #when#, after all these years.",)),
    ({"verb": "amends made"}, ("#teller# says #who# owned the old wrong done to the #whom#, #where#, #when#.",)),
    ({"verb": "stone of mourning"}, ("#teller# says #who# cut a stone for the dead of the #whom# #when#.",)),
    ({"verb": "stranger caught stealing"}, ("#teller# says #who# was caught trying to steal #whom# #where#, #when#.",)),
)

concept("tale.differs", "other", "what")
rules(
    "tale.differs",
    ({}, ("That is not how #other# told it.",)),
    ({"what": "count"}, ("#other# had told it with other numbers.",)),
    ({"what": "who"}, ("#other# put another name to it.",)),
    ({"what": "verb"}, ("#other# told it otherwise: not so bad, or worse.",)),
    ({"what": "day"}, ("#other# had another day for it.",)),
)

concept("tale.same", "other")
rules("tale.same", ({}, ("#other# told you the same.",)))

concept("linger")
rules("linger", ({}, ("You stay a while and watch the town.", "You sit by the houses and let the time go by.")))

# ---------------------------------------------------------------------------------------------- quests
KIND_WORD = {"hunger": "hunger", "fever": "fever", "beast": "beast", "theft": "theft", "feud": "feud", "relic": "relic",
             "wrong": "wrong"}

concept("trouble.none", "teller")
rules("trouble.none", ({}, ("#teller.cap# thinks, then shakes their head: nothing is wrong here that they know of.",
                            "#teller.cap# says all is well enough here, for now.")))

concept("trouble.elsewhere", "teller", "kind", "giver")
rules(
    "trouble.elsewhere",
    ({}, ("#teller.cap# says something is wrong here, but it is not theirs to tell: ask #giver#.",)),
    ({"kind": "hunger"}, ("The granary is near empty, #teller# says; #giver# would tell you more.",)),
    ({"kind": "fever"}, ("There is a fever in a house here, #teller# says, lowering their voice; #giver# is nursing them.",)),
    ({"kind": "beast"}, ("A beast has been coming in from the wild, #teller# says. Ask #giver#: it was theirs it struck.",)),
    ({"kind": "theft"}, ("Someone was robbed, #teller# says, and nobody saw who. #giver.cap# was the one robbed.",)),
    ({"kind": "feud"}, ("Two of them will not speak to each other, #teller# says; #giver# frets about it.",)),
    ({"kind": "relic"}, ("Something of theirs was lost long ago, #teller# says; #giver# would tell you what.",)),
    ({"kind": "wrong"}, ("There is an old grief here, #teller# says. Ask #giver#: they remember.",)),
)

concept("trouble.hopeless", "teller", "kind")
rules("trouble.hopeless", ({}, ("#teller.cap# tells you what is wrong, then waves it away: nothing anyone could do now.",)))

concept("quest.given", "teller", "kind", "sick", "a", "b", "beast", "victim", "relic", "place", "doers")
rules(
    "quest.given",
    ({}, ("#teller.cap# tells you what is wrong, and asks if you will help.",)),
    ({"kind": "hunger"}, (("#teller.cap# takes you to the granary: a few sacks in the corner, the rest swept bare. "
                          "They will not last till the next harvest. Will you help them find food?"),)),
    ({"kind": "fever"}, (("#teller.cap# says #sick# is down with a fever and getting no better. "
                         "They have done what they know. If you could find something that would help..."),)),
    ({"kind": "beast"}, (("#teller.cap# tells you of the #beast# that comes in from the wild. It will be back. "
                         "Someone has to deal with it."),)),
    ({"kind": "beast", "victim": lambda v: bool(v)}, (("#teller.cap# shows you where the #beast# struck #victim#. "
                                                      "It will come back, they say, unless someone stops it."),)),
    ({"kind": "theft"}, (("#teller.cap# says someone came in the night and took food from their stores, and nobody saw who. "
                         "Will you find out who, or help them make it good?"),)),
    ({"kind": "feud"}, (("#teller.cap# says #a# and #b# have been at each other's throats, and it is tearing the place apart. "
                        "Someone outside it might get them to talk."),)),
    ({"kind": "relic"}, (("#teller.cap# tells you of #relic#, that was theirs and is theirs no longer. "
                         "If it came home, the old ones could die easy. Will you find it?"),)),
    ({"kind": "wrong"}, (("Nobody of the #doers# has ever owned what was done at #place#, #teller# says. "
                         "Will you make them hear it?"),
                        ("It is not forgotten here, #teller# says, and the #doers# have never once said it was wrong. "
                         "Someone should make them hear it."))),
)

concept("seek", "name", "where", "place")
rules(
    "seek",
    ({}, ("You ask for #name#.",)),
    ({"where": "here"}, ("You ask for #name#; someone goes to fetch them, and they come.",)),
    ({"where": "out"}, ("#name# is out at work, they tell you; back by dusk.",)),
    ({"where": "asleep"}, ("#name# is asleep; nobody will wake them for a stranger.",)),
    ({"where": "away"}, ("#name# is not here: gone to #place#, they say.",)),
    ({"where": "dead"}, ("They look at you strangely. #name# is dead.",)),
)

concept("ask.told", "teller", "fact", "what")
rules(
    "ask.told",
    ({}, ("#teller.cap# tells you what they know.",)),
    ({"fact": "cure"}, ("#teller.cap# knows it: #what#, boiled, eases a fever. They tell you where it grows.",)),
    ({"fact": "plenty"}, ("#teller.cap# says #what# had a good year; they would have food to spare, if anyone asked.",)),
    ({"fact": "ground"}, ("#teller.cap# knows where the #what# bed down, and tells you the way.",)),
    ({"fact": "side"}, ("#teller.cap# tells you their side of it, at length, and none of it kindly.",)),
    ({"fact": "glimpse"}, ("#teller.cap# saw someone that night, they admit: not their face, but enough to know them again.",)),
    ({"fact": "house"}, ("#teller.cap# saw food carried into a house that night, and tells you whose.",)),
    ({"fact": "named"}, ("#teller.cap# looks at the floor a long while, then names them: #what#.",)),
    ({"fact": "whereabouts"}, ("#teller.cap# knows where it is: #what#.",
                               "#teller.cap# says it is at #what#; everyone there knows it, if nobody says so.")),
)

concept("ask.nothing", "teller", "fact", "other", "place")
rules(
    "ask.nothing",
    ({}, ("#teller.cap# does not know.", "#teller.cap# cannot help you there.")),
    ({"other": lambda v: bool(v)}, ("#teller.cap# does not know, but #other# of #place# would.",)),
)

concept("ask.favour", "teller", "want", "new")
rules("ask.favour", ({}, ("#teller.cap# might tell you, they say, if you brought them #want#.",
                          "#teller.cap# wants something first: #want#. Then they will talk.")))

concept("ask.refused", "teller", "degree")
rules("ask.refused", ({}, ("#teller.cap# will not speak of it. Not today.",)))

concept("roll", "stat", "degree")
rules("roll", ({}, ("[#stat#: #degree#]",)))

concept("gather", "name", "noun", "bears")
rules("gather", ({}, ("You gather what you can of the #name# #noun#.",)))
concept("gather.none", "name")
rules("gather.none", ({}, ("There is no #name# here after all.",)))

concept("hunt", "name", "degree")
rules("hunt", ({}, ("You bring down one of the #name#.",)), ({"degree": "partial"}, ("You bring down one of the #name#, a poor one.",)))
concept("hunt.gone", "name")
rules("hunt.gone", ({}, ("The #name# are gone from where you saw them.",)))
concept("hunt.missed", "name")
rules("hunt.missed", ({}, ("The #name# get away from you.",)))

concept("hurt", "harm", "left", "by")
rules("hurt", ({}, ("You are hurt by #by#.",)), ({"left": "low"}, ("You are hurt by #by#, and badly: you cannot take much more.",)))

concept("face", "name", "town")
rules("face", ({}, ("You stand your ground. It comes at you and you kill it. The rest of the #name# go, far from #town#.",)))
concept("face.failed", "name")
rules("face.failed", ({}, ("The #name# is too much for you; you get away from it.",)))
concept("lure", "name", "town")
rules("lure", ({}, ("The #name# follow the meat a long way. When you leave them, they are far from #town#.",)))
concept("lure.failed", "name")
rules("lure.failed", ({}, ("The #name# will not follow.",)))

concept("gave", "what", "to", "whom")
rules(
    "gave",
    ({}, ("You give it.",)),
    ({"to": "granary"}, ("You give the food you carry to the granary.",)),
    ({"to": "house"}, ("You give the robbed house food for what they lost.",)),
    ({"to": "sick"}, ("You give the #what# to the sick, as you were told. By evening the fever has broken.",)),
    ({"to": "person"}, ("You give #whom# the #what#. They are pleased.",)),
)

concept("persuaded", "who", "what", "relic", "place")
rules(
    "persuaded",
    ({}, ("#who.cap# agrees.",)),
    ({"what": "send"}, ("#who.cap# hears you out and agrees: they will send food along the road.",)),
    ({"what": "come"}, ("#who.cap# gathers their things: they will come.",)),
    ({"what": "peace"}, ("#who.cap# is quiet a long time, then goes to find the other. You do not hear what they say.",)),
    ({"what": "judge"}, ("#who.cap# calls the two of them and hears them both. What is decided, both will keep.",)),
    ({"what": "return"}, ("#who.cap# is a long time deciding. Then they send for #relic# and put it in your hands: let it go home.",)),
    ({"what": "amends"}, ("#who.cap# hears both tellings of #place#, and does not deny it. They will send gifts, and their own old ones to say it was wrong.",)),
)
concept("persuade.refused", "who")
rules("persuade.refused", ({}, ("#who.cap# will not, not now. Perhaps another day.",)))
concept("persuade.closed", "who")
rules("persuade.closed", ({}, ("You say the wrong thing. #who.cap# will not hear of it again.",)))
concept("persuade.early", "who")
rules("persuade.early", ({}, ("#who.cap# is not ready to hear it yet.",)))

concept("showed", "name")
rules("showed", ({}, ("You tell the hunters where the #name# graze. They will go out for the town.",)))

concept("accused", "name", "right")
rules(
    "accused",
    ({}, ("You name #name# before the elder.",)),
    ({"right": "yes"}, ("You name #name# before the elder. They deny it, then cannot. What is left is given back.",)),
    ({"right": "no"}, ("You name #name# before the elder. It is not so, and everyone knows it soon: you were wrong.",)),
)

concept("step.done", "verb")
rules("step.done", ({}, ("",)))
concept("step.opened", "what")
rules("step.opened", ({}, ("Now you could #what#.", "That opens a way: #what#.", "Next, you could #what#.")))

concept("quest.ended", "how", "kind", "town")
rules(
    "quest.ended",
    ({}, ("It is over.",)),
    ({"how": "mended"}, ("It is mended: #town# can breathe again.",)),
    ({"how": "mended", "kind": "hunger"}, ("The granary of #town# holds enough now to see them through.",)),
    ({"how": "mended", "kind": "fever"}, ("The fever has gone from #town#.",)),
    ({"how": "mended", "kind": "beast"}, ("The beast will not trouble #town# again.",)),
    ({"how": "mended", "kind": "theft"}, ("The theft in #town# is settled.",)),
    ({"how": "mended", "kind": "feud"}, ("The two in #town# speak again.",)),
    ({"how": "mended", "kind": "relic"}, ("What was lost is home in #town# again; they will sing of the day it came back.",)),
    ({"how": "mended", "kind": "wrong"}, ("The old wrong is owned at last. In #town# they say the names of their dead aloud, and no one hushes them.",)),
    ({"how": "passed"}, ("What was wrong in #town# has come right, though not by anything you did.",)),
    ({"how": "lost"}, ("There is nothing more to be done for #town#.",)),
    ({"how": "lost", "kind": "fever"}, ("You are too late: the sick of #town# has died.",)),
)

concept("fallen")
rules("fallen", ({}, ("You fall, and do not get up.",)))

# ---------------------------------------------------------------------------------------------- the old days
concept("telling", "verb", "side", "a", "b", "place", "leader", "whom", "why", "dead", "ago", "teller", "relic", "level",
        "frm", "cause")
LEFT_FOR = {"fever": "a fever that would not leave them", "drought": "the rains failed three years running",
            "hunger": "years of hunger"}
rules(
    "telling",
    ({}, ("#teller# tells you of something the #a# did #ago#, at #place#.",)),
    ({"verb": "came"}, ("#teller# says the #a# came into this land #ago# and built #place#, the first of their towns.",)),
    ({"verb": "came", "side": "doer"}, ("#teller# tells it with pride: #ago# the #a# came over the land, led by #leader#, and built #place#, first of all their towns.",
                                        "#ago.cap#, #teller# says, #leader# brought the #a# to this land, and #place# was the first town they raised.")),
    ({"verb": "founded"}, ("#teller# says the #a# founded #place# #ago#.",)),
    ({"verb": "founded", "side": "doer"}, ("#ago.cap#, #teller# says, #leader# led families out of #frm# and founded #place#.",
                                           "#teller# says #place# was founded #ago#, by #leader# and the families who followed out of #frm#.")),
    ({"verb": "rebuilt"}, ("#teller# says #place# was built again #ago#, on the stones of a town of the #b#.",)),
    ({"verb": "rebuilt", "side": "doer"}, ("#teller# says the #a# built #place# #ago# on old stones: the #b# had lived there before them.",)),
    ({"verb": "learned"}, ("#teller# says the #a# learnt to work #level# #ago#.",)),
    ({"verb": "learned", "side": "doer"}, ("#teller# says it was #leader# who first worked #level#, #ago#, and nothing was the same after.",)),
    ({"verb": "made"}, ("#teller# says the #a# have a great thing, #relic#, made #ago#.",)),
    ({"verb": "made", "side": "doer"}, ("#teller# speaks of #relic#, made by #leader# #ago#, the pride of the #a#.",)),
    ({"verb": "moved"}, ("#teller# says families of the #a# went to live in #place# #ago#, among the #b#.",)),
    ({"verb": "moved", "side": "done to"}, ("#teller# says the #a# came to live among them in #place# #ago#; they were let in.",)),
    ({"verb": "left"}, ("#teller# says #place# was left empty #ago#.",)),
    ({"verb": "left", "side": "doer"}, ("#teller# says #place# was left #ago#, after #cause#; its folk came away to the other towns.",)),
    ({"verb": "peace"}, ("#teller# says the #a# and the #b# made peace #ago#, and set up a stone to swear it on.",)),
    ({"verb": "peace", "side": "doer"}, ("#teller# says that #ago#, #leader# of the #a# and #whom# of the #b# made peace, and swore it on a stone.",)),
    ({"verb": "wed"}, ("#teller# says a daughter of the #a# was wed to a son of the #b# #ago#, to bind a peace.",)),
    ({"verb": "refused"}, ("#teller# says the #a# refused the #b# a bride #ago#.",)),
    ({"verb": "refused", "side": "doer"}, ("#teller# says that #ago#, the #b# asked for a bride of theirs, and #leader# said no: she was promised elsewhere.",)),
    ({"verb": "refused", "side": "done to"}, ("#teller# says the #a# promised them a bride #ago# and then gave her to another. It is not forgotten.",)),
    ({"verb": "repulsed"}, ("#teller# says the #a# came against #place# #ago# and were driven off.",)),
    ({"verb": "repulsed", "side": "doer"}, ("#teller# speaks of a raid on #place# #ago# that went badly; #dead# of theirs did not come home.",)),
    ({"verb": "repulsed", "side": "done to"}, ("#teller# says the #a# came against #place# #ago#, #why#, and they drove them off; #whom# led the defence.",
                                               "#ago.cap#, #teller# says, the #a# came to #place# #why#, and were beaten back from the walls.")),
    ({"verb": "took"}, ("#teller# says the #a# took #place# from the #b# #ago#; each side tells it its own way.",)),
    ({"verb": "took", "side": "doer"}, ("#teller# says the #a# took #place# #ago#, #why#. #leader# led them, and only #dead# of theirs fell.",
                                        "#ago.cap#, #teller# says, #leader# led the #a# into #place#, #why#.")),
    ({"verb": "took", "side": "done to"}, ("#teller#'s face darkens. #ago.cap# the #a# took #place# from them, #why#. #dead# of theirs were killed; #whom# fell defending it.",
                                           "#teller# says it as if it were yesterday: #ago# the #a# came, #why#, and took #place#. #dead# died.")),
    ({"verb": "took", "side": "doer", "dead": "none"}, ("#teller# says the #a# took #place# #ago#, #why#. #leader# led them, and not one of theirs fell.",)),
    ({"verb": "took", "side": "done to", "dead": "none"}, ("#teller#'s face darkens. #ago.cap# the #a# took #place# from them, #why#, and they could do nothing.",)),
    ({"verb": "repulsed", "side": "doer", "dead": "none"}, ("#teller# speaks of a raid on #place# #ago# that came to nothing.",)),
    ({"verb": "burned", "side": "done to", "dead": "none"}, ("#teller# goes quiet, then says it: #ago# the #a# came and burned #place#, #why#. They got out with their lives and little else.",)),
    ({"verb": "burned"}, ("#teller# says #place# was burned by the #a# #ago#; the #b# lived there.",)),
    ({"verb": "burned", "side": "doer"}, ("#teller# says that #ago#, the #a# burned #place#, #why#. #leader# led them.",)),
    ({"verb": "burned", "side": "done to"}, ("#teller# goes quiet, then says it: #ago# the #a# came and burned #place#, #why#. #dead# died in the fire.",
                                             "#teller# tells it slowly. #ago.cap# the #a# came by night to #place#, #why#, and burned it. #dead# died. #whom# was the last to fall.")),
)
concept("telling.relic", "relic", "side", "verb")
rules(
    "telling.relic",
    ({}, ("#relic.cap# was carried off.",)),
    ({"side": "doer"}, ("They brought #relic# home with them.",)),
    ({"side": "done to"}, ("And #relic# was taken from them.", "#relic.cap# was lost to them that day.")),
)
concept("telling.differs", "other", "people")
rules("telling.differs", ({}, ("That is not how #other# told it.",)),
      ({"people": lambda v: bool(v)}, ("That is not how #other#, of the #people#, told it to you.",)))
concept("olddays.none", "teller")
rules("olddays.none", ({}, ("#teller# has told you all they know of the old days.", "#teller# has no more old stories for you.")))
concept("olddays.shown", "teller", "thing")
rules("olddays.shown", ({}, ("You show #teller# #thing#. They turn it over in their hands a long while.",)))
concept("carving.worn")
rules("carving.worn", ({}, ("The marks are worn past reading.",)))
concept("carving.strange")
rules("carving.strange", ({}, ("Your translator has never heard the tongue these marks were cut in. They are only marks.",
                               "The marks mean nothing yet: your translator has heard nothing of whoever cut them.")))
concept("carving.unread", "people")
rules("carving.unread", ({}, ("You cannot make the marks out; your translator needs to hear more of the tongue.",)),
      ({"people": lambda v: bool(v)}, ("It is the tongue of the #people#, but your translator has heard too little of it to read this.",)))
concept("carving.gist", "verb", "people", "place")
rules(
    "carving.gist",
    ({}, ("You make out only the gist: something the #people# did, long ago.",)),
    ({"verb": ("burned", "took")}, ("You make out the gist: it tells of a victory of the #people#, at #place#.",)),
    ({"verb": ("burned", "took"), "place": ""}, ("You make out the gist: it tells of a victory of the #people#, over a town.",)),
    ({"verb": ("peace", "wed")}, ("You make out the gist: a peace, sworn here by the #people# and another people.",)),
    ({"verb": ("came", "founded", "rebuilt")}, ("You make out the gist: the founding of #place#, by the #people#.",)),
    ({"verb": ("came", "founded", "rebuilt"), "place": ""}, ("You make out the gist: the founding of a town, by the #people#.",)),
)

concept("gave.relic", "relic", "whom")
rules("gave.relic", ({}, ("You put #relic# into the hands of #whom#. For a long while they say nothing at all.",
                          "#whom.cap# takes #relic# from you as if it might break. Folk gather to see it.")))
concept("took relic", "relic")
rules("took relic", ({}, ("No one sees you. When you walk out, #relic# is under your arm.",)))
concept("take.gone", "relic")
rules("take.gone", ({}, ("#relic.cap# is not where you were told it was.",)))
concept("caught", "how")
rules("caught", ({}, ("Someone sees you near it, and shouts. You walk away fast; they will know you again.",)),
      ({"how": "badly"}, ("They catch you with your hands on it, and they are not gentle.",)))
concept("carved", "place")
rules("carved", ({}, (("You cut it as both sides told it, the names of the dead of both, and set the stone up at #place#. "
                       "By evening folk have come to look."),)))
concept("carve.early")
rules("carve.early", ({}, ("You do not know enough yet to cut it truly.",)))
concept("carve.failed")
rules("carve.failed", ({}, ("The stone splits along a flaw. You will need another, and a day's rest.",)))
concept("carve.spoiled")
rules("carve.spoiled", ({}, ("You cut it wrong: a name misspelt, a side slighted. Nobody will stand by it now.",)))

# ---------------------------------------------------------------------------------------------- on the road
concept("road.trader", "name", "to", "load", "time")
rules("road.trader", ({}, ("#time#: a trader comes the other way, #name#, bound for #to#. You pass the time of day.",
                           "#time#: you fall in for a while with #name#, a trader on the way to #to#.")),
      ({"load": "heavy"}, ("#time#: #name# goes by with a heavy load for #to#, and nods to you.",)))
concept("road.herd", "name", "many", "time")
rules("road.herd", ({}, ("#time#: a few #name# lift their heads to watch you pass.",)),
      ({"many": "yes"}, ("#time#: a herd of #name# streams across the way ahead of you.",)))
concept("road.hunter", "name", "size", "time")
rules("road.hunter", ({}, ("#time#: something follows you: #name#, keeping its distance. You stop and wait an hour until it loses interest.",)),
      ({"size": "large"}, ("#time#: one of the #name# stands across your way, watching. You keep very still for an hour, and at last it goes.",)))
concept("road.ruin", "fate", "name", "time")
rules("road.ruin", ({}, ("#time#: you pass close by broken walls.",)),
      ({"fate": "burned"}, ("#time#: you pass close by walls blackened with old fire.",)),
      ({"fate": "old"}, ("#time#: you pass walls of a make you do not know, older than anything here.",)),
      ({"name": lambda v: bool(v)}, ("#time#: you pass close by the ruins of #name#.",)))
