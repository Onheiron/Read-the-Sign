"""Finds: loot opened like an egg in Birds vs Bats.

Every place you reach (and every ruin you search, every creature you bring
down, every people you meet) gives a find. A find has a rarity, rolled from
how rich the place is, how far you are from the landing site and your
Luck. Opening it stops the game and offers a few things to choose from:
tools, food and discoveries. One option has the find's own rarity, the
others roll theirs from the same table as Birds vs Bats, rarest first, no
repeats. You take one. A run has a few rerolls (new options for the same
find) and a few skips (leave it all).
"""

from __future__ import annotations

import math
import random

from . import items, marks, rng
from .cards import OTHER_SLOTS, RARITIES, SCALE
from .codex import plant_ref
from .game import Action, Scene, Write
from .state import RunState

# How rich a place is: rarity weights, common .. mythical.
TIERS = {
    "open": [72, 21, 6, 1, 0, 0],  # grass, sand, tundra
    "wild": [64, 24, 8.5, 3, 0.4, 0.04],  # woods, hills, rivers
    "harsh": [50, 30, 14, 5, 1, 0.1],  # mountains, swamps, deserts, jungle
    "road": [70, 22, 7, 1, 0, 0],
    "village": [40, 42, 15, 3, 0, 0],
    "ruin": [15, 38, 32, 12, 2.5, 0.3],
    "traveller": [55, 32, 11, 2, 0, 0],
    "lander": [55, 32, 11, 2, 0, 0],  # the lander's stores, after the landing
    "small_creature": [72, 21, 6, 1, 0, 0],
    "medium_creature": [55, 30, 12, 3, 0, 0],
    "large_creature": [25, 40, 25, 8, 2, 0],
}
BIOME_TIER = {"grassland": "open", "beach": "open", "tundra": "open", "forest": "wild", "taiga": "wild", "hills": "wild",
              "jungle": "harsh", "swamp": "harsh", "desert": "harsh", "mountain": "harsh", "peak": "harsh",
              "savanna": "open", "badlands": "harsh", "mangrove": "harsh", "glacier": "harsh"}
# What a find tends to hold, by where it comes from.
KINDS = {
    "open": {"food": 4, "tool": 1.5, "discovery": 2.5},
    "wild": {"food": 4, "tool": 2, "discovery": 3},
    "harsh": {"food": 3, "tool": 3, "discovery": 3},
    "road": {"food": 2, "tool": 4, "discovery": 3},
    "village": {"food": 3, "tool": 4, "discovery": 4},
    "ruin": {"food": 1, "tool": 5, "discovery": 4},
    "traveller": {"food": 3, "tool": 3, "discovery": 4},
    "lander": {"food": 0, "tool": 5, "discovery": 2},  # supplies, and the charts: which way a town lies, never the way
    "small_creature": {"food": 6, "tool": 1, "discovery": 2},
    "medium_creature": {"food": 6, "tool": 1, "discovery": 2},
    "large_creature": {"food": 6, "tool": 2, "discovery": 2},
}
TOOLS = {
    "ruin": ["blade", "shield", "spyglass", "lantern", "satchel", "salve", "tonic"],
    "village": ["rations", "salve", "rope", "lantern", "bedroll", "satchel", "snare", "tonic", "boots"],
    "traveller": ["rations", "salve", "tonic", "rope", "snare", "lantern", "boots"],
    "lander": ["rations", "salve", "tonic", "rope", "lantern", "bedroll"],
}
DEFAULT_TOOLS = ["rope", "salve", "snare", "tonic", "blade", "bedroll", "lantern", "satchel", "shield", "boots"]
MIN_DISCOVERY = {"lore": "common", "place": "common", "heard": "common", "story": "uncommon", "trail": "rare", "past": "common"}
ROCKY = ("badlands", "hills", "mountain", "peak", "desert", "beach", "glacier")  # where the rock shows its layers
FOOD_WORDS = ["handful", "bundle", "basket", "sack", "hoard", "feast"]


def roll_rarity(source: str, r: random.Random, luck: int = 0, far: float = 0.0) -> str:
    """A find's rarity: the tier's table, then luck and distance may make it one step rarer (never past legendary)."""
    rarity = r.choices(RARITIES, weights=TIERS[source])[0]
    bump = 0.04 * max(0, luck) + 0.05 * far
    if rarity not in ("legendary", "mythical") and r.random() < bump:
        rarity = RARITIES[RARITIES.index(rarity) + 1]
    return rarity


def source_for(world, pos: tuple[int, int]) -> str:
    if pos in world.roads:
        return "road"
    return BIOME_TIER.get(world.biome_at(*pos), "wild")


# --- options ------------------------------------------------------------------

def _food(scene, source: str, rarity: str, r: random.Random) -> dict | None:
    scale = SCALE[RARITIES.index(rarity)]
    word = FOOD_WORDS[RARITIES.index(rarity)]
    meat = getattr(scene, "_find_meat", None)
    if source.endswith("_creature") and meat:
        name, base = meat
        return {"kind": "food", "rarity": rarity, "item": {"id": "food", "name": f"{word} of {name} meat",
                                                          "food": round(base * scale), "safe": True, "uses": 1}}
    if scene.pos in scene.world.river_at and r.random() < 0.4:
        if scene.world.planet is None:
            return {"kind": "food", "rarity": rarity, "item": {"id": "food", "name": f"{word} of river fish",
                                                              "food": round(3 * scale), "safe": True, "uses": 1}}
        # Carlo: no Earth fish on an alien world; the river gives what grows in it
        from .flora import dominant

        weed = dominant(scene.world, scene.flora, scene.pos, "water") if scene.flora else None
        if weed is not None and f"poison:{weed.id}" not in scene.state.knowledge:
            ref = plant_ref(scene.codex, weed)
            return {"kind": "food", "rarity": rarity, "item": {"id": "food", "plant": weed.id, "name": marks.plain(f"{word} of {ref} from the river"),
                                                              "food": round(weed.food * scale), "safe": f"safe:{weed.id}" in scene.state.knowledge,
                                                              "uses": 1}}
    plants = [p for p in _plants(scene) if f"poison:{p.id}" not in scene.state.knowledge]
    if not plants or (source in PEOPLE and getattr(scene, "cycle", False)):
        return None
    p = r.choice(plants)
    ref = plant_ref(scene.codex, p)
    safe = f"safe:{p.id}" in scene.state.knowledge
    return {"kind": "food", "rarity": rarity, "item": {"id": "food", "plant": p.id, "name": marks.plain(f"{word} of {ref}"),
                                                      "food": round(p.food * scale), "safe": safe, "uses": 1}}


PEOPLE = ("village", "traveller", "ruin")  # where things made by hands, and news, can be found


def _plants(scene) -> list:
    """The plants you can take from here: in the cycle, only those the description named."""
    if getattr(scene, "cycle", False):
        return scene.described_plants()
    from .flora import growing

    return growing(scene.world, scene.flora, scene.pos)


def _tool(source: str, rarity: str, r: random.Random) -> dict:
    item = items.make(r.choice(TOOLS.get(source, DEFAULT_TOOLS)), rarity)
    return {"kind": "tool", "rarity": rarity, "item": item}


def _material(scene, source: str, rarity: str, r: random.Random) -> dict | None:
    """Something to make things with: from the beast you brought down, or what grows here."""
    from . import materials

    level = RARITIES.index(rarity)
    beast = getattr(scene, "_find_beast", None)
    pool = []
    if source.endswith("_creature") and beast is not None:
        pool = materials.of_species(scene.world.seed, beast)
    elif source == "ruin":  # what the Ancients left: wire, lodestone, glass, grease (materials.ANCIENT)
        pool = materials.ancient(scene.world.seed)
    elif source not in PEOPLE:
        pool = [materials.of_plant(scene.world.seed, p) for p in _plants(scene)]
    if not pool:
        return None
    saga = getattr(scene, "saga", None)
    useful = [x for x in pool if saga is not None and saga.use_of({"id": "material", "props": x.props})]
    m = r.choice(useful) if useful and source.endswith("_creature") else r.choice(pool)  # the part you hunted it for
    props = {p: min(9, v + level // 2) for p, v in m.props.items()}
    name = m.name
    plant = next((p for p in scene.flora if p.id == m.source), None) if m.kind == "plant" else None
    if plant is not None and scene.codex is not None:
        name = marks.plain(f"{scene.codex.ref(plant)} {m.name.split()[-1]}")  # as the description calls the plant (data: plain)
    return {"kind": "material", "rarity": rarity,
            "item": {"id": "material", "mat": m.id, "name": name, "props": props, "rarity": rarity, "uses": 1}}


def _discovery(scene, rarity: str, r: random.Random, taken: set[str], source: str = "") -> dict | None:
    """Something to learn: what is safe to eat, where a place lies, an old story, a trail toward your goal."""
    level = RARITIES.index(rarity)
    state, world = scene.state, scene.world
    options = []
    from . import mind

    if source == "lander":  # the lander's charts: that a place exists and which way it lies, not where (Carlo)
        for lm in world.landmarks.values():
            x, y = lm.pos
            key = f"heard:{x},{y}:{scene.pos[0]},{scene.pos[1]}"
            if lm.kind in ("village", "town", "ruin") and not mind.knows_place(state, lm.pos) \
                    and mind.heard_from(state, lm.pos) is None and key not in taken:
                d = world.bearing(scene.pos, lm.pos) or "here"
                from .scenes import named

                options.append(("heard", key, f"the charts mark {named(lm)} to the {d} (not how far, nor the way)"))
        options = [o for o in options if RARITIES.index(MIN_DISCOVERY[o[0]]) <= level]
        if not options:
            return None
        kind, key, label = r.choice(options)
        return {"kind": "discovery", "rarity": rarity, "what": kind, "key": key, "label": label}
    if level >= RARITIES.index("rare") and scene._pull_target() is None:
        goal = _goal_target(scene)
        if goal is not None and f"trail:{goal}" not in taken:
            options.append(("trail", f"trail:{goal}", "a trail toward your goal"))
    cyc = getattr(scene, "cycle", False)
    for p in (_plants(scene) if cyc else getattr(scene, "flora", [])):
        if f"safe:{p.id}" in state.knowledge or f"poison:{p.id}" in state.knowledge or f"lore:{p.id}" in taken:
            continue
        ref = plant_ref(scene.codex, p)
        options.append(("lore", f"lore:{p.id}", f"whether the {ref} are safe to eat"))
    for lm in world.landmarks.values() if (not cyc or source in PEOPLE) else []:
        key = f"gossip:{lm.pos[0]},{lm.pos[1]}"
        if lm.kind in ("village", "town", "ruin") and key not in state.knowledge and key not in taken and lm.pos != scene.pos:
            d = world.bearing(scene.pos, lm.pos) or "here"
            options.append(("place", key, "the way to a " + ("ruin" if lm.kind == "ruin" else lm.kind) + f", to the {d}"))
    if level >= 1 and (not cyc or source in PEOPLE):
        from . import tales
        from .pack import _teller

        if tales.events(world):  # M34: the next thing these people would tell
            teller = _teller(scene)
            i = tales.next_for(scene, teller, str(getattr(world.landmarks.get(scene.pos), "name", "")))
            if i is not None and f"story:{i}" not in taken:
                options.append(("story", f"story:{i}", f"an old story, as {tales.told_by(world, teller)} tell it"))
        else:
            for i, line in enumerate(world.chronicle):
                if f"story:{i}" not in state.knowledge and f"story:{i}" not in taken:
                    options.append(("story", f"story:{i}", "an old story of this land"))
                    break
    options += _past(scene, source, taken)
    options = [o for o in options if RARITIES.index(MIN_DISCOVERY[o[0]]) <= level]
    if not options:
        return None
    # rarer finds favour the bigger discoveries
    weights = [{"lore": 3, "place": 3, "story": 2, "trail": 4, "past": 1}[o[0]] * (1 + level * (o[0] in ("trail", "story"))) for o in options]
    kind, key, label = r.choices(options, weights=weights)[0]
    return {"kind": "discovery", "rarity": rarity, "what": kind, "key": key, "label": label}


def _past(scene, source: str, taken: set[str]) -> list[tuple[str, str, str]]:
    """The planet's past as a find (genesis.py): fossils where the rock shows its layers or in a ruin's cut stone, the
    bones of a kin long dead, and from people what their oldest songs keep."""
    from .genesis import of_world

    past = of_world(scene.world)
    if past is None:
        return []
    st = scene.state
    rock = scene.world.biome_at(*scene.pos) in ROCKY or source == "ruin"
    # Carlo (2026-12-19, "riddled with fossils, pure spam"): a piece of the deep past is a rare find, one at a time, and the
    # ship's archive pays for it after the run (ship.recap)
    from . import rng

    if rng.stream(scene.world.seed, "past-find", str(st.turn), str(source)).random() > PAST_CHANCE:
        return []
    pay = " (the ship's archive pays for it)"
    for i, e in enumerate(past.eras):
        key = f"era:{i}"
        if key in st.knowledge or key in taken:
            continue
        if e.seen == "rocks" and rock:
            return [("past", key, "fossils in the rock, from long before any people" + pay)]
        if e.seen == "folk" and source in PEOPLE and source != "ruin":
            return [("past", key, "what their oldest songs say of the first people" + pay)]
    for lin in past.lineages:
        if rock and f"kin:{lin.id}" not in st.knowledge and f"kin:{lin.id}" not in taken and (lin.extinct or past.eras[lin.era].kind == "extinction"):
            return [("past", f"kin:{lin.id}", ("the bones of a kin long dead" if lin.extinct else "the bones of the first of a kin") + pay)]
    return []


PAST_CHANCE = 0.15


def _goal_target(scene) -> str | None:
    from . import quest

    if scene.story is None:
        return None
    for step in quest.open_steps(scene.story, scene.state):
        if step.main and step.target and "," in step.target:
            return step.target
    return None


def build(scene, source: str, rarity: str, r: random.Random, degree: int | None = None) -> list[dict]:
    """The options of a find: one of its rarity, the rest rolled from OTHER_SLOTS, rarest first, no repeats."""
    from . import spoils

    c = scene.character
    count = 3 + (c.mod("Perception") >= 2) + ("rerolls" in getattr(scene.state, "unlocks", []))  # the workshop's "Second look"
    if spoils.count(degree, c.mod("Perception")) is not None:  # M38: how well you did is how much you find
        count = spoils.count(degree, c.mod("Perception")) + ("rerolls" in getattr(scene.state, "unlocks", []))
    kinds = dict(KINDS[source])
    if getattr(scene, "cycle", False):
        kinds["material"] = {"village": 1, "road": 0.5, "traveller": 1.5, "lander": 0}.get(source, 3)
        if source not in PEOPLE and source != "lander":
            kinds["tool"] = 0  # nobody left tools out in the wild for you
        kinds["money"] = {"village": 0.6, "traveller": 1, "road": 0.25}.get(source, 0)  # a purse: a gift, a thanks, a robber's bundle
    kinds = spoils.kinds(source, kinds)  # M38: only what this source has
    if "discovery" in kinds:
        kinds["discovery"] *= max(0.5, 1 + 0.25 * c.mod("Intellect"))
    out: list[dict] = []
    seen: set[str] = set()
    rarities = [rarity] + [r.choices(RARITIES, weights=OTHER_SLOTS[rarity])[0] for _ in range(count - 1)]
    for rar in rarities:
        for _ in range(8):
            kind = r.choices(list(kinds), weights=list(kinds.values()))[0]
            if kind == "food":
                opt = _food(scene, source, rar, r)
            elif kind == "tool":
                opt = _tool(source, rar, r)
                if source in PEOPLE and source != "ruin":  # M20: made by hands of an age, named by it
                    from .eras import name_tool

                    name_tool(opt["item"], scene.world, scene.pos)
            elif kind == "material":
                opt = _material(scene, source, rar, r)
            elif kind == "money":  # M22 (economy.py)
                from .economy import purse_find

                opt = purse_find(scene, source, rar, r)
            else:
                opt = _discovery(scene, rar, r, seen, source)
            if opt is None:
                continue
            ident = opt.get("key") or describe(opt)
            if spoils.on() and opt["kind"] == "food" and opt["item"].get("plant"):  # M38: one helping of a plant, not three sizes
                ident = f"food:{opt['item']['plant']}"
            if ident in seen or (opt.get("what") == "heard" and any(o.get("what") == "heard" for o in out)):
                continue  # one chart a find: two towns that differ only by direction are not a choice (Carlo)
            seen.add(ident)
            out.append(opt)
            break
    out.sort(key=lambda o: -RARITIES.index(o["rarity"]))
    return out


def describe(opt: dict) -> str:
    if opt["kind"] == "food":
        it = opt["item"]
        return f"Food: {items.name(it)} (+{it['food']} food{'' if it['safe'] else ', unknown'})"
    if opt["kind"] == "material":
        return f"Material: {items.describe(opt['item'])}"
    if opt["kind"] == "money":
        return f"Money: {opt['label']}"
    if opt["kind"] == "tool":
        kind = "Tool" if items.BY_ID[opt["item"]["id"]].kind == "tool" else "Supply"
        return f"{kind}: {items.describe(opt['item'])}"
    return f"Discovery: {opt['label']}"


# --- the scene ------------------------------------------------------------------

class FindScene(Scene):
    """Opening a find (Carlo, 2026-12-18): it tells you what you found, and you take one thing or nothing. No rerolls, no
    counted skips."""

    def __init__(self, state: RunState, write: Write, world_scene, source: str, key: str, rarity: str, intro: str,
                 degree: int | None = None) -> None:
        super().__init__(state, write)
        self.scene = world_scene
        self.source = source
        self.key = key
        self.rarity = rarity
        self.intro = intro
        r = rng.stream(self.state.event_seed, "find", self.key, "0")
        self.options = build(self.scene, self.source, self.rarity, r, degree)

    def header(self) -> str:
        loot = "== LOOT ==\n" if getattr(self.scene, "cycle", False) else ""
        return f"{loot}[Find: {self.rarity}]"

    def describe(self) -> str:
        if not self.options:
            return self.intro + " There is nothing worth taking."
        return self.intro + " You find " + _listed([describe(o) for o in self.options]) + ". Take one thing, or nothing."

    def actions(self) -> list[Action]:
        from . import spoils

        saga = getattr(self.scene, "saga", None)

        def use(o) -> str:  # Carlo: say so when something you find could answer a step of your quest
            u = saga.use_of(o["item"]) if saga is not None and o["kind"] == "material" else ""
            if u:
                return f" - could help {u}"
            if o["kind"] == "material" and spoils.on():  # M38: what it is good for, when your quest has no use for it
                from .crafting import could_become

                can = could_become(o["item"])
                return f" - could be worked: {can[0]}" if can else ""
            return ""

        out = [Action(f"Take: [{o['rarity']}] {describe(o)}{use(o)}", self._take(o)) for o in self.options]
        out.append(Action("Take nothing" if self.options else "Go on", self._leave))
        return out

    def _leave(self):
        return self.scene.resume()

    def _take(self, opt: dict):
        def run():
            take(self.scene, opt)
            return self.scene.resume()

        return run


def _listed(parts: list[str]) -> str:
    return parts[0] if len(parts) == 1 else ", ".join(parts[:-1]) + " and " + parts[-1]


def take(scene, opt: dict) -> None:
    from . import pack

    write, state = scene.write, scene.state
    if opt["kind"] in ("food", "tool", "material"):
        item = opt["item"]
        if pack.add_item(state, write, item):
            write(f"You take the {items.name(item)}.")
        return
    if opt["kind"] == "money":
        from .economy import add

        add(state, opt["people"], opt["n"])
        write(f"You take {opt['label']}.")
        return
    what, key = opt["what"], opt["key"]
    state.knowledge.append(key)
    world = scene.world
    if what == "lore":
        plant = next(p for p in scene.flora if p.id == key[5:])
        pack.learn_plant(state, plant, safe=plant.edible, codex=scene.codex)
        ref = plant_ref(scene.codex, plant)
        write(f"You learn that the {ref} are {'good to eat' if plant.edible else 'poison'}.")
    elif what == "place":
        x, y = map(int, key.split(":")[1].split(","))
        lm = world.landmarks[(x, y)]
        d = world.bearing(scene.pos, lm.pos) or "here"
        far = "a long way" if math.dist(scene.pos, lm.pos) > 12 else "not far"
        what_place = f"the ruin of {lm.name}" if lm.kind == "ruin" else f"the {lm.kind} of {lm.name}"
        write(f"You learn of {what_place}: it lies {far} to the {d}.")
        scene._note(f"Heard of {what_place}, to the {d}.")
    elif what == "heard":
        x, y = map(int, key.split(":")[1].split(","))
        lm = world.landmarks[(x, y)]
        d = world.bearing(scene.pos, lm.pos) or "here"
        write(f"The lander's charts mark {scene.kind_of(lm.pos)} to the {d}. They say nothing of how far, nor of the way.")
        scene._note(f"The charts mark {scene.kind_of(lm.pos)} to the {d}.")
    elif what == "story":
        from . import tales
        from .pack import _teller

        i = int(key.split(":")[1])
        if tales.event(world, i) is not None:  # M34: as the people here tell it
            write(f"You piece together an old story: {tales.learn(scene, i, _teller(scene))}")
        else:
            line = world.chronicle[i]
            write(f"You piece together an old story: {line}")
            scene._note(f"History: {line}")
    elif what == "past":
        from .genesis import era_note, of_world

        past = of_world(world)
        kind, n = key.split(":")
        if kind == "era":
            e = past.eras[int(n)]
            write(f"You read the stone, layer by layer: {era_note(e)}")
            scene._note(f"The deep past: {e.title}.")
        else:
            lin = next(x for x in past.lineages if x.id == n)
            write(f"You find the bones of {lin.name}{', a kin that died out' if lin.extinct else ''}. {lin.why}")
            scene._note(f"The deep past: {lin.name}.")
    elif what == "trail":
        x, y = map(int, key.split(":")[1].split(","))
        d = world.bearing(scene.pos, (x, y)) or "right here"
        dist = math.dist(scene.pos, (x, y))
        far = "close" if dist < 6 else "a day or two away" if dist < 16 else "far"
        write(f"You find signs of the way: what you seek lies to the {d}, {far}.")
        scene._note(f"A trail: your goal lies to the {d}, {far}.")
