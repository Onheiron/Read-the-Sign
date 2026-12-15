"""The world scenes: creating the avatar, then exploring the planet."""

from __future__ import annotations

import math

from . import clock, features, grammar, rng
from .character import Character
from .game import Action, Scene, Write
from .narration import describe, short_name
from .perception import Fact, gather_facts, resolve, roll, sight_radius
from .races import Race, generate_races
from .state import RunState
from .world import DIRS, World

STEEP = {"mountain": 0.45, "peak": 0.65}
TRAVEL_STEPS = 3
REST_TURNS = 4


def start_scene(state: RunState, write: Write) -> Scene:
    world = World(state.build_seed)
    if state.character is None:
        return CreationScene(state, write, world)
    return WorldScene(state, write, world)


class CreationScene(Scene):
    def __init__(self, state: RunState, write: Write, world: World) -> None:
        super().__init__(state, write)
        self.world = world
        self.races = generate_races(rng.derive_seed(state.build_seed, "races"), world.language)
        self.race: Race | None = None

    def describe(self) -> str:
        if self.race is None:
            lines = [
                f"Your ship hangs in orbit above the planet {self.world.name}.",
                "Before landing, you must choose a body to wear down there. Three peoples live below:",
            ]
            lines += [f"- {race.description()}" for race in self.races]
            return "\n".join(lines)
        return f"You will walk among the {self.race.name}. What will they call you?"

    def actions(self) -> list[Action]:
        if self.race is None:
            return [Action(f"Become one of the {race.name}", self._pick_race(race)) for race in self.races]
        r = rng.stream(self.state.event_seed, "avatar-names", self.race.name)
        names = [self.world.language.name(r, 2, 2) for _ in range(3)]
        return [Action(f"{name}", self._pick_name(name)) for name in names]

    def _pick_race(self, race: Race):
        def run() -> None:
            self.race = race

        return run

    def _pick_name(self, name: str):
        def run() -> Scene:
            assert self.race is not None
            character = Character.create(name, self.race)
            self.state.character = character.to_dict()
            self.state.pos = list(self.world.start)
            self.state.attention = character.attention_max
            self.state.journal.append(f"Landed on {self.world.name} as {name}, one of the {self.race.name}.")
            self.write(f"\nYour lander touches down. You step out onto {self.world.name}.")
            return WorldScene(self.state, self.write, self.world)

        return run


class WorldScene(Scene):
    def __init__(self, state: RunState, write: Write, world: World) -> None:
        super().__init__(state, write)
        self.world = world
        if not state.rolls:
            self._new_roll()

    # --- state helpers ----------------------------------------------------
    @property
    def character(self) -> Character:
        assert self.state.character is not None
        return Character.from_dict(self.state.character)

    @property
    def pos(self) -> tuple[int, int]:
        assert self.state.pos is not None
        return (self.state.pos[0], self.state.pos[1])

    def _radius(self) -> int:
        radius = sight_radius(self.world, self.pos, self.character)
        if features.enabled("time"):
            now = clock.moment(self.state.turn)
            radius -= clock.SIGHT_PENALTY[now.period] + clock.SIGHT_PENALTY[self._weather()]
        return max(1, radius)

    def _weather(self) -> str:
        return clock.weather(self.world, self.pos, self.state.event_seed, self.state.turn)

    def _facts(self) -> list[Fact]:
        return gather_facts(self.world, self.pos, self._radius())

    def _new_roll(self) -> None:
        self.state.roll_count += 1
        r = rng.stream(self.state.event_seed, "perceive", str(self.state.roll_count))
        ids = roll(self._facts(), self.character, self._radius(), r)
        self.state.rolls.append({"n": self.state.roll_count, "facts": ids})
        self.state.roll_ptr = len(self.state.rolls) - 1

    def current(self) -> list[Fact]:
        entry = self.state.rolls[self.state.roll_ptr]
        return resolve(self._facts(), entry["facts"])

    # --- scene ------------------------------------------------------------
    def header(self) -> str:
        c = self.character
        when = clock.moment(self.state.turn).label() if features.enabled("time") else f"Turn {self.state.turn}"
        return f"[{when} | {c.name} | Attention {self.state.attention}/{c.attention_max}]"

    def describe(self) -> str:
        entry = self.state.rolls[self.state.roll_ptr]
        r = rng.stream(self.state.event_seed, "narrate", str(entry["n"]))
        if features.enabled("narration2"):
            extra, period = [], "day"
            if features.enabled("time"):
                period = clock.moment(self.state.turn).period
                extra.append(clock.sky_sentence(period, self._weather(), r))
            return grammar.describe(self.current(), self.world, r, extra, period)
        return describe(self.current(), self.world, r)

    def actions(self) -> list[Action]:
        facts = self.current()
        out: list[Action] = []
        here = {f.kind: f for f in facts if f.distance == 0}
        if "landmark_here" in here:
            kind = here["landmark_here"].subject
            label = {"ruin": "Search the ruin", "stone": "Examine the standing stone", "signpost": "Read the signpost"}[kind]
            out.append(Action(label, self._inspect))
        if "river_here" in here:
            out.append(Action("Follow the river downstream", self._follow_river(+1)))
            out.append(Action("Follow the river upstream", self._follow_river(-1)))

        moves = self._move_targets(facts)
        for f in moves:
            if f.kind == "land" and f.subject == self.world.biome_at(*self.pos):
                through = "through" if f.subject in ("forest", "jungle", "taiga", "swamp") else "across"
                label = f"Walk {f.direction} {through} the {short_name(f)}"
            else:
                verb = "Climb" if f.kind == "relief" and f.subject != "hills" else "Head"
                label = f"{verb} {f.direction} toward the {short_name(f)}"
            out.append(Action(label, self._travel(f.pos)))
        if not moves:
            out.append(Action("Wander", self._wander))

        out.append(Action(f"Look around again ({self._cost_word()})", self._reroll))
        if self.state.roll_ptr > 0:
            out.append(Action(f"Recall the previous view ({self._cost_word()})", self._back))
        if features.enabled("time") and clock.moment(self.state.turn).period in ("night", "dusk"):
            out.append(Action("Sleep until dawn", self._sleep))
        else:
            out.append(Action("Rest", self._rest))
        out.append(Action("Check yourself and your journal", self._sheet))
        return out

    def _move_targets(self, facts: list[Fact]) -> list[Fact]:
        """Where the player can head: landmarks and rivers first, then relief, then other land.

        Landmarks and rivers always get their own action; the rest is one per direction.
        """
        here = self.world.biome_at(*self.pos)
        priority = {"landmark": 0, "river": 1, "relief": 2, "land": 3}
        candidates = [
            f
            for f in facts
            if f.direction and f.pos and f.kind in priority
            and not (f.kind == "relief" and f.subject == here)
        ]
        candidates.sort(key=lambda f: (priority[f.kind], f.distance))
        chosen: list[Fact] = []
        used: set[str] = set()
        for f in candidates:
            if f.kind in ("landmark", "river") or f.direction not in used:
                chosen.append(f)
            else:
                continue
            used.add(f.direction)
        return chosen[:7]

    def _cost_word(self) -> str:
        return "1 attention" if self.state.attention > 0 else "no attention left"

    # --- actions ----------------------------------------------------------
    def _spend_attention(self) -> bool:
        if self.state.attention <= 0:
            self.write("You are too tired to take it all in again. Rest first.")
            return False
        self.state.attention -= 1
        return True

    def _reroll(self) -> None:
        if self._spend_attention():
            self.state.rerolls_used += 1
            self.write("You take a slower look around.")
            self._new_roll()

    def _back(self) -> None:
        if self.state.roll_ptr > 0 and self._spend_attention():
            self.state.roll_ptr -= 1
            self.write("You call back what you saw before.")

    def _rest(self) -> None:
        self.state.turn += REST_TURNS
        self.state.attention = self.character.attention_max
        self.write("You rest for a while. Your mind feels clear again.")

    def _sleep(self) -> None:
        self.state.turn += clock.hours_until(self.state.turn, 6)
        self.state.attention = self.character.attention_max
        self.write("You find shelter and sleep until dawn.")
        self.state.rolls = []
        self._new_roll()

    def _sheet(self) -> None:
        c = self.character
        self.write(f"{c.name}, one of the {c.race}.")
        self.write("  " + "  ".join(f"{s} {v}" for s, v in c.stats.items()))
        self.write("Journal:")
        for line in self.state.journal[-8:]:
            self.write(f"  - {line}")

    def _arrive(self, moved: int) -> None:
        self.state.turn += max(moved, 1)
        self.state.rolls = []
        self.state.roll_ptr = 0
        self._new_roll()

    def _step_ok(self, tile: tuple[int, int]) -> bool:
        """Entering steep ground takes an Agility roll."""
        biome = self.world.biome_at(*tile)
        if biome not in STEEP:
            return True
        r = rng.stream(self.state.event_seed, "climb", str(self.state.turn), f"{tile}")
        return r.random() + 0.07 * self.character.mod("Agility") >= STEEP[biome]

    def _walk(self, path: list[tuple[int, int]]) -> None:
        moved = 0
        slipped = False
        for tile in path:
            if not self.world.walkable(*tile):
                break
            if not self._step_ok(tile):
                self.write("The slope is too steep here. You slip back and have to stop.")
                slipped = True
                break
            self.state.pos = list(tile)
            moved += 1
        if moved == 0:
            if not slipped:
                self.write("You cannot find a way forward.")
            self.state.turn += 1
            return
        self.write("You walk on." if moved > 1 else "You take a few careful steps.")
        self._arrive(moved)

    def _travel(self, target: tuple[int, int]):
        def run() -> None:
            path = []
            cur = self.pos
            for _ in range(TRAVEL_STEPS):
                if cur == target:
                    break
                options = [t for t in self.world.neighbours(*cur) if self.world.walkable(*t)]
                if not options:
                    break
                nxt = min(options, key=lambda t: math.dist(t, target))
                if math.dist(nxt, target) >= math.dist(cur, target):
                    break
                path.append(nxt)
                cur = nxt
            self._walk(path)

        return run

    def _follow_river(self, direction: int):
        def run() -> None:
            river = self.world.river_at.get(self.pos)
            if river is None:
                return
            i = river.path.index(self.pos)
            steps = river.path[i + 1 : i + 1 + TRAVEL_STEPS] if direction > 0 else river.path[max(0, i - TRAVEL_STEPS) : i][::-1]
            if not steps:
                self.write("The river goes no further this way.")
                return
            self._walk(steps)

        return run

    def _wander(self) -> None:
        r = rng.stream(self.state.event_seed, "wander", str(self.state.turn))
        dx, dy = r.choice(list(DIRS.values()))
        x, y = self.pos
        self._walk([(x + dx, y + dy)])

    def _inspect(self) -> None:
        lm = self.world.landmarks.get(self.pos)
        if lm is None:
            return
        c = self.character
        r = rng.stream(self.state.event_seed, "inspect", f"{lm.pos}", str(self.state.turn))
        self.state.turn += 1
        lang = self.world.language
        if lm.kind == "signpost":
            text = lang.translate(lm.inscription)
            self.write(f'The arm reads: "{text}".')
            known = any(line.startswith("A signpost points") and line.endswith(f"{self._target_name(lm)}.") for line in self.state.journal)
            if known or r.random() + 0.08 * c.mod("Intellect") >= 0.5:
                d = self.world.direction_to(lm.pos, lm.points_to) if lm.points_to else "nowhere"
                name = self._target_name(lm)
                self.write(f"You puzzle it out: it points {d}, toward a ruin called {name}.")
                self._note(f"A signpost points {d} toward the ruin {name}.")
            else:
                self.write("The letters mean nothing to you yet.")
        elif lm.kind == "stone":
            words = lang.translate(["stone", lm.name.lower(), "remember"])
            self.write(f'Worn marks circle the stone: "{words}".')
            if r.random() + 0.08 * c.mod("Intellect") >= 0.6:
                self.write(f"You recognise a name among them: {lm.name}.")
                self._note(f"A standing stone bears the name {lm.name}.")
            else:
                self.write("Whatever it remembers, it keeps to itself.")
        else:
            if r.random() + 0.05 * c.mod("Perception") + 0.05 * c.mod("Luck") >= 0.55:
                self.write(f"Under the rubble you find a carved lintel. One word repeats on it: {lm.name}.")
                self._note(f"Found the ruin {lm.name}.")
            else:
                self.write("You search the rubble but find only dust and broken stone.")

    def _target_name(self, lm) -> str:
        target = self.world.landmarks.get(lm.points_to) if lm.points_to else None
        return target.name if target else "?"

    def _note(self, line: str) -> None:
        if line not in self.state.journal:
            self.state.journal.append(line)
