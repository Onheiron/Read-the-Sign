"""What you carry and what you learn: the pack, eating, and rolled knowledge."""

from __future__ import annotations

import math

from . import items, survival
from .flora import Plant
from .game import Action, Scene, Write
from .state import RunState


def add_item(state: RunState, write: Write, item: dict) -> bool:
    """Put an item in the pack, if there is room."""
    if len(state.inventory) >= items.capacity(state.inventory):
        write(f"Your pack is full: you leave the {items.name(item)} behind.")
        return False
    state.inventory.append(item)
    return True


def food_from_plant(p: Plant, state: RunState) -> dict:
    known = f"safe:{p.id}" in state.knowledge
    label = p.name if known or f"name:{p.id}" in state.knowledge else p.short()
    return {"id": "food", "plant": p.id, "name": f"handful of {label}", "food": p.food or 2, "safe": known, "uses": 1}


def meat(species_short: str, size: str) -> dict:
    return {"id": "food", "name": f"meat of a {species_short}", "food": {"small": 2, "medium": 4, "large": 6}[size],
            "safe": True, "uses": 1}


class PackScene(Scene):
    """Open the pack: eat, use or drop what you carry."""

    def __init__(self, state: RunState, write: Write, back: Scene, flora: list[Plant]) -> None:
        super().__init__(state, write)
        self.back = back
        self.flora = {p.id: p for p in flora}

    def header(self) -> str:
        cap = items.capacity(self.state.inventory)
        return f"[Pack {len(self.state.inventory)}/{cap} | {survival.words(self.state)} | Health {self.state.hp}]"

    def describe(self) -> str:
        if not self.state.inventory:
            return "Your pack is empty."
        return "In your pack:\n" + "\n".join(f"  - {items.describe(i)}" for i in self.state.inventory)

    def actions(self) -> list[Action]:
        out = []
        for n, item in enumerate(self.state.inventory):
            if item["id"] == "food" or items.BY_ID[item["id"]].kind == "food":
                out.append(Action(f"Eat the {items.name(item)}", self._use(n)))
            elif items.BY_ID[item["id"]].kind == "use":
                out.append(Action(f"Use the {items.name(item)}", self._use(n)))
        for n, item in enumerate(self.state.inventory):
            out.append(Action(f"Throw away the {items.name(item)}", self._drop(n)))
        out.append(Action("Close the pack", lambda: self.back))
        return out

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
                    s.food = min(survival.FULL, s.food + 1)
                    self.write(f"The {plant.short()} burn in your throat. You retch and shake for an hour.")
                    s.turn += 1
                    learn_plant(s, plant, safe=False)
                    if s.hp <= 0:
                        s.hp, s.over = 0, True
                        s.journal.append(f"Poisoned by {plant.look()}.")
                else:
                    s.food = min(survival.FULL, s.food + item["food"])
                    self.write(f"You eat the {item['name']}.")
                    if plant is not None:
                        learn_plant(s, plant, safe=True)
                item["uses"] = 0
            else:
                d = items.BY_ID[item["id"]]
                n_ = items.amount(item["id"], item["rarity"])
                if d.id == "rations":
                    s.food = min(survival.FULL, s.food + n_)
                    self.write("You eat some of the rations.")
                elif d.id == "salve":
                    s.hp += n_
                    self.write("You rub the salve into your wounds. The pain eases.")
                elif d.id == "tonic":
                    s.energy = min(survival.FULL, s.energy + n_)
                    self.write("You drink the tonic. It tastes of rust, but you feel awake.")
                item["uses"] -= 1
            if item["uses"] <= 0 and item in s.inventory:
                s.inventory.remove(item)

        return run


def learn_plant(state: RunState, plant: Plant, safe: bool) -> None:
    key = f"{'safe' if safe else 'poison'}:{plant.id}"
    if key in state.knowledge:
        return
    state.knowledge.append(key)
    verdict = "are good to eat" if safe else "are poison"
    line = f"The {plant.look()} {verdict}."
    if line not in state.journal:
        state.journal.append(line)


# --- knowledge as loot ------------------------------------------------------

def knowledge_options(scene, here_name: str | None) -> list[tuple[str, str, str, float]]:
    """What people here could tell you that you do not know yet: (key, text, note, weight)."""
    world, state = scene.world, scene.state
    out = []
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
        d = world.direction_to(scene.pos, lm.pos) or "here"
        far = "a day's walk" if math.dist(scene.pos, lm.pos) > 12 else "not far"
        what = "the ruin of" if lm.kind == "ruin" else f"the {lm.kind} of"
        gossip = _gossip(scene, lm)
        out.append((key, f"some gossip|{gossip} {what.capitalize()} {lm.name} lies {far} to the {d}.",
                    f"Heard of {what} {lm.name}, to the {d}.", 2.0 if lm.kind == "ruin" else 1.0))
    for p in getattr(scene, "flora", []):
        if f"safe:{p.id}" in state.knowledge or f"poison:{p.id}" in state.knowledge:
            continue
        if p.edible:
            text = f"something about plants|The {p.look()} are good to eat. Here they call them {p.name}."
        else:
            text = f"a warning|Never eat the {p.look()}. Here they call them {p.name}, and bury those who did."
        out.append((f"lore:{p.id}", text, "", 1.5))
    return out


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
        scene.state.knowledge.append(key)
        label, body = text.split("|", 1)
        if speaker and learned == 0:
            scene.write(f"{speaker} tells you {label}: {body}")
        else:
            scene.write(f"{label[0].upper() + label[1:]}: {body}")
        if key.startswith("lore:"):
            plant = next(p for p in scene.flora if p.id == key[5:])
            scene.state.knowledge.append(f"name:{plant.id}")
            learn_plant(scene.state, plant, safe=plant.edible)
        elif note:
            scene._note(note)
        learned += 1
    return learned
