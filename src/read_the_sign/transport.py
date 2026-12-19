"""M21 how you go (Carlo, 2026-12-19: "mounts and vehicles, to find, catch, train, learn to drive; caravans, chariots, taxis,
transport of every kind"). Three ways not to walk, all chosen where you choose your pace (`scenes.PaceScene`) and walked by
the same journey (`WorldScene._journey`), tile by tile, with `factor` on each tile's hours:

- **a mount** (`state.mount`): a beast you tamed (`cycle.tame`) and broke to ride (`break_in`, a SOLVE offered wherever it
  follows you), or one bought in a village that keeps beasts (`for_sale`). Fast on open land, slower in woods, led by the
  halter on steep ground; it grazes where it finds its food and eats from your bag where it does not; you may be thrown
  (`thrown`, less as you ride better: `state.ride` 0-3);
- **a vehicle** (`state.vehicle`): bought in a market of steam or beyond (`VEHICLES`, by path and level): wheels fly on roads
  and crawl off them, hovering things go anywhere but up a mountain; most burn fuel (`fuel`, a quality: flammable for
  boilers and engines, conductive for cells), filled in any town of their age or from a material you carry; it can break
  down (`breakdown`, less as you drive better: `state.drive` 0-3);
- **a fare** (`SERVICES`): from a town to another, a caravan (slow, safe, they feed you), a coach, a train on the line of
  one people, a cab within reach of a city, an airship between their towns; a bred hauler or grown flier on the growth path.
  Paid with something from your pack (`fare`) until there is money (M22). Nothing finds you on a train or in the air.
"""

from __future__ import annotations

import math

from . import items, marks, rng, tech

OPEN = {"grassland", "savanna", "desert", "tundra", "beach", "badlands", "hills"}
WOODS = {"forest", "jungle", "taiga", "swamp", "mangrove"}
STEEP = {"mountain", "peak", "glacier"}

# (id, name, kind, fuel quality or "", speed on its ground)
VEHICLES = {
    "fire": {2: [("velocipede", "velocipede", "wheels", "", 0.55), ("steamcart", "steam tricycle", "wheels", "flammable", 0.4)],
             3: [("motorbike", "motorbike", "wheels", "flammable", 0.3), ("ecart", "electric cart", "wheels", "conductive", 0.32)],
             4: [("skimmer", "hover-skimmer", "hover", "conductive", 0.35)],
             5: [("glider", "silent glider", "hover", "glowing", 0.25)]},
    "growth": {3: [("gskimmer", "grown skimmer", "hover", "nutritious", 0.4)], 4: [("gskimmer", "grown skimmer", "hover", "nutritious", 0.35)],
               5: [("gskimmer", "grown skimmer", "hover", "nutritious", 0.3)]},
}
# fares: id -> (label, what it is, speed, events, where it runs)
SERVICES = {
    "caravan": ("Join a caravan of the {P}", "slow but safe; they feed you on the way", 0.9, 0.15),
    "coach": ("Take the coach", "a seat in a rattling coach, along the road", 0.55, 0.3),
    "train": ("Take the train", "the line runs there: hours instead of days", 0.15, 0.0),
    "cab": ("Hire a cab", "a driver who knows every road round the city", 0.35, 0.1),
    "airship": ("Fly by airship", "straight over everything, high and slow and steady", 0.12, 0.0),
    "hauler": ("Ride on a bred hauler", "a beast the size of a house that knows the road", 0.6, 0.2),
    "flier": ("Fly on a grown flier", "a thing with wings that was bred to carry", 0.18, 0.0),
}
PACES = {  # merged into cycle.PACES: name, slow (the tiles' own factor does the rest), what it is
    "ride": ("Ride", 1.0, "on your mount: fast on open land, led by hand on steep ground"),
    "drive": ("Drive", 1.0, "in your vehicle: fast on its ground, slow off it"),
    **{k: (v[0].split(" ")[0], 1.0, v[1]) for k, v in SERVICES.items()},
}
PACE_EVENTS = {"ride": {"*": 0.7}, "drive": {"*": 0.5}, **{k: {"*": v[3]} for k, v in SERVICES.items()}}
PASSENGER = set(SERVICES)


def mount_of(scene):
    sid = getattr(scene.state, "mount", "")
    return scene.species.get(sid) if sid and hasattr(scene, "species") else None


def mount_word(scene) -> str:
    sp = mount_of(scene)
    return scene.creature_word(sp) if sp is not None and hasattr(scene, "creature_word") else (sp.short() if sp else "")


def factor(scene, tile, pace: str) -> float:
    """How much of a walker's hours a tile takes, going this way."""
    w = scene.world
    biome = w.biome_at(*tile)
    road = tile in w.roads
    if pace == "ride":
        sp = mount_of(scene)
        if sp is None:
            return 1.0
        if biome in STEEP:
            return 1.15  # you lead it by the halter
        base = 0.5 if sp.size == "large" else 0.6
        return base * (1.5 if biome in WOODS else 1.0) * (0.9 if road else 1.0)
    if pace == "drive":
        v = scene.state.vehicle
        if not v:
            return 1.0
        if v.get("fuel_need") and v.get("fuel", 0) <= 0:
            return 1.6 if v["kind"] == "wheels" else 1.3  # pushing it
        if v["kind"] == "wheels":
            return v["speed"] if road else (1.6 if biome in WOODS | STEEP else 0.9)
        return 1.5 if biome in STEEP else v["speed"]
    if pace in SERVICES:
        speed = SERVICES[pace][2]
        if pace in ("train", "coach", "cab", "caravan", "hauler"):
            return speed if road else max(speed * 2, 0.6)
        return speed
    return 1.0


# --- fares -------------------------------------------------------------------------------------------------------------
def _people(scene, lm):
    c = scene.world.cultures[lm.peoples[0]] if lm is not None and lm.peoples and scene.world.cultures else None
    return c if c is not None and getattr(c, "pid", -1) >= 0 else None


def services(scene, path, dest_lm) -> list[str]:
    """The fares from here to there: you stand in a town or village, and the way ends in one."""
    w = scene.world
    here = w.landmarks.get(scene.pos)
    if here is None or here.kind not in ("village", "town") or dest_lm is None or dest_lm.kind not in ("village", "town"):
        return []
    c, d = _people(scene, here), _people(scene, dest_lm)
    if c is None:
        return []
    if f"banned:{here.name!s}" in scene.state.claimed:
        return []
    lv, growth = tech.level(c), tech.path_of(c) == "growth"
    roads = sum(1 for t in path if t in w.roads) / max(1, len(path))
    same = d is not None and d.index == c.index
    out = []
    if roads >= 0.6:
        out.append("caravan")
        if not growth and lv in (1, 2):
            out.append("coach")
        if growth and lv >= 2:
            out.append("hauler")
    if not growth and lv >= 2 and same and roads >= 0.7 and not tech.fallen(c):
        out.append("train")
    if not growth and lv >= 3 and math.dist(here.pos, dest_lm.pos) <= 14 and not tech.fallen(c):
        out.append("cab")
    if lv >= 3 and same and not tech.fallen(c):
        out.append("flier" if growth else "airship")
    return out


def _price_items(st) -> list[dict]:
    goods = [i for i in st.inventory if i["id"] != "food" and not i.get("held")]
    return sorted(goods, key=lambda i: (items.RARITIES.index(i.get("rarity", "common")), str(i.get("name", i["id"]))))


def fare_text(scene, value: int = 1) -> str:
    goods = _price_items(scene.state)
    if not goods:
        return "you have nothing to pay with"
    return f"for your {marks.plain(str(items.name(goods[0])))}" if value <= 1 else f"for {value} things from your pack"


def pay(scene, value: int = 1) -> bool:
    """Until there is money (M22), a fare or a price is the least of what you carry."""
    st = scene.state
    goods = _price_items(st)
    if len(goods) < value:
        return False
    for g in goods[:value]:
        st.inventory.remove(g)
        scene.write(f"You pay with your {items.name(g)}.")
    return True


def board(scene, pace: str, dest: str) -> bool:
    """Before a fare: pay it. False if you cannot."""
    if pace not in SERVICES:
        return True
    if not pay(scene):
        scene.write("You have nothing they will take for the fare.")
        return False
    scene.write({"caravan": f"The caravan master takes you on; you walk beside the beasts toward {dest}.",
                 "coach": f"You squeeze into the coach for {dest}.", "train": f"You find a seat on the train for {dest}; the whistle goes.",
                 "cab": f"The driver nods at {dest} and pulls out into the street.",
                 "airship": f"You climb the mast and step aboard; the ropes are cast off and the ground falls away under you.",
                 "hauler": f"You climb onto the back of the hauler, among the bales, for {dest}.",
                 "flier": f"The flier kneels for you, and then the ground is gone."}[pace])
    return True


def arrived(scene, pace: str, hours: float) -> list[str]:
    """After a trip: what it did to you and to what carries you."""
    st = scene.state
    out = []
    if pace in ("ride", "drive") or pace in PASSENGER:
        st.tired_clock = max(0, st.tired_clock - int(hours) // 2)  # carried, you tire half as much
    if pace == "caravan":
        st.food = max(st.food, 8)
        out.append("The caravan fed you on the way.")
    if pace == "ride" and st.ride < 3 and hours >= 4:
        st.ride += 1
        out.append(["You keep your seat better now.", "You and your mount have learned each other.", "You ride as if you were born to it."][st.ride - 1])
    if pace == "drive" and st.drive < 3 and hours >= 3:
        st.drive += 1
        out.append(["You have the feel of the controls now.", "You drive without thinking about it.", "You could drive it blind."][st.drive - 1])
    return out


def on_tile(scene, tile, pace: str, hours: float) -> list[str]:
    """Each tile of a trip on your own mount or vehicle: it eats, it drinks fuel."""
    st = scene.state
    out = []
    if pace == "ride":
        sp = mount_of(scene)
        if sp is not None and scene.world.biome_at(*tile) not in sp.biomes:
            st.__dict__["_mount_hungry"] = st.__dict__.get("_mount_hungry", 0) + hours
            if st._mount_hungry >= 12:
                st._mount_hungry = 0
                if st.food > 0:
                    st.food -= 1
                    out.append(f"Your {mount_word(scene)} finds nothing to graze here: it eats from your bag.")
        elif sp is not None:
            st.__dict__["_mount_hungry"] = 0
    if pace == "drive":
        v = st.vehicle
        if v and v.get("fuel_need"):
            v["burn"] = v.get("burn", 0.0) + hours
            if v["burn"] >= 6 and v.get("fuel", 0) > 0:
                v["burn"] = 0.0
                v["fuel"] -= 1
                if v["fuel"] <= 0 and not refuel(scene, v):
                    out.append(f"The {v['name']} runs dry; you push it from here.")
    return out


def refuel(scene, v: dict) -> bool:
    """Fill a vehicle: in a town of its age, or from a material you carry that has its fuel's quality."""
    st = scene.state
    lm = scene.world.landmarks.get(scene.pos)
    c = _people(scene, lm) if lm is not None and lm.kind in ("village", "town") else None
    if c is not None and tech.level(c) >= 2:
        v["fuel"] = FULL
        return True
    need = v.get("fuel_need")
    for m in [i for i in st.inventory if i["id"] == "material" and i.get("props", {}).get(need, 0) >= 5]:
        st.inventory.remove(m)
        v["fuel"] = min(FULL, v.get("fuel", 0) + m["props"][need] // 2)
        scene.write(f"You feed the {m['name']} to the {v['name']}.")
        return True
    return False


FULL = 6


# --- getting one --------------------------------------------------------------------------------------------------------
def for_sale(scene, lm, c) -> list[tuple[str, str, int]]:
    """What a market sells to ride or drive: (kind "mount"/"vehicle", id, price in things from your pack)."""
    out = []
    lv, path = tech.level(c), tech.path_of(c)
    if not scene.state.vehicle and not tech.fallen(c):
        table = VEHICLES.get(path, {}).get(min(lv, 5), [])
        if table:
            pick = table[rng.stream(scene.world.seed, "vehicle", str(lm.name)).randrange(len(table))]
            out.append(("vehicle", pick[0], 1 + lv // 2))
    if not scene.state.mount:
        steeds = sorted((s for s in scene.species.values() if s.temperament != "aggressive" and s.size in ("medium", "large")
                         and not getattr(s, "machine", False)), key=lambda s: s.id)
        if steeds and (lv <= 2 or path == "growth"):
            out.append(("mount", steeds[rng.stream(scene.world.seed, "steed", str(lm.name)).randrange(len(steeds))].id, 2))
    return out


def vehicle(path: str, vid: str) -> dict:
    for lv in VEHICLES.get(path, {}).values():
        for v in lv:
            if v[0] == vid:
                return {"id": v[0], "name": v[1], "kind": v[2], "fuel_need": v[3], "speed": v[4], "fuel": FULL if v[3] else 0}
    return {}


def market_options(scene, lm, c, Option) -> tuple[list, str]:
    """The market's stalls for mounts and vehicles (cycle.trade)."""
    from . import cycle

    st = scene.state
    opts, text = [], ""
    for kind, what, price in for_sale(scene, lm, c):
        if kind == "vehicle":
            v = vehicle(tech.path_of(c), what)

            def buy_v(d: int, v=v, price=price):
                st.turn += cycle.ACT_HOURS
                if d <= 1:
                    scene.write(f"The {v['name']} is not for a stranger." if d else f"You haggle so badly over the {v['name']} that they laugh you out.")
                    return
                if not pay(scene, max(1, price - (d == 4))):
                    scene.write("You do not have enough to give for it.")
                    return
                st.vehicle = dict(v)
                scene.write(f"The {v['name']} is yours." + (f" It runs on anything {v['fuel_need']}: towns of its age fill it." if v["fuel_need"] else "")
                            + " You have never driven one; you will learn on the way.")
                scene._note(f"Bought a {v['name']} in {lm.name}.")

            opts.append(Option(f"Bargain for the {v['name']} ({fare_text(scene, price)})", "Presence", buy_v))
            text += f" Outside, a {v['name']} stands for sale."
        else:
            sp = scene.species[what]
            name = scene.creature_word(sp) if hasattr(scene, "creature_word") else sp.short()

            def buy_m(d: int, sp=sp, name=name, price=price):
                st.turn += cycle.ACT_HOURS
                if d <= 1:
                    scene.write(f"The {name} is not for a stranger." if d else f"The {name} takes against you, and its owner will not sell.")
                    return
                if not pay(scene, max(1, price - (d == 4))):
                    scene.write("You do not have enough to give for it.")
                    return
                st.mount, st.companion = sp.id, sp.id
                scene.write(f"The {name} is yours, broken to the saddle. It follows its new rider out of {lm.name}.")
                scene._note(f"Bought a {name} to ride in {lm.name}.")

            opts.append(Option(f"Buy a {name} to ride ({fare_text(scene, price)})", "Empathy", buy_m))
            text += f" In a pen, {marks.plural(name) if hasattr(marks, 'plural') else name} broken to the saddle wait for buyers."
    return opts, text


def break_in(scene):
    """A tamed medium or large beast that follows you: break it to ride."""
    from . import cycle

    st = scene.state
    sp = scene.species.get(st.companion)
    if sp is None or sp.size not in ("medium", "large") or st.mount == sp.id:
        return None
    name = scene.creature_word(sp) if hasattr(scene, "creature_word") else sp.short()

    def go(d: int):
        st.turn += cycle.ACT_HOURS + 3
        if d <= 1:
            scene.write(f"The {name} throws you, and stands over you blowing." if d else f"The {name} throws you, hard, onto stone.")
            cycle.wound(scene, 2 if d else cycle.epic(scene, heavy=False), f"Thrown and trampled by a {name}.")
            return
        if d == 2:
            scene.write(f"The {name} lets you sit on it, and no more. Another day.")
            return
        st.mount = sp.id
        scene.write(f"By the end of the day the {name} carries you. It does not love it, but it carries you.")
        scene._note(f"Broke the {name} to ride.")

    return cycle.Encounter(f"The {name}", f"The {name} follows you, and is big enough to carry you, if it will.", kind="beast", options=[
        cycle.Option(f"Get on its back, and stay there ({cycle.ACT_HOURS + 3}h)", "Agility", go),
        cycle.Option(f"Work it slowly, with food and patience ({cycle.ACT_HOURS + 3}h)", "Calm", go)])


# --- what goes wrong ------------------------------------------------------------------------------------------------------
EVENTS = {"thrown": "wild", "breakdown": "build"}


def chance(scene, kind: str, pace: str) -> float:
    st = scene.state
    if kind == "thrown":
        return 0.04 * (3 - st.ride) / 3 + 0.005 if pace == "ride" and mount_of(scene) is not None else 0.0
    if kind == "breakdown":
        return 0.035 * (3 - st.drive) / 3 + 0.008 if pace == "drive" and st.vehicle else 0.0
    return 0.0


def thrown(ev):
    from . import cycle

    s = ev.s
    name = mount_word(s)

    def hold(d: int):
        if d <= 1:
            s.write(f"The {name} shies and you come off; it runs, and you spend hours bringing it back." if d else
                    f"The {name} rears and you go down under its feet.")
            ev.hurt(cycle.epic(s) if d == 0 else 2, f"Thrown from a {name}.")
            ev.wait(3 if d else 1)
            return
        s.write(f"The {name} shies, and you keep your seat." if d < 4 else f"The {name} shies, and you sit it out as if nothing happened; it calms at once.")

    def off(d: int):
        if d <= 1:
            hold(d)
            return
        s.write(f"You slide off and hold the {name} by the head until it stops shaking.")

    return cycle.Encounter(f"Your {name}", f"Something spooks your {name}: it shies and bucks under you.", [
        cycle.Option("Keep your seat", "Agility", hold), cycle.Option("Get down and calm it", "Calm", off)])


def breakdown(ev):
    from . import cycle

    s = ev.s
    v = s.state.vehicle

    def mend(d: int):
        if d <= 1:
            s.write(f"You make it worse; the {v['name']} will not go another step, and you leave it by the way." if d == 0 else
                    f"Hours of work, and it coughs back to life, barely.")
            if d == 0:
                s.state.vehicle = {}
                s._note(f"Left the broken {v['name']} by the way.")
            ev.wait(4)
            return
        s.write(f"You find what came loose and put it back. The {v['name']} runs again." if d < 4 else f"You fix it better than it was made.")

    def push(d: int):
        s.write(f"You push the {v['name']} on, cursing it." if d else f"You push it until your back gives.")
        s.state.energy = max(0, s.state.energy - (2 if d else 4))
        ev.wait(2)

    return cycle.Encounter(f"The {v['name']}", f"With a bang and a stink the {v['name']} stops dead.", [
        cycle.Option("Mend it", "Craft", mend), cycle.Option("Push it on", "Vigor", push, idle=True)])
