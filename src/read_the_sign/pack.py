"""What you carry and what you learn: the pack, eating, and rolled knowledge."""

from __future__ import annotations

import math

from . import items, marks, survival
from .codex import plant_ref
from .flora import Plant
from .game import Action, Scene, Write
from .state import RunState


def has_room(state: RunState, item: dict) -> bool:
    if item["id"] == "satchel":
        return True  # it makes more room than it takes
    is_food = item["id"] in ("food", "rations")
    if item.get("gear"):
        return True  # M31: worn, not carried
    same = [i for i in state.inventory if (i["id"] in ("food", "rations")) == is_food and not i.get("gear")]
    return len(same) < (items.FOOD_BAG if is_food else items.capacity(state.inventory))


def add_item(state: RunState, write: Write, item: dict, ask: bool = True) -> bool:
    """Put an item in the pack, if there is room. Food has its own bag of six. With no room: something you chose (a
    find, what a SOLVE gave you) waits in `state.overflow`, and before the game goes on you choose what to leave
    (`SwapScene`, Carlo); something picked up in passing (ask off) is just left, and nothing is said."""
    if "name" in item:
        item["name"] = marks.plain(item["name"])  # an item's name is data: never marked
    if not has_room(state, item):
        if ask:
            state.overflow.append(item)
            write(marks.block("alert", f"Your pack is full: keep the {items.name(item)}, or leave it?"))
        return False
    state.inventory.append(item)
    return True


def _food(item: dict) -> bool:
    return item["id"] in ("food", "rations")


class SwapScene(Scene):
    """Your pack is full and you found something you want: leave it, or leave something you carry to take it."""

    def __init__(self, state: RunState, write: Write, back: Scene) -> None:
        super().__init__(state, write)
        self.back = back

    @property
    def item(self) -> dict:
        return self.state.overflow[0]

    def header(self) -> str:
        bag = "food bag" if _food(self.item) else "pack"
        return f"[Your {bag} is full]"

    def _use(self, it: dict) -> str:
        """M35: what your quest could do with a thing, so a full pack does not make you drop the one thing it needs."""
        saga = getattr(self.back, "saga", None)
        try:
            return saga.use_of(it) if saga is not None and it.get("id") == "material" else ""
        except Exception:  # noqa: BLE001 - a hint never breaks the choice
            return ""

    def describe(self) -> str:
        use = self._use(self.item)
        need = f"\nYour quest could use it: it could help {use}." if use else ""
        return f"You found: {items.describe(self.item)}.{need}\nKeep it and leave something you carry, or leave it here."

    def actions(self) -> list[Action]:
        it = self.item
        out = [Action(f"Leave the {items.name(it)} here", self._leave)]
        told: set[str] = set()
        for i in self.state.inventory:
            what = items.describe(i)
            if _food(i) == _food(it) and i["id"] != "satchel" and not i.get("gear") and what not in told:  # worn gear takes no room
                told.add(what)
                keep = " - your quest could use it" if self._use(i) else ""
                out.append(Action(f"Take it, leave the {what}{keep}", self._swap(i)))
        return out

    def _next(self) -> Scene:
        return self if self.state.overflow else self.back

    def _leave(self) -> Scene:
        it = self.state.overflow.pop(0)
        self.write(f"You leave the {items.name(it)} where you found it.")
        return self._next()

    def _swap(self, old: dict):
        def run() -> Scene:
            it = self.state.overflow.pop(0)
            self.state.inventory.remove(old)
            self.state.inventory.append(it)
            self.write(f"You leave the {items.name(old)} behind and take the {items.name(it)}.")
            return self._next()

        return run


def auto_eat(state: RunState, hungry_at: int = 3) -> list[str]:
    """On the move you eat when you get hungry, never food you are not sure of, and wasting as little as you can:
    the biggest meal that still fits in your stomach, or else the smallest you have."""
    out = []
    while state.food <= hungry_at:
        room = survival.FULL - state.food
        meals = []
        for it in state.inventory:
            if it["id"] == "food" and (it.get("safe") or f"safe:{it.get('plant')}" in state.knowledge):  # M35: known safe is safe
                it["safe"] = True
                meals.append((it["food"], it))
            elif it["id"] == "rations":
                meals.append((items.amount("rations", it["rarity"]), it))
        if not meals:
            food = [it for it in state.inventory if it["id"] == "food"]
            unsure = [it for it in food if f"poison:{it.get('plant')}" not in state.knowledge]
            if food and "Hungry, but" not in " ".join(out):
                out.append("Hungry, but all the food you carry is food you are not sure of. You leave it be." if unsure else
                           "Hungry, but all the food you carry is poison. You leave it be.")
            break
        fits = [m for m in meals if m[0] <= room]
        amount, it = max(fits, key=lambda m: m[0]) if fits else min(meals, key=lambda m: m[0])
        got = survival.eat(state, amount, local=it["id"] != "rations")
        if it["id"] == "rations":
            it["uses"] -= 1
            if it["uses"] <= 0:
                state.inventory.remove(it)
            out.append(f"On the way you eat some of your rations. {marks.change('food', got)}")
        else:
            state.inventory.remove(it)
            poor = " Your body gets little from it: its chemistry is not yours." if got < amount else ""
            out.append(f"On the way you eat the {items.name(it)}.{poor} {marks.change('food', got)}")
    return out


def food_from_plant(p: Plant, state: RunState, codex=None) -> dict:
    known = f"safe:{p.id}" in state.knowledge
    label = plant_ref(codex, p)
    return {"id": "food", "plant": p.id, "name": marks.plain(f"handful of {label}"), "food": p.food or 2, "safe": known, "uses": 1}


def meat(species_short: str, size: str) -> dict:
    return {"id": "food", "name": f"meat of a {species_short}", "food": {"small": 2, "medium": 4, "large": 6}[size],
            "safe": True, "uses": 1}


class PackScene(Scene):
    """Open the pack: eat, use or drop what you carry."""

    def __init__(self, state: RunState, write: Write, back: Scene, flora: list[Plant], codex=None) -> None:
        super().__init__(state, write)
        self.back = back
        self.flora = {p.id: p for p in flora}
        self.codex = codex

    def header(self) -> str:
        cap = items.capacity(self.state.inventory)
        food = sum(1 for i in self.state.inventory if i["id"] in ("food", "rations"))
        gear = len(self.state.inventory) - food
        return (f"[Pack {gear}/{cap}, food bag {food}/{items.FOOD_BAG} | {survival.words(self.state)} | "
                f"Health {self.state.hp}]")

    def describe(self) -> str:
        from . import economy

        world = getattr(getattr(self.back, "world", None), "cultures", None) and self.back.world
        cash = f"\nYour purse: {economy.purse_text(world, self.state)}." if world else ""
        if not self.state.inventory:
            return "Your pack is empty." + cash
        return "In your pack:\n" + "\n".join(f"  - {items.describe(i)}" for i in self.state.inventory) + cash

    def actions(self) -> list[Action]:
        out = []
        for n, item in enumerate(self.state.inventory):
            if item["id"] == "material":
                continue
            if item["id"] == "food" or items.BY_ID[item["id"]].kind == "food":
                out.append(Action(f"Eat the {items.name(item)}", self._use(n)))
            elif items.BY_ID[item["id"]].kind == "use":
                out.append(Action(f"Use the {items.name(item)}", self._use(n)))
        for n, item in enumerate(self.state.inventory):
            if item["id"] in items.HELD:
                out.append(Action(f"Put away the {items.name(item)}" if item.get("held") else f"Hold the {items.name(item)}", self._hold(n)))
        for n, item in enumerate(self.state.inventory):
            out.append(Action(f"Throw away the {items.name(item)}", self._drop(n)))
        out.append(Action("Close the pack", lambda: self.back))
        return out

    def _hold(self, n: int):
        """Take a tool in hand, or put it back in the pack (items.HANDS)."""
        def run() -> None:
            item = self.state.inventory[n]
            if item.get("held"):
                items.put_away(item)
                self.write(f"You put the {items.name(item)} away.")
                return
            back = items.hold(self.state.inventory, item)
            self.write(f"You take the {items.name(item)} in hand" + (f" and put the {items.name(back)} away." if back else "."))

        return run

    def _drop(self, n: int):
        def run() -> None:
            item = self.state.inventory.pop(n)
            self.write(f"You leave the {items.name(item)} behind.")

        return run

    def _use(self, n: int):
        def run() -> None:
            item = self.state.inventory[n]
            s = self.state
            if item["id"] == "food":
                plant = self.flora.get(item.get("plant", ""))
                if plant is not None and not plant.edible:
                    s.hp -= plant.harm
                    survival.eat(s, 1)
                    self.write(f"The {item['name'].removeprefix('handful of ')} burn in your throat. You retch and shake for an hour.")
                    s.turn += 1
                    learn_plant(s, plant, safe=False, codex=self.codex)
                    from . import deeds

                    deeds.did(s, "ate_poison")
                    if s.hp <= 0:
                        s.hp, s.over = 0, True
                        s.journal.append(f"Poisoned by {plant.look()}.")
                else:
                    survival.eat(s, item["food"])
                    self.write(f"You eat the {items.name(item)}.")
                    if plant is not None:
                        learn_plant(s, plant, safe=True, codex=self.codex)
                item["uses"] = 0
            else:
                d = items.BY_ID[item["id"]]
                n_ = items.amount(item["id"], item["rarity"])
                if d.id == "rations":
                    survival.eat(s, n_, local=False)
                    self.write("You eat some of the rations.")
                elif d.id == "salve":
                    s.hp += n_
                    from . import deeds

                    self.write("You rub the salve into your wounds. The pain eases." +
                               (" The fever breaks." if deeds.cure(s) else ""))
                elif d.id == "cell":  # M31: the piece of gear lowest on charge
                    from .needs import GEAR

                    gear = [i for i in s.inventory if i.get("gear")]
                    if gear:
                        low = min(gear, key=lambda i: i.get("charge", 0) / GEAR[i["id"]][2])
                        low["charge"] = GEAR[low["id"]][2]
                        self.write(f"You slot the cell into your {GEAR[low['id']][0]}. It hums back to full.")
                    else:
                        item["uses"] += 1
                        self.write("You have no gear to charge.")
                elif d.id == "tonic":
                    s.energy = min(survival.FULL, s.energy + n_)
                    self.write("You drink the tonic. It tastes of rust, but you feel awake.")
                item["uses"] -= 1
            if item["uses"] <= 0 and item in s.inventory:
                s.inventory.remove(item)

        return run


def learn_plant(state: RunState, plant: Plant, safe: bool, codex=None) -> None:
    key = f"{'safe' if safe else 'poison'}:{plant.id}"
    if key in state.knowledge:
        return
    state.knowledge.append(key)
    if codex is not None:
        codex.learn_eating(plant, safe)
        return
    verdict = "are good to eat" if safe else "are poison"
    line = f"The {plant.look()} {verdict}."
    if line not in state.journal:
        state.journal.append(line)


# --- knowledge as loot ------------------------------------------------------

def knowledge_options(scene, here_name: str | None) -> list[tuple[str, str, str, float]]:
    """What people here could tell you that you do not know yet: (key, text, note, weight)."""
    world, state = scene.world, scene.state
    out = []
    from . import tales

    teller = _teller(scene)
    if tales.events(world):  # M34: they tell it their way
        i = tales.next_for(scene, teller, here_name or "")
        if i is not None:
            out.append((f"tale:{i}:{teller if teller is not None else 'x'}", f"an old story|{tales.telling(world, i, teller)}",
                        "", 3.0 if here_name and here_name in world.chronicle[i] else 1.0))
    else:
        for i, line in enumerate(world.chronicle):
            key = f"story:{i}"
            if key not in state.knowledge:
                w = 3.0 if here_name and here_name in line else 1.0
                out.append((key, f"an old story|{line}", f"History: {line}", w))
    for lm in world.landmarks.values():
        if lm.kind not in ("village", "town", "ruin"):
            continue
        key = f"gossip:{lm.pos[0]},{lm.pos[1]}"
        if key in state.knowledge or lm.pos == scene.pos:
            continue
        d = world.bearing(scene.pos, lm.pos) or "here"
        far = "a day's walk" if math.dist(scene.pos, lm.pos) > 12 else "not far"
        what = "the ruin of" if lm.kind == "ruin" else f"the {lm.kind} of"
        gossip = _gossip(scene, lm)
        out.append((key, f"some gossip|{gossip} {what.capitalize()} {lm.name} lies {far} to the {d}.",
                    f"Heard of {what} {lm.name}, to the {d}.", 2.0 if lm.kind == "ruin" else 1.0))
    codex = getattr(scene, "codex", None)
    for p in getattr(scene, "flora", []):
        if f"safe:{p.id}" in state.knowledge or f"poison:{p.id}" in state.knowledge:
            continue
        thing = codex.ref(p) if codex is not None else marks.tag("plant", p.id, p.look())
        local = _local_name(scene, p, here_name)
        if p.edible:
            text = f"something about plants|The {thing} are good to eat. Here they call them {local}."
        else:
            text = f"a warning|Never eat the {thing}. Here they call them {local}, and bury those who did."
        carried = any(i.get("plant") == p.id for i in state.inventory)  # M32: they see what is in your bag, and say
        out.append((f"lore:{p.id}", text, "", 5.0 if carried else 1.5))
    return out


def _teller(scene):
    """The people who would tell you the old days here (None: travellers, or nobody's town)."""
    lm = scene.world.landmarks.get(scene.pos)
    if lm is not None and lm.kind in ("village", "town") and (lm.peoples or lm.culture is not None):
        return lm.peoples[0] if lm.peoples else lm.culture
    return None


def _local_name(scene, p: Plant, here_name: str | None) -> str:
    """What the people telling you call a plant, in their own language."""
    from . import rng

    lm = scene.world.landmarks.get(scene.pos)
    if lm is not None and lm.peoples:
        lang = scene.world.cultures[lm.peoples[0]].language  # the people who live here now
    else:
        lang = scene.world.language_of(lm) if lm is not None else scene.world.language
    codex = getattr(scene, "codex", None)
    if codex is not None and codex.language.seed == lang.seed:  # your own people: the very word you know it by
        return codex.word(p.id)
    return lang.word(rng.stream(lang.seed, "codex", p.id, "0"), 1, 2)  # theirs, made the way your own words are


def _gossip(scene, lm) -> str:
    from . import rng

    r = rng.stream(scene.state.event_seed, "gossip", lm.name)
    if lm.kind == "ruin":
        return r.choice(["Nobody goes there anymore.", "Children dare each other to touch its stones.",
                         "Some say lights move there at night.", "A trader swears he heard singing from it."])
    return r.choice(["They brew a fine bitter drink there.", "Their elder is said to be very old.",
                     "They do not trust strangers.", "Their market is the best on the coast.",
                     "There was a fight there last season.", "They are building a new wall."])


def teach(scene, r, here_name: str | None, count: int = 1, speaker: str = "") -> int:
    """Roll pieces of knowledge you did not have; returns how many you learned."""
    learned = 0
    for _ in range(count):
        options = knowledge_options(scene, here_name)
        if not options:
            break
        key, text, note, _w = r.choices(options, weights=[o[3] for o in options])[0]
        if key.startswith("tale:"):  # M34: kept in Old days, with who told it
            from . import tales

            _t, i, who = key.split(":")
            tales.learn(scene, int(i), None if who == "x" else int(who))
        else:
            scene.state.knowledge.append(key)
        label, body = text.split("|", 1)
        if speaker and learned == 0:
            scene.write(f"{speaker} tells you {label}: {body}")
        else:
            scene.write(f"{marks.cap(label)}: {body}")
        if key.startswith("lore:"):
            plant = next(p for p in scene.flora if p.id == key[5:])
            scene.state.knowledge.append(f"name:{plant.id}")
            codex = getattr(scene, "codex", None)
            learn_plant(scene.state, plant, safe=plant.edible, codex=codex)
            if codex is not None:
                lm = scene.world.landmarks.get(scene.pos)
                people = scene.world.cultures[lm.peoples[0]].name if lm is not None and lm.peoples else "locals"
                codex.learn_local_name(plant, people, _local_name(scene, plant, here_name))
        elif note:
            scene._note(note)
        learned += 1
    return learned

