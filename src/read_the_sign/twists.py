"""M23 the turns a quest can take (Carlo, 2026-12-19, "Parti con M23", from docs/quest-proposal.md): four new pieces
of the quest engine, each a part of the trouble itself, not a coat of paint on it.

- A deadline (`days`): the trouble must be settled within so many days of landing (a wager, a ransom, a serum, a waking
  mountain, a moon coming down, the trapped knocking weaker). When the day comes and the goal is not reached, the quest is
  lost (`SagaPlay.lost`), and the journal, the quest sheet and every try at the goal say how many days are left.
- Someone or something in your care (`charge`): a bride to her wedding, a witness to the elders, an old keeper to the
  stone they want to see before they die; eggs back to their nest, the great lens of a town, a sapling of the old grove,
  the Ancients' power core to your lander. Taking it is a step of its own (Need key `("charge",)`, `questgen.Engine.rule_charge`);
  the goal's ways need it with you. A person eats from your bag and walks slower (the frail slower still); a cargo knocks
  against rough ground when you hurry; a heavy wound may hurt the one you guard. At nothing left it is lost: the step is
  undone and its ways closed (`lose_charge`), and the ways that needed it die with it.
- A target that moves (`roam`): an outlaw who never sleeps two nights in one place, the white beast of a herd, a runaway
  engine walking toward a town. Every so many hours it is somewhere else (`SagaPlay.tick` moves the goal). You know where it
  is only while it is where you last learnt it (`located`): in a town they tell you where it was seen; near where it was you
  find its tracks, fresh for a day, then too faded to follow; in sight you see it.
- A front (`front`): a fire, a blight, a tide of crystal that spreads over the land a little every day toward a town (or
  your lander), a sickness that goes from town to town. You meet it where it will come next (the goal's place moves with the
  edge); its ground is on the map and in the view; walking through it hurts; when it reaches what it was going to, the
  quest is lost.

`town(f, t, add, lair)` and `dead(f)` give the new troubles (questgen.problems); `shape(f, pr)` gives the old ones that are
a race against time or a front their twist. `STORIES`, `NODE_KIND`, `ESCALATE`, `GROWS`, `FAMILY`, `TAGS` are merged
like those of perils.py. The run keeps its side in `RunState.twist` (start turn, the charge, what you know of the target).
"""

from __future__ import annotations

import heapq
import itertools
import math

from . import marks, rng

# kind -> (title tag, stake, win, lose)
STORIES = {
    "bride": ("guardian", "{thing} of {place} is to be married in {Q}; the road is long, and not everyone on it wishes the wedding well.",
              "{thing} is married in {Q}, and dances; the guests drink to the stranger who brought the bride through.",
              "The wedding day passes with no bride. {place} and {Q} each say the other is to blame."),
    "witness": ("guardian", "{thing} of {place} saw what happened, and the elders of {Q} must hear it; someone would rather they did not.",
                "{thing} speaks before the elders of {Q}, and the truth stands. Nobody on the road dares touch them after.",
                "{thing} never speaks before the elders of {Q}. What they saw is forgotten, as someone wanted."),
    "pilgrim": ("guardian", "{thing}, the oldest keeper of {place}, wants to see {Q} once before they die, and has not long.",
                "{thing} sits by {Q} through a night and a day, and is content. {place} sings the old keeper home.",
                "{thing} dies on the way, far from {Q}. The {P} say the stone was waiting."),
    "eggs": ("beastfriend", "Hunters of {place} took the eggs of the {thing} from its nest; until they are back, it raids the town by night.",
             "The eggs hatch back in the nest. The {thing} keeps to its ground, and {place} sleeps.",
             "The eggs die in the cold. The {thing} does not forgive {place}."),
    "lens": ("builder", "The great lens ground in {place} must reach the tower of {Q} whole; one crack and it is sand.",
             "The great lens burns in the tower of {Q}; the light of it reaches {place} on clear nights.",
             "The great lens is broken. The tower of {Q} stays dark, and the glass-makers of {place} will not grind another."),
    "seedling": ("lorekeeper", "The old tree in the square of {place} has died; a sapling of the first grove must be carried in before the {P} lose heart.",
                 "The sapling takes in the square of {place}. The {P} hang their ribbons on it the same night.",
                 "No sapling comes. The square of {place} is bare, and the {P} take that as an answer."),
    "outlaw": ("tracker", "The outlaw {thing} robs the roads round {place} and never sleeps two nights in one camp.",
               "{thing} is brought to {place}, and the roads are safe again; the carters drink to you in every inn.",
               "{thing} is never caught. The roads round {place} belong to them now."),
    "whitebeast": ("tracker", "A white {thing} has been seen near {place}, the first in a generation; the {P} say whoever touches it is blessed, but it will leave with the season.",
                   "You touch the white {thing}, and it lets you. {place} tells the story to every child for a generation.",
                   "The white {thing} leaves the land before anyone reaches it. {place} waits another generation."),
    "runaway": ("machinist", "{thing} broke loose from its works and walks, slow and blind, straight toward {place}.",
                "{thing} stops a day short of {place}. They build a fence round it and charge to see it.",
                "{thing} walks through {place}, and does not stop."),
    "blight": ("provider", "A blight is eating the {thing} toward {place}: black stalks a day's walk wide, and wider every morning.",
               "The blight stops at the edge you held. {place} brings in its harvest, small but whole.",
               "The blight takes the fields of {place}. They eat their seed-corn that winter."),
    "core": ("prospector", "Your lander's power will not last; the {P} left a core under {place} that would feed it, if it reaches the lander whole.",
             "The core hums in your lander. It will take you home, and further.",
             "The core is cracked, and dead. Your lander will limp home on what it has."),
}
NODE_KIND = {"bride": "people", "witness": "people", "pilgrim": "lore", "eggs": "beast", "lens": "build", "seedling": "food",
             "outlaw": "people", "whitebeast": "beast", "runaway": "build", "blight": "food", "core": "build", "charge": "people"}
ESCALATE = {"eggs": ("rebuild", "The beast whose eggs died tore through {town}."),
            "blight": ("famine", "The blight took the fields of {town}."),
            "outlaw": ("ransom", "The outlaw's band took a trader on the road to {town}."),
            "runaway": ("rebuild", "The runaway engine walked through {town}.")}
GROWS = {  # changes.grows: {place}, {P}
    "bride": ["The wedding guests are already on the road.", "They have hung the lamps for the wedding."],
    "witness": ["Someone has asked after the witness at every inn.", "A stranger was seen watching the road out of {place}."],
    "pilgrim": ["The old keeper sleeps more than they wake now.", "The old keeper asked again how far it is."],
    "eggs": ["The beast came to the walls of {place} again last night.", "The eggs are cooling."],
    "outlaw": ["The outlaw's band robbed another cart.", "They say the outlaw has a new camp every night."],
    "blight": ["The blight crossed another field.", "The {P} of {place} have begun to cut their corn green."],
    "runaway": ["The runaway engine flattened a farm on its way.", "You can hear it at night from {place} now."],
}
FAMILY = {"bride": "ways", "witness": "ways", "pilgrim": "old", "eggs": "beast", "lens": "works", "seedling": "ways",
          "outlaw": "road", "whitebeast": "beast", "runaway": "works", "blight": "sick", "core": "works"}
TAGS = {  # titles.TAGS: word, stats, kinds of SOLVE, what it helps with
    "guardian": ("Guardian", ("Courage", "Endurance", "Empathy"), {"people", "wild"}, "keeping others safe on the road"),
    "tracker": ("Tracker", ("Instinct", "Perception", "Smell"), {"beast", "wild", "people"}, "following what does not want to be found"),
}

# what spreads, and how fast over which land (front steps per tile; the rest is slow going for it)
SPREAD = {
    "fire": {"grassland": 1.0, "savanna": 0.8, "forest": 1.0, "taiga": 1.0, "jungle": 1.4, "shrub": 1.0, "hills": 1.5},
    "blight": {"grassland": 1.0, "savanna": 1.0, "forest": 1.6, "taiga": 1.8, "jungle": 1.8, "shrub": 1.2, "hills": 2.0},
    "crystal": {},
    "sickness": {},
}
SLOW = {"fire": 14.0, "blight": 10.0, "crystal": 1.0, "sickness": 1.0}  # sand, ice, stone: it barely crosses them
FRONT_WORDS = {  # what it is, what its ground looks like, what it does to you, its glyph on the map
    "fire": ("the fire", "smoke stands over the land", "the burning ground scorches you", "▒"),
    "blight": ("the blight", "the land is black with the blight", "", "▒"),
    "crystal": ("the crystal tide", "the ground glitters, glassed over", "the crystal cuts your feet", "▒"),
    "sickness": ("the sickness", "the roads are empty", "", ""),
}
ROUGH = {"jungle", "swamp", "mountain", "peak", "mangrove", "glacier", "badlands", "hills"}
CARGO_RISK = {"rush": 0.4, "walk": 0.12, "stroll": 0.05, "forage": 0.06, "hunt": 0.1, "crawl": 0.0}
CHARGE_HP = {"person": 4, "cargo": 3}
HEALTH = {"person": ["near the end of their strength", "hurt", "tired and sore", "well"],
          "cargo": ["cracked through, one knock from breaking", "cracked", "scratched, but whole", "whole"]}


def _q():
    from . import questgen

    return questgen


def _near_tile(f, pos, lo: float, hi: float, kinds=None, salt: str = ""):
    """A reachable open tile lo..hi tiles from pos (of these lands, if given), the same every time."""
    w = f.world
    joined, todo = {tuple(pos)}, [tuple(pos)]  # M29: the land that runs to pos, not an island over the liquid
    while todo:
        cur = todo.pop()
        for n in w.neighbours(*cur):
            if n not in joined and w.walkable(*n) and math.dist(n, pos) <= hi * 1.6:
                joined.add(n)
                todo.append(n)
    tiles = sorted(t for t in f.near_tiles(pos, int(hi) + 1) if t in f.reach and t in joined and lo <= math.dist(t, pos) <= hi
                   and t not in w.landmarks and (kinds is None or w.biome_at(*t) in kinds))
    if not tiles:
        return None
    return tiles[sum(map(ord, salt + str(pos))) % len(tiles)]


def _travel(f, *legs) -> float:
    """Days to walk the legs (start -> a, a -> b ...), roughly, as the land goes."""
    hours = f.cost.get(legs[0], 40) * 1.3
    for a, b in itertools.pairwise(legs):
        hours += math.dist(a, b) * 2.6
    return hours / 24


def _days(f, base: int, *legs) -> int:
    """A deadline you can meet if you do not dawdle: the walk more than twice over (you will not know the way, and you
    must eat and sleep), and some days to do it in (M35: deadlines lost on day 7 of 60 were too tight)."""
    return max(base, round(_travel(f, *legs) * 2.5)) + base // 2


# --- the new troubles ------------------------------------------------------------------------------------------------

def town(f, t, add, lair) -> None:
    """The troubles of one town that come with a twist (questgen.problems, after perils.town)."""
    q = _q()
    Fix, Act, Need, Problem, have = q.Fix, q.Act, q.Need, q.Problem, q.have
    w = f.world
    p = f.people_of(t)
    P = f.name(p)
    c = f.peoples[p] if p < len(f.peoples) else None
    lv = getattr(c, "tech", 1) if c is not None else 1
    path = getattr(c, "path", "fire")
    r = rng.stream(w.seed, "twists", str(t.name))
    lang = getattr(c, "language", None)

    def person() -> str:
        return marks.cap(lang.name(r, 2, 3)) if lang is not None else "Ama"

    others = sorted((x for x in f.towns if x is not t and 8 <= math.dist(x.pos, t.pos) <= 30), key=lambda x: (math.dist(x.pos, t.pos), str(x.name)))
    with_you = Need("{who} must be there with you, whole.", ("charge",))

    def need_charge(who: str):
        return Need(with_you.text.format(who=who), ("charge",))

    if others:  # a bride to her wedding, in a town of another people if there is one
        far = next((x for x in reversed(others) if f.people_of(x) != p), others[-1])
        fp = f.people_of(far)
        bride = person()
        take = [Fix("Win her family's leave to take her", "Presence", Act("talk", "her family", t.pos), [Need(f"The {P} do not give a daughter to a stranger.", ("trust", p))]),
                Fix("Swear before her kin to bring her through", "Courage", Act("talk", "her kin", t.pos), [Need("They want a pledge they can hold.", have((f.values(p), 5)))])]
        add(Problem(("bride", t.name), f"See {bride} of {t.name} safe to her wedding in {far.name}",
                    f"{bride} of {t.name} is to marry in {far.name}; the road between is long and not safe.", 0.9, [
            Fix(f"Stand for her before the {f.name(fp)} elders", "Presence", Act("talk", "the elders", far.pos), [need_charge(bride), Need(f"The {f.name(fp)} must trust you.", ("trust", fp))]),
            Fix("Bring the gifts her groom's people ask", "Empathy", Act("bring", "the gifts", far.pos), [need_charge(bride), Need(f"The {f.name(fp)} value what is {f.values(fp)}.", have((f.values(fp), 6)))]),
            Fix("Keep the peace at the feast", "Calm", Act("talk", "the guests", far.pos), [need_charge(bride), Need(f"You must speak the {f.name(fp)} tongue.", ("know", f"tongue:{fp}"))]),
        ], twist={"days": _days(f, 12, t.pos, far.pos), "until": f"before the wedding in {far.name}",
                  "charge": {"name": bride, "kind": "person", "at": t.pos, "text": f"Take {bride} into your care",
                             "why": "Her family will not let her go with a stranger.", "take": take}}),
            "bride", p, place=t.name, P=P, Q=str(far.name), thing=bride)
    if len(others) >= 2:  # a witness the elders of another town must hear
        far = others[len(others) // 2]
        fp = f.people_of(far)
        who = person()
        take = [Fix(f"Persuade {who} to come", "Empathy", Act("talk", who, t.pos), [Need(f"{who} is afraid; they will come only with someone of their people's trust.", ("trust", p))]),
                Fix(f"Get {who} out of {t.name} unseen", "Stealth", Act("search", "a way out", t.pos), [Need("A cloak to go unseen in.", have(("soft", 4), ("pigmented", 4)))])]
        add(Problem(("witness", t.name), f"Bring {who} to speak before the elders of {far.name}",
                    f"{who} of {t.name} saw what happened, and those who did it would rather they never spoke.", 0.8, [
            Fix(f"Have {who} speak before the elders", "Presence", Act("talk", "the elders", far.pos), [need_charge(who), Need(f"The {f.name(fp)} elders hear only friends.", ("trust", fp))]),
            Fix(f"Bring {who} into the hall unseen", "Stealth", Act("search", "the hall", far.pos), [need_charge(who)]),
            Fix(f"Speak for {who} in the {f.name(fp)} tongue", "Tongues", Act("talk", "the elders", far.pos), [need_charge(who), Need("Their own tongue.", ("know", f"tongue:{fp}"))]),
        ], twist={"charge": {"name": who, "kind": "person", "hunted": True, "at": t.pos, "text": f"Take {who} into your care",
                             "why": "They will not leave home with just anyone.", "take": take}}),
            "witness", p, place=t.name, P=P, Q=str(far.name), thing=who)
    shrine = f.nearest(f.stones + f.ancient, t.pos)
    if shrine is not None and 5 <= math.dist(shrine.pos, t.pos) <= 16:  # an old keeper, to the stone before they die
        who = person()
        take = [Fix(f"Get {who}'s kin to let them go", "Empathy", Act("talk", "their kin", t.pos), [Need(f"The {P} must trust you with their oldest.", ("trust", p))]),
                Fix("Make a litter to carry them on", "Craft", Act("build", "a litter", t.pos), [Need("Poles and cord that hold.", have(("fibrous", 6), ("hard", 4)))])]
        add(Problem(("pilgrim", t.name), f"Bring old {who} of {t.name} to {shrine.name} while they live",
                    f"{who}, the oldest keeper of {t.name}, wants to see {shrine.name} once before they die.", 0.8, [
            Fix(f"Read the stone to {who}", "Tongues", Act("read", str(shrine.name), shrine.pos), [need_charge(who), Need("It is in the Ancients' signs.", ("know", "the Ancient word"))]),
            Fix(f"Sit with {who} through the night by it", "Calm", Act("wait", "a night by the stone", shrine.pos), [need_charge(who), Need("A warm night for old bones.", have(("warm", 5)))]),
            Fix(f"Sing {who} the songs of the place", "Memory", Act("wait", "by the stone", shrine.pos), [need_charge(who), Need(f"The songs are in the {P} tongue.", ("know", f"tongue:{p}"))]),
        ], twist={"days": _days(f, 10, t.pos, shrine.pos), "until": f"while {who} still lives",
                  "charge": {"name": who, "kind": "person", "frail": True, "at": t.pos, "text": f"Take old {who} into your care",
                             "why": "Their kin fear the road will kill them.", "take": take}}),
            "pilgrim", p, place=t.name, P=P, Q=str(shrine.name), thing=who)
    nesters = sorted((s for s in f.species if s.temperament != "aggressive" and s.size in ("medium", "large")
                      and set(s.biomes) & f.near(t.pos, 10)), key=lambda s: s.id)
    nest = lair(nesters[0]) if nesters else None
    if nest is not None:  # eggs taken: back to the nest before they cool
        sp = nesters[0]
        take = [Fix("Buy the eggs back from the hunters", "Presence", Act("talk", "the hunters", t.pos), [Need("They want something for them.", have((f.values(p), 5)))]),
                Fix("Take the eggs from the hunters' store by night", "Stealth", Act("search", "the hunters' store", t.pos), [Need("A bag that will not break them.", have(("soft", 5)))])]
        add(Problem(("eggs", sp.id, t.name), f"Take the eggs of the {sp.short()} back to its nest",
                    f"Hunters of {t.name} took the eggs of a {sp.short()}; it comes to the walls every night.", 0.9, [
            Fix("Lay them back in the nest unseen", "Stealth", Act("bring", "the eggs", nest), [need_charge("The eggs")]),
            Fix("Warm them in the nest until the parent takes them", "Empathy", Act("tend", "the eggs", nest), [need_charge("The eggs"), Need("They must be kept warm.", have(("warm", 5)))]),
            Fix("Stand off the parent while you put them down", "Courage", Act("bring", "the eggs", nest), [need_charge("The eggs"), Need("You must know its ground.", ("lair", sp.id))]),
        ], twist={"days": _days(f, 9, t.pos, nest), "until": "before the eggs cool",
                  "charge": {"name": "the eggs", "kind": "cargo", "frail": True, "at": t.pos, "text": f"Get the eggs of the {sp.short()} back",
                             "why": "The hunters will not give them up for nothing.", "take": take}}),
            "eggs", p, place=t.name, P=P, thing=sp.short())
    if others and (lv >= 2 or path == "growth" and lv >= 1):  # the great lens, whole, to another town's tower
        far = others[0]
        thing = "the great lens" if path != "growth" else "the great seed-pearl"
        take = [Fix(f"Pack {thing} so it will travel", "Craft", Act("build", "a crate", t.pos), [Need("Padding that takes a knock.", have(("soft", 6), ("elastic", 3)))]),
                Fix(f"Get the glass-makers to trust you with {thing}", "Presence", Act("talk", "the glass-makers", t.pos), [Need(f"The {P} must trust you.", ("trust", p))])]
        add(Problem(("lens", t.name), f"Carry {thing} of {t.name} whole to the tower of {far.name}",
                    f"{marks.cap(thing)} ground in {t.name} must reach the tower of {far.name} without a crack.", 0.8, [
            Fix(f"Set {thing} in the tower", "Craft", Act("build", "the setting", far.pos), [need_charge(marks.cap(thing)), Need("A cement that holds glass.", have(("sticky", 5)))]),
            Fix(f"Hoist {thing} up the tower", "Vigor", Act("build", "a hoist", far.pos), [need_charge(marks.cap(thing)), Need("A rope that will not snap.", have(("fibrous", 6), ("elastic", 4)))]),
        ], twist={"charge": {"name": thing, "kind": "cargo", "frail": True, "at": t.pos, "text": f"Take charge of {thing}",
                             "why": "The glass-makers do not give their work to anyone.", "take": take}}),
            "lens", p, place=t.name, P=P, Q=str(far.name), thing=thing)
    grove = _near_tile(f, t.pos, 5, 11, ("forest", "jungle", "taiga"), "grove")
    if grove is not None:  # a sapling of the first grove, carried in alive
        take = [Fix("Lift a sapling with its roots whole", "Craft", Act("dig", "a sapling", grove), [Need("A spade's edge.", have(("hard", 5), ("sharp", 4)))]),
                Fix("Find the one sapling of the old tree's line", "Perception", Act("search", "the grove", grove), [Need("You must know what grows here, to tell it.", ("know", "safe food"))])]
        add(Problem(("seedling", t.name), f"Bring a sapling of the first grove to {t.name}",
                    f"The old tree of {t.name} has died; only a sapling of the first grove can take its place.", 0.8, [
            Fix("Plant the sapling in the square", "Craft", Act("build", "the planting", t.pos), [need_charge("The sapling"), Need("Rich earth to set it in.", have(("nutritious", 5)))]),
            Fix(f"Sing it in, as the {P} do", "Tongues", Act("tend", "the sapling", t.pos), [need_charge("The sapling"), Need(f"The {P} tongue.", ("know", f"tongue:{p}"))]),
        ], twist={"days": _days(f, 10, grove, t.pos), "until": "before the sapling dries out",
                  "charge": {"name": "the sapling", "kind": "cargo", "at": grove, "text": "Lift a sapling of the first grove",
                             "why": "Only one of them is of the old tree's line.", "take": take}}),
            "seedling", p, place=t.name, P=P, thing="sapling")
    camps = [x for x in [_near_tile(f, y.pos, 2, 4, None, "camp") for y in [t] + others[:4]] if x is not None]
    if len(camps) >= 3:  # an outlaw who never sleeps twice in one camp
        who = person()
        add(Problem(("outlaw", t.name), f"Bring the outlaw {who} to justice",
                    f"The outlaw {who} and their band rob the roads round {t.name}, and never camp twice in one place.", 0.9, [
            Fix("Take them in a fight", "Vigor", Act("fight", "the outlaw", camps[0]), [Need("Their band is armed: you need a real blade.", have(("sharp", 6), ("hard", 4)))]),
            Fix("Talk them into giving themselves up", "Presence", Act("talk", "the outlaw", camps[0]), [Need(f"They will listen only to one the {P} trust.", ("trust", p))]),
            Fix("Take them asleep in their camp", "Stealth", Act("search", "the camp", camps[0]), [Need("Something to bind them with.", have(("fibrous", 5), ("elastic", 3)))]),
        ], twist={"roam": {"route": camps, "hours": 30, "what": f"the outlaw {who}", "it": "they", "loop": True}}),
            "outlaw", p, place=t.name, P=P, thing=who)
    calm = sorted((s for s in f.species if s.temperament != "aggressive" and s.size == "large" and set(s.biomes) & f.near(t.pos, 8)), key=lambda s: s.id)
    if calm:  # the white one of a herd, seen once a generation, leaving with the season
        sp = calm[0]
        tiles = [x for x in (_near_tile(f, t.pos, 3 + i, 5 + i, tuple(sp.biomes), f"white{i}") for i in range(0, 10, 2)) if x is not None]
        if len(tiles) >= 3:
            add(Problem(("whitebeast", sp.id), f"Touch the white {sp.short()} before it leaves the land",
                        f"A white {sp.short()} has been seen near {t.name}; it moves every day, and will be gone with the season.", 0.8, [
                Fix("Get close enough to touch it", "Stealth", Act("reach", f"the white {sp.short()}", tiles[0])),
                Fix("Hold out what it eats until it comes to you", "Empathy", Act("tend", f"the white {sp.short()}", tiles[0]), [Need("Something it would eat.", have(("nutritious", 5), ("sweet", 3)))]),
                Fix("Follow its calls until it lets you near", "Hearing", Act("search", "its calls", tiles[0]), [Need("You must know its kind's signs.", ("lair", sp.id))]),
            ], twist={"days": _days(f, 12, t.pos), "until": "before it leaves with the season",
                      "roam": {"route": tiles + tiles[-2:0:-1], "hours": 20, "what": f"the white {sp.short()}", "loop": True}}),
                "whitebeast", p, place=t.name, P=P, thing=sp.short())
    if lv >= 4 or path == "growth" and lv >= 3:  # a runaway engine walking toward the town
        start = _near_tile(f, t.pos, 11, 16, None, "runaway")
        if start is not None:
            route = _line(w, start, t.pos)[::2][:-1]
            what = "the runaway digger" if path != "growth" else "the runaway grown hauler"
            if len(route) >= 4:
                hours = 36
                add(Problem(("runaway", t.name), f"Stop {what} before it reaches {t.name}",
                            f"{marks.cap(what)} broke loose from its works and walks toward {t.name}.", 1.0, [
                    Fix("Cut it off from its power", "Courage", Act("cut", "its power", route[0]), [Need("Its lines carry death: something that does not.", have(("insulating", 6)))]),
                    Fix("Talk it down in its makers' words", "Intellect", Act("talk", what, route[0]), [Need("It answers only to its makers' words.", ("know", "the makers' words"))]),
                    Fix("Lead it off with a signal it follows", "Hearing", Act("lure", what, route[0]), [Need("Something that rings clear and long.", have(("resonant", 6)))]),
                ], twist={"days": max(3, len(route) * hours // 24), "until": f"before it reaches {t.name}",
                          "roam": {"route": route, "hours": hours, "what": what, "loop": False}}),
                    "runaway", p, place=t.name, P=P, thing=marks.cap(what))
    near = f.near(t.pos, 5)
    if near & {"grassland", "savanna", "shrub"} and lv >= 1:  # a blight through the fields
        start = _near_tile(f, t.pos, 8, 12, ("grassland", "savanna", "shrub", "forest"), "blight")
        if start is not None:
            land = next(b for b in ("grassland", "savanna", "shrub") if b in near)
            fields = {"grassland": "fields", "savanna": "grazing", "shrub": "gardens"}[land]
            add(Problem(("blight", t.name), f"Stop the blight before it reaches {t.name}",
                        f"A blight is eating the {fields} toward {t.name}, a little more every morning.", 0.9, [
                Fix("Burn a break ahead of it", "Vigor", Act("burn", "a break", start), [Need("Fuel that burns even green stalks.", have(("flammable", 6)))]),
                Fix("Find what it cannot grow through", "Smell", Act("search", "the blight's edge", start), [Need("You must know the plants here to see what is wrong.", ("know", "safe food"))]),
                Fix("Dust the edge with something bitter", "Craft", Act("bring", "the dust", start), [Need("Something bitter enough to stop it.", have(("bitter", 6)))]),
            ], twist={"front": {"kind": "blight", "start": start, "target": t.pos, "days": _days(f, 11, start)}}),
                "blight", p, place=t.name, P=P, thing=fields)


def dead(f) -> list:
    """The twisted troubles of a world where nobody lives (questgen.problems, with mysteries.problems)."""
    q = _q()
    Fix, Act, Need, Problem, have = q.Fix, q.Act, q.Need, q.Problem, q.have
    w = f.world
    ruins = sorted(f.ancient, key=lambda lm: (f.cost.get(lm.pos, 0), lm.pos))
    gone = getattr(w, "gone", None)
    P = str(gone.name) if gone is not None else "ones before"
    out = []
    if ruins and gone is not None and gone.tech >= 2:  # a power core, whole, from a ruin to your lander
        rn = ruins[len(ruins) // 2]
        take = [Fix("Lift the core out of its cradle", "Craft", Act("cut", "the cradle", rn.pos), [Need("Its cradle still carries a current.", have(("insulating", 5)))]),
                Fix("Wake it just enough to carry", "Intellect", Act("mend", "the core", rn.pos), [Need(f"Its controls are in the {P} signs.", ("know", "the Ancient word"))])]
        out.append((Problem(("core", str(rn.name)), f"Carry the {P} power core from {rn.name} to your lander",
                            f"Under {rn.name} the {P} left a core that would feed your lander, if it gets there whole.", 3.0, [
            Fix("Fit the core into the lander", "Intellect", Act("build", "the core's housing", w.start), [Need("The core must be with you, whole.", ("charge",)), Need("A line to carry its current.", have(("conductive", 5)))]),
            Fix("Bring it in slow, by hand", "Calm", Act("build", "the core's housing", w.start), [Need("The core must be with you, whole.", ("charge",))]),
        ], twist={"charge": {"name": "the core", "kind": "cargo", "frail": True, "at": rn.pos, "text": f"Take the core from under {rn.name}",
                             "why": "It sits in a cradle that still bites.", "take": take}}), "core", {"place": rn.name, "P": P}))
    return out


def _line(w, a, b) -> list[tuple[int, int]]:
    """Walkable tiles on a straight line from a to b (what walks blind walks straight)."""
    n = max(1, int(max(abs(b[0] - a[0]), abs(b[1] - a[1]))))
    out = []
    for i in range(n + 1):
        t = (round(a[0] + (b[0] - a[0]) * i / n), round(a[1] + (b[1] - a[1]) * i / n))
        if w.walkable(*t) and t not in out:
            out.append(t)
    return out


def shape(f, pr) -> None:
    """The old troubles that are a race or a front get their twist (questgen.problems, for every problem)."""
    kind = pr.key[0]
    if getattr(pr, "twist", None):
        return
    goal = next((fx.act.pos for fx in pr.fixes if fx.act.pos), None)
    town = next((t for t in f.towns if str(t.name) == str(pr.place)), None)
    home = town.pos if town is not None else goal
    if kind == "wager" and goal is not None and home is not None:
        pr.twist = {"days": _days(f, 12, home, goal, home), "until": "before the moon turns"}
    elif kind == "ransom" and goal is not None:
        pr.twist = {"days": _days(f, 10, goal), "until": "before the robbers stop waiting"}
    elif kind == "serum" and home is not None:
        pr.twist = {"days": _days(f, 10, home), "until": "before the wards are full"}
    elif kind == "trapped" and goal is not None:
        pr.twist = {"days": _days(f, 9, goal), "until": "while they still knock"}
    elif kind == "eruption" and home is not None:
        pr.twist = {"days": _days(f, 14, home), "until": "before the mountain wakes"}
    elif kind == "moonfall" and home is not None:
        pr.twist = {"days": _days(f, 16, home), "until": "before the moon comes down"}
    elif kind == "wildfire" and home is not None:
        land = ("forest", "jungle", "taiga", "savanna", "grassland", "shrub")
        start = _near_tile(f, home, 7, 11, land, "fire")
        if start is not None:
            pr.twist = {"front": {"kind": "fire", "start": start, "target": home, "days": _days(f, 9, start)}}
    elif kind == "pandemic" and home is not None and len(f.towns) >= 3:
        last = max(f.towns, key=lambda x: (math.dist(x.pos, home), str(x.name)))
        pr.twist = {"front": {"kind": "sickness", "start": home, "target": last.pos, "days": _days(f, 16, last.pos)}}
    elif kind == "crystal" and goal is not None and not f.towns:
        pr.twist = {"front": {"kind": "crystal", "start": goal, "target": f.world.start, "days": _days(f, 12, goal)}}


# --- playing it (saga.SagaPlay calls these) -----------------------------------------------------------------------------

def of(play) -> dict:
    return getattr(play.saga.problem, "twist", None) or {}


def begin(play) -> None:
    """The run's side of the twist: when the clock started."""
    st = play.state
    if not isinstance(getattr(st, "twist", None), dict):
        st.twist = {}
    if of(play) and "start" not in st.twist:
        st.twist["start"] = st.turn
        for ch in (of(play).get("charge"), of(play).get("choice")):  # M24: where the choice is to be made, too
            _show_way(play, ch)


def _show_way(play, ch) -> None:
    """Who brings you the trouble tells you where to go first: the way to a town or a ruin, which way to a place on the land."""
    st = play.state
    if not ch or not isinstance(getattr(st, "knowledge", None), list):
        return
    at = tuple(ch["at"])
    if at in play.world.landmarks:
        key = f"gossip:{at[0]},{at[1]}"
        if key not in st.knowledge:
            st.knowledge.append(key)
    else:
        from . import mind

        mind.hear(st, at, tuple(st.pos) if st.pos else tuple(play.world.start))


def _elapsed(play) -> float:
    st = play.state
    return max(0.0, (st.turn - st.twist.get("start", st.turn)) / 24)


def deadline(play) -> int | None:
    """The turn by which it must be done, or None."""
    tw = of(play)
    days = tw.get("days") or tw.get("front", {}).get("days")
    if not days:
        return None
    return play.state.twist.get("start", play.state.turn) + int(days) * 24


def days_left(play) -> int | None:
    end = deadline(play)
    if end is None:
        return None
    return max(0, math.ceil((end - play.state.turn) / 24))


def overdue(play) -> bool:
    end = deadline(play)
    return end is not None and play.state.turn >= end and not play.won()


# -- the front --
class Front:
    """How far the front has to go to reach each tile (Dijkstra, in front steps), and how fast it goes."""

    def __init__(self, world, fr: dict) -> None:
        self.kind = fr["kind"]
        self.target = tuple(fr["target"])
        start = tuple(fr["start"])
        weights, slow = SPREAD[self.kind], SLOW[self.kind]
        self.dist: dict[tuple[int, int], float] = {start: 0.0}
        self.prev: dict[tuple[int, int], tuple[int, int]] = {}
        heap = [(0.0, start)]
        while heap:
            d, (x, y) = heapq.heappop(heap)
            if d > self.dist.get((x, y), 1e9):
                continue
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    n = (x + dx, y + dy)
                    if (dx or dy) and world.inside(*n) and world.walkable(*n):
                        step = weights.get(world.biome_at(*n), slow) * math.hypot(dx, dy)
                        if n in world.river_at and self.kind == "fire":
                            step += 3
                        if d + step < self.dist.get(n, 1e9):
                            self.dist[n] = d + step
                            self.prev[n] = (x, y)
                            heapq.heappush(heap, (d + step, n))
        self.speed = self.dist.get(self.target, 20.0) / (int(fr["days"]) + 1)  # a day's worth has spread when you land

    def reach(self, days: float) -> float:
        return self.speed * (days + 1)

    def covers(self, tile, days: float) -> bool:
        d = self.dist.get(tuple(tile))
        return d is not None and d <= self.reach(days) + 1e-6

    def edge(self, days: float):
        """Where it will come next on its way to the target: the first open tile from its edge toward the target."""
        t, ahead = self.target, self.target
        line = []
        while t in self.prev:
            line.append(t)
            t = self.prev[t]
        for tile in line:  # from the target back toward where it began
            if self.dist[tile] <= self.reach(days) + 1e-6:
                break
            ahead = tile
        return ahead


def front(play):
    tw = of(play)
    if "front" not in tw:
        return None
    if getattr(play, "_front", None) is None:
        play._front = Front(play.world, tw["front"])
    return play._front


def tick(play) -> None:
    """The goal moves: a target to its stop of the hour, a front's stand to where it will come next."""
    tw = of(play)
    goal = play.saga.nodes[play.saga.goal]
    if "roam" in tw:
        goal.pos = stop_pos(play)
    fr = front(play)
    if fr is not None and fr.kind != "sickness":
        goal.pos = fr.edge(_elapsed(play))


# -- the target that moves --
def stop(play) -> int:
    ro = of(play)["roam"]
    n = int(_elapsed(play) * 24 // ro["hours"])
    route = ro["route"]
    return n % len(route) if ro.get("loop") else min(n, len(route) - 1)


def stop_pos(play, k: int | None = None):
    route = of(play)["roam"]["route"]
    k = stop(play) if k is None else k
    return tuple(route[k % len(route)])


def located(play, pos) -> bool | None:
    """Whether you know where the moving target is now (None: this is not about it)."""
    tw = of(play)
    fr = front(play)
    if fr is not None and fr.kind != "sickness" and not play.won() and tuple(pos) == play.saga.nodes[play.saga.goal].pos:
        return True  # its smoke, its glitter, its black stalks are seen from far off
    if "roam" not in tw or play.won() or tuple(pos) != stop_pos(play):
        return None
    return play.state.twist.get("seen") == _stop_id(play)


def _stop_id(play) -> int:
    ro = of(play)["roam"]
    return int(_elapsed(play) * 24 // ro["hours"])


def _since(play) -> int:
    """Hours since the target came to where it is."""
    ro = of(play)["roam"]
    return int(_elapsed(play) * 24 % ro["hours"])


def arrive(scene) -> list[str]:
    """You came somewhere: what you learn of the moving target, the sickness in a town, how your charge bears up."""
    play = getattr(scene, "saga", None)
    if play is None or play.won() or scene.state.over:
        return []
    tw, st, out = of(play), scene.state, []
    pos = tuple(scene.pos)
    lm = scene.world.landmarks.get(pos)
    if "roam" in tw:
        ro = tw["roam"]
        what = ro["what"]
        now, sid = stop_pos(play), _stop_id(play)
        if math.dist(now, pos) <= 3:
            if st.twist.get("seen") != sid:
                way = scene.world.bearing(pos, now)
                out.append(f"There: {what}, {'to the ' + way if way else 'right here'}. {marks.cap(ro.get('it', 'it'))} {'have' if ro.get('it') == 'they' else 'has'} not seen you.")
            st.twist["seen"] = sid
        elif lm is not None and lm.kind in ("village", "town"):
            it = ro.get("it", "it")
            out.append(f"Word in {lm.name}: {what} was seen at {scene.place_label(now)}, {_ago(_since(play))}."
                       + (f" They say {it} move{'s' * (it == 'it')} on every {ro['hours']} hours or so." if "told" not in st.twist else ""))
            st.twist["seen"], st.twist["told"] = sid, True
        else:
            k = stop(play)
            last = stop_pos(play, k - 1) if (ro.get("loop") or k > 0) else None
            if last is not None and math.dist(last, pos) <= 1.5 and sid > 0:
                if _since(play) < 24:
                    out.append(f"Fresh tracks: {what} was here not a day ago, and went {scene.world.bearing(pos, now) or 'on'}, "
                               f"toward {scene.place_label(now)}.")
                    st.twist["seen"] = sid
                else:
                    out.append(f"Old tracks of {what}, too faded to follow.")
    fr = front(play)
    if fr is not None and fr.kind == "sickness" and lm is not None and lm.kind in ("village", "town") and fr.covers(pos, _elapsed(play)):
        key = f"sick-town:{lm.name}"
        if key not in st.claimed:
            st.claimed.append(key)
            out.append(f"The sickness is in {lm.name}: shut doors, a cart of the dead at the gate.")
            from . import deeds

            r = rng.stream(st.event_seed, "twist-sick", str(st.turn))
            if r.random() < 0.3 and not deeds.ill(st):
                deeds.fever(st, r)
                out.append("By evening you are burning too.")
    return out


def _ago(hours: int) -> str:
    return "within the hour" if hours < 1 else f"{hours} hour{'s' * (hours != 1)} ago" if hours < 24 else "more than a day ago"


# -- the charge --
def charge(st) -> dict | None:
    ch = getattr(st, "twist", {}).get("charge")
    return ch if ch and ch.get("hp", 0) > 0 else None


def take(play, node, scene) -> list[str]:
    """The charge step is done: it is in your care now."""
    ch = of(play).get("charge")
    if not ch:
        return []
    hp = CHARGE_HP[ch["kind"]] - (1 if ch.get("frail") else 0)
    play.state.twist["charge"] = {"name": str(ch["name"]), "kind": ch["kind"], "hp": hp, "max": hp, "frail": bool(ch.get("frail")),
                                  "hunted": bool(ch.get("hunted")), "fed": 0.0, "node": node.id}
    name = marks.cap(str(ch["name"]))
    if ch["kind"] == "person":
        return [f"{name} is in your care now. {'They are frail: go gently, and they will slow you.' if ch.get('frail') else 'They will eat from your bag and walk at your side.'}"]
    return [f"{name} is in your care now. {'Rough ground and haste will break it.' if ch.get('frail') else 'Go carefully over rough ground.'}"]


def charge_ok(play) -> bool:
    return charge(play.state) is not None


def charge_text(st) -> str:
    ch = charge(st)
    if ch is None:
        return ""
    words = HEALTH[ch["kind"]]
    k = min(len(words) - 1, round(ch["hp"] / max(1, ch["max"]) * (len(words) - 1)))
    return f"{marks.cap(ch['name'])}, {words[k]}"


def hurt_charge(scene, n: int, why: str) -> list[str]:
    """Harm to what you carry or guard; at nothing left it is lost, and so is the step of taking it."""
    st = scene.state
    ch = charge(st)
    if ch is None:
        return []
    ch["hp"] = max(0, ch["hp"] - n)
    name = marks.cap(ch["name"])
    if ch["hp"] > 0:
        return [f"{why} {name} is {HEALTH[ch['kind']][min(3, ch['hp'] - 1)]} now."]
    return [why] + lose_charge(scene)


def lose_charge(scene) -> list[str]:
    st = scene.state
    ch = st.twist.get("charge") or {}
    ch["hp"] = 0
    play = getattr(scene, "saga", None)
    name = marks.cap(str(ch.get("name", "what you carried")))
    out = [f"{name} is lost to you: dead on the road." if ch.get("kind") == "person" else f"{name} is lost, broken past mending."]
    if play is not None:
        nid = ch.get("node")
        node = play.saga.nodes.get(nid)
        if node is not None:
            if nid in st.saga_cleared:
                st.saga_cleared.remove(nid)
            for i in range(len(node.ways)):
                if f"{nid}:{i}" not in st.saga_closed_ways:
                    st.saga_closed_ways.append(f"{nid}:{i}")
        st.journal.append(f"Lost {ch.get('name', 'the charge')}.")
        from . import deeds

        deeds.did(st, "lost_charge")
    return out


def factor(scene) -> float:
    """Someone walking at your side slows you; the frail more."""
    ch = charge(scene.state)
    if ch is None or ch["kind"] != "person":
        return 1.0
    return 1.25 if ch.get("frail") else 1.1


def on_tile(scene, tile, pace: str, step: float) -> list[str]:
    """A tile of the way: your charge eats, knocks, tires; the front burns or cuts you."""
    from . import transport

    st = scene.state
    out: list[str] = []
    play = getattr(scene, "saga", None)
    if play is None or play.won():
        return out
    r = rng.stream(st.event_seed, "twist-tile", f"{tile[0]},{tile[1]}:{st.turn}")
    ch = charge(st)
    rough = scene.world.biome_at(*tile) in ROUGH
    if ch is not None:
        if ch["kind"] == "person":
            ch["fed"] = ch.get("fed", 0.0) + step
            if ch["fed"] >= 8:
                ch["fed"] -= 8
                if st.food > 0:
                    st.food -= 1
                else:
                    out += hurt_charge(scene, 1, f"There is nothing to share with {ch['name']}.")
            if ch.get("frail") and rough and pace == "rush" and r.random() < 0.3:
                out += hurt_charge(scene, 1, f"You push {ch['name']} too hard over the {scene.world.biome_at(*tile)}.")
        elif rough:
            risk = 0.03 if pace in transport.PASSENGER else CARGO_RISK.get(pace, 0.12) * (1.5 if ch.get("frail") else 1.0)
            if r.random() < risk:
                out += hurt_charge(scene, 1, f"{marks.cap(ch['name'])} knocks against the rock of the {scene.world.biome_at(*tile)}.")
    fr = front(play)
    if fr is not None and fr.kind in ("fire", "crystal") and fr.covers(tile, _elapsed(play)) and st.hp > 1 and r.random() < 0.5:
        st.hp -= 1
        out.append(f"{marks.cap(FRONT_WORDS[fr.kind][2])}. {marks.change('health', -1)}")
        if ch is not None:
            out += hurt_charge(scene, 1, f"{marks.cap(ch['name'])} suffers it too.")
    return out


def shared_wound(scene, n: int) -> list[str]:
    """A heavy blow to you may fall on the one you guard (cycle.wound)."""
    ch = charge(scene.state)
    if ch is None or n < 3:
        return []
    r = rng.stream(scene.state.event_seed, "twist-wound", str(scene.state.turn))
    if r.random() < (0.5 if ch["kind"] == "person" else 0.35):
        return hurt_charge(scene, 1, f"{marks.cap(ch['name'])} is caught in it too.")
    return []


# -- what the text says --
def line(scene) -> str:
    """A sentence in the view: the front in sight, the moving target close."""
    play = getattr(scene, "saga", None)
    if play is None or play.won():
        return ""
    pos = tuple(scene.pos)
    fr = front(play)
    if fr is not None and fr.kind != "sickness":
        days = _elapsed(play)
        if fr.covers(pos, days):
            return f"You stand on ground {FRONT_WORDS[fr.kind][0]} has taken."
        near = [t for t in _ring(pos, 9) if fr.covers(t, days)]
        if near:
            t = min(near, key=lambda x: (math.dist(x, pos), x))
            return f"{marks.cap(FRONT_WORDS[fr.kind][1])} to the {scene.world.bearing(pos, t) or 'side'}: {FRONT_WORDS[fr.kind][0]}, {_off(math.dist(t, pos))} and coming."
    if "roam" in of(play):
        now = stop_pos(play)
        if math.dist(now, pos) <= 4 and scene.knows_tile(now):
            play.state.twist["seen"] = _stop_id(play)
            way = scene.world.bearing(pos, now)
            return f"{'Off to the ' + way if way else 'Close by'}, {of(play)['roam']['what']} moves."
    return ""


def _off(tiles: float) -> str:
    hours = round(tiles * 2)
    return "a short walk off" if hours <= 2 else f"about {hours} hours' walk off"


def _ring(pos, r: int):
    x, y = pos
    return [(x + dx, y + dy) for dx in range(-r, r + 1) for dy in range(-r, r + 1) if 0 < math.hypot(dx, dy) <= r]


def status(play, scene=None) -> list[str]:
    """What the twist says about where you stand: days left, the charge, the target, the front."""
    if play.won():
        return []
    tw, st, out = of(play), play.state, []
    left = days_left(play)
    if left is not None:
        out.append(f"⧗ {left} day{'s' * (left != 1)} left, {tw.get('until') or 'before ' + FRONT_WORDS[tw['front']['kind']][0] + ' reaches ' + _target_name(play, scene)}.")
    if "charge" in tw:
        ch = st.twist.get("charge")
        if ch and ch.get("hp", 0) > 0:
            out.append(f"In your care: {charge_text(st)}.")
        elif ch:
            out.append(f"You lost {ch['name']}.")
        else:
            out.append(f"Not yet in your care: {tw['charge']['name']}.")
    if "roam" in tw:
        what = tw["roam"]["what"]
        if st.twist.get("seen") == _stop_id(play):
            where = scene.place_label(stop_pos(play)) if scene is not None else "where you last learnt"
            out.append(f"You know where {what} is now: {where}.")
        elif "seen" in st.twist:
            out.append(f"{marks.cap(what)} has moved on since you last knew where it was: ask in the towns, or find its tracks.")
        else:
            out.append(f"Nobody has told you yet where {what} is: ask in the towns.")
    fr = front(play)
    if fr is not None:
        word = FRONT_WORDS[fr.kind][0]
        if fr.kind == "sickness":
            n = sum(1 for t in scene.world.settlements if fr.covers(t.pos, _elapsed(play))) if scene is not None else 0
            out.append(f"{marks.cap(word)} is in {n} town{'s' * (n != 1)} now.")
        else:
            out.append(f"{marks.cap(word)} has taken {sum(1 for d in fr.dist.values() if d <= fr.reach(_elapsed(play)))} tiles of land; meet it where it comes next.")
    from . import inquiry, people, strange, timing, works
    from .sim import quests as sim_quests

    out += sim_quests.status(scene, play)  # M44: where the living world stands on it
    return out + inquiry.board(play, scene) + works.status(play, scene) + timing.status(play, scene) + people.status(play, scene) + strange.status(play, scene)  # M24: suspects, the two stories, the side you took; M25: the work


def _target_name(play, scene) -> str:
    fr = front(play)
    lm = play.world.landmarks.get(fr.target) if fr is not None else None
    if lm is not None:
        return str(lm.name)
    return "your lander" if fr is not None and fr.target == tuple(play.world.start) else "it"


def map_glyph(ws, pos) -> tuple[str, str] | None:
    """The front's ground on the map, where you have seen the land."""
    play = getattr(ws, "saga", None)
    if play is None or play.won():
        return None
    fr = front(play)
    if fr is None or fr.kind == "sickness" or not fr.covers(pos, _elapsed(play)):
        return None
    return FRONT_WORDS[fr.kind][3], "Mk"
