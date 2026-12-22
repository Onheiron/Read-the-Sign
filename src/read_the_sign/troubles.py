"""More troubles a town can have (Carlo, 2026-12-19: "I find only the cough and something living below: there must be MANY
more, and MUCH more varied"). Each is read from the town, its people, its land and how far its people have come (tech.py):
a river town floods, a forest town faces a wildfire, a coast town loses its beacon; steam towns have stalled trains and
strikes, towns of lightning go dark, towns of signals hear a voice that jams them. `town(f, t, add)` is called by
`questgen.problems` for every town; the words and tables of each kind are merged into questgen, cycle, deeds and titles.
"""

from __future__ import annotations

import math


def _q():
    from . import questgen

    return questgen


# kind -> (title tag, stake, win, lose)
STORIES = {
    "theft": ("silvertongue", "The {P} of {place} have lost the {thing}; without it no oath sworn there holds.",
              "The {thing} is back in {place}. The {P} swear their first oath on it in your name.",
              "The {thing} is never seen again. Oaths in {place} are sworn on nothing now, and nobody keeps them."),
    "missing": ("pathfinder", "A child of {place} went out to the {thing} and did not come back. The {P} search by day; at night they wait.",
                "You bring the child home to {place}. Its mother will not let go of your hand.",
                "The child of {place} is never found. The {P} leave a lamp burning at the edge of the {thing}."),
    "rite": ("guest", "The great rite of the {P} is near, and {place} has nothing fit to offer.",
             "The rite of {place} is held as it should be. The {P} sing your name into the song.",
             "The rite of {place} is held with empty hands. The {P} fear the year to come."),
    "ransom": ("unbroken", "Robbers hold a trader of {place} in the {thing}, and ask more than the {P} have.",
               "The trader walks back into {place} beside you. The robbers will think twice about the {P}.",
               "The robbers keep their word: the trader of {place} does not come back."),
    "flood": ("builder", "The {thing} rises every night at {place}; the lower houses are already under water.",
              "The {thing} goes back to its bed. {place} dries out, and the {P} raise a stone to mark the line it reached.",
              "The {thing} takes the lower half of {place}. The {P} move up the hill and do not come down again."),
    "wildfire": ("warden", "Smoke rolls over {place}: a fire is eating the {thing} and the wind brings it closer.",
                 "The fire turns aside from {place}. Its people walk out into the ash and find their fields whole.",
                 "The fire comes into {place}. The {P} save what they can carry."),
    "beacon": ("lightbringer", "The beacon of {place} has gone out; boats feel their way in by night, and not all of them find it.",
               "The beacon of {place} burns again. The boats come home, and the first of them flies a flag for you.",
               "The beacon of {place} stays dark. The {P} lose another boat, and then stop sailing."),
    "quarrel": ("peacemaker", "Traders of {place} and {thing} each say the other cheats them; the market has closed.",
                "The market of {place} opens again, with weights everybody trusts.",
                "The market of {place} stays shut; the {P} trade with nobody now."),
    "song": ("lorekeeper", "The {P} of {place} have forgotten the end of their oldest song, and say the world ends with it.",
             "The {P} of {place} sing their song to its end again, and the last verse has you in it.",
             "The song of the {P} stays broken. The young of {place} stop learning it."),
    "champion": ("champion", "{place} owes the {Q} a contest; whoever stands for it and loses, loses the town its fields.",
                 "You win the contest for {place}. Its fields stay its own.",
                 "{place} loses the contest. The {Q} take its best fields."),
    "young": ("beastfriend", "Hunters of {place} took the young of a {thing}; its mother tears down the fences every night.",
              "The young {thing} is back with its mother, and she leaves {place} alone.",
              "The mother {thing} breaks into {place} and does not leave alone."),
    "train": ("machinist", "The train that feeds {place} has stopped dead on the rails, its boiler cold, its wagons full of grain.",
              "The train steams into {place}, whistling all the way. The {P} unload it singing.",
              "The train rusts where it stopped. {place} goes hungry with its grain in sight."),
    "strike": ("peacemaker", "The works of {place} have stopped: the workers will not go in, the masters will not pay.",
               "The works of {place} start again, and both sides drink to you.",
               "The works of {place} stay shut. Workers and masters fight in the streets."),
    "blackout": ("lightbringer", "The lights of {place} went out three nights ago; the pumps, the cold-stores and the doctors' machines with them.",
                 "The lights come back on all over {place}. The street cheers, then the whole town.",
                 "{place} stays dark. The cold-stores rot and the sick die first."),
    "jamming": ("listener", "Something drowns every signal of {place} in a howl; no word comes in, none goes out.",
                "The howl stops. {place} hears the world again, and the first word it sends out is your name.",
                "The howl never stops. {place} is alone in the noise."),
    "airship": ("pathfinder", "An airship of {place} came down in the {thing}; its crew may still be alive.",
                "You bring the crew of the airship back to {place}, and the {P} hang its broken helm over the gate.",
                "The airship's crew is never found. {place} grounds the rest of its fleet."),
    "serum": ("healer", "A sickness spreads in {place} faster than its doctors can work; they know the serum, they lack what it is made of.",
              "The serum works. The wards of {place} empty one bed at a time.",
              "There is no serum. The wards of {place} fill and the doctors stop counting."),
}
NODE_KIND = {"theft": "people", "missing": "wild", "rite": "people", "ransom": "people", "flood": "river", "wildfire": "weather",
             "beacon": "build", "quarrel": "people", "song": "lore", "champion": "people", "young": "beast", "train": "build",
             "strike": "people", "blackout": "build", "jamming": "lore", "airship": "wild", "serum": "sick"}
ESCALATE = {"flood": ("famine", "The flood at {town} took the stores: now they go hungry."),
            "wildfire": ("famine", "The fire at {town} took the fields: now they go hungry."),
            "train": ("famine", "No train reached {town}: now they go hungry."),
            "serum": ("fever", "The sickness at {town} never left; now it is a fever."),
            "blackout": ("fever", "In the dark at {town} the sick got worse: now it is a fever."),
            "strike": ("exile", "After the strike {town} looked for someone to blame.")}
GROWS = {
    "flood": ["The water has reached the square of {place}.", "Two houses of {place} came down in the night."],
    "wildfire": ["Ash falls on {place} like snow.", "The fire has crossed the last stream before {place}."],
    "missing": ["The search parties of {place} come back with less hope each night.", "They found a shoe of the child near {place}."],
    "ransom": ["The robbers have sent a finger of the trader to {place}.", "The robbers say they will not wait much longer."],
    "train": ["The grain on the stalled train is starting to rot.", "Bread costs twice what it did at {place}."],
    "blackout": ["The cold-stores of {place} have begun to stink.", "The first of the sick at {place} has died in the dark."],
    "serum": ["Every ward of {place} is full.", "The doctors of {place} sleep in turns, an hour at a time."],
}
PLACES = {"missing": "the wild", "airship": "the wild", "ransom": "the wild"}  # where the trouble lies, if not in town
RELICS = ["oath-stone", "founders' cup", "speaking drum", "chain of the elders", "first seed-jar", "elder's mask"]
RITES = {"sweet": "honey-cakes", "scented": "incense", "pigmented": "painted cloth", "glowing": "lamps", "resonant": "bells",
         "warm": "furs", "nutritious": "a feast", "soft": "fine cloth"}


def town(f, t, add) -> None:
    """The troubles of one town (questgen.problems)."""
    q = _q()
    Fix, Act, Need, Problem, have = q.Fix, q.Act, q.Need, q.Problem, q.have
    w = f.world
    n = len(f.peoples)
    p = f.people_of(t)
    P = f.name(p)
    o = (p + 1) % n if n else p
    Q = f.name(o) if n else "strangers"
    c = f.peoples[p] if p < len(f.peoples) else None
    lv = getattr(c, "tech", 1) if c is not None else 1
    fire = getattr(c, "path", "fire") == "fire"
    near = f.near(t.pos, 3)
    key = sum(map(ord, str(t.name)))
    relic = RELICS[key % len(RELICS)]
    others = [x for x in f.towns if x is not t]
    wild = _wild(f, t)

    add(Problem(("theft", t.name), f"Find the stolen {relic} of {t.name}", f"Someone took the {relic} of the {P} from {t.name} by night.", 1.0, [
        Fix("Buy it back from the fence", "Presence", Act("bring", f"the price of the {relic}", t.pos),
            [Need("The fence wants something the market prizes.", have((f.values(o), 6))), Need(f"The {Q} must trust you to deal with you.", ("trust", o))]),
        Fix("Steal it back by night", "Stealth", Act("search", "the thieves' den", t.pos),
            [Need("You need soft soles to walk unheard.", have(("soft", 5))), Need("And a light that shows nothing to the street.", have(("glowing", 4)))]),
        Fix("Name the thief before the elders", "Intellect", Act("talk", "the elders", t.pos),
            [Need(f"You must follow what is said in the {Q} tongue.", ("know", f"tongue:{o}")), Need(f"The {P} must trust you.", ("trust", p))]),
    ]), "theft", p, place=t.name, P=P, Q=Q, thing=relic)
    if wild is not None:
        wpos, wname = wild
        add(Problem(("missing", t.name), f"Find the child lost near {t.name}", f"A child of the {P} went into the {wname} and did not come back.", 1.0, [
            Fix("Track the child", "Instinct", Act("search", f"the {wname}", wpos),
                [Need("Night is falling: you need a light.", have(("glowing", 5))), Need("And something warm to wrap the child in.", have(("warm", 5)))]),
            Fix("Call through the woods until it answers", "Hearing", Act("search", f"the {wname}", wpos),
                [Need("A voice does not carry: you need something that rings.", have(("resonant", 5)))]),
            Fix("Get the hunters to show you its tracks", "Empathy", Act("talk", "the hunters", t.pos), [Need(f"The {P} hunters must trust you.", ("trust", p))]),
        ]), "missing", p, place=t.name, P=P, thing=wname)
        for sp in [s for s in f.species if s.temperament != "aggressive" and s.size in ("medium", "large")][:1]:
            add(Problem(("young", sp.id, t.name), f"Return the young of the {sp.short()} to its mother",
                        f"Hunters of {t.name} caught the young of a {sp.short()}; its mother tears down the fences every night.", 0.9, [
                Fix("Carry the young back to its den", "Calm", Act("bring", "the young", wpos),
                    [Need("You must know where the mother lairs.", ("lair", sp.id)), Need("It must be fed on the way.", have(("nutritious", 5)))]),
                Fix("Make the hunters give it up", "Presence", Act("talk", "the hunters", t.pos), [Need(f"The {P} must trust you.", ("trust", p))]),
            ]), "young", p, place=t.name, P=P, thing=sp.short())
        add(Problem(("ransom", t.name), f"Free the trader held for ransom near {t.name}",
                    f"Robbers took a trader of the {P} on the way to {t.name} and want a ransom.", 1.0, [
            Fix("Pay the ransom", "Presence", Act("bring", "the ransom", wpos), [Need("They want something rich.", have((f.values(p), 6), ("dense", 4)))]),
            Fix("Free the trader by night", "Stealth", Act("search", "the robbers' camp", wpos),
                [Need("You need soft soles.", have(("soft", 5))), Need("And a blade for the ropes.", have(("sharp", 5)))]),
            Fix("Talk them into letting go", "Tongues", Act("talk", "the robbers", wpos), [Need(f"They speak the {Q} tongue.", ("know", f"tongue:{o}"))]),
        ]), "ransom", p, place=t.name, P=P, thing=wname)
    want = f.values(p) if f.values(p) in RITES else "scented"
    add(Problem(("rite", t.name), f"Bring the offering for the great rite of {t.name}", f"The {P} hold their great rite soon, and {t.name} has nothing fit to offer.", 0.9, [
        Fix(f"Make {RITES[want]} for the rite", "Craft", Act("bring", RITES[want], t.pos), [Need(f"The offering must be {want}.", have((want, 6))), Need("And worthy to look at.", have(("pigmented", 4)))]),
        Fix("Lead the song of the rite", "Presence", Act("talk", "the singers", t.pos), [Need(f"You must know the {P} tongue.", ("know", f"tongue:{p}")), Need(f"The {P} must trust you.", ("trust", p))]),
    ]), "rite", p, place=t.name, P=P)
    add(Problem(("song", t.name), f"Find the lost end of the oldest song of the {P}", f"The {P} of {t.name} forgot how their oldest song ends.", 0.8, [
        Fix("Hear it on the old stones", "Hearing", Act("read", "the stones", f.stones[0].pos if f.stones else t.pos),
            [Need("The stones only sing when struck true.", have(("resonant", 6))), Need("Their marks are the Ancients' signs.", ("know", "the Ancient word"))]),
        Fix("Piece it together from the old singers", "Memory", Act("talk", "the old singers", t.pos), [Need(f"They sing in the old {P} tongue.", ("know", f"tongue:{p}"))]),
    ]), "song", p, place=t.name, P=P)
    if n >= 2 and others:
        u = min(others, key=lambda x: math.dist(x.pos, t.pos))
        add(Problem(("quarrel", t.name, u.name), f"Settle the market quarrel between {t.name} and {u.name}",
                    f"The traders of {t.name} and {u.name} each say the other cheats on the weights.", 0.9, [
            Fix("Make weights both can trust", "Craft", Act("bring", "true weights", t.pos), [Need("A true weight is dense and hard.", have(("dense", 6), ("hard", 5)))]),
            Fix("Judge between them", "Intellect", Act("talk", "both markets", u.pos),
                [Need(f"The {P} must trust you.", ("trust", p)), Need(f"So must the people of {u.name}.", ("trust", f.people_of(u)))]),
        ]), "quarrel", p, place=t.name, P=P, thing=u.name)
        add(Problem(("champion", t.name), f"Stand as champion for {t.name}", f"{t.name} owes the {Q} a contest, and has nobody to send.", 0.8, [
            Fix("Win the contest of strength", "Vigor", Act("fight", "the champion", f.town_pos(o) or t.pos), [Need("You need something tough to wear.", have(("hard", 5), ("soft", 3)))]),
            Fix("Win the contest of wits", "Intellect", Act("talk", "the judges", f.town_pos(o) or t.pos), [Need(f"The riddles are in the {Q} tongue.", ("know", f"tongue:{o}"))]),
            Fix("Win the contest of nerve", "Calm", Act("wait", "the long night", f.town_pos(o) or t.pos), [Need("You need something to keep you awake.", have(("bitter", 5)))]),
        ]), "champion", p, place=t.name, P=P, Q=Q)
    rivers = sorted((tile for tile in f.near_tiles(t.pos, 2) if tile in w.river_at), key=lambda x: (x not in f.reach, x))
    if rivers and rivers[0] in f.reach:  # the bank is built where you can stand
        rv = w.river_at[rivers[0]]
        add(Problem(("flood", t.name), f"Hold back the flood at {t.name}", f"The {rv} rises every night at {t.name}.", 1.0, [
            Fix("Raise a bank of filled sacks", "Vigor", Act("build", "a bank", rivers[0]),
                [Need("Sacks need cloth.", have(("fibrous", 5))), Need("And something heavy to fill them.", have(("dense", 5)))]),
            Fix("Cut a channel to take the water off", "Endurance", Act("dig", "a channel", rivers[0]), [Need("You need a hard, sharp tool.", have(("hard", 6), ("sharp", 4)))]),
            Fix("Seal the houses against it", "Craft", Act("seal", "the houses", t.pos), [Need("The seal must keep water out.", have(("waterproof", 6), ("sticky", 4)))]),
        ]), "flood", p, place=t.name, P=P, thing=str(rv))
    if near & {"forest", "jungle", "taiga", "savanna", "grassland"}:
        land = next(b for b in ("forest", "jungle", "taiga", "savanna", "grassland") if b in near)
        add(Problem(("wildfire", t.name), f"Turn the wildfire from {t.name}", f"A fire is eating the {land} round {t.name}, and the wind is bringing it in.", 1.0, [
            Fix("Cut a firebreak", "Endurance", Act("cut", "a firebreak", t.pos), [Need("You need a blade for the brush.", have(("sharp", 6), ("hard", 4)))]),
            Fix("Wet the roofs and the edge of town", "Craft", Act("bring", "water", t.pos),
                [Need("Something that soaks up water.", have(("absorbent", 6))), Need("And something that holds it.", have(("waterproof", 5)))]),
            Fix("Read the wind and light a backfire", "Instinct", Act("burn", "a backfire", t.pos), [Need("A backfire needs fuel that catches fast.", have(("flammable", 6)))]),
        ]), "wildfire", p, place=t.name, P=P, thing=land)
    if near & {"beach", "ocean", "mangrove"}:
        add(Problem(("beacon", t.name), f"Light the beacon of {t.name} again", f"The beacon that guides the boats of {t.name} has gone out.", 0.9, [
            Fix("Feed it a fuel that burns all night", "Endurance", Act("burn", "the beacon", t.pos), [Need("A fuel that burns long and bright.", have(("flammable", 6), ("oily", 4)))]),
            Fix("Set a cold light in it", "Craft", Act("bring", "a light", t.pos), [Need("A light that wind and rain cannot put out.", have(("glowing", 7)))]),
            Fix("Ring the boats home with a bell", "Hearing", Act("mend", "the bell", t.pos), [Need("Something that rings far over water.", have(("resonant", 6)))]),
        ]), "beacon", p, place=t.name, P=P)
    # the troubles of an age (tech.py): they make a town of steam, lightning or signals what it is
    if lv >= 2 and fire:
        add(Problem(("train", t.name), f"Get the stalled train to {t.name} moving", f"The train that brings {t.name} its grain stopped dead on the rails.", 1.6, [
            Fix("Get the boiler going again", "Craft", Act("mend", "the boiler", wild[0] if wild else t.pos),
                [Need("The works want grease.", have(("oily", 5))), Need("And the firebox fuel.", have(("flammable", 6)))]),
            Fix("Uncouple and haul the wagons in", "Vigor", Act("bring", "the wagons", wild[0] if wild else t.pos), [Need("You need a strong cable.", have(("fibrous", 6), ("elastic", 4)))]),
            Fix("Talk the engineers into going out", "Presence", Act("talk", "the engineers", t.pos), [Need(f"The {P} must trust you.", ("trust", p))]),
        ]), "train", p, place=t.name, P=P)
        add(Problem(("strike", t.name), f"End the strike at the works of {t.name}", f"The workers of {t.name} have walked out; the masters will not pay.", 1.4, [
            Fix("Feed the strikers while they talk", "Empathy", Act("bring", "food", t.pos), [Need("A lot of food.", have(("nutritious", 6))), Need("And something warm to drink.", have(("warm", 4)))]),
            Fix("Bring both sides to one table", "Presence", Act("talk", "both sides", t.pos), [Need(f"The {P} must trust you.", ("trust", p)), Need("You must know the masters' trade words.", ("know", "the makers' words"))]),
            Fix("Show the masters the books lie", "Intellect", Act("read", "the books", t.pos), [Need("The books are in a cipher of engineers.", ("know", "the makers' words"))]),
        ]), "strike", p, place=t.name, P=P)
    if lv >= 3 and fire:
        add(Problem(("blackout", t.name), f"Bring the lights back to {t.name}", f"The lights of {t.name} went out three nights ago, and everything that ran on them.", 1.6, [
            Fix("Mend the burned line", "Intellect", Act("mend", "the line", t.pos), [Need("The break wants something that carries a current.", have(("conductive", 7))),
                                                                                   Need("And something that keeps it from your hands.", have(("insulating", 5)))]),
            Fix("Wake the old dynamo by hand", "Vigor", Act("mend", "the dynamo", t.pos), [Need("Its bearings are dry.", have(("oily", 6))), Need("You must know how it was made.", ("know", "the makers' words"))]),
        ]), "blackout", p, place=t.name, P=P)
        if wild is not None:
            add(Problem(("airship", t.name), f"Find the airship that came down near {t.name}", f"An airship of {t.name} came down in the {wild[1]}.", 1.4, [
                Fix("Search the wreck", "Perception", Act("search", "the wreck", wild[0]), [Need("You must carry the crew out.", have(("fibrous", 5), ("elastic", 4))), Need("And see in the smoke.", have(("glowing", 5)))]),
                Fix("Raise it again", "Craft", Act("mend", "the airship", wild[0]), [Need("The bag needs patching with something light and airtight.", have(("buoyant", 6), ("waterproof", 6)))]),
            ]), "airship", p, place=t.name, P=P, thing=wild[1])
        add(Problem(("serum", t.name), f"Make the serum the sick of {t.name} need", f"A sickness runs through {t.name}; its doctors know the serum but lack what it is made of.", 1.4, [
            Fix("Grow the serum", "Intellect", Act("bring", "the serum", t.pos), [Need("It grows in something that ferments.", have(("fermentable", 6))), Need("From something that heals.", have(("healing", 6)))]),
            Fix("Keep the sick alive until it comes", "Empathy", Act("tend", "the sick", t.pos), [Need("You need something that numbs.", have(("numbing", 6)))]),
        ]), "serum", p, place=t.name, P=P)
    if lv >= 4 and fire:
        add(Problem(("jamming", t.name), f"Find the voice that jams the signals of {t.name}", f"Every signal of {t.name} drowns in a howl from somewhere in the hills.", 1.6, [
            Fix("Find it by its howl", "Hearing", Act("search", "the howl", wild[0] if wild else t.pos), [Need("You need something that rings to its note.", have(("resonant", 6)))]),
            Fix("Talk to it in its own words", "Memory", Act("read", "the voice", wild[0] if wild else t.pos), [Need("Only the makers' words reach it.", ("know", "the makers' words"))]),
            Fix("Cut its mast down", "Courage", Act("cut", "the mast", wild[0] if wild else t.pos), [Need("Its mast carries a current.", have(("insulating", 6)))]),
        ]), "jamming", p, place=t.name, P=P)


def _wild(f, t) -> tuple[tuple[int, int], str] | None:
    """A stretch of wild land a short walk from a town, where someone can get lost: (tile, its land)."""
    w = f.world
    for radius in (4, 6, 8):
        tiles = sorted((tile for tile in f.near_tiles(t.pos, radius) if tile in f.reach and math.dist(tile, t.pos) >= radius - 2
                        and w.biome_at(*tile) in ("forest", "jungle", "taiga", "hills", "swamp", "mangrove", "savanna", "badlands", "mountain")),
                       key=lambda tile: (math.dist(tile, t.pos), tile))
        if tiles:
            return tiles[0], w.biome_at(*tiles[0])
    return None
