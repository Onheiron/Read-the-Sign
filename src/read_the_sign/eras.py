"""M20 the ages you can see (Carlo, 2026-12-19: "the modern, steampunk, futuristic settings do not look it: a half-boiled
reskin of the usual"). How far the nearest people have come (tech.py) now shapes what you walk through, not only a line in
their streets:

- the land: roads become railways, paved roads under wires, highways, glowing ways (`road_noun`, grammar's road noun);
  far off you see the chimneys of a steam town by day, the glow of a city at night, airships, aircraft, lights that cross
  the stars; near the roads, telegraph poles, pylons, masts, fences, the litter of an age; where a people fell from it, rusted
  rails and dead pylons (`horizon`, in every view);
- their towns: what you see when you walk in, by age and path (`TOWNS`, `grammar.settlement_here`), a city once it has
  lightning (`town_word`); who meets you at the gate (`GATES`, `cycle.village_greeting`);
- what happens on their roads (`EVENTS`, `cycle.Events`): a patrol that wants your papers, a live wire down across the way,
  a blast at the works, a train you can jump (it takes you hours down the line toward a town);
- what they give: a tool from their hands bears their age's name (`name_tool`: an oil lamp, an electric torch, a cold light).

`level(world, pos)` is the age of the nearest living people (path, level, fallen); lone islands and dead worlds are 0.
"""

from __future__ import annotations

import math

from . import marks, tech


def _cycle():
    from . import cycle

    return cycle


# --- whose age is it here ------------------------------------------------------------------------------------------------
def level(world, pos) -> tuple[str, int, bool]:
    """(path, level, fallen) of the nearest people's town within reach; ("fire", 0, False) where there is none to say."""
    cache = world.__dict__.setdefault("_eras", {})
    if pos in cache:
        return cache[pos]
    out = ("fire", 0, False)
    if getattr(world, "site", None) is not None and world.cultures:
        towns = [lm for lm in world.landmarks.values() if lm.kind in ("village", "town") and lm.peoples]
        if towns:
            t = min(towns, key=lambda lm: (math.dist(lm.pos, pos), lm.pos))
            if math.dist(t.pos, pos) <= 16:
                c = world.cultures[t.peoples[0]]
                if getattr(c, "pid", -1) >= 0:
                    out = (tech.path_of(c), tech.level(c), tech.fallen(c))
    cache[pos] = out
    return out


def nearest_town(world, pos):
    towns = [lm for lm in world.landmarks.values() if lm.kind in ("village", "town") and lm.peoples]
    return min(towns, key=lambda lm: (math.dist(lm.pos, pos), lm.pos)) if towns else None


def town_word(lm, world) -> str:
    """"city" for a town of lightning or beyond: what you call it in prose."""
    if lm.kind != "town" or not lm.peoples or not world.cultures:
        return lm.kind
    c = world.cultures[lm.peoples[0]]
    return "city" if getattr(c, "pid", -1) >= 0 and tech.level(c) >= 3 and not tech.fallen(c) else lm.kind


# --- the land --------------------------------------------------------------------------------------------------------------
ROADS = {
    "fire": {2: ["a railway beside the road", "iron rails along the road", "a road with a railway at its side"],
             3: ["a paved road under humming wires", "a paved road lined with pylons", "a straight paved road"],
             4: ["a smooth highway", "a highway with masts along it", "a broad grey highway"],
             5: ["a glowing way", "a road that shines faintly", "a way of something smoother than stone"]},
    "growth": {2: ["a road trodden by great bred beasts", "a road of packed shell"], 3: ["a road under glowing vines", "a road of grown stone"],
               4: ["a living road that heals its ruts", "a road of grown stone, warm underfoot"], 5: ["a way that grows ahead of you"]},
}
FALLEN_ROADS = ["a road with rusted rails sunk in it", "a broken paved road", "a road along a line of dead pylons"]


def road_noun(world, pos, r) -> str:
    """The road as their age made it, or "" for the usual words."""
    path, lv, fell = level(world, pos)
    if fell and lv >= 1:
        return r.choice(FALLEN_ROADS)
    pool = ROADS[path].get(min(lv, 5))
    return r.choice(pool) if pool else ""


FAR = {  # what the age of a town shows from far off: by path, level, day or night ({place} = the town, {dir} = which way)
    "fire": {2: {"day": ["Far to the {dir}, the chimneys of {place} smudge the sky with smoke.",
                         "A plume of steam crawls along the land to the {dir}: a train, heading for {place}.",
                         "An airship hangs over {place}, far to the {dir}, its engines a faint drone."],
                 "night": ["To the {dir} the furnaces of {place} light the bottoms of the clouds red.",
                           "Far to the {dir} a train goes by in the dark, sparks streaming from its stack."]},
             3: {"day": ["Far to the {dir}, pylons stride across the land toward {place}, their wires singing.",
                         "Something flies over {place} to the {dir}, too fast and too straight for a bird.",
                         "The towers of {place} stand to the {dir}, glass catching the light."],
                 "night": ["To the {dir} {place} is a lake of light on the horizon; the stars are fewer over it.",
                           "Lights move along a line to the {dir}: carts with lamps, all running to {place}."]},
             4: {"day": ["High over {place}, to the {dir}, something draws a white line across the sky.",
                         "A mast stands on every hill toward {place}, blinking to each other.",
                         "Far to the {dir} things fly over {place} in their dozens, coming and going on errands of their own."],
                 "night": ["A light crosses the stars from one edge of the sky to the other: something made, going round the world.",
                           "To the {dir} {place} glows, and beams of light sweep the clouds above it."]},
             5: {"day": ["To the {dir}, {place} seems to float a little above the land; your eyes slide off its edges.",
                         "Something huge and silent hangs over {place}, to the {dir}, and nobody seems to mind it."],
                 "night": ["Points of light rise from {place}, to the {dir}, and do not come down."]}},
    "growth": {2: {"day": ["To the {dir}, great bred beasts haul loads toward {place}, slow as hills."],
                   "night": ["To the {dir} the grown lamps of {place} glow green."]},
               3: {"day": ["Living lights pulse along the vines that run toward {place}, to the {dir}."],
                   "night": ["To the {dir} {place} glows like a field of fireflies; the glow breathes."]},
               4: {"day": ["Things with wings that were never birds fly to and from {place}, to the {dir}."],
                   "night": ["Over {place}, to the {dir}, the clouds themselves give off a faint light."]},
               5: {"day": ["To the {dir} {place} is a forest that thinks; the air hums near it."], "night": ["To the {dir} the land itself is lit."]}},
}
NEAR = {  # what the age leaves in the land near its roads and towns
    "fire": {2: ["Telegraph poles march beside the way, one wire sagging between them.", "A pile of coal lies by the way, spilled from a wagon.",
                 "A milestone of cast iron tells the miles to {place}.", "A fence of wire runs along the land, and a sign says keep out."],
             3: ["A pylon stands over you, humming; the air smells sharp beneath it.", "Painted lines and a sign: {place}, and a number.",
                 "Broken glass and a crushed tin lie in the grass, left by somebody from {place}."],
             4: ["A post by the way watches you with a glass eye, and turns as you pass.", "A small machine is mowing the edge of the way, all by itself.",
                 "A voice from a post by the way tells you something in the tongue of {place}, and repeats it."],
             5: ["The air by the way shimmers where nothing is.", "A thing like a seed of light drifts beside you for a while, then goes back to {place}."]},
    "growth": {2: ["Dung of great beasts lies along the way, and a cart-shell left to rot."], 3: ["A grown lamp glows in a ditch by the way."],
               4: ["A tree by the way turns a bud toward you, like an eye."], 5: ["The ground here is warm, and moves a little when you stand still."]},
}
FALLEN_NEAR = ["Rails rust in the grass, going nowhere.", "A dead pylon leans over the way, its wires on the ground.",
               "An engine lies on its side by the way, trees growing through it.", "A mast stands black against the sky, silent for a hundred years."]


def _fresh(scene, pool: list[str]) -> list[str]:
    """The lines not told yet in this run, or all of them again once every one was."""
    told = scene.state.__dict__.setdefault("_era_told", set())  # for the run, whatever scene tells it
    left = [x for x in pool if x not in told]
    if not left:
        told.difference_update(pool)
        left = list(pool)
    return left


def horizon(scene, r, period: str) -> str:
    """Now and then, a sign of the age of the nearest people: far off (their town), or near the way."""
    world, pos = scene.world, scene.pos
    path, lv, fell = level(world, pos)
    if lv < 2 and not (fell and lv >= 1):
        return ""
    t = nearest_town(world, pos)
    if t is None or r.random() > 0.65:
        return ""
    if fell:
        return r.choice(FALLEN_NEAR)
    road = pos in world.roads or any((pos[0] + dx, pos[1] + dy) in world.roads for dx in (-1, 0, 1) for dy in (-1, 0, 1))
    if t.pos != pos and (not road or r.random() < 0.5):
        pool = FAR[path].get(min(lv, 5), {}).get("night" if period == "night" else "day", [])
        if t.kind == "village":  # a village has no towers, no lake of light: only what passes by it
            pool = [x for x in pool if not any(w in x for w in ("towers", "lake of light", "glows", "chimneys", "furnaces", "floats"))]
        pool = _fresh(scene, pool)
        if pool:
            d = world.bearing(pos, t.pos) or "north"
            line = r.choice(pool)
            scene.state._era_told.add(line)
            return line.format(dir=marks.direction(d), place=t.name)
    pool = _fresh(scene, NEAR[path].get(min(lv, 5), []))
    if not pool or not (road or math.dist(pos, t.pos) <= 5):
        return ""
    line = r.choice(pool)
    scene.state._era_told.add(line)
    return line.format(place=t.name)


# --- their towns -----------------------------------------------------------------------------------------------------------
TOWNS = {  # walking in: the first sentence of a town, by path and level ({place}, {homes})
    "fire": {2: ["You walk into {place} through smoke and steam: brick {homes} black with soot, iron bridges, a station whose clock is always right.",
                 "{place} clanks and hisses round you: rails down the main street, foundries with their doors open on the fire, {homes} crowded behind them.",
                 "Gas lamps line the streets of {place}, lit even by day in the smoke; the {homes} lean together over cobbles worn by iron wheels."],
             3: ["You walk into {place} under wires: {homes} of brick and glass, shop windows lit from inside, carts that hum by without beasts.",
                 "{place} is louder than any town you have seen: machines in every yard, wires overhead, a tram ringing its bell down the street.",
                 "The streets of {place} are paved and lit; posters cover the walls of the {homes}, and a loudspeaker on a pole reads out the news."],
             4: ["You walk into {place} and it notices you: doors open, screens on the walls change to greet a stranger, towers of glass go up into the haze.",
                 "{place} is quiet for its size: carts glide without wheels touching the road, drones carry parcels between the towers, and everyone talks to someone who is not there.",
                 "The towers of {place} are lit from within; down in the streets, people of every kind walk among {homes} that adjust their windows to the sun."],
             5: ["{place} does not look built: its {homes} are grown or poured or thought into being, and they move slightly when you are not watching.",
                 "You walk into {place} and the street meets your feet; light comes from nowhere, the air tastes of nothing, and nobody is in a hurry."]},
    "growth": {2: ["You walk into {place} past pens of great bred beasts that do its work; the {homes} are shell and woven living wood.",
                   "{place} smells of beasts and sap: haulers the size of houses kneel in the square, and the {homes} are hung with grown lamps."],
               3: ["{place} glows: vines of living light run along the {homes}, and bred messengers fly between the roofs.",
                   "The {homes} of {place} breathe; doors open like leaves, and the street is soft underfoot."],
               4: ["{place} is one great grown thing: halls like hollow trees, bridges like roots, minds bred into its walls that watch you go by."],
               5: ["{place} is alive, and knows you are here; it opens a way for you and closes it behind."]},
}
GATES = {  # who meets you at a gate of their age, at the first visit (cycle.village_greeting)
    "fire": {2: "a gatekeeper in a brass-buttoned coat, with a ledger", 3: "a clerk behind a window, who wants your name and your papers",
             4: "a voice from the gate itself, and then a guard who has seen everything you carry",
             5: "nobody, and then somebody who was always there"},
    "growth": {2: "a herder on a bred beast twice your height", 3: "a keeper with a bred thing on a leash that tastes the air at you",
               4: "a grown guard that is half tree", 5: "the town itself"},
}


def town_scene(lm, world, r) -> str:
    """The first sentence of a town of an age (level ≥ 2), or "" for the old words."""
    if not lm.peoples or not world.cultures:
        return ""
    c = world.cultures[lm.peoples[0]]
    if getattr(c, "pid", -1) < 0 or tech.fallen(c):
        return ""
    pool = TOWNS[tech.path_of(c)].get(min(tech.level(c), 5))
    return r.choice(pool).format(place=lm.name, homes=c.homes) if pool else ""


def gate(world, lm) -> str:
    if not lm.peoples or not world.cultures:
        return ""
    c = world.cultures[lm.peoples[0]]
    if getattr(c, "pid", -1) < 0 or tech.fallen(c):
        return ""
    return GATES[tech.path_of(c)].get(min(tech.level(c), 5), "")


# --- what they make --------------------------------------------------------------------------------------------------------
def name_tool(item: dict, world, pos) -> dict:
    """A tool given or found among a people bears the name of their age (tech.TOOLS): an oil lamp, an electric torch."""
    path, lv, fell = level(world, pos)
    if lv < 2 or fell or "id" not in item:
        return item
    names: dict[str, str] = {}
    for n in range(1, min(lv, 5) + 1):
        names.update(dict(tech.TOOLS[path].get(n, [])))
    if item["id"] in names:
        item["name"] = names[item["id"]]
    return item


# --- what happens on their roads ------------------------------------------------------------------------------------------
EVENTS = {"patrol": "people", "wire": "wild", "blast": "people", "train": "wild"}


def chance(scene, kind: str, road: bool, night: bool) -> float:
    path, lv, fell = level(scene.world, scene.pos)
    if fell or path != "fire":
        return 0.0
    return {"patrol": 0.04 if road and lv >= 3 else 0.0, "wire": 0.02 if road and lv >= 3 else 0.0,
            "blast": 0.02 if lv >= 2 and _near_town(scene, 4) else 0.0, "train": 0.05 if road and lv >= 2 and not night else 0.0}[kind]


def _near_town(scene, d: float) -> bool:
    t = nearest_town(scene.world, scene.pos)
    return t is not None and math.dist(t.pos, scene.pos) <= d


def patrol(ev):
    """Lightning or beyond: a patrol on the road wants to know who you are."""
    cy = _cycle()
    s = ev.s
    people = s.nearest_people(s.pos)
    t = nearest_town(s.world, s.pos)
    where = t.name if t else "the city"

    def talk(d: int):
        if d <= 1:
            s.write("They do not like your answers. They hold you at a post for half a day and take a fine from your pack." if d else
                    f"They do not like your answers, or your face. They hold you overnight in {where}, and not gently.")
            ev.wait(6 if d else 12)
            ev.lose_item("taken as a fine")
            if d == 0:
                ev.hurt(3, "Beaten to death in a cell.")
            return
        s.write("You answer every question, and they wave you on." if d < 4 else
                "You answer so well that they give you a pass, and tell you where the trouble is on this road.")
        if d == 4:
            ev.find("traveller", ev.key("patrol"), "They tell you about the road.", 0)

    def papers(d: int):
        if d <= 1:
            talk(d)
            return
        s.write("You show them something with the ship's seal; they have never seen one, and do not want to admit it. They let you go.")

    def slip(d: int):
        if d <= 1:
            s.write("They see you leave the road, and that is all they need." if d else "They see you run, and their dogs do the rest.")
            ev.hurt(cy.epic(s) if d == 0 else 2, "Shot running from a patrol.")
            ev.wait(4)
            return
        s.write("You are off the road and out of sight before they reach where you were.")

    return cy.Encounter("A patrol", f"A patrol from {where} blocks the road: uniforms, a vehicle ticking as it cools, and an officer who wants your papers.", [
        cy.Option("Answer their questions", "Presence", talk), cy.Option("Show the ship's seal as your papers", "Tongues", papers),
        cy.Option("Leave the road before they reach you", "Stealth", slip)], people=people)


def wire(ev):
    """A live wire down across the way."""
    cy = _cycle()
    s = ev.s

    def step(d: int):
        if d <= 1:
            s.write("The wire jumps as you pass. You wake on your back with your teeth aching." if d else
                    "The wire jumps to your foot. The world goes white.")
            ev.hurt(cy.epic(s, heavy=True) if d == 0 else 3, "Killed by a fallen wire.")
            return
        s.write("You step over it, slowly, and the hum follows you a while.")

    def round_(d: int):
        if d <= 1:
            s.write("The way round takes you through brambles and a ditch, and longer than you thought.")
            ev.wait(3)
            return
        s.write("You find a way round, and a post where the wire can be cut off; you leave it dead for the next walker." if d == 4 else
                "You find a way round.")

    return cy.Encounter("A fallen wire", "A wire has come down across the way, writhing a little and humming, sparks where it touches wet ground.", [
        cy.Option("Step over it", "Agility", step), cy.Option("Find a way round", "Perception", round_)])


def blast(ev):
    """A boiler or a works blows up near a town of steam or more."""
    cy = _cycle()
    s = ev.s
    people = s.nearest_people(s.pos)

    def help_(d: int):
        if d <= 1:
            s.write("You run toward it; a second blast throws you down." if d else "You run toward it, and the second blast is bigger.")
            ev.hurt(cy.epic(s, heavy=True) if d == 0 else 3, "Killed helping at a works that blew up.")
            return
        s.write("You pull two of them out before the roof comes down. Their people will not forget it." if d >= 3 else
                "You help them carry out the hurt, and nobody thanks you, nobody has the time.")
        if people is not None and d >= 3:
            from . import deeds

            deeds.did(s.state, "helped", people, s.world.cultures[people].name)
            deeds.shift(s.state, people, 1)
        ev.wait(3)
        ev.find("village", ev.key("blast"), "They give you what they can spare.", 1 if d == 4 else 0)

    def away(d: int):
        s.write("You keep away from it, and walk on with the smoke behind you." if d else
                "You keep away from it, but the smoke finds you, and you cough for hours.")
        if d == 0:
            s.state.energy = max(0, s.state.energy - 3)

    return cy.Encounter("A blast", "A boom rolls over you; to one side a works has blown open, steam and screams coming out of it.", [
        cy.Option("Run to help", "Courage", help_), cy.Option("Keep away", "Calm", away, idle=True)], people=people)


def train(ev):
    """A train comes along the line: jump it, and it carries you hours toward a town."""
    cy = _cycle()
    s = ev.s
    t = nearest_town(s.world, s.pos)

    def jump(d: int):
        if d <= 1:
            s.write("You miss the step and the ground hits you hard; the train goes on without you." if d else
                    "You catch the rail, and lose it, and the wheels are very close.")
            ev.hurt(cy.epic(s, heavy=True) if d == 0 else 2, "Killed jumping a train.")
            return
        s.write("You swing up onto a wagon and ride it to the next halt, watching the land go by faster than you could ever walk." +
                (f" A painted board there shows the line and the way to {t.name}; you walk back to where you left your way." if t else ""))
        if t is not None and f"gossip:{t.pos[0]},{t.pos[1]}" not in s.state.knowledge:  # the line shows you the way to it
            s.state.knowledge.append(f"gossip:{t.pos[0]},{t.pos[1]}")
        ev.wait(1)

    def watch(d: int):
        s.write("You watch it go by: wagon after wagon, faces at the windows looking at you as at a beast in a field.")

    return cy.Encounter("A train", "Down the line comes a train, smoke and noise and iron, slowing on the climb.", [
        cy.Option("Jump onto a wagon", "Agility", jump), cy.Option("Watch it go by", "Calm", watch, idle=True)])

