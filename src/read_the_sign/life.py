"""Scenes for fights and rewards: turn-based combat and card offers."""

from __future__ import annotations

from . import cards, features, items, rng
from .character import Character
from .fauna import SIZES, Species
from .game import Action, Scene, Write
from .state import RunState

FLEE_BASE = 0.5


def health_words(hp: int, hp_max: int) -> str:
    share = hp / hp_max
    if share >= 0.99:
        return "unhurt"
    if share > 0.6:
        return "lightly hurt"
    if share > 0.3:
        return "wounded"
    return "badly wounded"


class CombatScene(Scene):
    """A fight, one exchange per turn: you act, then the creature does."""

    def __init__(self, state: RunState, write: Write, creature: dict, species: Species, back: Scene, ambush: bool) -> None:
        super().__init__(state, write)
        self.creature = creature
        self.species = species
        self.back = back
        self.round = 0
        self.guarding = False
        self.edge = 0.0  # bonus to the next strike
        named = getattr(back, "cycle", False) and getattr(back, "codex", None) is not None and species.id != "machine"
        self.name = back._creature_name(species) if named else species.short()
        self.full = f"a {species.size} {self.name}" if named else species.look()
        if ambush:
            self.write(f"The {self.name} lunges at you!")
            self._creature_turn()

    @property
    def character(self) -> Character:
        from . import survival

        return survival.current(self.state)

    def _r(self, what: str):
        return rng.stream(self.state.event_seed, "combat", str(self.state.roll_count), self.creature["id"], str(self.round), what)

    def header(self) -> str:
        c = self.character
        return f"[Fight | {c.name} | Health {self.state.hp}/{c.hp_max}]"

    def describe(self) -> str:
        c = self.character
        s = self.species
        hp_max = SIZES[s.size]["hp"]
        if c.stats["Perception"] >= 3 or self.round > 1:
            state = f"It looks {health_words(self.creature['hp'], hp_max)}."
        else:
            state = "You cannot tell how hurt it is."
        return f"You face {self.full}. {state} You are {health_words(self.state.hp, c.hp_max)}."

    def actions(self) -> list[Action]:
        return [
            Action("Strike", self._strike),
            Action("Guard and wait for an opening", self._guard),
            Action("Try to flee", self._flee),
        ]

    def _strike(self) -> Scene | None:
        c = self.character
        r = self._r("strike")
        chance = 0.55 + 0.05 * c.mod("Agility") + self.edge
        self.edge = 0.0
        if r.random() < chance:
            damage = max(1, r.randint(3, 6) + c.mod("Vigor") + items.bonus(self.state.inventory, "blade"))
            crit = r.random() < 0.05 + 0.03 * c.mod("Luck")
            if crit:
                damage *= 2
            self.creature["hp"] -= damage
            self.write(("A perfect blow! " if crit else "") + f"You hit the {self.name}.")
        else:
            self.write("You miss.")
        if self.creature["hp"] <= 0:
            return self._win()
        return self._creature_turn()

    def _guard(self) -> Scene | None:
        self.guarding = True
        self.edge = 0.2
        self.write("You raise your guard and watch for an opening.")
        return self._creature_turn()

    def _flee(self) -> Scene | None:
        c = self.character
        if self._r("flee").random() < FLEE_BASE + 0.07 * c.mod("Agility") + 0.05 * c.mod("Stealth"):
            self.write("You break away and run until it stops following.")
            self._remove_creature()
            self.state.turn += 1
            return self.back
        self.write("You try to run, but it cuts you off.")
        return self._creature_turn()

    def _creature_turn(self) -> Scene | None:
        self.round += 1
        c = self.character
        r = self._r("creature")
        lo, hi = SIZES[self.species.size]["damage"]
        if r.random() < 0.5 - 0.04 * c.mod("Agility"):
            damage = r.randint(lo, hi)
            if self.guarding:
                damage = max(0, damage // 2)
            damage = max(0, damage - items.bonus(self.state.inventory, "shield"))
            self.state.hp -= damage
            self.write(f"The {self.name} hits you{' (your guard takes the worst of it)' if self.guarding else ''}.")
        else:
            self.write(f"The {self.name} misses.")
        self.guarding = False
        if self.state.hp <= 0:
            self.state.hp = 0
            self.write(f"You fall. The last thing you see is {self.full} standing over you.")
            self.state.over = True
            self.state.journal.append(f"Killed by {self.full}.")
        return None

    def _remove_creature(self) -> None:
        self.state.creatures = [k for k in self.state.creatures if k["id"] != self.creature["id"]]

    def _win(self) -> Scene:
        self._remove_creature()
        self.state.turn += 1
        self.write(f"The {self.name} falls still.")
        line = f"Defeated {self.full}."
        self.state.journal.append(line)
        notify = getattr(self.back, "notify", None)
        if notify:
            notify("defeat", self.species.id)
            notify("defeat", self.creature["id"])
        if features.enabled("loot"):

            queue = getattr(self.back, "queue_find", None)
            if queue is not None:
                base = {"small": 2, "medium": 4, "large": 6}[self.species.size]
                self.back._find_meat = (self.name, base) if self.species.id != "machine" else None
                self.back._find_beast = self.species if self.species.id != "machine" else None
                self.state.claimed.append(f"killed:{self.creature['id']}")
                queue(SIZES[self.species.size]["reward"], f"fight:{self.state.roll_count}:{self.creature['id']}",
                      "You search what is left of it.")
            return resume(self.back)
        source = SIZES[self.species.size]["reward"]
        return reward_scene(self.state, self.write, source, f"fight:{self.state.roll_count}:{self.creature['id']}", self.back)


def resume(scene: Scene) -> Scene:
    """Go back to a scene, letting it hand over anything waiting (more rewards, an ending)."""
    hook = getattr(scene, "resume", None)
    return hook() if hook else scene


def reward_scene(state: RunState, write: Write, source: str, key: str, back: Scene) -> Scene:
    """A card offer for a reward, given once per key."""
    if key in state.claimed:
        return resume(back)
    state.claimed.append(key)
    assert state.character is not None
    c = Character.from_dict(state.character)
    rarity = cards.roll_reward(source, rng.stream(state.event_seed, "reward", key), max(0, c.mod("Luck")))
    return CardOfferScene(state, write, rarity, key, back)


class CardOfferScene(Scene):
    def __init__(self, state: RunState, write: Write, rarity: str, key: str, back: Scene) -> None:
        super().__init__(state, write)
        self.rarity = rarity
        self.key = key
        self.back = back
        self.rerolls = 0
        self.cards = self._roll()

    def _roll(self) -> list[tuple[str, str]]:
        assert self.state.character is not None
        r = rng.stream(self.state.event_seed, "offer", self.key, str(self.rerolls))
        return cards.offer(self.rarity, Character.from_dict(self.state.character), r)

    def header(self) -> str:
        return f"[Reward: {self.rarity}]"

    def describe(self) -> str:
        return "You feel something change in you. Choose what you become:"

    def actions(self) -> list[Action]:
        out = [Action(cards.describe_card(cid, rar), self._take(cid, rar)) for cid, rar in self.cards]
        if self.state.offer_rerolls > 0:
            out.append(Action(f"Reroll these cards ({self.state.offer_rerolls} left this run)", self._reroll))
        out.append(Action("Take nothing", lambda: resume(self.back)))
        return out

    def _take(self, card_id: str, rarity: str):
        def run() -> Scene:
            assert self.state.character is not None
            c = Character.from_dict(self.state.character)
            effects = cards.apply(c, card_id, rarity)
            self.state.character = c.to_dict()
            self.state.offer_rerolls += effects.get("offer_rerolls", 0)
            self.state.hp = min(c.hp_max, self.state.hp + effects.get("heal", 0))
            self.state.attention = min(self.state.attention, c.attention_max)
            self.write(f"You take {cards.BY_ID[card_id].name}.")
            return resume(self.back)

        return run

    def _reroll(self) -> None:
        self.state.offer_rerolls -= 1
        self.rerolls += 1
        self.cards = self._roll()
