"""Perils (Carlo, 2026-12-19, his own list): a wager nobody can win, power running out, a cruel god, people changing into
something else, a secret cult, a sickness over the whole land, a mountain waking, stars falling, people trapped in ice,
sand, rock or cellars, a creature far from where it belongs, the monster of the marsh (or wood, or desert), a dead kin
brought back from its bones, a moon coming down, and the black star that bends time (alien.Planet.hole).

Each is read from the planet: its towns and their age (tech.py), its land, its beasts, its past (genesis.py: volcanoes, kins
that died out), its sky (moons, a black hole). `town(f, t, add)` gives the perils of one town, `world(f, add)` those of the
whole land (once a planet). Their stories, kinds of node, what they grow into, their words on the road and their causes
(`CHAINS`, read by causes.Chains) are merged into questgen, cycle, deeds, changes and causes like those of troubles.py.
"""

from __future__ import annotations

import math

# kind -> (title tag, stake, win, lose)
STORIES = {
    "wager": ("gambler", "A rich {P} of {place} has bet the town that nobody can fetch the {thing} and be back before the moon turns.",
              "You walk into {place} with the {thing} held high. The bettor pays, and the {P} drink to the stranger for a week.",
              "The moon turns before you are back. The bettor laughs, and {place} pays him what it owed."),
    "energy": ("machinist", "The {thing} that feed the engines of {place} are running out; one district goes dark every week.",
               "The engines of {place} run again, on something that will not run out so soon.",
               "The last engine of {place} stops. The {P} go back to doing by hand what they had forgotten how to do."),
    "god": ("godslayer", "The {P} of {place} live under {thing}, that takes what it likes and kills for sport. They call it god.",
            "{thing} troubles {place} no more. The {P} take down its shrine, slowly, as if it might still be watching.",
            "{thing} still takes what it likes from {place}, and now it takes more: you made it angry."),
    "mutation": ("healer", "The {P} of {place} are changing: skin, eyes, temper. The changed ones no longer know their own.",
                 "The changing stops in {place}. Those who changed do not change back, but they know their own again.",
                 "{place} is left to the changed. The others are gone, and nobody goes near it."),
    "cult": ("unmasker", "People vanish from {place} on the nights the {thing} is honoured, and nobody will say where they go.",
             "The cult of {place} is broken; those it took come home, thin and silent, but home.",
             "The cult of {place} grows in the dark, until it is the town."),
    "pandemic": ("healer", "A sickness walks the roads from town to town; it began near {place}, and it is everywhere now.",
                 "The sickness burns out. The roads fill again, and every town has a name it will not forget, and yours.",
                 "The sickness takes one town in three. The roads stay empty for a generation."),
    "eruption": ("warden", "The mountain over {place} smokes and the ground shakes; the {P} say it will wake before the season ends.",
                 "The mountain wakes, but {place} is ready: its people watch the fire come down where you sent it.",
                 "The mountain wakes and {place} is under its ash."),
    "meteor": ("starwatcher", "Stars fall on the land round {place}: each night another field burns, and last night a house.",
               "The falling stars pass. {place} keeps a piece of one over its gate, and your name beside it.",
               "The stars keep falling on {place} until there is nothing left to hit."),
    "trapped": ("pathfinder", "Folk of {place} are trapped {thing}; their knocking still comes through, weaker every day.",
                "You bring them out {thing}, one by one, into the light. {place} feasts them, and you.",
                "The knocking from {thing} stops. {place} raises a stone for them."),
    "stray": ("beastfriend", "A {thing} has come into {place}, far from any land of its kind: lost, frightened, and breaking what it touches.",
              "The {thing} goes home. The {P} of {place} watch it go and are sorry, a little, to see it leave.",
              "The {thing} dies in {place}, far from home; the {P} burn it and say it was a sign."),
    "monster": ("slayer", "The {P} of {place} will not go into the {thing} any more: something lives there that takes those who do.",
                "The {thing} round {place} is only a {thing} again. The children go in for berries, and come out.",
                "The {thing} round {place} keeps its monster, and its dead."),
    "revive": ("scholar", "A scholar of {place} has found the bones of the {thing}, a kin dead for an age, and wants it to walk again.",
               "The {thing} walks again, the first in an age. {place} comes out to see it, and so does the whole land.",
               "The bones of the {thing} go back into the dark. The scholar of {place} burns his notes."),
    "moonfall": ("starwatcher", "The moon {thing} grows larger every night; the tides climb into {place} and the ground will not stay still.",
                 "{thing} goes back to its old road in the sky. The tides of {place} fall back, and the {P} sleep again.",
                 "{thing} comes closer every night. The {P} leave {place} for the high ground, and do not come back."),
    "hole": ("seeker", "Since the black star {thing} came round, the clocks of {place} disagree: an hour in the low town is a day on the hill.",
             "The hours of {place} run together again. The {P} set their clocks by the one you made.",
             "Time in {place} runs as it likes now. Children there grow old before their parents."),
}
NODE_KIND = {"wager": "wild", "energy": "build", "god": "beast", "mutation": "sick", "cult": "people", "pandemic": "sick",
             "eruption": "wild", "meteor": "weather", "trapped": "wild", "stray": "beast", "monster": "beast", "revive": "lore",
             "moonfall": "weather", "hole": "lore"}
ESCALATE = {"energy": ("famine", "When the engines of {town} stopped, the cold-stores and the mills stopped with them."),
            "pandemic": ("fever", "The sickness never left {town}: now it is a fever there."),
            "eruption": ("famine", "The ash of the mountain lies on the fields of {town}."),
            "cult": ("exile", "{town} turned on anyone the cult had touched."),
            "mutation": ("exile", "{town} drove the changed ones out."),
            "meteor": ("rebuild", "A falling star burned half of {town}.")}
GROWS = {
    "energy": ["Another district of {place} has gone dark.", "The engines of {place} run one day in two now."],
    "god": ["It took a whole herd from {place} last night.", "The {P} of {place} have started offering it their young."],
    "mutation": ["Three more changed in {place} this week.", "The changed of {place} have begun to gather at night."],
    "cult": ["Two more are gone from {place}.", "The cult's sign is painted on the elder's door in {place}."],
    "pandemic": ["The sickness has reached another town.", "The roads are empty: only the carts of the dead move."],
    "eruption": ["Ash falls on {place} every morning now.", "A crack has opened in the street of {place}; it smokes."],
    "meteor": ["Another star came down near {place} last night.", "The {P} of {place} sleep in the cellars now."],
    "trapped": ["The knocking is weaker.", "Only one of them still knocks."],
    "moonfall": ["The tide came into the square of {place} last night.", "The moon fills a quarter of the sky now."],
    "hole": ["The clocks of {place} are a day apart now.", "Some who went down to the low town have not come back up yet."],
    "wager": ["The bettor of {place} has doubled the stake.", "Half the moon is gone."],
}
FAMILY = {"wager": "ways", "energy": "works", "god": "old", "mutation": "sick", "cult": "ways", "pandemic": "sick", "eruption": "old",
          "meteor": "old", "trapped": "road", "stray": "beast", "monster": "beast", "revive": "old", "moonfall": "old", "hole": "old"}
TAGS = {  # titles.TAGS: word, stats, kinds of SOLVE, what it helps with
    "gambler": ("Gambler", ("Luck", "Endurance", "Presence"), {"people", "wild"}, "long odds and wagers"),
    "godslayer": ("Godslayer", ("Courage", "Presence", "Vigor"), {"beast", "lore", "people"}, "the mighty and the cruel"),
    "unmasker": ("Unmasker", ("Perception", "Stealth", "Intellect"), {"people", "lore"}, "secrets and lies"),
    "starwatcher": ("Starwatcher", ("Intellect", "Perception", "Memory"), {"lore", "weather"}, "the sky and what falls from it"),
}
FUELS = {"fire": "coal seams", "growth": "feeding-grounds of the grown engines"}
TRAPS = {"glacier": "in the ice", "tundra": "in the ice", "desert": "under the sand", "badlands": "under the sand",
         "mountain": "behind a rockfall", "peak": "behind a rockfall"}
LAIRS = ("swamp", "mangrove", "forest", "jungle", "taiga", "desert", "badlands")


def _q():
    from . import questgen

    return questgen


def _tile(f, pos, kinds: tuple[str, ...], radius: int = 8):
    """The nearest tile of these lands you can walk to."""
    w = f.world
    tiles = [t for t in f.near_tiles(pos, radius) if t in f.reach and w.biome_at(*t) in kinds]
    return min(tiles, key=lambda t: (math.dist(t, pos), t)) if tiles else None


def town(f, t, add) -> None:
    """The perils of one town (questgen.problems, after troubles.town)."""
    q = _q()
    Fix, Act, Need, Problem, have = q.Fix, q.Act, q.Need, q.Problem, q.have
    w = f.world
    n = len(f.peoples)
    p = f.people_of(t)
    P = f.name(p)
    c = f.peoples[p] if p < len(f.peoples) else None
    lv = getattr(c, "tech", 1) if c is not None else 1
    path = getattr(c, "path", "fire")
    near = f.near(t.pos, 4)
    others = [x for x in f.towns if x is not t]
    ruin = f.nearest(f.ancient, t.pos)

    if others and lv >= 1:  # a wager: the farthest town you can walk to, and back
        far = max(others, key=lambda x: (f.cost.get(x.pos, 0), str(x.name)))
        token = f"bell-rope of {far.name}" if lv <= 2 else f"stamp of the post-house of {far.name}"
        add(Problem(("wager", t.name), f"Win the wager of {t.name}: fetch the {token}",
                    f"A rich {P} of {t.name} bets that nobody can bring back the {token} from the far end of the land in time.", 0.8, [
            Fix(f"Make the whole journey to {far.name} and back", "Endurance", Act("bring", f"the {token}", far.pos),
                [Need("The way is long: you need food that keeps.", have(("nutritious", 6))), Need("And something to sleep warm on the way.", have(("warm", 5)))]),
            Fix("Take the old short way the elders speak of", "Instinct", Act("bring", f"the {token}", far.pos),
                [Need("Only the old ones remember it.", ("know", "the ford"))]),
            Fix(f"Get the people of {far.name} to send it ahead by their own runners", "Presence", Act("talk", "the runners", far.pos),
                [Need("They run only for friends.", ("trust", f.people_of(far)))]),
        ]), "wager", p, place=t.name, P=P, thing=token)
    if lv >= 2:  # the power runs out
        fuel = FUELS.get(path, FUELS["fire"])
        hill = _tile(f, t.pos, ("mountain", "hills", "badlands"), 10) or t.pos
        rivers = [tile for tile in f.near_tiles(t.pos, 3) if tile in w.river_at and tile in f.reach]
        fixes = [Fix("Find a new seam in the hills", "Perception", Act("search", "the hills", hill), [Need("The rock must be broken open.", have(("hard", 6), ("sharp", 4)))]),
                 Fix("Teach them an engine that wastes less", "Intellect", Act("teach", "a better engine", t.pos),
                     [Need("You must know how their engines were made.", ("know", "the makers' words")), Need("And bring something that carries a current.", have(("conductive", 6)))]),
                 Fix("Get the town to share out what is left", "Presence", Act("talk", "the works-masters", t.pos), [Need(f"The {P} must trust you.", ("trust", p))])]
        if rivers:
            fixes.append(Fix("Build a mill on the river to drive the works", "Craft", Act("build", "a mill", rivers[0]),
                             [Need("A wheel needs strong, springy wood.", have(("fibrous", 6), ("elastic", 4)))]))
        add(Problem(("energy", t.name), f"Find the power {t.name} needs", f"The {fuel} that feed the engines of {t.name} are nearly spent.", 1.2, fixes),
            "energy", p, place=t.name, P=P, thing=fuel)
    big = sorted((s for s in f.hunters if s.size == "large" and set(s.biomes) & f.near(t.pos, 8)), key=lambda s: s.id)
    if big or lv >= 4:  # a cruel god: the greatest beast of the land, or an engine that thinks itself one
        if big:
            sp = big[0]
            name = f"the great {sp.short()}"
            fixes = [Fix("Stand against it at its lair", "Courage", Act("fight", name, f.town_pos(p) or t.pos), [Need("You must find where it lairs.", ("lair", sp.id)), Need("And carry a blade worth the name.", have(("sharp", 7), ("hard", 5)))]),
                     Fix("Put it to sleep with a drugged offering", "Craft", Act("bring", "the offering", t.pos), [Need("It must sleep deep.", have(("numbing", 7))), Need("And the offering must smell sweet to it.", have(("scented", 5)))])]
        else:
            name = "the engine that calls itself god"
            fixes = [Fix("Talk it down in its makers' words", "Intellect", Act("talk", name, t.pos), [Need("It answers only to its makers' words.", ("know", "the makers' words"))]),
                     Fix("Cut it off from its power", "Courage", Act("cut", "its cables", t.pos), [Need("Its cables carry death: you need something that does not.", have(("insulating", 7)))])]
        fixes += [Fix(f"Show the {P} that it bleeds like anything else", "Presence", Act("talk", "the town", t.pos),
                      [Need(f"The {P} must trust you before they doubt their god.", ("trust", p)), Need("And hear it in their own tongue.", ("know", f"tongue:{p}"))]),
                  Fix("Pay it what it asks, one last time, and lead it away", "Empathy", Act("bring", "the tribute", t.pos),
                      [Need("It wants what the town prizes most.", have((f.values(p), 7)))])]
        add(Problem(("god", t.name), f"Free {t.name} from {name}", f"The {P} of {t.name} live in fear of {name}, which they call god.", 0.8, fixes),
            "god", p, place=t.name, P=P, thing=name)
    toxic = [pl for pl in f.plants_near(t.pos, 4) if not pl.edible]
    if lv >= 3 or ruin is not None and math.dist(ruin.pos, t.pos) <= 10 or toxic:  # changing into something else
        add(Problem(("mutation", t.name), f"Stop the change that is taking {t.name}", f"The {P} of {t.name} are changing, and the changed turn on their own.", 0.9, [
            Fix("Find what is changing them", "Smell", Act("search", "the town", t.pos), [Need("You must know what is safe to eat here, to see what is not.", ("know", "safe food"))]),
            Fix("Brew something that stops it", "Intellect", Act("bring", "the cure", t.pos), [Need("It must heal deep.", have(("healing", 7))), Need("And work slowly in the body.", have(("fermentable", 4)))]),
            Fix("Bind the changed ones and keep them safe", "Calm", Act("tend", "the changed", t.pos), [Need("Bonds that hold without cutting.", have(("fibrous", 6), ("elastic", 4)))]),
            Fix("Lead the whole ones away", "Presence", Act("talk", "the town", t.pos), [Need(f"The {P} must trust you to leave their homes.", ("trust", p))]),
        ]), "mutation", p, place=t.name, P=P)
    worship = "the Ancients' door" if ruin is not None else (f"the {f.hunters[0].short()}" if f.hunters else "the ship in the sky")
    meet = ruin.pos if ruin is not None and math.dist(ruin.pos, t.pos) <= 12 else t.pos
    add(Problem(("cult", t.name), f"Find the secret cult of {t.name}", f"People vanish from {t.name} on the nights {worship} is honoured.", 0.9, [
        Fix("Join them and learn their secret", "Stealth", Act("search", "the cult's meeting", meet),
            [Need("They speak an old form of the tongue.", ("know", f"tongue:{p}")), Need("And you must come robed, soft-footed.", have(("soft", 5)))]),
        Fix("Find where they meet", "Perception", Act("search", "the cellars", t.pos), [Need("The cellars are dark.", have(("glowing", 5)))]),
        Fix("Turn the town against them", "Presence", Act("talk", "the elders", t.pos), [Need(f"The {P} must trust you over their own.", ("trust", p))]),
    ]), "cult", p, place=t.name, P=P, thing=worship)
    land = next((b for b in near if b in TRAPS), None)
    where = TRAPS[land] if land else (f"in the cellars of {ruin.name}" if ruin is not None and math.dist(ruin.pos, t.pos) <= 10 else None)
    if where:  # folk trapped in ice, sand, rock or the Ancients' cellars
        spot = _tile(f, t.pos, (land,), 6) if land else ruin.pos
        spot = spot or t.pos
        fixes = [Fix("Dig them out", "Endurance", Act("dig", "them out", spot), [Need("You need a hard, sharp tool.", have(("hard", 6), ("sharp", 4)))]),
                 Fix("Find them by their knocking", "Hearing", Act("search", "the knocking", spot), [Need("You need something that rings back to it.", have(("resonant", 5)))])]
        if where == "in the ice":
            fixes.append(Fix("Melt a way in to them", "Craft", Act("burn", "a way in", spot), [Need("A fire that burns on ice.", have(("flammable", 6), ("oily", 4)))]))
        elif where == "under the sand":
            fixes.append(Fix("Keep them alive with water until they are out", "Empathy", Act("bring", "water", spot), [Need("Skins that hold water.", have(("waterproof", 6)))]))
        else:
            fixes.append(Fix("Lower a rope to them", "Agility", Act("build", "a rope", spot), [Need("A rope that holds and gives.", have(("fibrous", 6), ("elastic", 4)))]))
        add(Problem(("trapped", t.name), f"Bring out the folk trapped near {t.name}", f"Folk of {t.name} are trapped {where}.", 0.9, fixes),
            "trapped", p, place=t.name, P=P, thing=where)
    strays = sorted((s for s in f.species if not set(s.biomes) & f.near(t.pos, 6) and s.size in ("medium", "large")), key=lambda s: s.id)
    if strays:  # a creature far from where it belongs
        sp = strays[sum(map(ord, str(t.name))) % len(strays)]
        add(Problem(("stray", sp.id, t.name), f"Take the lost {sp.short()} out of {t.name}",
                    f"A {sp.short()} has wandered into {t.name}, far from any land of its kind.", 0.8, [
            Fix("Lead it home", "Empathy", Act("bring", f"the {sp.short()}", t.pos), [Need("You must know where its kind lairs.", ("lair", sp.id)), Need("And feed it on the way.", have(("nutritious", 5)))]),
            Fix("Carry it home in a sling", "Vigor", Act("bring", f"the {sp.short()}", t.pos), [Need("A sling that will hold it.", have(("fibrous", 6), ("elastic", 5)))]),
            Fix("Calm it until it finds its own way", "Calm", Act("tend", f"the {sp.short()}", t.pos), [Need("Something to quiet it.", have(("numbing", 5)))]),
        ]), "stray", p, place=t.name, P=P, thing=sp.short())
    lair = next((b for b in LAIRS if b in f.near(t.pos, 6)), None)
    hunters = sorted((s for s in f.hunters if lair in s.biomes), key=lambda s: ({"large": 0, "medium": 1}.get(s.size, 2), s.id)) if lair else []
    if hunters:  # the monster of the marsh, the wood, the desert
        sp, spot = hunters[0], _tile(f, t.pos, (lair,), 6) or t.pos
        word = {"swamp": "marsh", "mangrove": "mangroves", "forest": "wood", "jungle": "jungle", "taiga": "pinewood", "desert": "desert", "badlands": "badlands"}[lair]
        add(Problem(("monster", sp.id, t.name), f"Face the monster of the {word} by {t.name}", f"Something in the {word} by {t.name} takes those who go in.", 0.9, [
            Fix("Hunt it down in its lair", "Courage", Act("fight", "the monster", spot), [Need("You must find its lair.", ("lair", sp.id)), Need("And carry something that cuts deep.", have(("sharp", 6), ("hard", 4)))]),
            Fix("Lure it into a pit", "Craft", Act("dig", "a pit", spot), [Need("Bait it cannot leave alone.", have(("scented", 6))), Need("And stakes to line the pit.", have(("sharp", 5)))]),
            Fix("Go in by night and see what it really is", "Perception", Act("search", f"the {word}", spot), [Need("A light that does not frighten it off.", have(("glowing", 5)))]),
        ]), "monster", p, place=t.name, P=P, thing=word)


def world(f, add) -> None:
    """The perils of the whole land, once a planet (questgen.problems)."""
    q = _q()
    Fix, Act, Need, Problem, have = q.Fix, q.Act, q.Need, q.Problem, q.have
    w = f.world
    if not f.towns:
        return
    n = len(f.peoples)
    t = min(f.towns, key=lambda x: (f.cost.get(x.pos, 0), str(x.name)))
    p = f.people_of(t)
    P = f.name(p)
    o = (p + 1) % n if n else p
    planet = w.planet
    past = getattr(planet, "genesis", None) if planet is not None else None
    if len(f.towns) >= 3:
        far = max(f.towns, key=lambda x: (math.dist(x.pos, t.pos), str(x.name)))
        add(Problem(("pandemic", t.name), "End the sickness that walks the roads", f"A sickness has spread from {t.name} along every road.", 0.45, [
            Fix("Close the roads until it burns out", "Presence", Act("talk", "the elders", t.pos),
                [Need(f"The {P} must trust you.", ("trust", p)), Need("And so must their neighbours.", ("trust", o))]),
            Fix("Find where it began, and what began it", "Instinct", Act("search", "where it began", far.pos), [Need("Know what is safe to eat, to see what is not.", ("know", "safe food"))]),
            Fix("Brew a cure strong enough for a whole land", "Intellect", Act("bring", "the cure", t.pos), [Need("It must heal deep.", have(("healing", 7))), Need("And ease the pain.", have(("numbing", 4)))]),
            Fix("Tend the sick until it passes", "Empathy", Act("tend", "the sick", t.pos), [Need("Something that numbs, and soft bedding.", have(("numbing", 5), ("soft", 4)))]),
        ]), "pandemic", p, place=t.name, P=P)
    if past is not None and getattr(past, "volcanic", False):
        for town in f.towns:
            peak = _tile(f, town.pos, ("mountain", "peak"), 7)
            if peak is None:
                continue
            tp = f.people_of(town)
            add(Problem(("eruption", town.name), f"Save {town.name} from the waking mountain", f"The mountain over {town.name} smokes and shakes.", 1.0, [
                Fix("Lead the town to safety before it wakes", "Presence", Act("talk", "the town", town.pos), [Need(f"The {f.name(tp)} must trust you to leave.", ("trust", tp))]),
                Fix("Dig channels to send the fire aside", "Endurance", Act("dig", "the channels", peak), [Need("The rock is hard: you need a hard, sharp tool.", have(("hard", 7), ("sharp", 4)))]),
                Fix("Climb up and read the vents", "Courage", Act("search", "the vents", peak), [Need("Something to keep the heat off you.", have(("insulating", 5)))]),
            ]), "eruption", tp, place=town.name, P=f.name(tp))
            break
    add(Problem(("meteor", t.name), f"Shelter {t.name} from the falling stars", f"Stars fall every night on the land round {t.name}.", 0.8, [
        Fix("Chart where they will fall", "Intellect", Act("read", "the sky", f.stones[0].pos if f.stones else t.pos), [Need("The Ancients charted the sky: you need their signs.", ("know", "the Ancient word"))]),
        Fix("Build shelters that a stone will not break", "Craft", Act("build", "shelters", t.pos), [Need("Something hard and heavy.", have(("hard", 6), ("dense", 5)))]),
        Fix("Ring the alarm before each fall", "Hearing", Act("mend", "the alarm", t.pos), [Need("Something that rings over the whole town.", have(("resonant", 6)))]),
    ]), "meteor", p, place=t.name, P=P)
    if planet is not None and planet.moons:
        moon = planet.moons[0]
        high = _tile(f, t.pos, ("mountain", "peak", "hills"), 10) or t.pos
        add(Problem(("moonfall", t.name), f"Stop the moon {moon.name} coming down on {t.name}", f"The moon {moon.name} comes closer every night.", 0.7, [
            Fix("Raise a mast and call your ship to push it back", "Intellect", Act("build", "a signal mast", high),
                [Need("A mast that carries the call.", have(("conductive", 6))), Need("And something that rings it out.", have(("resonant", 5)))]),
            Fix("Read the Ancients' charts of the moon's road", "Memory", Act("read", "the charts", f.stones[0].pos if f.stones else t.pos), [Need("They are in the Ancients' signs.", ("know", "the Ancient word"))]),
            Fix("Lead the town to high ground", "Presence", Act("talk", "the town", t.pos), [Need(f"The {P} must trust you.", ("trust", p))]),
        ]), "moonfall", p, place=t.name, P=P, thing=str(moon.name))
    hole = getattr(planet, "hole", None) if planet is not None else None
    if hole is not None:
        add(Problem(("hole", t.name), f"Set the hours of {t.name} right", f"Since the black star {hole.name} came round, time in {t.name} runs unevenly.", 1.2, [
            Fix("Make a clock that keeps one time everywhere", "Craft", Act("build", "a clock", t.pos), [Need("Its weight must be heavy and true.", have(("dense", 6))), Need("And its bell clear.", have(("resonant", 5)))]),
            Fix("Read what the Ancients knew of the black star", "Memory", Act("read", "the stone", f.stones[0].pos if f.stones else t.pos), [Need("Their signs.", ("know", "the Ancient word"))]),
            Fix("Lead the folk out of the slow ground", "Instinct", Act("talk", "the low town", t.pos), [Need(f"The {P} must trust you.", ("trust", p))]),
        ]), "hole", p, place=t.name, P=P, thing=str(hole.name))
    dead = [lin for lin in (past.lineages if past is not None else ()) if lin.extinct]
    able = [x for x in f.towns if (c := f.peoples[f.people_of(x)]) is not None and (c.tech >= 3 or (c.path == "growth" and c.tech >= 2))]
    if dead and able:  # a dead kin brought back from its bones
        lin, town = dead[0], able[0]
        tp = f.people_of(town)
        dig = _tile(f, town.pos, ("mountain", "hills", "badlands", "desert"), 10) or town.pos
        add(Problem(("revive", lin.id), f"Bring {lin.name} back to life", f"A scholar of {town.name} has found the bones of {lin.name}, dead for an age.", 0.8, [
            Fix("Dig out a whole skeleton", "Perception", Act("dig", "the bones", dig), [Need("The rock must be split without breaking them.", have(("hard", 5), ("sharp", 4)))]),
            Fix("Grow it again from what is left in the bones", "Intellect", Act("bring", "what it grows in", town.pos),
                [Need("It must grow in something that ferments.", have(("fermentable", 6))), Need("And you must know how their engines work.", ("know", "the makers' words"))]),
            Fix("Keep the young one alive", "Empathy", Act("tend", "the young one", town.pos), [Need("It needs warmth.", have(("warm", 6))), Need("And food.", have(("nutritious", 6)))]),
        ]), "revive", tp, place=town.name, P=f.name(tp), thing=str(lin.name))


# -- why (causes.Chains reads these as c_<kind>) ----------------------------------------------------------------------

def _c_cult(ch, pr):
    from .causes import Act, Fix, Link, Need, have

    t = ch.town(pr.key[1])
    if t is None:
        return []
    who = ch._folk(t, "keeper", "elder", "healer")
    if who is None:
        return []
    return [Link(f"Who leads the cult of {t.name}?",
                 f"{who.name}, the {who.job} of {t.name}, leads it: they promise the taken a life that will not end, and take their goods.",
                 "lore", "Watch who goes out on the cult's nights", "Stealth", t.pos,
                 Fix(f"Show the town what {who.name} keeps in their house", "Perception", Act("search", f"the house of {who.name}", t.pos),
                     [Need("It is hidden in the dark of a cellar.", have(("glowing", 5)))]),
                 short=f"{who.name}, who leads it")]


def _c_monster(ch, pr):
    from .causes import Link, beast

    t = ch.town(pr.key[2])
    sp = next((s for s in ch.f.species if s.id == pr.key[1]), None)
    if t is None or sp is None:
        return []
    return [Link("What is the monster, and why does it take people now?",
                 f"It is a {beast(sp)}, nothing more: the beasts it lived on were hunted out of its grounds for the market of {t.name}, and it hunts what is left.",
                 "beasts", "Follow its tracks back from the edge of town", "Instinct", t.pos, short=f"a {sp.short()} gone hungry")]


def _c_mutation(ch, pr):
    from .causes import Act, Fix, Link, Need, have, plant

    t = ch.town(pr.key[1])
    if t is None:
        return []
    toxic = [pl for pl in ch.f.plants_near(t.pos, 4) if not pl.edible]
    if toxic:
        pl = toxic[0]
        return [Link(f"What is changing the folk of {t.name}?", f"The {plant(pl)} by {t.name} seed into the grain; whoever eats the bread changes.",
                     "plants", "Look at what grows in the fields", "Smell", ch.spot(pl, t.pos) or t.pos,
                     Fix(f"Clear the {plant(pl)} out of the fields", "Endurance", Act("dig", f"the {pl.short()}", ch.spot(pl, t.pos) or t.pos),
                         [Need("Their roots go deep.", have(("hard", 5), ("sharp", 4)))]), short=f"the {plant(pl)} in the grain")]
    ruin = ch.f.nearest(ch.f.ancient, t.pos)
    if ruin is None:
        return []
    return [Link(f"What is changing the folk of {t.name}?", f"Something leaks from under {ruin.name} into the water: the Ancients left it to change whatever drank.",
                 "history", f"Follow the water up to {ruin.name}", "Perception", ruin.pos,
                 Fix(f"Seal what leaks under {ruin.name}", "Craft", Act("seal", "the leak", ruin.pos), [Need("A seal that holds water out.", have(("waterproof", 6), ("sticky", 4)))]),
                 short=f"the leak under {ruin.name}")]


def _c_energy(ch, pr):
    from .causes import Act, Fix, Link, Need

    t = ch.town(pr.key[1])
    if t is None or len(ch.f.peoples) < 2:
        return []
    p = pr.people if pr.people is not None else 0
    q = ch.other(p)
    return [Link(f"Why is the power of {t.name} running out so fast?",
                 f"Half of it is carried down the road to the {ch.P(q)}, who pay more than {t.name} can.",
                 "roads", f"Count what goes down the road out of {t.name}", "Perception", ch.f.road_near(t.pos),
                 Fix(f"Get the {ch.P(q)} to take less", "Presence", Act("trade", "a fairer share", ch.f.town_pos(q)), [Need(f"The {ch.P(q)} bargain only with friends.", ("trust", q))]),
                 short=f"the trade with the {ch.P(q)}")]


def _c_stray(ch, pr):
    from .causes import Link

    t = ch.town(pr.key[2])
    sp = next((s for s in ch.f.species if s.id == pr.key[1]), None)
    if t is None or sp is None:
        return []
    why = "a fire ran through its grounds and drove its kind out" if ch.r.random() < 0.5 else "hunters of the town took its herd, and it followed their cart"
    return [Link(f"How did a {sp.short()} come so far from home?", f"It did not come by choice: {why}.", "beasts", "Read its tracks back the way it came", "Instinct", t.pos,
                 short="what drove it out")]


def _c_pandemic(ch, pr):
    from .causes import Link

    t = ch.town(pr.key[1])
    if t is None:
        return []
    return [Link("How does the sickness travel?", f"It rides the carts of the traders out of {t.name}: whoever unloads them falls sick in two days.",
                 "roads", f"Ask who fell sick first in each town on the road from {t.name}", "Memory", ch.f.road_near(t.pos), short="the traders' carts")]


CHAINS = {"cult": _c_cult, "monster": _c_monster, "mutation": _c_mutation, "energy": _c_energy, "stray": _c_stray, "pandemic": _c_pandemic}
