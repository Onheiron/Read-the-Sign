"""What happens among the folk, as news: how much it matters and how it changes when told again.

verb: (weight, what grows in the telling, what it becomes when told worse)
"""

NEWS = {
    "fell ill": (2, "", "died"),
    "recovered": (1, "", ""),
    "died": (4, "", ""),
    "born": (2, "", ""),
    "beast struck": (4, "count", "beast killed"),
    "beast killed": (5, "count", ""),
    "hunted": (1, "count", ""),
    "theft": (3, "count", ""),
    "quarrel": (2, "", "fight"),
    "fight": (3, "", ""),
    "short of food": (3, "", "starving"),
    "starving": (4, "", ""),
    "blight": (3, "", ""),
    "trader came": (1, "", ""),
    "stranger came": (3, "", ""),
    # what the stranger does among them
    "gave food": (3, "count", ""),
    "sent food": (3, "count", ""),
    "healer came": (3, "", ""),
    "cured": (3, "count", ""),
    "beast slain": (5, "", ""),
    "beast driven off": (4, "", ""),
    "judged": (4, "", ""),
    "made peace": (3, "", ""),
    "showed the herd": (2, "", ""),
    "relic home": (5, "", ""),
    "amends made": (5, "", ""),
    "stone of mourning": (4, "", ""),
    "stranger caught stealing": (4, "", ""),
}
NEGATIVE = ("theft", "quarrel", "fight", "stranger caught stealing")      # verbs that make the listeners think worse of who did it

GROW = 0.3          # a count grows when told on (after the first mouth)
VAGUE = 0.06        # a name is forgotten: "someone"
WORSE = 0.07        # the news is told worse than it was
DRIFT = 0.15        # the day it happened slips by one
BLAME = 0.3         # "someone" becomes the one the teller thinks ill of
FRESH_DAYS = 20     # news older than this is not passed on
FORGET_DAYS = 40    # light news older than this is forgotten
