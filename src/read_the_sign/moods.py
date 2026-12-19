"""The mood of a site (M18, Carlo: "steampunk, horror, sci-fi, dark, gore... a consequence of the world, not a label").
A site feels as it does because of what its world is: towns of boilers and rails feel steampunk, towns of thinking
engines feel like the future, a dying star, a dim sky or a people that bred a plague feel like horror, burned towns and
peoples fallen from what they were feel dark, big hunters and their leavings feel like gore. `of(world)` weighs it all;
the strongest wins, if it is strong enough (else the site is simply a wonder to see).

A mood changes words (a line now and then in what you see: `line`), events (one of its own on the way: `EVENTS`, and
the weight of some others: `WEIGHT`), and what goes wrong (heavy wounds and deaths told its way: `hurt`, `death`). The
ship's scan reads it from orbit (`FEEL`).
"""

from __future__ import annotations

from dataclasses import dataclass, field

from . import marks

MOODS = ("wonder", "steampunk", "scifi", "horror", "dark", "gore")


@dataclass
class Mood:
    name: str = "wonder"
    why: list[str] = field(default_factory=list)  # what makes it so, in words
    second: str = ""
    feel: str = ""  # what the scan says, when the usual words (FEEL) would not fit: a world where nobody lives


def feel(world) -> str:
    m = of(world)
    return m.feel or FEEL[m.name]


def of(world) -> Mood:
    """The mood of a site world (cached). Lone island worlds have none."""
    if getattr(world, "_mood", None) is not None:
        return world._mood
    world._mood = _weigh(world)
    return world._mood


def name(world) -> str:
    return of(world).name if world is not None else "wonder"


def _weigh(world) -> Mood:
    from .fauna import generate_species
    from .genesis import STARS, of_world

    past = of_world(world)
    cultures = [c for c in getattr(world, "cultures", []) if getattr(c, "pid", -1) >= 0]
    if past is None:
        return Mood()
    if not cultures:
        return _dead(world, past)
    score = {m: 0.0 for m in MOODS}
    why: dict[str, list[str]] = {m: [] for m in MOODS}

    def add(m, n, reason):
        score[m] += n
        why[m].append(reason)

    top = max(c.tech for c in cultures)
    growth = cultures[0].path == "growth"
    if top == 2 and not growth:
        add("steampunk", 4, "towns of boilers and rails")
    if top >= 3 and not growth:
        add("scifi", 2 + top, "towns of lightning and engines")
    if top >= 2 and growth:
        add("horror", 2, "engines that are bred beasts")
        add("scifi", 1 + top, "living engines")
    if past.light < 0.35:
        add("horror", 2, "a dim sky")
    if past.age > 0.8 * STARS[past.star][1]:
        add("horror", 2, "a star near its end")
    if past.fall in ("plague", "engines", "flare"):
        add("horror", 3, "what ended the old cities")
    if any(e.kind == "extinction" and e.ago < 0.02 for e in past.eras):
        add("gore", 1, "a great dying not long ago")
    burned = sum(1 for s in world.settlements if s.fallen_to is not None)
    if burned >= 2:
        add("dark", 1 + min(3, burned // 2), "towns burned by their neighbours")
    if any(c.peak > c.tech for c in cultures):
        add("dark", 2, "peoples fallen from what they were")
    if past.fall == "war":
        add("dark", 2, "a war that ended the old world")
        add("gore", 1, "a war that ended the old world")
    if "heavy" in past.pressures or "cold" in past.pressures:
        add("dark", 1, "a hard land to live on")
    big = [s for s in generate_species(world) if s.temperament == "aggressive" and s.size in ("medium", "large")]
    if len(big) >= 2:
        add("gore", min(3, len(big) - 1), "big hunters")
    if "oxygen" in past.pressures:
        add("gore", 1, "an air rich enough for big, fast hunters")
    ranked = sorted((m for m in MOODS if m != "wonder"), key=lambda m: (-score[m], MOODS.index(m)))
    best = ranked[0]
    if score[best] < 3:
        return Mood("wonder", [])
    second = ranked[1] if score[ranked[1]] >= 3 else ""
    return Mood(best, why[best], second)


DEAD = {  # M19: a world where nobody lives: what moves there, and how the ones before died, give its mood
    "machine": ("scifi", "machines still at work for nobody", ("The scan is full of the chatter of machines, and of no one at all: "
                "the works of the ones before still run, and nothing answers them.")),
    "cloud": ("horror", "a sky that thinks", ("Something in the scan is wrong: the clouds hold their shape against the wind, "
              "and turn as the ship passes over.")),
    "crystal": ("wonder", "stone that grows", "The scan reads life where there is only rock: the stone is growing, slowly, in patterns."),
    "plasma": ("wonder", "lights that live", "The scan finds lights over the high ground that move against the wind and feed on the field."),
}
DEATHS = {"war": ("horror", "a world its makers burned"), "bleed": ("horror", "the air bled out of a living world"),
          "boil": ("dark", "a world that boiled"), "freeze": ("dark", "a world that froze")}


def _dead(world, past) -> Mood:
    """Nobody lives here (mysteries.dead): what is left of the ones before and what moves in their place make the mood."""
    if past.strange in DEAD:
        m, why, feel = DEAD[past.strange]
        if past.gone in DEATHS:
            return Mood(m, [why, DEATHS[past.gone][1]], feel=feel)
        return Mood(m, [why], feel=feel)
    if past.gone in DEATHS:
        m, why = DEATHS[past.gone]
        return Mood("horror" if m == "horror" else "wonder", [why], feel="The scan finds cities and no one in them: "
                    f"{why}, long ago, and the ruins are all that answers.")
    return Mood("wonder", [], feel="The scan finds nobody at all; the land is quiet and keeps whatever it keeps.")


# --- words ---------------------------------------------------------------------------------------------------------
FEEL = {
    "wonder": "Nothing in the scan looks like danger, and a great deal of it looks worth seeing.",
    "steampunk": "The scan comes back thick with coal smoke and engine heat; iron rails run between the towns.",
    "scifi": "The scan is full of the chatter of machines: towns lit all night, signals, things that fly.",
    "horror": "Something in the scan is wrong: the life readings move when nothing should, and the ship cannot say at what.",
    "dark": "The scan shows burned towns, and walls round the living ones.",
    "gore": "The scan is full of big hunters, and of what they leave behind.",
}
LINES = {
    "steampunk": {
        "town": ["Chimneys smoke over {place}; brass pipes run along every wall, ticking as they cool.",
                 "A whistle shrieks somewhere in {place}, and a cloud of steam rolls down the street.",
                 "Carts with boilers in them clank past you, dripping hot water."],
        "wild": ["Far off, a plume of smoke marks an engine on the rails.", "Soot has settled on the {plant}; your fingers come away black.",
                 "An iron post stands in the {land}, its wire long gone."],
        "ruin": ["Rusted gears as tall as you lie in the rubble.", "A boiler burst here long ago; its iron curls outward like petals."],
        "night": ["Furnace-glow lights the clouds from below."]},
    "scifi": {
        "town": ["Lights run along the walls of {place}, and something overhead hums as it watches you.",
                 "Doors in {place} open before anyone touches them.", "A voice with nobody behind it greets you by a name it has guessed."],
        "wild": ["A thin light crosses the sky in a straight line and is gone.", "A mast stands in the {land}, blinking to itself.",
                 "Something small and quick flies over you, turns, and comes back for a second look."],
        "ruin": ["Dead screens fill a wall, one of them still flickering.", "Glass and a metal that does not rust lie under the dust."],
        "night": ["Far off, the lights of a town pulse slowly, like breathing."]},
    "horror": {
        "town": ["The doors of {place} are marked with signs you do not know, and the shutters stay closed by day.",
                 "People in {place} stop talking when you come near, and look past you, at something behind."],
        "wild": ["Nothing sings here. The {plant} move a little when there is no wind.",
                 "You find a ring of {plant} pressed flat, as if something had lain there, listening.",
                 "Every so often all the sounds stop at once, and then start again.",
                 "Something has been following your tracks, just off to the side."],
        "ruin": ["Scratches cover the inside of the door, all at the height of a child.", "The dust has been swept into patterns nobody would make."],
        "night": ["Out in the dark something calls in a voice almost like yours."]},
    "dark": {
        "town": ["Gallows stand at the gate of {place}; nobody meets your eye.",
                 "Guards with hard faces watch the street; a beggar holds out a hand with no fingers.",
                 "A pyre still smokes in the square of {place}."],
        "wild": ["A burned cart lies on its side; whatever it carried is long gone.", "Old graves line the way, more of them than there should be.",
                 "A pole by the way carries a warning, and what is left of the last one who did not heed it."],
        "ruin": ["The walls are black with old fire; bones lie where they fell."],
        "night": ["Fires burn on the hills, and nobody you could ask would say whose."]},
    "gore": {
        "town": ["Hides are stretched on frames along the street of {place}, still wet.", "The butchers of {place} work in the open; the gutters run red."],
        "wild": ["The bones of a big beast lie picked clean among the {plant}; the flies are busy.",
                 "Blood dries black on the stones; something was dragged off that way.",
                 "A carcass split from end to end lies in the {plant}, and something has been eating it from the inside."],
        "ruin": ["Something has made its larder here: bones, and worse, piled in the corners."],
        "night": ["Out in the dark something screams, then stops. Then the eating starts."]},
}
HURT = {  # a heavy wound, told the mood's way
    "gore": ["The wound is deep: you can see what is under the skin, and it is not the colour it should be.",
             "Blood runs down into your boots, warm, then cold."],
    "horror": ["For a moment the pain is far away, and you watch yourself bleed as if it were someone else.",
               "When you look at the wound again it is larger than you remember."],
    "dark": ["Nobody comes to help. Nobody ever does here."],
}
DEATH = {
    "gore": "It is too much. You fall, and the first of the scavengers are there before you stop breathing.",
    "horror": "It is too much. You fall. The last thing you hear is something coming closer, unhurried.",
    "dark": "It is too much. You fall, and nobody comes.",
}
WEIGHT = {"dark": {"robbers": 1.8, "thief": 1.6}, "horror": {"lost": 1.4}, "gore": {"sickness": 1.2}}


def line(scene, r, period: str) -> str:
    """Now and then, a line in the mood of the site about where you stand."""
    m = name(scene.world)
    if m not in LINES or r.random() > 0.45:
        return ""
    lm = scene.world.landmarks.get(scene.pos)
    where = "night" if period == "night" else ("town" if lm is not None and lm.kind in ("village", "town") else
                                                 "ruin" if lm is not None and lm.kind == "ruin" else "wild")
    pool = LINES[m].get(where) or LINES[m]["wild"]
    plant = "grass"
    codex = getattr(scene, "codex", None)
    if codex is not None:
        main, _ = codex.cover(scene.pos)
        if main is not None:
            plant = codex.ref(main)
    land = marks.plain(scene.world.biome_at(*scene.pos))
    text = r.choice(pool)
    if "{place}" in text and lm is None:
        return ""
    return text.format(place=lm.name if lm is not None else "", plant=plant, land=land)


def hurt(scene, r) -> str:
    return r.choice(HURT[name(scene.world)]) if name(scene.world) in HURT else ""


def death(scene) -> str:
    return DEATH.get(name(scene.world), "It is too much. You fall and do not get up.")


def _cycle():
    from . import cycle

    return cycle


# --- events -------------------------------------------------------------------------------------------------------
def chance(scene, kind: str, road: bool, night: bool) -> float:
    m = name(scene.world)
    return {("horror", "watcher"): 0.025 if night or not road else 0.01, ("gore", "carcass"): 0.03 if not road else 0.01,
            ("steampunk", "engine"): 0.05 if road else 0.0, ("scifi", "drone"): 0.03, ("dark", "press"): 0.025 if road else 0.008
            }.get((m, kind), 0.0)


EVENTS = {"watcher": "wild", "carcass": "beast", "engine": "people", "drone": "wild", "press": "people"}


def watcher(ev):
    """Horror: something follows you, and stops when you stop."""
    cy = _cycle()
    s = ev.s

    def face(d: int):
        if d <= 1:
            s.write("You turn, and there is nothing; when you turn back, it is closer. You run, and you do not stop for a long time." if d else
                    "You turn, and it is there, nearer than anything should be. You do not remember the next hour, only the cuts.")
            ev.hurt(cy.epic(s) if d == 0 else 2, "Taken by something that followed in the dark.")
            ev.wait(2 if d else 4)
            s.state.energy = max(0, s.state.energy - 2)
        elif d == 2:
            s.write("You stand and wait. After a long time the steps go away, and the sounds come back.")
            ev.wait(1)
        else:
            s.write("You stand your ground and call out. It goes, and where it stood you find something it dropped." if d == 4 else
                    "You stand your ground. Whatever it is, it goes.")
            if d == 4:
                ev.find("ruin", ev.key("watcher"), "Where it stood.", 1)

    def hide(d: int):
        if d <= 1:
            s.write("You hide, and you hear it breathe on the other side of the stone. When it goes, it takes something of yours." if d else
                    "You hide, and it finds you as if you had called it.")
            if d:
                ev.lose_item("taken while you hid")
            else:
                ev.hurt(cy.epic(s), "Found where it hid by something that followed.")
        else:
            s.write("You keep still until the steps go past, and away.")

    return cy.Encounter("Followed", "Steps behind you that stop when you stop. When you look, there is nothing there; the sounds of the land have gone quiet.", [
        cy.Option("Turn and face it", "Courage", face), cy.Option("Stand still and wait it out", "Calm", face),
        cy.Option("Hide and let it pass", "Stealth", hide)])


def carcass(ev):
    """Gore: a fresh kill left in the open. What it holds is yours, if what killed it does not come back."""
    cy = _cycle()
    s = ev.s

    def take(d: int):
        ev.wait(1)
        if d <= 1:
            s.write("You are elbow-deep in it when the killer comes back for its meal." if d else
                    "It comes back while your hands are full, and it does not stop at the carcass.")
            ev.hurt(cy.epic(s) if d == 0 else 3, "Killed over a carcass by what had killed it.")
            return
        s.write("You cut what you can and go, fast, with the flies following you." if d < 4 else "You take the best of it and go before anything comes.")
        ev.find("large_creature", ev.key("carcass"), "What the carcass gives.", 1 if d == 4 else 0)

    def read(d: int):
        if d <= 1:
            s.write("You cannot make out what killed it; that is the worst of it.")
            return
        s.write("The bites tell you its size, and the tracks tell you which way it went: the other way.")
        ev.wait(1)

    return cy.Encounter("A fresh kill", "A big beast lies torn open in the open, still warm. Whatever killed it has only eaten the soft parts, and will be back.", [
        cy.Option("Take what you can from it", "Courage", take), cy.Option("Read the bites and tracks", "Instinct", read),
        cy.Option("Go round it, wide", None, lambda d: s.write("You go wide round it, and the flies do not follow."), idle=True)])


def engine(ev):
    """Steampunk: an engine on the road, hissing, its driver in trouble."""
    cy = _cycle()
    s = ev.s
    people = s.nearest_people(s.pos)

    def ride(d: int):
        if d <= 1:
            s.write("You jump for the step and miss; the wheels go by a hand from your head." if d else
                    "You jump for the step, and the engine drags you twenty paces before you let go.")
            ev.hurt(cy.epic(s, heavy=False) if d == 0 else 2, "Crushed under an engine on the road.")
            return
        s.write("You swing up behind the boiler and ride it, hot and deafened, a good way down the road.")
        s.state.energy = min(10, s.state.energy + 2)  # the hours you would have walked, sitting down

    def mend(d: int):
        ev.wait(2)
        if d <= 1:
            s.write("The valve you touch spits steam into your face." if d else "You open the wrong cock and the boiler screams; the blast throws you into the ditch.")
            ev.hurt(cy.epic(s, heavy=False) if d == 0 else 2, "Scalded by an engine's boiler.")
            return
        s.write("You find the stuck valve and free it; the driver laughs, and gives you something for your trouble.")
        ev.find("traveller", ev.key("engine"), "What the driver gives you.", 1 if d == 4 else 0)

    return cy.Encounter("An engine on the road", "A boiler on wheels comes clanking up the road, leaking steam from every joint; its driver shouts at it as if it could hear.", [
        cy.Option("Ride on the back of it", "Agility", ride), cy.Option("Help the driver mend it", "Craft", mend),
        cy.Option("Step aside and let it pass", None, lambda d: s.write("It clanks past and is gone in its own cloud."), idle=True)], people=people)


def drone(ev):
    """Sci-fi: a small machine that watches you."""
    cy = _cycle()
    s = ev.s

    def let(d: int):
        if d <= 1:
            s.write("It scans you with a red light, and you feel it in your teeth for an hour." if d else
                    "It does not like what it sees: something in it fires, and you go down.")
            ev.hurt(cy.epic(s) if d == 0 else 2, "Shot by a watching machine.")
            return
        s.write("It looks you over, chirps, and flies off the way you are going: it was showing you the way." if d == 4 else
                "It looks you over and loses interest.")
        if d == 4:
            ev.find("traveller", ev.key("drone"), "Where it showed you.", 0)

    def hide(d: int):
        if d <= 1:
            s.write("It finds you anyway, and follows you for an hour, close enough to touch.")
            ev.wait(1)
        else:
            s.write("You keep under cover until it gives up.")

    return cy.Encounter("A watching machine", "Something small hums down out of the sky and hangs in the air in front of you, turning a glass eye.", [
        cy.Option("Stand still and let it look", "Calm", let), cy.Option("Get under cover", "Stealth", hide)])


def press(ev):
    """Dark: a press-gang looking for hands, and not asking."""
    cy = _cycle()
    s = ev.s
    people = s.nearest_people(s.pos)

    def talk(d: int):
        if d <= 1:
            s.write("They do not listen. You work a day in chains before you slip them." if d else
                    "They do not listen, and when you argue they make an example of you.")
            ev.wait(10 if d else 6)
            s.state.energy = 0
            if d == 0:
                ev.hurt(cy.epic(s), "Worked to death by a press-gang.")
            return
        s.write("You talk your way out of it: off-worlders are bad luck, you tell them, and they believe you.")

    def slip(d: int):
        if d <= 1:
            talk(d)
            return
        s.write("You are off the road and into the brush before they look your way.")

    def fight(d: int):
        if d <= 1:
            s.write("There are too many of them." if d else "There are too many of them, and they are angry now.")
            ev.hurt(cy.epic(s) if d == 0 else 3, "Beaten to death by a press-gang.")
            ev.lose_item("taken by the press-gang")
            return
        s.write("You break through them and run, and they do not think you are worth the chase.")

    return cy.Encounter("A press-gang", "A gang with clubs and a cart full of the unlucky blocks the road: they need hands, and they are not asking.", [
        cy.Option("Talk your way out", "Tongues", talk), cy.Option("Break through them", "Vigor", fight),
        cy.Option("Slip off the road before they see you", "Stealth", slip)], people=people)
