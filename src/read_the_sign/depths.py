"""M16 under the ruins (Carlo, 2026-12-18): the Ancients built down as much as up, and a fallen town keeps its cellars.

A ruin has a way down (`plan`): under the Ancients' ruins 3-6 rooms, under a fallen town 1-2 cellars. You go down one
room at a time, and each is a SOLVE of its own (`room`): a stair or a shaft [Agility, a rope], a hall too dark to see
[Perception, your light], a flooded passage [Endurance, something that floats], a machine still awake [Intellect,
something that carries a current], fallen ceilings [Calm], passages that turn on themselves [Instinct]. In each you can
go on, search it, or climb back up. Down there light is everything (`light`): a lantern in hand, a glowing thing, or
nothing at all, and with nothing a dark room may lose you (`lost`: find your way by the draught, retrace your steps,
or trust your sense of the way). What lies deepest is the best: the Ancients' vault keeps their scrap and their word
(a quest step that needs the Ancient word is done there). A ruin whose trouble is the quest (flooded, dark, machine)
is mostly that trouble down below. How deep you got stays (`state.depths`), and the next time you go straight down.
"""

from __future__ import annotations

from . import items, marks, rng

HOURS = 2  # a room

# kind: (stat, what you do, how it looks, what an epic failure does, heavy?)
ROOMS = {
    "stair": ("Agility", "Climb down", ["A stair goes down, its steps worn to a slope.", "A shaft drops into the dark; rungs of old metal are set in its side.",
                                         "The floor has fallen through to a room below; the way down is a heap of rubble."],
              "A rung gives under your hand and you fall.", True),
    "dark": ("Perception", "Feel your way across", ["A hall so wide your light does not reach its walls.", "Rooms open off rooms, all of them black.",
                                                     "The dark here is thick; something drips far off."],
             "You walk off an edge you never saw.", True),
    "flooded": ("Endurance", "Wade and swim through", ["Black water stands in the passage up to the ceiling's curve.",
                                                       "The way goes on under water; a breath of air moves beyond it.",
                                                       "The floor slopes into a flooded hall."],
                "The water closes over you and you come up choking, far too late.", True),
    "machine": ("Intellect", "Get past the machine", ["Something here still hums; lights crawl along the walls.",
                                                      "A machine the size of a house turns slowly in the dark, ticking.",
                                                      "The air smells of storms; blue sparks leap between two pillars."],
                "It wakes as you touch it: the shock throws you across the room.", True),
    "collapse": ("Calm", "Crawl through the fall", ["The ceiling has come down; a gap runs under the slabs.",
                                                    "Half the passage is buried; the rest creaks when you breathe.",
                                                    "Stones still trickle from a crack overhead."],
                 "You hurry, and the slabs settle on you.", True),
    "maze": ("Instinct", "Find the way on", ["Passages branch and branch again, all alike.", "Every door here opens on a room like the last.",
                                             "The corridors curve; you could swear you have been here."],
             "You go round and round until you no longer know which way is up.", False),
}
CELLAR = ["stair", "dark", "collapse"]
ANCIENT = ["stair", "dark", "flooded", "machine", "collapse", "maze"]
TROUBLE = {"flooded": "flooded", "dark": "dark", "machine": "machine"}  # a ruin's trouble is what you meet down there

VAULT = ["The last room is round, and dry, and its walls are covered in the Ancients' signs from floor to ceiling.",
         "At the bottom a door of a metal that never rusted stands ajar. Behind it, shelves, and on them, what they kept.",
         "The deepest hall ends in a well of light: a cold glow from the floor shows a room the Ancients left in order."]
_HEART = {"dark": "This is where the call comes from: it fills the room, from everywhere at once.",
          "flooded": "This is the bottom of the drowned halls: the water is waist-deep and still rising.",
          "machine": "This is the heart of the hum: the floor shakes with it."}
STORE = ["At the bottom, the town's store: jars, sacks gone to dust, a chest under a fallen beam.",
         "The cellar ends in a room where they hid what they could, the night it fell."]


def key(lm) -> str:
    return f"{lm.pos[0]},{lm.pos[1]}"


def plan(world, lm, trouble: str = "") -> list[str]:
    """The rooms under a ruin, from the top: the last is the vault (the Ancients) or the store (a fallen town)."""
    r = rng.stream(world.seed, "depths", key(lm))
    if not lm.ancient:
        return ["stair"] + [r.choice(CELLAR[1:]) for _ in range(r.randint(0, 1))] + ["store"]
    n = r.randint(3, 6)
    rooms = ["stair"]
    from .genesis import of_world

    past = of_world(world)
    engines = past is not None and past.peak >= 3 and past.path == "fire"  # M18: the ruins are the old cities of engines
    for _ in range(n - 1):
        kind = TROUBLE[trouble] if trouble in TROUBLE and r.random() < 0.6 else r.choice(ANCIENT[1:])
        if engines and r.random() < 0.35:
            kind = "machine"
        rooms.append(kind if kind != rooms[-1] else r.choice(ANCIENT))
    return rooms + ["vault"]


def light(inv: list[dict]) -> tuple[int, str]:
    """What you see by down there: (bonus, what it is)."""
    if items.in_hand(inv, "lantern") or (items.bonus(inv, "lantern") and items.free_hands(inv) > 0):
        return 2 + items.bonus(inv, "lantern") // 2, "by lantern light"
    glow = _best(inv, "glowing")
    if glow is not None and glow["props"]["glowing"] >= 5:
        return 1, f"by the glow of the {glow['name']}"
    if glow is not None or _best(inv, "flammable") is not None:
        return 0, "by a poor, smoking light"
    return -3, "in the dark"


def _best(inv, prop: str):
    mats = [i for i in inv if i.get("props", {}).get(prop)]
    return max(mats, key=lambda i: i["props"][prop], default=None)


def help_of(kind: str, inv: list[dict]) -> tuple[int, str]:
    """What else helps in a room of this kind: a rope on a stair, something that floats in water, a conductor by a machine."""
    if kind == "stair" and items.bonus(inv, "rope"):
        return 2 + items.bonus(inv, "rope") // 2, "with your rope"
    if kind == "flooded":
        m = _best(inv, "buoyant")
        if m is not None and m["props"]["buoyant"] >= 4:
            return 2, f"with the {m['name']} to float on"
    if kind == "machine":
        m = _best(inv, "conductive")
        if m is not None and m["props"]["conductive"] >= 4:
            return 2, f"with the {m['name']} to earth it"
    return 0, ""


def trouble_node(scene, lm):
    """The quest's goal, if its trouble lies down under this ruin and is still open: it is met at the bottom."""
    play = getattr(scene, "saga", None)
    if play is None or not _trouble_here(scene, lm) or play.won() or play.lost():
        return None
    goal = play.saga.nodes[play.saga.goal]
    return None if play.done(goal) else goal


def _trouble_here(scene, lm) -> str:
    play = getattr(scene, "saga", None)
    pr = play.saga.problem if play is not None else None
    if pr is None or str(pr.key[0]) not in TROUBLE:
        return ""
    return str(pr.key[0]) if marks.plain(str(pr.key[1])) == marks.plain(str(lm.name)) else ""


# --- the SOLVEs -------------------------------------------------------------------------------------------------------
def entry(scene, lm):
    """At a ruin: the way down, as the first SOLVE of a chain."""
    from .cycle import Encounter, EncounterScene, Option

    st = scene.state
    rooms = plan(scene.world, lm, _trouble_here(scene, lm))
    deepest = st.depths.get(key(lm), 0)
    _lit, how = light(st.inventory)
    told = ("A stair of the Ancients goes down under the rubble, further than any light from above reaches."
            if lm.ancient else "Under the burned floor a trapdoor opens on the cellars of the town." if "burned" in lm.story
            else "In the floor of an empty house a trapdoor opens on the cellars of the town.")
    if how == "in the dark":
        told += " You have no light to take down."
    opts = [Option(f"Go down {how} ({HOURS}h)", None, lambda d: EncounterScene(st, scene.write, scene, room(scene, lm, rooms, 0)))]
    if 0 < deepest < len(rooms):
        def back_down(d: int):
            st.turn += HOURS * deepest
            scene.write(f"You know the way: down past {deepest} {'room' if deepest == 1 else 'rooms'}, to where you turned back.")
            return EncounterScene(st, scene.write, scene, room(scene, lm, rooms, deepest))
        opts.append(Option(f"Go straight back down to where you stopped ({HOURS * deepest}h)", None, back_down))
    opts.append(Option("Leave it", None, lambda d: None, idle=True))
    return Encounter(f"Under {lm.name}", told, opts, source="ruin", kind="ruin")


def room(scene, lm, rooms: list[str], i: int, searched: bool = False, stuck: bool = False, read: bool = False):
    """Room i under a ruin: go on, search it, or climb back up."""
    from .cycle import Encounter, EncounterScene, Option, epic, wound

    st, inv = scene.state, scene.state.inventory
    kind = rooms[i]
    r = rng.stream(scene.world.seed, "depths", key(lm), str(i))
    lit, how = light(inv)
    k = key(lm)
    st.depths[k] = max(st.depths.get(k, 0), i)
    st.below = {"ruin": k, "room": i, "lost": False}
    deep = f"{i + 1} {'room' if i == 0 else 'rooms'} down"
    def again(**kw):
        flags = {"searched": searched, "stuck": stuck, "read": read} | kw
        return EncounterScene(st, scene.write, scene, room(scene, lm, rooms, i, **flags))

    def search(d: int):
        st.turn += HOURS
        if d >= 2:
            scene.write("You go over the room inch by inch " + how + ", and something is left.")
            scene.queue_find("ruin", f"depths:{k}:{i}", f"{marks.cap(deep)}, where nobody has been in an age.", i // 2 + (d - 2) + (2 if kind in ("vault", "store") else 0))
        elif d == 1:
            scene.write("Dust and broken things: nothing you can use.")
        else:
            scene.write("You put your hand on something that bites.")
            wound(scene, epic(scene, heavy=False), f"Bitten in the dark under {lm.name}.")
        return None if st.over else again(searched=True)

    def climb(d: int):
        st.turn += i + 1
        st.below = {}
        scene.write("You climb back up, room by room, into the daylight." if i else "You climb back up into the daylight.")

    opts: list = []
    if kind in ("vault", "store"):
        text = r.choice(VAULT if kind == "vault" else STORE)
        goal = trouble_node(scene, lm)
        if goal is not None:  # what calls from the depths is here
            from .cycle import challenge

            text += " " + _HEART.get(_trouble_here(scene, lm), "")
            opts.append(Option(marks.cap(goal.text), None, lambda d: EncounterScene(st, scene.write, scene, challenge(scene, goal))))
        if kind == "vault" and not read:
            opts.append(Option(f"Read what the Ancients wrote here ({HOURS}h)", "Intellect", lambda d: _read_vault(scene, lm, d, again), lit // 2))
        if not searched:
            opts.append(Option(f"Search it {how} ({HOURS}h)", "Perception", search, lit))
        opts.append(Option(f"Climb back up ({i + 1}h)", None, climb, idle=searched))
        return Encounter(f"{marks.cap(deep)} under {lm.name}", text, opts, source="ruin", kind="ruin")
    stat, verb, looks, fall, heavy = ROOMS[kind]
    text = r.choice(looks)
    helps, with_ = help_of(kind, inv)
    bonus = helps + (lit if kind in ("dark", "maze") else min(lit, 1))
    if lit < 0:
        text += " You cannot see your own hands."

    def go(d: int):
        st.turn += HOURS
        if d >= 3:
            scene.write("You get through cleanly.")
        elif d == 2:
            scene.write("You get through, at a cost.")
            st.energy = max(0, st.energy - 1)
        elif d == 1:
            scene.write("You cannot find a way through here, and you hurt yourself trying.")
            wound(scene, 1 + r.randint(0, 2), f"Hurt under {lm.name}.")
            return None if st.over else again(stuck=True)
        else:
            if kind in ("dark", "maze") and lit < 2:
                scene.write("You are lost: every way looks like every other, and you no longer know the way back.")
                return EncounterScene(st, scene.write, scene, lost(scene, lm, rooms, i))
            scene.write(fall)
            wound(scene, epic(scene, heavy=heavy), f"Died under {lm.name}.")
            return None if st.over else again(stuck=True)
        return EncounterScene(st, scene.write, scene, room(scene, lm, rooms, i + 1))

    if not stuck:
        label = f"{verb}{' ' + with_ if with_ else ''} ({HOURS}h)"
        opts.append(Option(label, stat, go, bonus))
    if not searched:
        opts.append(Option(f"Search it {how} ({HOURS}h)", "Perception", search, lit))
    opts.append(Option(f"Climb back up ({i + 1}h)", None, climb, idle=True))
    return Encounter(f"{marks.cap(deep)} under {lm.name}", text, opts, source="ruin", kind="ruin")


def _read_vault(scene, lm, d: int, again):
    """The Ancients' word, in their vault: a quest step that needs it is done here."""
    st = scene.state
    st.turn += HOURS
    if d < 2:
        scene.write("The signs swim before your eyes; you make nothing of them.")
        return again(read=True)
    if "ancient-word" not in st.knowledge:
        st.knowledge.append("ancient-word")
    scene.write("Sign by sign it comes: a word of the Ancients, and what they meant by it. You will not forget it.")
    play = getattr(scene, "saga", None)
    if play is not None:
        for n in play.open_next():
            if tuple(n.key[:2]) == ("know", "the Ancient word") and n.id not in st.saga_cleared:
                st.saga_cleared.append(n.id)
                scene.write(f"Done: {marks.uncap(n.text)}. You read it where they left it.")
                scene._note(f"Done: {marks.uncap(n.text)}. Read in the vault under {lm.name!s}.")
    return again(read=True)


def lost(scene, lm, rooms: list[str], i: int, tried: tuple = ()):
    """Lost below: find the way back by the draught, by memory, or by your sense of the way. Every way you try and fail
    is gone; with none left you wander until you come out somewhere, half a day later and spent."""
    from .cycle import Encounter, EncounterScene, Option, epic, wound

    st = scene.state
    st.below = {"ruin": key(lm), "room": i, "lost": True}
    ways = [("Follow the draught", "Smell"), ("Retrace your steps", "Memory"), ("Trust your sense of the way", "Instinct")]

    def attempt(d: int, n: int):
        st.turn += HOURS
        if d >= 2:
            scene.write("There: the room you came from. You know where you are again.")
            return EncounterScene(st, scene.write, scene, room(scene, lm, rooms, i, stuck=True))
        if d == 0:
            scene.write("You fall down a step you did not see.")
            wound(scene, epic(scene, heavy=False), f"Lost for good under {lm.name}.")
            if st.over:
                return None
        else:
            scene.write("It leads nowhere you know.")
        st.energy = max(0, st.energy - 1)
        return EncounterScene(st, scene.write, scene, lost(scene, lm, rooms, i, tried + (n,)))

    def wander(d: int):
        st.turn += 12
        st.below = {}
        st.energy = max(0, st.energy - 4)
        st.food = max(0, st.food - 3)
        scene.write("You wander for half a day in the dark, and come out at last through a crack among the stones, spent.")

    opts = [Option(f"{label} ({HOURS}h)", stat, lambda d, n=n: attempt(d, n)) for n, (label, stat) in enumerate(ways) if n not in tried]
    if not opts:
        opts = [Option("Keep walking until you come out somewhere (12h)", None, wander, idle=True)]
    return Encounter(f"Lost under {lm.name}", "You do not know the way back. The dark is the same in every direction.", opts,
                     source="ruin", kind="ruin")


# --- the map below ------------------------------------------------------------------------------------------------------
WORDS = {"stair": "a stair down", "dark": "a dark hall", "flooded": "drowned halls", "machine": "a machine, awake",
         "collapse": "a fallen ceiling", "maze": "turning passages", "vault": "the Ancients' vault", "store": "the town's store"}


def map_rows(ws) -> list[tuple[str, str, str]]:
    """The way down under the ruin you are in, for the journal's Map: (glyph, text, style) from the top. Rooms you
    reached are named; the rest are only a "?" (you do not know how deep it goes)."""
    below = ws.state.below
    x, y = (int(v) for v in below["ruin"].split(","))
    lm = ws.world.landmarks.get((x, y))
    if lm is None:
        return []
    rooms = plan(ws.world, lm, _trouble_here(ws, lm))
    deepest = ws.state.depths.get(below["ruin"], 0)
    rows = [("▲", f"{marks.plain(str(lm.name))}, above: daylight", "d")]
    for i, kind in enumerate(rooms):
        if i > deepest:
            rows.append(("?", "you do not know what lies further down", "d"))
            break
        here = i == below["room"]
        if here and below.get("lost"):
            rows.append(("?", f"{i + 1}. somewhere near {WORDS[kind]}: you are lost", "Mz"))
        else:
            rows.append(("@" if here else "·", f"{i + 1}. {WORDS[kind]}", "Mu" if here else ""))
    return rows
