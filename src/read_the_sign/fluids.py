"""M29 fluids (Carlo, 2026-12-22: "not only water: it depends on the planet's chemistry; the air too, floating, clouds;
worlds all under a liquid, with towns under it or floating on it").

**The planet's liquid** (`of(world)` → `Fluid`): its seas, lakes and rivers are what its past left (`genesis.SOLVENTS`:
water, ammonia, methane, sulphuric acid, liquid nitrogen, molten sulphur), told by name (`word`, `sea_word`), with what its
touch does (`harm`: a fall overboard, a splash) and what a hull must be made of to float on it (`HULL`). The air holds a
float up only where it is thick enough (`air_lifts`: pressure ≥ `LIFT`), and a thick air has its own cloud decks (`sky_line`).

**Going by liquid or by air** (paces `sail`, `ferry`, `fly`; `PACES`, merged into `cycle.PACES`):
- what you carry: a hull you made or bought (items `coracle`, `skiff` insulated for the cold seas, `glasshull` for acid;
  `fit(item, liquid)`), a gas float or a balloon (items `float`, `balloon`: only where the air lifts);
- a boat bought in a port (`state.boat`: id, name, speed, `at` = where it is moored; `BOATS` by path and level): it waits
  where you left it, and a route may use the sea only from beside it (`can_sail`);
- a ferry between two ports (`ports`, `ferry_ok`), paid like a fare.
`cycle.route(..., water=)` takes the liquid's tiles at your hull's hours (`water_cost`); `WorldScene._plan` uses it, so
islands and towns on the water are places to go; `ways` gives the PaceScene the ways over the liquid and through the air;
`factor` the hours per tile (wind behind you or against you: `climate.wind`), `on_tile` moors your boat where you step
ashore; `afloat` lets the journey go on over the liquid.

**Liquid worlds** (site shape `sea`: an ocean world, `system._shape`): islets in a sea that covers nearly everything;
towns float on it or lie under it (`settle`: `world.afloat` pos → "floating" / "under"), reached by boat or ferry; the
landing is the largest islet. `town_line` tells a town of the water as you reach it.

**On the way** (`EVENTS`, `chance`, `event`: in `cycle.Events.roll` over the liquid or in the air): a squall, shoals, a
beast of the deep, fog, a leak, the liquid's touch (acid, cold, fire); in the air a gust, a downdraught, the cold of the
heights.

**Quests** (`problems`, from questgen for every port and liquid world): a wreck to reach, raiders on a sea route, a fisher
lost in the fog, a floating town adrift, the air of a town under the sea failing; their goal is out on the liquid and
needs the step `("vessel",)` (`Engine.rule_vessel`: hire a boat, be lent one, build one on the shore), done → `lend`.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from . import marks, rng, tech

# solvent: the liquid as the prose says it, its touch (health lost), a hull fit for it (items), what a hull must be made of
LIQUIDS = {
    "water": ("water", 0, ("coracle", "skiff", "glasshull"), (("buoyant", 5), ("waterproof", 5))),
    "ammonia": ("ammonia", 2, ("coracle", "skiff", "glasshull"), (("buoyant", 5), ("waterproof", 6))),
    "methane": ("liquid methane", 5, ("skiff",), (("buoyant", 5), ("insulating", 6))),
    "nitrogen": ("liquid nitrogen", 7, ("skiff",), (("buoyant", 4), ("insulating", 7))),
    "acid": ("sulphuric acid", 5, ("glasshull",), (("hard", 6), ("waterproof", 6))),
    "sulphur": ("molten sulphur", 12, (), (("dense", 6), ("insulating", 7))),
}
TOUCH = {"water": "cold and wet", "ammonia": "it stings and stinks", "methane": "it burns with cold", "nitrogen": "it freezes flesh at a touch",
         "acid": "it eats into you", "sulphur": "it is fire"}
LIFT = 0.8  # a float needs at least this much air (atm) to hold it up
CARRIED = {"coracle": "liquid", "skiff": "liquid", "glasshull": "liquid", "float": "air", "balloon": "air"}
SPEED = {"coracle": 0.9, "skiff": 0.8, "glasshull": 0.85, "float": 0.6, "balloon": 0.45}  # × the 2h of open land
# boats a port sells: path -> level -> (id, name, speed, sails by the wind)
BOATS = {
    "fire": {1: ("canoe", "dugout canoe", 0.85, False), 2: ("sailboat", "sailing boat", 0.5, True), 3: ("steamboat", "steam launch", 0.38, False),
             4: ("launch", "motor launch", 0.28, False), 5: ("hovercraft", "hovercraft", 0.22, False)},
    "growth": {1: ("swimmer", "bred swimmer", 0.7, False), 2: ("swimmer", "bred swimmer", 0.65, False), 3: ("gship", "grown ship", 0.4, False),
               4: ("gship", "grown ship", 0.35, False), 5: ("gship", "grown ship", 0.3, False)},
}
PACES = {  # merged into cycle.PACES
    "sail": ("Sail", 1.0, "over the liquid in your own hull"),
    "fly": ("Fly", 1.0, "through the thick air, wherever the wind lets you"),
}
PACE_EVENTS = {"sail": {"*": 0.4}, "fly": {"*": 0.4}}
FERRY = 0.4


@dataclass
class Fluid:
    solvent: str
    word: str  # "liquid methane"
    look: str  # "black, oily"
    harm: int
    fit: tuple
    hull: tuple
    pressure: float

    @property
    def sea_word(self) -> str:
        return "sea" if self.solvent == "water" else f"sea of {self.word}"


def _then(*_done) -> None:
    """Do these things, and go on with the trip (an Option's resolve must give a scene or None, never a tuple)."""
    return


def of(world) -> Fluid:
    cache = world.__dict__.get("_fluid")
    if cache is not None:
        return cache
    from . import genesis

    p = world.planet
    past = getattr(p, "genesis", None)
    solvent = getattr(past, "liquid", "") or getattr(p, "liquid", "water") or "water"
    if solvent not in LIQUIDS:  # the planet says it by name ("sulphuric acid")
        solvent = next((k for k, v in genesis.SOLVENTS.items() if v[3] == solvent), "water")
    pres = past.pressure if past is not None else 1.0
    word, harm, fit, hull = LIQUIDS[solvent]
    out = Fluid(solvent, word, genesis.SEA_LOOK.get(solvent, "dark"), harm, fit, hull, pres)
    world.__dict__["_fluid"] = out
    return out


def air_lifts(world) -> bool:
    return of(world).pressure >= LIFT


def wet(world, t) -> bool:
    from .world import WATER

    return world.inside(*t) and world.biome_at(*t) in WATER


def fit(item_id: str, world) -> bool:
    kind = CARRIED.get(item_id)
    if kind == "air":
        return air_lifts(world)
    return kind == "liquid" and item_id in of(world).fit


def _carried(scene, medium: str):
    """The best thing in your pack that carries you over the liquid or through the air here."""
    inv = scene.state.inventory
    mine = [i for i in inv if CARRIED.get(i["id"]) == medium and fit(i["id"], scene.world)]
    return min(mine, key=lambda i: SPEED[i["id"]], default=None)


# --- ports, boats, ferries ----------------------------------------------------------------------------------------------
def port(world, lm) -> bool:
    """A town or village on the liquid's edge, a river's bank, or on the liquid itself."""
    if lm is None or lm.kind not in ("village", "town"):
        return False
    if lm.pos in getattr(world, "afloat", {}):
        return True
    return any(wet(world, n) or n in world.river_at for n in world.neighbours(*lm.pos)) or lm.pos in world.river_at


def ports(world) -> list:
    return [lm for lm in world.landmarks.values() if port(world, lm)]


def can_sail(scene) -> float | None:
    """Your own hull's hours per tile over the liquid, if you can set out from here: a carried hull fit for this liquid, or
    your boat moored beside you."""
    st = scene.state
    it = _carried(scene, "liquid")
    best = SPEED[it["id"]] if it is not None else None
    b = st.boat
    if b and b.get("at") and math.dist(tuple(b["at"]), scene.pos) <= 1.5:
        best = min(best or 9, b["speed"])
    return best


def ferry_ok(scene, target) -> bool:
    here = scene.world.landmarks.get(scene.pos)
    there = scene.world.landmarks.get(tuple(target))
    return port(scene.world, here) and port(scene.world, there) and _boatmen(scene, here) is not None \
        and f"banned:{here.name!s}" not in scene.state.claimed


def _boatmen(scene, lm):
    from . import transport

    return transport._people(scene, lm)


def water_cost(scene, target=None):
    """What the liquid costs a route from here: hours per tile (× the 2h of open land), or None if you cannot go on it."""
    sp = can_sail(scene)
    if sp is None and target is not None and ferry_ok(scene, target):
        sp = FERRY
    if sp is None:
        return None
    w = scene.world

    def cost(t):
        return 2.0 * sp if wet(w, t) or t in getattr(w, "afloat", {}) else None

    return cost


def boat_for_sale(scene, lm, c) -> dict | None:
    """A port sells one boat a day, of its people's age."""
    if c is None or scene.state.boat or not port(scene.world, lm) or tech.fallen(c):
        return None
    if of(scene.world).solvent == "sulphur" and tech.level(c) < 3:
        return None  # nothing of wood or hide floats on fire
    lv, path = max(1, min(5, tech.level(c))), tech.path_of(c)
    bid, name, speed, sails = BOATS.get(path, BOATS["fire"])[lv]
    return {"id": bid, "name": name, "speed": speed, "sails": sails, "at": list(lm.pos), "level": lv}


def boat_price(c, boat: dict) -> int:
    from . import economy

    return math.ceil((10 + 5 * boat.get("level", 1)) / economy.rate(c))


def lend(play, node, scene) -> list[str]:
    """The vessel step done: a boat is yours to use, moored at the port it was had from."""
    st = scene.state
    if st.boat:
        return []
    pos = node.pos or scene.pos
    lm = scene.world.landmarks.get(tuple(pos))
    c = _boatmen(scene, lm) if lm is not None else None
    lv, path = (max(1, min(5, tech.level(c))), tech.path_of(c)) if c is not None else (1, "fire")
    bid, name, speed, sails = BOATS.get(path, BOATS["fire"])[lv]
    st.boat = {"id": bid, "name": name, "speed": speed, "sails": sails, "at": list(pos), "level": lv}
    return [f"A {name} waits for you at {marks.plain(str(lm.name)) if lm is not None else 'the shore'}: it will take you out on the {of(scene.world).sea_word}."]


# --- the PaceScene and the journey ---------------------------------------------------------------------------------------
def ways(ws, land_path, target) -> list[tuple[str, str, str, list]]:
    """(pace, label, what, path) of the ways to go there by liquid or by air."""
    from . import cycle

    out = []
    w = ws.world
    sp = can_sail(ws)
    wpath = land_path if any(wet(w, t) for t in land_path) else []
    if sp is not None and not wpath:
        wpath = cycle.route(w, ws.pos, target, ws.tile_factor, water=lambda t: 2.0 * sp if wet(w, t) or t in getattr(w, "afloat", {}) else None)
        if not any(wet(w, t) for t in wpath):
            wpath = []
    if sp is not None and wpath:
        b = ws.state.boat
        own = b["name"] if b and b.get("at") and math.dist(tuple(b["at"]), ws.pos) <= 1.5 and b["speed"] <= sp else items_name(_carried(ws, "liquid"))
        out.append(("sail", f"Sail your {own}", f"over the {of(w).sea_word}", wpath))
    if ferry_ok(ws, target):
        fpath = cycle.route(w, ws.pos, target, lambda t: 1.0, water=lambda t: 2.0 * FERRY if wet(w, t) or t in getattr(w, "afloat", {}) else None)
        if fpath and any(wet(w, t) for t in fpath):
            from . import transport

            c = _boatmen(ws, w.landmarks.get(ws.pos))
            out.append(("ferry", f"Take the boat of the {c.name if c else 'boatmen'}", f"a passage across the {of(w).sea_word}; {transport.fare_text(ws, 'ferry', fpath)}", fpath))
    fl = _carried(ws, "air")
    if fl is not None:
        speed = SPEED[fl["id"]]
        apath = cycle.route(w, ws.pos, target, lambda t: 2.0 * speed / cycle.tile_hours(w, t), water=lambda t: 2.0 * speed)
        if apath:
            out.append(("fly", f"Fly your {items_name(fl)}", "over everything below, as far as the wind allows", apath))
    return out


def items_name(it) -> str:
    from . import items

    return marks.plain(items.name(it)) if it else "boat"


def afloat(scene, tile, pace: str) -> bool:
    return pace in PACES and (wet(scene.world, tile) or tile in getattr(scene.world, "afloat", {}) or pace == "fly")


def _wind(scene, tile) -> float:
    """Behind you a wind speeds you, against you it holds you back."""
    from . import climate
    from .world import DIRS

    st = scene.state
    force, frm = climate.wind(scene.world, tuple(tile), st.turn, st.event_seed, scene._weather() if hasattr(scene, "_weather") else "")
    dx, dy = tile[0] - scene.pos[0], tile[1] - scene.pos[1]
    if not (dx or dy):
        return 1.0
    fx, fy = DIRS[frm]
    with_it = -(fx * dx + fy * dy) / (math.hypot(fx, fy) * math.hypot(dx, dy))  # the wind blows from fx,fy toward -fx,-fy
    return max(0.6, min(1.6, 1 - 0.06 * force * with_it))


def factor(scene, tile, pace: str) -> float:
    """× the tile's walking hours, going this way."""
    from . import cycle

    w = scene.world
    if pace == "fly":
        fl = _carried(scene, "air")
        speed = SPEED[fl["id"]] if fl else 0.6
        return 2.0 * speed / cycle.tile_hours(w, tile) * _wind(scene, tile)
    if not (wet(w, tile) or tile in getattr(w, "afloat", {})):
        return 1.0  # ashore you walk, your hull on your back
    if pace == "ferry":
        return FERRY
    b = scene.state.boat
    if b and b.get("at"):
        return b["speed"] * (_wind(scene, tile) if b.get("sails") else 1.0)
    it = _carried(scene, "liquid")
    return SPEED[it["id"]] if it else 1.0


def on_tile(scene, tile, pace: str, hours: float) -> list[str]:
    """Your boat comes with you over the liquid, and stays moored where you step ashore."""
    st = scene.state
    if pace == "sail" and st.boat and st.boat.get("at") and (wet(scene.world, tile) or tile in getattr(scene.world, "afloat", {})):
        st.boat["at"] = list(tile)
    return []


def arrived(scene, pace: str) -> list[str]:
    st = scene.state
    if pace == "sail" and st.boat and st.boat.get("at") and not wet(scene.world, scene.pos):
        return [f"You leave the {st.boat['name']} moored at the shore; it will be there when you come back."]
    if pace == "fly":
        return ["You let the gas out and fold the float away."]
    return []


# --- liquid worlds -------------------------------------------------------------------------------------------------------
def settle(world, settlements) -> None:
    """On a world all under its liquid, about half the towns float on it or lie beneath it, near the islets."""
    world.afloat = {}
    if getattr(world.site, "shape", "") != "sea":
        return
    from .world import WATER

    taken = {s.pos for s in settlements} | set(world.landmarks)
    r = rng.stream(world.seed, "fluids", "settle")
    for s in sorted(settlements, key=lambda s: s.pos):
        if s.fallen is not None or r.random() < 0.45:
            continue
        x, y = s.pos
        spots = [(x + dx, y + dy) for dx in range(-3, 4) for dy in range(-3, 4)
                 if world.inside(x + dx, y + dy) and world.biome_at(x + dx, y + dy) in WATER and (x + dx, y + dy) not in taken
                 and 2 <= math.dist((x, y), (x + dx, y + dy)) <= 3.5]
        if not spots:
            continue
        p = min(spots, key=lambda t: (math.dist(t, s.pos), t))
        taken.add(p)
        s.pos = p
        c = world.cultures[s.culture] if s.culture < len(world.cultures) else None
        deep = c is not None and tech.level(c) >= 3 and r.random() < 0.6
        world.afloat[p] = "under" if deep else "floating"


def story(world, pos) -> str:
    kind = getattr(world, "afloat", {}).get(tuple(pos))
    sea = of(world).sea_word
    if kind == "floating":
        return f" It floats on the {sea}, rafts and hulls lashed together, moored to the bottom by long chains."
    if kind == "under":
        return f" It lies under the {sea}, its domes lit far below; a lift goes down from a raft on the surface."
    return ""


def town_line(world, pos) -> str:
    kind = getattr(world, "afloat", {}).get(tuple(pos))
    sea = of(world).sea_word
    if kind == "floating":
        return f"The town rides the swell of the {sea} under your feet: decks, ropes, hulls lashed side by side."
    if kind == "under":
        return f"You go down by their lift, through the {sea}, into the lit domes on the bottom."
    return ""


def here_line(world, biome: str, r, night: bool) -> str:
    """Out on the liquid: what it is, what it looks like, what it does under you."""
    flu = of(world)
    what = flu.sea_word if biome == "ocean" else ("lake" if flu.solvent == "water" else f"lake of {flu.word}")
    if night:
        return r.choice([f"You are out on the {what} in the dark; it moves under you, and you cannot see where it ends.",
                         f"Night on the {what}: only the slap of it against your hull."])
    return r.choice([f"You are out on the open {what}, {flu.look} and moving under you.",
                     f"All round you the {what} lies {flu.look}, and the land is a line far off.",
                     f"The {what} rocks you, {flu.look} to every side."])


def sky_line(world) -> str:
    """A thick air has its decks of cloud, and things drift in it."""
    p = of(world).pressure
    if p >= 3:
        return "The air is thick enough to lean on; decks of cloud lie in layers above, and things drift between them."
    if p >= 1.8:
        return "The heavy air carries a deck of cloud low over the land."
    return ""


# --- on the way ----------------------------------------------------------------------------------------------------------
EVENTS = {"squall": "weather", "shoals": "wild", "deep": "beast", "seafog": "wild", "leak": "build", "splash": "wild",
          "gust": "weather", "downdraught": "weather", "heights": "wild"}


def chance(scene, kind: str, pace: str, tile) -> float:
    w = scene.world
    air = pace == "fly"
    if kind in ("gust", "downdraught", "heights"):
        return {"gust": 0.05, "downdraught": 0.025, "heights": 0.02}[kind] if air else 0.0
    if air or not wet(w, tile):
        return 0.0
    flu = of(w)
    return {"squall": 0.03, "shoals": 0.025, "deep": 0.02, "seafog": 0.025, "leak": 0.02 if pace == "sail" else 0.0,
            "splash": 0.02 if flu.harm and pace == "sail" else 0.0}[kind]


def table(scene, tile, pace: str) -> list[tuple[str, float]]:
    return [(k, chance(scene, k, pace, tile)) for k in EVENTS]


def event(ev, kind: str):
    from . import cycle

    s = ev.s
    flu = of(s.world)
    sea = flu.sea_word
    O, E = cycle.Option, cycle.Encounter

    def hurt_or(d, n, cause, ok, epic_heavy=False):
        if d <= 1:
            ev.hurt(cycle.epic(s, heavy=epic_heavy) if d == 0 else n, cause)
            return False
        s.write(ok)
        return True

    if kind == "squall":
        def ride(d):
            if hurt_or(d, 2, f"Thrown about in a squall on the {sea}.", "You keep her head to the waves until it passes." if d < 4 else "You ride the squall as if it were nothing."):
                return
            s.write("The squall throws you about; you come out bruised and soaked." if d else "The squall rolls you over, and you come up half drowned.")
            ev.wait(2)

        def run(d):
            s.write("You run before it and lose hours, but nothing worse." if d >= 2 else "You run before it, and it catches you anyway.")
            ev.wait(3)
            if d < 2:
                ride(d)
        return E("A squall", f"The {sea} heaves up grey and the wind comes at you all at once.", [O("Hold her head to the waves", "Calm", ride), O("Run before the wind", "Instinct", run, idle=True)])
    if kind == "shoals":
        def read(d):
            if d <= 1:
                s.write("You run aground; it takes hours to work free." if d else "You strike hard and the hull opens.")
                ev.wait(4 if d else 6)
                if d == 0:
                    ev.hurt(2, "Struck on the shoals.")
                return
            s.write("You read the colour of the liquid and steer clear." if d < 4 else "You thread the shoals like a local.")
        return E("Shoals", f"The {sea} goes pale ahead: something lies just under the surface.", [O("Read the way through", "Perception", read), O("Go round them", "Instinct", lambda d: _then(s.write("A long way round."), ev.wait(3)), idle=True)])
    if kind == "deep":
        def still(d):
            hurt_or(d, 3, "Struck by something from the deep.", "You keep still, and the shape below loses interest." if d < 4 else "You keep still; it passes under you and away.", True)

        def scare(d):
            hurt_or(d, 3, "Struck by something from the deep.", "You beat the hull and shout, and it sinks away.", True)
        return E("Something below", f"A shape much bigger than your hull rises under you through the {sea}.", [O("Keep still and quiet", "Stealth", still), O("Drive it off", "Courage", scare)])
    if kind == "seafog":
        def steer(d):
            if d <= 1:
                s.write("You lose all sense of where you are; when the fog lifts you have drifted far.")
                s.state.unsure = max(s.state.unsure, 6)
                ev.wait(5)
                return
            s.write("You hold your course by the feel of the swell.")
        return E("Fog on the water", f"Fog comes down on the {sea} until you cannot see the end of your own hull.", [O("Hold your course", "Instinct", steer), O("Wait for it to lift", "Calm", lambda d: _then(s.write("You wait, and it lifts."), ev.wait(4)), idle=True)])
    if kind == "leak":
        def mend(d):
            if d <= 1:
                s.write("You bail and patch for hours, and it still seeps." if d else "The patch gives way and you barely make it to shore.")
                ev.wait(3)
                if d == 0:
                    ev.hurt(2, "Nearly sank.")
                return
            s.write("You find the seam and close it.")
        return E("A leak", f"The {sea} is coming in through a seam.", [O("Patch it", "Craft", mend), O("Bail and keep going", "Endurance", lambda d: _then(s.write("You bail all the way."), s.state.__setattr__("energy", max(0, s.state.energy - 2))), idle=True)])
    if kind == "splash":
        def dodge(d):
            if d <= 1:
                ev.hurt(flu.harm if d else max(flu.harm * 2, cycle.epic(s)), f"Splashed by {flu.word}.")
                s.write(f"It catches you: {TOUCH[flu.solvent]}.")
                return
            s.write("You throw yourself clear.")
        return E(f"The {flu.word}", f"A wave breaks over the side: {flu.word}, and {TOUCH[flu.solvent]}.", [O("Throw yourself clear", "Agility", dodge)])
    if kind == "gust":
        def hold(d):
            hurt_or(d, 2, "Thrown by a gust.", "You hold on and ride it out.")
        return E("A gust", "A gust takes the float and spins you round.", [O("Hold on", "Agility", hold), O("Let it carry you", "Calm", lambda d: _then(s.write("It carries you off your way."), ev.wait(2)), idle=True)])
    if kind == "downdraught":
        def climb(d):
            hurt_or(d, 3, "Dropped by a downdraught.", "You let out ballast and climb out of it.", True)
        return E("A downdraught", "The air drops away under you and the ground comes up fast.", [O("Throw out ballast", "Courage", climb)])

    def endure(d):
        hurt_or(d, 2, "The cold of the heights.", "You wrap up and bear it.")
    return E("The heights", "The float climbs into air so cold your breath freezes.", [O("Bear it", "Endurance", endure)])


# --- quests --------------------------------------------------------------------------------------------------------------
STORIES = {
    "wreck": ("navigator", "A ship of {place} went down out on the {thing}, with folk and cargo aboard.",
              "What was left of the wreck off {place} is brought home.", "The wreck off {place} is never reached."),
    "raiders": ("navigator", "Raiders on the {thing} take the boats of {place}.", "The raiders of the {thing} are gone, and the boats of {place} go out again.",
                "The raiders keep the {thing}; {place} stops sending boats."),
    "fogbound": ("navigator", "A fisher of {place} went out on the {thing} and the fog took them.", "The fisher of {place} is home.",
                 "The fisher of {place} is never found."),
    "adrift": ("navigator", "{place} has broken its moorings and drifts on the {thing}.", "{place} is moored again.",
               "{place} drifts away over the {thing}, and is not seen again."),
    "domes": ("navigator", "The air of {place}, under the {thing}, is failing.", "{place} breathes again under the {thing}.",
              "{place} is left empty under the {thing}."),
}
NODE_KIND = {k: "wild" for k in STORIES} | {"vessel": "people"}
ESCALATE = {"raiders": ("famine", "No boats went out from {town}, and the stores ran low.")}
GROWS = {
    "wreck": ["The wreck sinks lower every day.", "Gulls and worse gather over the wreck."],
    "raiders": ["Another boat of {place} was taken.", "The raiders came close to {place} last night."],
    "fogbound": ["Lights were seen on the water, then nothing.", "The fog has not lifted since."],
    "adrift": ["{place} has drifted further out.", "The chains of {place} are gone for good."],
    "domes": ["The domes of {place} sweat and creak.", "Folk of {place} came up gasping."],
}
FAMILY = {k: "road" for k in STORIES}
TAGS = {"navigator": ("Navigator", ("Instinct", "Calm", "Perception"), {"wild", "weather"}, "going where the land ends")}


def _q():
    from . import questgen

    return questgen


def _out(f, pos, r, near: float = 3, far: float = 8):
    """A tile out on the liquid, `near`..`far` tiles from pos."""
    from .world import WATER

    w = f.world
    x, y = pos
    tiles = [(x + dx, y + dy) for dx in range(-int(far), int(far) + 1) for dy in range(-int(far), int(far) + 1)
             if w.inside(x + dx, y + dy) and w.biome_at(x + dx, y + dy) in WATER and near <= math.dist(pos, (x + dx, y + dy)) <= far]
    return r.choice(sorted(tiles)) if tiles else None


def vessel_fixes(f, t) -> list:
    """How you get a boat for the quest, at its port."""
    from . import economy, folk

    q = _q()
    Fix, Act, Need, have = q.Fix, q.Act, q.Need, q.have
    p = f.people_of(t)
    c = f.peoples[p] if p < len(f.peoples) else None
    man = next((x for x in folk.town_folk(f.world, t) if x.role in ("ferryman", "trader")), None)
    n = max(1, round(8 / economy.rate(c))) if c is not None else 8
    hull = LIQUIDS[of(f.world).solvent][3]
    out = [Fix(f"Hire a boat at {t.name}", "", Act("pay", str(n), t.pos, str(p)))]
    if man is not None:
        out.append(Fix(f"Talk {man.label()} into lending you a boat", "Presence" if man.temper in ("proud", "stubborn", "greedy") else "Empathy",
                       Act("talk", str(man.name), t.pos, man.id)))
    out.append(Fix("Build a boat on the shore", "Craft", Act("build", "a boat", t.pos), [Need(f"A hull for the {of(f.world).sea_word}.", have(*hull))]))
    return out


def problems(f, add) -> None:
    """The quests of the liquid (questgen.problems): from its ports, and on worlds all under it."""
    q = _q()
    Fix, Act, Need, Problem, have = q.Fix, q.Act, q.Need, q.Problem, q.have
    w = f.world
    flu = of(w)
    sea = flu.sea_word
    afl = getattr(w, "afloat", {})
    for t in sorted((x for x in f.towns if port(w, x)), key=lambda x: (str(x.name), x.pos)):
        p = f.people_of(t)
        P = f.name(p)
        r = rng.stream(w.seed, "fluids", str(t.name))
        boat = Need(f"You need a boat to go out on the {sea}.", ("vessel",))
        spot = _out(f, t.pos, r)
        if spot is None:
            continue
        twist = {"vessel": {"at": t.pos, "fixes": vessel_fixes(f, t)}}
        kind = r.choice(["wreck", "raiders", "fogbound"])
        if kind == "wreck":
            add(Problem(("wreck", t.name), f"Reach the wreck off {t.name}", f"A ship of {t.name} went down out on the {sea}.", 0.8, [
                Fix("Dive for what is left of the cargo", "Endurance", Act("search", "the wreck", spot),
                    [boat, Need(f"Something to keep the {flu.word} off you.", have(("waterproof", 6)))]),
                Fix("Raise the wreck with floats", "Craft", Act("build", "floats", spot), [boat, Need("Floats that hold up a hull.", have(("buoyant", 7)))]),
            ], twist=twist), "wreck", p, place=t.name, P=P, thing=sea)
        elif kind == "raiders":
            add(Problem(("raiders", t.name), f"Clear the raiders off the {sea} by {t.name}", f"Raiders take the boats of {t.name}.", 0.8, [
                Fix("Outsail them to their hiding place", "Instinct", Act("reach", "their hiding place", spot), [boat]),
                Fix("Talk their captain into another sea", "Presence", Act("talk", "the raiders", spot), [boat, Need(f"In the {P} tongue.", ("know", f"tongue:{p}"))]),
                Fix("Fight them on the water", "Courage", Act("fight", "the raiders", spot), [boat, Need("A blade worth the name.", have(("sharp", 6), ("hard", 5)))]),
            ], twist=twist), "raiders", p, place=t.name, P=P, thing=sea)
        else:
            add(Problem(("fogbound", t.name), f"Find the fisher lost off {t.name}", f"A fisher of {t.name} went out and the fog took them.", 0.8, [
                Fix("Search the fog for their boat", "Perception", Act("search", "the fog", spot), [boat, Need("A light that carries in fog.", have(("glowing", 6)))]),
                Fix("Listen for their call over the water", "Hearing", Act("search", "the fog", spot), [boat, Need("Something that rings far.", have(("resonant", 5)))]),
            ], twist=twist), "fogbound", p, place=t.name, P=P, thing=sea)
        if t.pos in afl:  # a town on the liquid itself
            if afl[t.pos] == "floating":
                add(Problem(("adrift", t.name), f"Moor {t.name} again", f"{t.name} has broken its moorings and drifts.", 1.0, [
                    Fix("Dive and fix new chains to the bottom", "Endurance", Act("build", "new moorings", t.pos),
                        [Need("Chains that hold a town.", have(("hard", 6), ("dense", 6)))]),
                    Fix("Tow it back with the boats of its neighbours", "Presence", Act("talk", "the boatmen", t.pos),
                        [boat, Need(f"The {P} must trust you.", ("trust", p))]),
                ], twist=twist), "adrift", p, place=t.name, P=P, thing=sea)
            else:
                add(Problem(("domes", t.name), f"Save the air of {t.name}", f"The air under the domes of {t.name} is failing.", 1.0, [
                    Fix("Mend the pumps that bring the air down", "Intellect", Act("build", "the pumps", t.pos),
                        [Need("Wire that carries their current.", have(("conductive", 6)))]),
                    Fix("Seal the cracks in the domes", "Craft", Act("build", "the domes", t.pos), [Need("Something that seals under the liquid.", have(("sticky", 6), ("waterproof", 5)))]),
                    Fix("Bring them up to the surface town", "Presence", Act("talk", "the elders", t.pos), [Need(f"The {P} must trust you.", ("trust", p))]),
                ]), "domes", p, place=t.name, P=P, thing=sea)
