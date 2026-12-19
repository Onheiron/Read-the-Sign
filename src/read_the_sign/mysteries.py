"""Worlds with nobody left (M19, Carlo: "lifeless planets with things to discover: civilisations extinct for ages, the
search for useful materials, strange phenomena, non-standard 'life', abstract goals"). A world with no minds today may
still have a past: *the ones before*, minds that climbed (tech.py) and died with their world, for a reason its state
today still shows (the seas boiled, the air bled away, the cold came, a war poisoned everything). And something may
move there that is not life as the cradle knows it (`STRANGE`): crystals that grow and seed, the machines of the ones
before still making themselves, lights that live where the field meets the star's wind, thoughts in deep clouds.

`past` adds this to genesis.make. The rest of the game reads it from `Genesis.gone`/`strange`: such a world gets sites
(system._sites), its ruins are the cities of the ones before (world._civilise), crystals or machines stand for its plants
and beasts (flora, fauna), the body the cradle grows lives on little (`FOOD_HOURS`), and its quests are of another
kind (questgen: a mineral for the ship, a phenomenon to study, the last message of the ones before...).
"""

from __future__ import annotations

DEATHS = {  # how the world died: title, what happened
    "boil": ("The seas boiled", "Their star grew brighter, the seas boiled into the sky, and the heat they made held; everything died."),
    "bleed": ("The air bled away", "The core cooled, the field failed, and the star's wind stripped the air away a breath at a time."),
    "freeze": ("The long cold", "The air thinned and the world froze, from the poles down to the last warm sea."),
    "war": ("The poisoning", "They fought a war with weapons that poisoned the whole world: its air, its seas, its soil."),
}
STRANGE = {  # what moves there that is not life: title, what it is
    "machine": ("The machines that stayed", "The machines of the ones before kept making themselves when nobody was left to tell them to stop."),
    "crystal": ("The growing crystals", "Crystals grow in the hot rock, branch and seed like living things; nothing has told them they are not alive."),
    "plasma": ("The living lights", "Lights live in the high air where the field meets the star's wind: they gather, part, and seem to choose."),
    "cloud": ("The thinking clouds", "Something thinks in the deep clouds: patterns of charge that last for years and answer one another."),
}
# what the ship packs into the lander for a world with nothing on it to work with: one of each (in the pack at landing)
KIT = [("roll of ship's foil", {"insulating": 7, "waterproof": 6, "buoyant": 6, "soft": 5, "pigmented": 4}),
       ("ship's charge-pack", {"flammable": 7, "sticky": 5, "dense": 4, "conductive": 4, "glowing": 4})]
FOOD_HOURS = 12  # a body grown for a world with nothing to eat lives on little (survival.FOOD_HOURS is 4)


def past(r, age: float, temp: float, pressure: float, shield: bool, volcanic: bool, stuff: str):
    """For a world with no minds today: (gone: how the ones before died or "", their peak, their path, strange, eras as
    (ago, title, text, cause, effect, kind, seen))."""
    from . import tech

    eras = []
    gone, peak, path = "", 0, ""
    if age > 2 and stuff != "ice" and r.random() < 0.55:
        gone = ("boil" if temp > 330 else "bleed" if pressure < 0.05 else "freeze" if temp < 240 else
                r.choice(["war", "war", "boil", "freeze"]))
        death = r.uniform(0.00002, 0.002)
        minds = death + r.uniform(0.0005, 0.003)
        eras.append((round(age * r.uniform(0.6, 0.8), 2), "Life, once", "Life came out of the seas and spread over the land; the rocks are full of it.",
                     "seas, and a kinder sky", "a living world", "life", "rocks"))
        eras.append((round(minds, 5), "The ones before", "One kin of the land began to make things, to speak, to remember.",
                     "", "minds", "minds", "rocks"))
        _now, peak, path, _fall, steps = tech.civilise(r, minds - death, 0.2 if gone != "war" or r.random() < 0.8 else 0.05,
                                                       stuff, volcanic, 1.0, False)
        for ago, title, text, cause, effect, kind in steps:
            eras.append((round(death + ago, 7), title, text, cause, effect, kind, "rocks"))
        title, text = DEATHS[gone]
        eras.append((round(death, 7), title, text, "the world itself" if gone != "war" else "the ones before",
                     "a dead world, and the shells of their cities", "death", "orbit"))
    strange = ""
    if gone and peak >= 3 and r.random() < 0.6:
        strange = "machine"
    elif (volcanic or temp > 400) and r.random() < 0.45:
        strange = "crystal"
    elif shield and pressure < 2 and r.random() < 0.4:
        strange = "plasma"
    elif pressure > 5 and r.random() < 0.5:
        strange = "cloud"
    if strange:
        title, text = STRANGE[strange]
        eras.append((round(r.uniform(0.00001, 0.0001) if strange == "machine" else age * r.uniform(0.05, 0.4), 5), title, text,
                     "", "something that moves, and is not life", "strange", "orbit"))
    return gone, peak, path, strange, eras


def of_world(world):
    from .genesis import of_world as g

    past_ = g(world)
    return past_ if past_ is not None and (past_.gone or past_.strange) and past_.life < 5 else None


def dead(world) -> bool:
    """A site where nobody lives: the ones before, or something strange, but no peoples."""
    return getattr(world, "site", None) is not None and not world.site.peoples


# --- what a dead world asks of you (questgen.problems) ----------------------------------------------------------------
ORES = [("drive-crystal", "a crystal the ship's drive can grow new cores from"), ("cold iron", "an iron that holds a field, for the ship's shields"),
        ("heavy salt", "a salt the ship's reactor burns slow and clean"), ("star-glass", "a glass that bends light the way the ship's sensors need")]


def problems(f):
    """The quests of a dead world: (Problem, kind, story context), made of what is there: the ruins of the ones before,
    their standing stones, the high and the frozen ground, and whatever moves there that is not life."""
    import math

    from .questgen import Act, Fix, Need, Problem, have

    w = f.world
    g = of_world(w)
    out = []
    r = __import__("random").Random(w.seed)
    ruins = sorted(f.ancient, key=lambda lm: (f.cost.get(lm.pos, 0), lm.pos))
    stones = sorted(f.stones, key=lambda lm: (f.cost.get(lm.pos, 0), lm.pos))
    marks_ = ruins + stones
    high = sorted((t for t in f.reach if w.biome_at(*t) in ("mountain", "hills", "badlands")), key=lambda t: (-f.cost.get(t, 0), t))
    cold = sorted((t for t in f.reach if w.biome_at(*t) in ("glacier", "tundra")), key=lambda t: (-f.cost.get(t, 0), t))
    gone = getattr(w, "gone", None)
    P = str(gone.name) if gone is not None else "ones before"

    def near(t):
        lm = min(marks_, key=lambda lm: (math.dist(lm.pos, t), lm.pos)) if marks_ else None
        return lm.name if lm is not None else w.name

    if high or ruins:
        ore, what = r.choice(ORES)
        at = high[len(high) // 3] if high else ruins[-1].pos
        place = near(at)
        fixes = [Fix(f"Dig the {ore} out of the rock", "Endurance", Act("dig", f"the {ore}", at), [Need("The rock is hard: you need a hard, sharp tool.", have(("hard", 6), ("sharp", 4)))]),
                 Fix(f"Split the {ore} free along its grain", "Craft", Act("cut", f"the {ore}", at), [Need("Only a very fine edge finds the grain.", have(("sharp", 7)))]),
                 Fix("Blast the rock open", "Courage", Act("burn", "a charge", at), [Need("A charge must burn fast and hard.", have(("flammable", 7), ("dense", 3)))])]
        if gone is not None and ruins:
            fixes.append(Fix(f"Find the old workings of the {P}", "Memory", Act("search", ruins[0].name, ruins[0].pos),
                             [Need(f"Their records are in the {P} signs.", ("know", "the Ancient word"))]))
        out.append((Problem(("ore", str(place)), f"Bring the ship {ore} from near {place}", f"The ship needs {what}.", 0.7, fixes), "ore",
                    {"place": place, "thing": ore}))
    if g.strange == "plasma" and marks_:
        at = high[0] if high else marks_[-1].pos
        place = near(at)
        out.append((Problem(("lights", str(place)), f"Find out what the lights over {place} are", "Lights gather there at night, and seem to choose.", 3.0, [
            Fix("Measure their charge as they pass", "Intellect", Act("wait", "a night under the lights", at), [Need("You need something that carries a current to the needle.", have(("conductive", 6)))]),
            Fix("Walk in among them", "Courage", Act("reach", "the lights", at), [Need("Their touch burns: you need something that stops it.", have(("insulating", 7)))]),
            Fix("Answer them in light", "Perception", Act("wait", "a night under the lights", at), [Need("You need a light of your own.", have(("glowing", 6)))]),
        ]), "lights", {"place": place}))
    if gone is not None and gone.tech >= 3 and ruins:
        rn = ruins[len(ruins) // 2]
        out.append((Problem(("time", str(rn.name)), f"Find why time runs wrong at {rn.name}", "Clocks disagree after a night there.", 3.0, [
            Fix("Measure the drift against a steady tone", "Hearing", Act("wait", f"a night at {rn.name}", rn.pos), [Need("You need something that rings true and long.", have(("resonant", 6)))]),
            Fix("Follow the drift to where it is worst", "Instinct", Act("search", rn.name, rn.pos), [Need("A needle that points shows where it bends.", have(("magnetic", 5)))]),
            Fix("Shut down what drives it", "Intellect", Act("mend", "the engine", rn.pos),
                [Need("The engine's lines want something that carries a current.", have(("conductive", 6))), Need(f"Its controls are in the {P} signs.", ("know", "the Ancient word"))]),
        ]), "time", {"place": rn.name}))
    if cold and (g.liquid or g.temp < 260):
        at = cold[len(cold) // 3]
        place = near(at)
        out.append((Problem(("ice", str(place)), f"Find what sings under the ice near {place}", "Something sings under the ice.", 2.5, [
            Fix("Listen to it until you know its shape", "Hearing", Act("wait", "on the ice", at), [Need("You need something that carries the sound to you.", have(("resonant", 6)))]),
            Fix("Cut down through the ice", "Endurance", Act("dig", "the ice", at), [Need("The ice is old and hard: a hard, sharp tool.", have(("hard", 7), ("sharp", 4)))]),
            Fix("Melt a shaft down to it", "Craft", Act("burn", "a shaft", at), [Need("You need something that burns long and hot.", have(("flammable", 7)))]),
        ]), "ice", {"place": place}))
    if gone is not None and ruins:
        rn = max(ruins, key=lambda lm: (len(str(lm.story)), lm.pos))
        out.append((Problem(("message", str(rn.name)), f"Read the last message of the {P} in {rn.name}", "They left one message, for whoever came after.", 2.5, [
            Fix("Read it in their own signs", "Tongues", Act("read", "the message", rn.pos), [Need(f"It is written in the {P} signs.", ("know", "the Ancient word"))]),
            Fix("Wake the machine that keeps it", "Intellect", Act("mend", "the machine", rn.pos), [Need("Its dead lines want something that carries a current.", have(("conductive", 6)))]),
            Fix("Take rubbings and piece it together", "Memory", Act("copy", "the message", rn.pos), [Need("You need something soft, and something that stains.", have(("soft", 5), ("pigmented", 4)))]),
        ]), "message", {"place": rn.name, "P": P}))
    if g.strange == "machine" and ruins:
        rn = ruins[0]
        out.append((Problem(("works", str(rn.name)), f"Stop the machines that build round {rn.name}", "They build for nobody, and they are spreading.", 3.5, [
            Fix("Jam the works that make them", "Craft", Act("jam", "the works", rn.pos), [Need("You need something hard and something that binds.", have(("hard", 6), ("sticky", 5)))]),
            Fix("Cut their power", "Agility", Act("jam", "their power", rn.pos), [Need("Bare-handed, their lines kill: something that stops a current, and an edge.", have(("insulating", 6), ("sharp", 5)))]),
            Fix("Lead them away with a signal they follow", "Hearing", Act("lure", "the machines", rn.pos), [Need("You need something that rings clear.", have(("resonant", 6)))]),
            Fix("Order them to stop", "Tongues", Act("talk", "the machines", rn.pos), [Need(f"They answer only in the {P} signs.", ("know", "the Ancient word"))]),
        ]), "works", {"place": rn.name}))
    if g.strange == "cloud" and marks_:
        at = high[0] if high else marks_[0].pos
        place = near(at)
        out.append((Problem(("cloud", str(place)), f"Speak with the cloud over {place}", "The cloud holds still against the wind, and flickers.", 3.0, [
            Fix("Answer its flickers with charges of your own", "Intellect", Act("wait", "under the cloud", at), [Need("You need something that carries a current.", have(("conductive", 6)))]),
            Fix("Sing to it", "Hearing", Act("wait", "under the cloud", at), [Need("Only a deep, true note carries that high.", have(("resonant", 7)))]),
            Fix("Climb up into it", "Courage", Act("reach", "the cloud", at), [Need("You need something that lifts you.", have(("buoyant", 6))),
                                                                              Need("And something to keep its charge off you.", have(("insulating", 5)))]),
        ]), "cloud", {"place": place}))
    if g.strange == "crystal" and marks_:
        crystals = [p for p in f.flora]
        at = next((t for t in sorted(f.where.get(crystals[0].id, [])) if t in f.reach), marks_[0].pos) if crystals else marks_[0].pos
        place = near(at)
        out.append((Problem(("crystal", str(place)), f"Find out how the crystals round {place} grow", "They grow, seed and spread.", 3.0, [
            Fix("Watch them seed through a day and a night", "Calm", Act("wait", "among the crystals", at), [Need("Their edges cut: you need something to sit on that they will not.", have(("soft", 5)))]),
            Fix("Break one open and read its layers", "Intellect", Act("cut", "a crystal", at), [Need("They are hard: a hard, sharp tool.", have(("hard", 6), ("sharp", 5)))]),
            Fix("Feel for the current that runs through them", "Perception", Act("search", "the crystals", at), [Need("You need something that carries a current.", have(("conductive", 5)))]),
        ]), "crystal", {"place": place}))
    return out


def kit_materials():
    from .materials import Material

    return [Material(f"m:kit:{i}", name, "kit", "kit", dict(props)) for i, (name, props) in enumerate(KIT)]


def kit_items() -> list[dict]:
    return [{"id": "material", "mat": f"m:kit:{i}", "name": name, "props": dict(props), "rarity": "rare", "uses": 1}
            for i, (name, props) in enumerate(KIT)]
