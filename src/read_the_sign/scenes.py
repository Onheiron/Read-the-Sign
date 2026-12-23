"""The world scenes: creating the avatar, then exploring the planet."""

from __future__ import annotations

import math

from . import (
    biology,
    changes,
    climate,
    clock,
    cycle,
    ecology,
    eras,
    features,
    finds,
    fluids,
    grammar,
    inquiry,
    items,
    marks,
    mind,
    moods,
    mysteries,
    needs,
    pack,
    people,
    plan,
    quest,
    questplay,
    rng,
    saga,
    spoils,
    strange,
    survival,
    tech,
    timing,
    transport,
    twists,
    works,
)
from . import game as game_mod
from . import signs as readsigns  # M39 (`signs` is a local name in the journey)
from .character import Character
from .codex import Codex, plant_ref
from .fauna import DOING, MACHINE, SIZES, Species, generate_species, spawn
from .flora import generate_flora, growing, is_crystal
from .game import Action, Scene, Write
from .life import CombatScene, reward_scene
from .narration import describe, short_name
from .perception import Fact, gather_facts, resolve, roll, sight_radius, visible_tiles
from .profile import body_signature
from .races import Race, generate_races
from .sim import history as sim_history
from .state import RunState
from .world import DIRS, SETTLEMENTS, TALL_COVER, World


def named(lm) -> str:
    """A place by its kind and name: "the town of X", "the ruin of X", "the standing stone X"."""
    if lm.kind == "stone":
        return f"the standing stone {lm.name}"
    return f"the {lm.kind} of {lm.name}"


NOUN = {"stone": "standing stone"}  # what a landmark is called before you know its name

ARROWS = {"north": "↑", "northeast": "↗", "east": "→", "southeast": "↘", "south": "↓", "southwest": "↙", "west": "←",
          "northwest": "↖"}

STEEP = {"mountain": 0.45, "peak": 0.65}
ROAD_STEPS = 5
FOLK = {"village": "villagers", "town": "townsfolk"}
TRAVELLERS = {
    "caravan": {"vague": "figures on the road", "look": "a caravan of {people} merchants", "short": "caravan",
                "doing": "moving slowly"},
    "pilgrims": {"vague": "figures on the road", "look": "pilgrims of the {people}", "short": "pilgrims",
                 "doing": "walking in single file"},
    "messenger": {"vague": "a lone figure", "look": "a {people} messenger", "short": "messenger",
                  "doing": "hurrying along"},
}
TRAVEL_STEPS = 3
REST_TURNS = 4
# Hours to cross one tile (flag "survival"); roads are quicker.
TILE_HOURS = {"grassland": 1.0, "beach": 1.0, "tundra": 1.2, "desert": 1.3, "forest": 1.5, "taiga": 1.5, "hills": 1.5,
              "jungle": 2.0, "swamp": 2.0, "mountain": 3.0, "peak": 4.0, "savanna": 1.1, "badlands": 1.8, "mangrove": 2.2,
              "glacier": 2.5}
ROAD_HOURS = 0.6
ROUGH = {"jungle", "swamp", "mountain", "peak", "mangrove", "glacier", "badlands"}


def start_scene(state: RunState, write: Write) -> Scene:
    from .system import world_for

    world = world_for(state)
    if state.character is None:
        return CreationScene(state, write, world)
    return WorldScene(state, write, world)


def _apply_unlocks(state: RunState, write: Write, world: World) -> None:
    """What the ship's workshop gave this landing (bought with credits between runs)."""
    if not state.unlocks or state.character is None:
        return
    if "medbay" in state.unlocks:
        state.character["hp_bonus"] = state.character.get("hp_bonus", 0) + 2
        if state.hp >= 0:
            state.hp = Character.from_dict(state.character).hp_max
    if "rations" in state.unlocks:
        state.inventory += [items.make("rations", "uncommon"), items.make("rations", "common")]
    if "scanner" in state.unlocks:
        towns = sorted((lm for lm in world.landmarks.values() if lm.kind in ("village", "town")),
                       key=lambda lm: math.dist(lm.pos, world.start))
        if towns:
            t = towns[0]
            state.knowledge.append(f"gossip:{t.pos[0]},{t.pos[1]}")
            write(f"The ship's scanner marks the nearest town for you: {t.name}.")


def land(state: RunState, write: Write, world: World) -> Scene:
    """Touch down: the world scene, the story's opening line, the first goals."""
    if world.planet is not None and state.turn == 0:
        write(f"\nThe ship's scanners sweep {world.name}:")
        for line in world.planet.summary():
            write(f"  {line}")
    if state.turn == 0:
        for line in plan.chart(state, world):  # M36: the land as the scan charted it
            write(line)
    scene = WorldScene(state, write, world)
    if scene.cycle and state.turn == 0:
        write("\n== MOVE ==")
        write(f"The lander drops out of orbit toward {world.name}.")
    else:
        write(f"\nYour lander touches down. You step out onto {world.name}.")
    if (scene.loot or scene.survive) and not state.inventory:
        state.inventory.append(items.make("rations", "uncommon"))
        write("You carry a ration pack from the ship. It will not last long.")
    if state.turn == 0 and mysteries.dead(world) and not state.food_hours:  # M19: nothing to eat down there
        from .mysteries import FOOD_HOURS

        state.food_hours = FOOD_HOURS
        state.inventory.append(items.make("rations", "rare"))
        state.inventory += mysteries.kit_items()  # nothing down there to work with, either
        write("Nothing down there can be eaten. The cradle grew this body to live on very little, and the ship packed "
              "what rations it could spare, with foil and a charge-pack to work with: make them last.")
    if state.turn == 0 and "unlocks-applied" not in state.claimed:
        state.claimed.append("unlocks-applied")
        _apply_unlocks(state, write, world)
    if scene.saga or scene.play:
        for line in (scene.saga or scene.play).intro():
            write(line)
            if line.startswith("New goal:"):
                state.journal.append("Goal: " + line[len("New goal: "):].rstrip("."))
        if scene.saga:
            for line in sim_history.vouch(scene):  # M46: a friend of an earlier landing speaks for you
                write(line)
                state.journal.append(line)
        told = scene.tell_steps()  # the lander's scanner: what lies which way, never where
        if told:
            note = ["The lander's scanner picks up more:"] + [f"  {t}" for t in told]
            if game_mod.UI["hud"]:
                state.quest_notes += note
            else:
                for line in note:
                    write(line)
    elif scene.story:
        write(scene.story.intro)
    scene.notify("landed", "")
    if scene.cycle and features.enabled("landing") and "landed" not in state.claimed:
        state.claimed.append("landed")
        return cycle.EncounterScene(state, write, scene, cycle.landing(scene))
    return scene


class CreationScene(Scene):
    def __init__(self, state: RunState, write: Write, world: World, on_created=None, forbidden: set[str] | None = None) -> None:
        super().__init__(state, write)
        self.world = world
        self.on_created = on_created
        self.forbidden = forbidden or set()  # bodies lost for good: never grown again
        if world.cultures:
            self.races = [c.race for c in world.cultures]
        else:
            self.races = generate_races(rng.derive_seed(state.build_seed, "races"), world.language)
        self.race: Race | None = None
        self.picks: dict[str, object] = {}  # choice label -> the race or the body it stands for (the HUD's card)

    def header(self) -> str:
        site = self.world.site
        return (f"== CRADLE ==\n[Above {site.name}, on {site.body.name}]" if site is not None
                else f"== CRADLE ==\n[In orbit above {self.world.name}]")

    def _people(self, race: Race) -> str:
        """The race's name marked as the people it is (so it reads in their colour), or plain if no people of this world."""
        for c in self.world.cultures:
            if c.race is race:
                return str(marks.tag("people", str(c.index), race.name))
        return race.name

    def _culture(self, race: Race):
        return next((c for c in self.world.cultures if c.race is race), None)

    def hud_top(self) -> tuple[list, list]:
        site = self.world.site
        where = [("Above ", "d"), (str(site.name), "Mq"), (", on the planet ", "d"),
                 (str(site.body.name), "b")] if site is not None else [("Above ", "d"), (str(self.world.name), "b")]
        step = [("Choose a people to be born among", "d")] if self.race is None else \
            [("Among the ", "d"), (self._people(self.race), ""), ("  ·  choose one of the three bodies the cradle grows", "d")]
        return where, step

    def hud_draw(self, f, x: int, y: int, w: int, h: int, chosen: str) -> None:
        from .hud_panels import stat_rows
        from .hud_ship import card, heading, para

        pick = self.picks.get(chosen)
        lw = max(26, min(40, w // 3))
        rw = w - lw - 3
        left: list = []
        right: list = []
        if self.race is None:
            n = len(self.races)
            left.append(heading("Peoples below", lw))
            for race in self.races:
                on = race is pick
                left.append([("▸ " if on else "  ", "t"), (self._people(race), "t" if on else "")])
            left.append([])
            left += para("Nobody lives down there. The cradle offers bodies of its own making, shaped for this world." if self._dead() else
                         ("One people lives" if n == 1 else f"{n} peoples live") + " down there. You will be born as one of them: "
                         "their body, their tongue, their place among the others.", lw, "d")
            if isinstance(pick, Race):
                c = self._culture(pick)
                right.append(heading(pick.name, rw))
                right += para(f"The {self._people(pick)} are {pick.body}.", rw)
                right.append([])
                right += para("They are " + (", ".join(pick.traits[:-1]) + " and " if len(pick.traits) > 1 else "")
                              + pick.traits[-1] + ".", rw, "g")
                right += para(marks.cap(pick.weakness) + ".", rw, "a")
                if pick.modifiers:
                    right.append([])
                    right.append(heading("A body of theirs leans to", rw))
                    up = [s for s, v in sorted(pick.modifiers.items(), key=lambda kv: -kv[1]) if v > 0]
                    down = [s for s, v in pick.modifiers.items() if v < 0]
                    right.append([("more  ", "d"), (", ".join(up), "g")])
                    right.append([("less  ", "d"), (", ".join(down), "a")])
                if c is not None and (c.homes or c.craft):
                    right.append([])
                    right.append(heading("Their ways", rw))
                    if c.homes:
                        right += para(f"They live in {c.homes}.", rw, "d")
                    if c.dress:
                        right += para(f"They wear {c.dress}.", rw, "d")
                    if c.craft:
                        right += para(f"Their craft: {c.craft}.", rw, "d")
                    if getattr(c, "pid", -1) >= 0:  # M18
                        right += para(f"They live in {tech.age(c)}. {tech.works(c)}", rw, "d")
        else:
            left.append(heading("Bodies", lw))
            for label, body in self.picks.items():
                on = body is pick
                left.append([("▸ " if on else "  ", "t"), (label.split(":")[0], "t" if on else "")])
            left.append([])
            left += para("Every body has the same sum of gifts, shaped otherwise. "
                         "Hunger and tiredness will take from it down there; titles add to it.", lw, "d")
            if isinstance(pick, Character):
                right.append(heading(f"{pick.name}, one of the {self.race.name}", rw))
                right += para(marks.cap(pick.looks()) + ".", rw)
                right.append([])
                right += stat_rows(pick.stats, rw)
        card(f, x, y, lw, h, left)
        card(f, x + lw + 3, y, rw, h, right)

    def _dead(self) -> bool:
        return mysteries.dead(self.world)

    def describe(self) -> str:
        if self.race is None:
            site = self.world.site
            n = len(self.races)
            count = "One people lives" if n == 1 else f"{['Two', 'Three', 'Four'][min(n, 4) - 2]} peoples live"
            if self._dead():  # M19: nobody to be born among
                count = "Nobody lives down there; the cradle offers bodies of its own making, shaped for this world. They come"
            lines = [
                f"Your ship hangs in orbit above {self.world.name}, on the planet {site.body.name}." if site is not None else
                f"Your ship hangs in orbit above the planet {self.world.name}.",
                f"Before landing, you must choose a body to wear down there. {count} {'in these kinds' if self._dead() else 'below'}:",
            ]
            lines += [f"- {race.description()}" for race in self.races]
            return "\n".join(lines)
        if self._dead():
            return (f"You will wear a body of the {self.race.name} kind. The cradle grows three; every one is different, "
                    "and none is stronger than another, only shaped otherwise. Which will you wear?")
        return (f"You will walk among the {self.race.name}. The cradle grows three bodies; every one is different, "
                "and none is stronger than another, only shaped otherwise. Which will you wear?")

    def actions(self) -> list[Action]:
        if self.race is None:
            self.picks = {(f"Take a body of the {race.name} kind" if self._dead() else f"Become one of the {race.name}"): race for race in self.races}
            return [Action(label, self._pick_race(race)) for label, race in self.picks.items()]
        r = rng.stream(self.state.event_seed, "avatar-names", self.race.name)
        names = [self.world.language.name(r, 2, 2) for _ in range(3)]
        out = []
        self.picks = {}
        for name in names:
            body = Character.create(name, self.race, rng.stream(self.state.event_seed, "avatar-body", self.race.name, name))
            tries = 0
            while body_signature(body.stats) in self.forbidden and tries < 50:
                tries += 1
                body = Character.create(name, self.race, rng.stream(self.state.event_seed, "avatar-body", self.race.name, name, str(tries)))
            label = f"{name}: {body.looks()}"
            self.picks[label] = body
            out.append(Action(label, self._pick_name(name, body)))
        return out

    def _pick_race(self, race: Race):
        def run() -> None:
            self.race = race

        return run

    def _pick_name(self, name: str, character: Character):
        def run() -> Scene:
            assert self.race is not None
            self.state.character = character.to_dict()
            self.state.pos = list(self.world.start)
            self.state.attention = character.attention_max
            self.state.journal.append(f"Landed on {self.world.name} as {name}, one of the {self.race.name}.")
            if self.on_created:
                self.on_created(character)
            return land(self.state, self.write, self.world)

        return run


def _span(hours: float) -> str:
    """A stretch of time as the log tells it: "1h 30m", "45m", "3h"."""
    m = max(1, round(hours * 60))
    h, m = divmod(m, 60)
    text = f"{h}h {m:02d}m" if h and m else f"{h}h" if h else f"{m}m"
    return marks.tag("time", text, text)


STOPS = {"Lost": "you lose your way", "Sick": "you fall sick", "Exhausted": "you are too tired to go on",
         "Starving": "you have nothing left to eat", "Woken": "something wakes you", "Sap on your hands": "sap burns your hands",
         "Something off the path": "something off the path catches your eye", "Camp": "you come to a camp",
         "Food": "you stop for food"}


def _stops(title: str) -> str:
    """Why a trip stops, in words that agree: "robbers stop you", "the Lebud stops you", "you lose your way"."""
    if title in STOPS:
        return STOPS[title]
    read = marks.plain(title)  # how it reads decides the grammar; the title keeps its marks
    words = read.split()
    plural = words[-1].endswith("s") and not words[-1].endswith("ss") and words[0].lower() not in ("a", "an")
    name = title if read[:1].isupper() and words[0] not in ("A", "An", "The") and len(words) == 1 and not plural else marks.uncap(title)
    return f"{name} {'stop' if plural else 'stops'} you"


class WorldScene(Scene):
    def __init__(self, state: RunState, write: Write, world: World) -> None:
        super().__init__(state, write)
        self.world = world
        clock.use_planet(world.planet, clock.year_offset(state.event_seed))
        if state.folk_names:  # M45: who holds each place now, the living world having gone on between landings
            from .sim import play as sim_play

            sim_play.rename_folk(world, state.folk_names)
        self.life = features.enabled("life")
        self.species: dict[str, Species] = {s.id: s for s in generate_species(world)} if self.life else {}
        self.species[MACHINE.id] = MACHINE
        self.loot = features.enabled("loot")
        self.survive = features.enabled("survival")
        self.flora = generate_flora(world) if (self.loot or self.survive) else []
        self.codex = Codex(state, world, self.flora) if world.planet is not None and self.flora else None
        if self.codex is not None and features.enabled("time"):
            self.codex.temp_at = self.temp_at
        self._slept = 0  # hours of the last action spent asleep
        self.cycle = features.enabled("cycle") and self.life and self.survive
        self.herds = cycle.place_fauna(world, list(self.species.values())) if self.cycle else []
        self.eco = ecology.of(world, list(self.species.values()), self.flora) if self.cycle else None
        self._walked = set(state.map_walked)
        self._seen = set(state.map_seen)
        if self.cycle and not self._seen and state.pos is not None and state.character is not None:
            self.learn_tiles(visible_tiles(world, self.pos, self._radius()))
        self.events = cycle.Events(self)
        self.saga = (
            saga.SagaPlay(world, generate_species(world), state)
            if features.enabled("story") and features.enabled("saga") and self.cycle
            else None
        )
        self.play = (
            questplay.Play(world, generate_species(world), state)
            if features.enabled("story") and features.enabled("questgen") and self.saga is None
            else None
        )
        self.story = (
            quest.generate(world, generate_species(world), state.event_seed, state.planet_history)
            if features.enabled("story") and self.play is None and self.saga is None
            else None
        )
        if state.hp < 0 and state.character is not None:
            state.hp = self.character.hp_max
        if not state.rolls:
            self._new_roll()

    # --- state helpers ----------------------------------------------------
    @property
    def character(self) -> Character:
        return survival.current(self.state)

    @property
    def pos(self) -> tuple[int, int]:
        assert self.state.pos is not None
        return (self.state.pos[0], self.state.pos[1])

    def _radius(self) -> int:
        radius = sight_radius(self.world, self.pos, self.character)
        if features.enabled("time"):
            now = clock.moment(self.state.turn)
            period = now.period
            if period == "night" and self.world.planet and self.world.planet.second_light(self.state.turn):
                period = "dusk"  # a lesser sun is still up
            radius -= clock.SIGHT_PENALTY[period] + clock.SIGHT_PENALTY[self._weather()]
            if now.period in ("night", "dusk"):
                radius += items.bonus(self.state.inventory, "lantern")
            else:
                radius += items.bonus(self.state.inventory, "spyglass")
        return max(1, radius)

    def _weather(self) -> str:
        return clock.weather(self.world, self.pos, self.state.event_seed, self.state.turn)

    def temp_at(self, tile: tuple[int, int]) -> float:
        """How warm it is at a tile now (climate.py)."""
        weather = clock.weather(self.world, tile, self.state.event_seed, self.state.turn)
        return climate.temperature(self.world, tile, self.state.turn, weather, self.state.event_seed)

    def _facts(self) -> list[Fact]:
        facts = gather_facts(self.world, self.pos, self._radius())
        if self.state.travellers:
            seen = visible_tiles(self.world, self.pos, self._radius())
            for t in self.state.travellers:
                tile = (t["pos"][0], t["pos"][1])
                if tile not in seen or tile == self.pos:
                    continue
                data = {**TRAVELLERS[t["kind"]], "tid": t["id"]}
                data["look"] = data["look"].format(people=self.world.cultures[t["culture"]].name)
                facts.append(Fact(f"traveller:{t['id']}", "traveller", t["kind"], self.world.direction_to(self.pos, tile),
                                  math.dist(self.pos, tile), 0.65, tile, data=data))
        if self.life and self.state.creatures:
            seen = visible_tiles(self.world, self.pos, self._radius())
            for k in self.state.creatures:
                tile = (k["pos"][0], k["pos"][1])
                sp = self.species.get(k["species"])
                if sp is None or tile not in seen or tile == self.pos:
                    continue
                r = rng.stream(self.state.event_seed, "doing", k["id"], str(self.state.roll_count))
                if self.cycle and self.codex is not None:
                    self.know_species(sp)
                data = {
                    "vague": sp.vague(), "look": sp.look(), "short": sp.short(), "name": self._creature_name(sp),
                    "doing": r.choice(DOING[sp.temperament]), "known": sp.id in self.state.known_species,
                    "creature": k["id"], "named": self.cycle and self.codex is not None,
                }
                facts.append(
                    Fact(f"creature:{k['id']}", "creature", sp.id, self.world.direction_to(self.pos, tile),
                         math.dist(self.pos, tile), SIZES[sp.size]["salience"], tile, data=data)
                )
        return facts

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
        return ("== CHOOSE ==\n" if self.cycle and not self.state.over else "") + self.status()

    def status(self) -> str:
        c = self.character
        when = clock.moment(self.state.turn).label() if features.enabled("time") else f"Turn {self.state.turn}"
        if features.enabled("time") and self.world.civ:
            when += f", {clock.season(self.state.turn, self.state.event_seed)}, {climate.feel(self.temp_at(self.pos))}"
        health = f" | Health {self.state.hp}/{c.hp_max}" if self.life else ""
        body = f" | {survival.words(self.state)}" if self.survive else ""
        left = f" | {survival.days_left(self.state)} days left" if self.cycle else ""
        return f"[{when} | {c.name}{health} | Attention {self.state.attention}/{c.attention_max}{body}{left}]"

    def _fade(self) -> str:
        """Carlo: a body lasts so many days on a planet; then it fades, and is lost for good."""
        st = self.state
        if not self.cycle or st.over or survival.days_left(st) > 0:
            return ""
        st.over, st.ending = True, "faded"
        st.journal.append("Faded away: the body's days on the planet ran out.")
        return ("== THE END ==\nYour hands grow thin as mist. The link to the ship frays, then breaks: this body has "
                "spent its days here. Its last steps fade from the land, and nobody grows it again.")

    def describe(self) -> str:
        self.state.below = {}  # back on the land (depths.py)
        gone = self._fade()
        if gone:
            return gone
        if self.cycle and self.state.over:  # M41: no view of the land under a body that fell
            return ""
        view = self.view()
        if self.cycle:  # M42: the world goes on round you, even where the land has not changed
            from .sim import play as sim_play

            alive = sim_play.view(self)
            if alive and view.startswith("Around you, nothing has changed."):  # the land, not its people
                view = "The land around you is as it was." + view[len("Around you, nothing has changed."):]
            if alive:
                view = (view + "\n\n" + alive) if view else alive
        if self.cycle and self.saga is not None and not self.state.over:
            found = self.saga.check_pack(self) + changes.grows(self.saga, self.state)  # the trouble does not wait
            for line in found:
                if line.startswith("Word on the road"):
                    self._note(line)
            if game_mod.UI["hud"]:  # Carlo: the quest lives in the journal; the view says only what you see
                for line in found:
                    if line not in self.state.quest_notes:
                        self.state.quest_notes.append(line)
            else:
                if found:
                    view = "\n".join(found) + "\n" + view
                view += "\n" + "\n".join(self.saga.aim(self))
        if self.cycle and mind.on() and self.state.unsure and not self.state.over:
            view += "\n" + marks.block("alert", mind.where(self, self.place_label(self.pos)))
        return view

    def view(self) -> str:
        entry = self.state.rolls[self.state.roll_ptr]
        r = rng.stream(self.state.event_seed, "narrate", str(entry["n"]))
        if features.enabled("narration2"):
            extra, period = [], "day"
            if features.enabled("time"):
                period = clock.moment(self.state.turn).period
                planet = self.world.planet
                if planet:
                    extra += self._alien_sky(planet, period, r)
                    if period == "night" and planet.second_light(self.state.turn, clock._offset):
                        period = "dusk"
                else:
                    extra.append(clock.sky_sentence(period, self._weather(), r))
                    if self.world.civ and period == "day" and r.random() < 0.5:
                        extra.append(r.choice(clock.SEASON_LINES[clock.season(self.state.turn, self.state.event_seed)]))
            if self.codex is not None:
                if self.state.shown_roll == entry["n"]:
                    # the same view as before: say so, and only what changed in the sky
                    return " ".join(["Around you, nothing has changed."] + extra)
                self.state.shown_roll = entry["n"]
                mood = moods.line(self, rng.stream(self.state.event_seed, "mood", str(entry["n"])), period)
                age = eras.horizon(self, rng.stream(self.state.event_seed, "era", str(entry["n"])), period)  # M20
                sky = fluids.sky_line(self.world) if "sky:thick" not in self.state.claimed else ""  # M29: a thick air, told once
                if sky:
                    self.state.claimed.append("sky:thick")
                mood = " ".join(x for x in (sky, age, mood, twists.line(self)) if x)  # M23: the front, the target
                return grammar.describe(self.current(), self.world, r, extra, period, self.codex, self.pos, self._place_here, mood)
            return grammar.describe(self.current(), self.world, r, extra, period)
        return describe(self.current(), self.world, r)

    def _alien_sky(self, planet, period: str, r) -> list[str]:
        """The sky, the season and the air: told when they change, not at every step. The plants answer to the light
        and the warmth (climate.py), and that too is told when it changes."""
        weather = self._weather()
        season = clock.season(self.state.turn, self.state.event_seed)
        lit = period == "night" and planet.second_light(self.state.turn, clock._offset) is not None
        suns = ",".join(st.name for st in planet.suns_up(self.state.turn, clock._offset))
        plants = self._plants_line()
        key = marks.plain(f"{period}|{weather}|{suns}|{lit}|{plants}|{season}")  # data: what was seen, without marks
        out = []
        changes = planet.changes(self.state.turn, clock._offset)
        if key != self.state.sky_seen or changes:
            old = self.state.sky_seen.split("|") if self.state.sky_seen else []
            old_season, old_plants = (old[-1], old[-2]) if len(old) >= 6 else ("", "")
            out.append(planet.sky_sentence(period, weather, self.state.turn, r, clock._offset))
            if season != old_season:
                out.append(f"It is {season}.")
            if plants and marks.plain(plants) != old_plants:
                out.append(plants)
            self.state.sky_seen = key
        if self.codex is not None and not self.codex.known("air"):
            self.codex.add("air", "The air of " + self.world.name, f"It smells of {planet.smell}; there is {planet.sound}.")
            out.append(f"The air smells of {planet.smell}, and all around there is {planet.sound}.")
            if planet.gravity > 1.25:
                out.append("Your limbs feel heavy; every step costs more than it should.")
            elif planet.gravity < 0.75:
                out.append("Each step lifts you a little too far, as if the ground does not want you.")
        return out

    def _plants_line(self) -> str:
        """How the plants here answer to the light and the warmth right now."""
        if self.codex is None:
            return ""
        main, _ = self.codex.cover(self.pos)
        if main is None:
            return ""
        lit = climate.light(self.state.turn, self._weather())
        tell = climate.crystals if is_crystal(main) else climate.plants
        return tell(self.codex.ref(main), lit, self.temp_at(self.pos))

    def _place_here(self, lm, r) -> str:
        """Standing at a landmark: in full the first time, briefly after that."""
        key = f"place:{lm.pos[0]},{lm.pos[1]}"
        if self.codex is not None and self.codex.known(key):
            if lm.kind in SETTLEMENTS:
                main = self.world.cultures[lm.peoples[0]] if lm.peoples else None
                homes = f", among {main.homes}" if main else ""
                return r.choice([f"You are in {lm.name}{homes}.", f"You are back in the {'streets' if lm.kind == 'town' else 'lanes'} of {lm.name}."])
            what = f"the ruin of {lm.name}" if lm.kind == "ruin" else f"the {marks.tag('place', key.split(':', 1)[1], NOUN.get(lm.kind, lm.kind))}"
            return f"You are at {what}."
        if lm.kind in SETTLEMENTS and lm.peoples:
            text = grammar.settlement_here(lm, self.world, r)
        else:
            from .narration import landmark_here

            text = landmark_here(lm.kind, lm.pos)
        if self.codex is not None:
            title = lm.name if lm.kind in SETTLEMENTS or lm.kind == "ruin" else f"A {lm.kind}"
            self.codex.add(key, title, text if not lm.story else f"{text} {lm.story}")
        return text

    def actions(self) -> list[Action]:
        return [Action(a.label, self._then_resume(a.run)) for a in self._actions()]

    def _hours(self, path: list[tuple[int, int]], road: bool = False) -> int:
        if self.cycle and not road:
            return cycle.hours(self.world, path, self.walk_factor, self.pos)
        if not self.survive:
            return max(1, len(path))
        total = sum(ROAD_HOURS if (road or t in self.world.roads) else TILE_HOURS.get(self.world.biome_at(*t), 1.0) for t in path)
        return max(1, math.ceil(total))

    def _plan(self, target: tuple[int, int]) -> list[tuple[int, int]]:
        if self.cycle:
            path = cycle.route(self.world, self.pos, target, self.tile_factor)
            if not path and (water := fluids.water_cost(self, target)) is not None:  # M29: over the liquid, in a hull or by ferry
                path = cycle.route(self.world, self.pos, target, self.tile_factor, water=water)
            return path
        path: list[tuple[int, int]] = []
        cur = self.pos
        for _ in range(2 if self.survive else TRAVEL_STEPS):  # short, direct moves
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
        return path

    def _h(self, hours: int) -> str:
        return f" ({marks.tag('time', f'{hours}h', f'{hours}h')})" if self.survive else ""

    def _time_label(self, path) -> str:
        """What CHOOSE says a way takes: what you believe (mind.py), or the true time without the mental map."""
        if self.cycle and mind.on():
            return mind.label(self, path)
        return self._h(self._hours(path))

    def _then_resume(self, run):
        def wrapped() -> Scene | None:
            before, self._slept, self._predrained = self.state.turn, 0, 0
            result = run()
            if self.survive and not self.state.over:
                result = self._body(max(0, self.state.turn - before - self._predrained)) or result
            if result is None and (self.state.pending_rewards or self.state.pending_finds or self.state.ending == "pending"):
                return self.resume()
            return result

        return wrapped

    def resume(self) -> Scene:
        """Back in the world: hand over waiting finds and rewards, or the ending."""
        if self.saga is not None and self.cycle and not self.state.pending_finds:
            self._saga_check()  # M23: time runs out wherever it is spent
        if self.play is not None and not self.state.pending_finds:
            for line in self.play.check_pack():
                self.write(line)
                self._note(line)
        if self.state.pending_finds and self.state.ending != "pending":
            source, key, rarity, intro, *rest = self.state.pending_finds.pop(0)
            return finds.FindScene(self.state, self.write, self, source, key, rarity, intro, rest[0] if rest else None)
        if self.state.pending_rewards:
            source, key = self.state.pending_rewards.pop(0)
            return reward_scene(self.state, self.write, source, key, self)
        if self.state.ending == "pending":
            return EndingScene(self.state, self.write, self.world, self)
        return self

    def _body(self, hours: int) -> Scene | None:
        """Hours went by: hunger and tiredness catch up with you."""
        slept = min(self._slept, hours)
        lines = survival.drain(self.state, slept, sleeping=True) + survival.drain(self.state, hours - slept)
        for line in dict.fromkeys(lines):
            self.write(line)
        self.state.hp = min(self.state.hp, self.character.hp_max)
        if self.state.hp <= 0:
            self.state.hp, self.state.over = 0, True
            self.write("Your legs give way. You lie down and do not get up again.")
            self.state.journal.append("Starved to death.")
        return None

    def notify(self, trigger: str, target: str) -> None:
        """A game event: complete the quest steps it matches."""
        if self.story is None:
            return
        for step in quest.on_event(self.story, self.state, trigger, target):
            if step.id == "spire":
                self.state.ending = "pending"
                continue
            self.write(step.done_text)
            self._note(("Done: " if step.main else "Side quest done: ") + step.objective)
        opened = [s for s in quest.open_steps(self.story, self.state) if f"Goal: {s.objective}" not in self.state.journal]
        for s in opened:
            self.state.journal.append(f"Goal: {s.objective}")
            self.write(f"New goal: {s.objective}")

    def _pull_target(self) -> tuple[int, int] | None:
        """Once the key is whole enough, its fragments pull toward the next place of the main story."""
        if not self.story:
            return None
        open_ids = {s.id: s for s in quest.open_steps(self.story, self.state)}
        for sid in ("decipher", "spire"):
            step = open_ids.get(sid)
            if step and step.target:
                x, y = map(int, step.target.split(","))
                return (x, y)
        return None

    def objectives(self) -> list[str]:
        if self.saga is not None:
            return self.saga.goals(self.pos)
        if self.play is not None:
            return self.play.goals(self.pos)
        if self.story is None:
            return []
        return [("" if s.main else "(side) ") + s.objective for s in quest.open_steps(self.story, self.state)]

    def _actions(self) -> list[Action]:
        if self.cycle:
            return self._cycle_actions()
        facts = self.current()
        out: list[Action] = []
        if self.play is not None and not self.state.over:
            for hid in self.play.here(self.pos):
                h = self.play.q.hows[hid]
                odds = questplay.Play.odds(self.character.stats.get(h.stat, 5), h.dc)
                out.append(Action(f"{h.text} [{h.stat}, {odds}]{self._h(self.quest_hours)}", self._quest_try(hid)))
        here = {f.kind: f for f in facts if f.distance == 0}
        if "landmark_here" in here:
            kind = here["landmark_here"].subject
            if kind in SETTLEMENTS:
                if not self.loot or self._talk_key() not in self.state.claimed:
                    out.append(Action(f"Talk to the {FOLK[kind]}{self._h(self.act_hours)}", self._talk))
                lm_here = self.world.landmarks.get(self.pos)
                if lm_here is not None and lm_here.peoples and self._streets_key() not in self.state.claimed:
                    out.append(Action(f"Walk the streets{self._h(self.act_hours)}", self._streets))
                if not self.loot and self.world.chronicle and self._next_history() is not None:
                    out.append(Action("Ask about the old days", self._history))
                night = features.enabled("time") and clock.moment(self.state.turn).period in ("night", "dusk")
                if not self.survive or night or self.state.energy <= 4:
                    inn = clock.hours_until(self.state.turn, 8) if features.enabled("time") else REST_TURNS
                    out.append(Action(f"Sleep at the inn{self._h(inn)}", self._inn))
            else:
                label = {"ruin": "Search the ruin", "stone": "Examine the standing stone", "signpost": "Read the signpost"}[kind]
                out.append(Action(label + self._h(self.act_hours), self._inspect))
        for f in facts:
            if f.kind != "creature":
                continue
            name = f.data["short"] if (f.detailed or f.data["known"]) else f.data["vague"].replace("something ", "") + " thing"
            if f.data["vague"] == "an animal" and not (f.detailed or f.data["known"]):
                name = "animal"
            if f.distance <= 1.5:
                out.append(Action(f"Attack the {name}", self._attack(f.data["creature"])))
            else:
                where = "" if self.survive else f" to the {marks.direction(f.direction)}"
                out.append(Action(f"Approach the {name}{where}{self._h(self._hours(self._plan(f.pos)))}",
                                  self._approach(f.data["creature"])))
            if not f.data["known"]:
                out.append(Action(f"Observe the {name}{self._h(self.act_hours)}", self._observe(f.data["creature"])))
        if "river_here" in here:
            for label, direction in (("downstream", +1), ("upstream", -1)):
                steps = self._river_steps(direction)
                if steps:
                    out.append(Action(f"Follow the river {label}{self._h(self._hours(steps))}", self._follow_river(direction)))
        if "road_here" in here:
            for d, nxt in self._road_ways():
                out.append(Action(f"Follow the road {d}{self._h(self._hours([nxt] * ROAD_STEPS, road=True))}", self._follow_road(nxt)))
        for f in facts:
            if f.kind == "traveller" and f.distance <= 6:
                where = "" if self.survive else f" to the {marks.direction(f.direction)}"
                out.append(Action(f"Meet the {f.data['short']}{where}{self._h(self.act_hours)}", self._meet(f.data["tid"])))

        moves = self._move_targets(facts)
        if self.survive:
            labels = [self._move_label(f) for f in moves]
            for f, label in zip(moves, labels):
                if labels.count(label) > 1:
                    label += f", {f.direction}"  # only when two moves would read the same
                out.append(Action(label + self._h(self._hours(self._plan(f.pos))), self._travel(f.pos, self._dest(f))))
        for f in moves if not self.survive else []:
            if f.kind == "land" and f.subject == self.world.biome_at(*self.pos):
                through = "through" if f.subject in cycle.WOODS else "across"
                label = f"Walk {f.direction} {through} the {self._place_name(f)}"
            else:
                verb = "Climb" if f.kind == "relief" and f.subject != "hills" else "Head"
                label = f"{verb} {f.direction} toward the {self._place_name(f)}"
            out.append(Action(label + self._h(self._hours(self._plan(f.pos))), self._travel(f.pos)))
        if self.cycle:
            out.extend(self._far_moves(moves))
        if not moves:
            out.append(Action("Wander", self._wander))
        pull = self._pull_target()
        if pull:
            d = self.world.bearing(self.pos, pull)
            if d:
                label = "Follow the fragments' pull" if self.survive else f"Follow the fragments' pull, {d}"
                out.append(Action(f"{label}{self._h(self._hours(self._plan(pull)))}", self._travel(pull)))

        if self.survive:
            out.append(Action(f"Search around here more closely ({self.act_hours}h, {self._cost_word()})", self._reroll))
        else:
            out.append(Action(f"Look around again ({self._cost_word()})", self._reroll))
        if self.state.roll_ptr > 0:
            out.append(Action(f"Recall the previous view ({self._cost_word()})", self._back))
        night = features.enabled("time") and clock.moment(self.state.turn).period in ("night", "dusk")
        if night and not (self.survive and self.state.energy >= 8):
            out.append(Action(f"Sleep until dawn{self._h(clock.hours_until(self.state.turn, 6))}", self._sleep))
        elif self.survive and self.state.energy <= 4:
            out.append(Action(f"Lie down and sleep{self._h(6)}", self._nap))
        elif not self.survive:
            out.append(Action("Rest", self._rest))
        if self.loot or self.survive:
            out.append(Action("Open your pack", lambda: pack.PackScene(self.state, self.write, self, self.flora, self.codex)))
        if self.codex is not None:
            out.append(Action("Read your encyclopedia", self._encyclopedia))
        out.append(Action("Check yourself and your journal", self._sheet))
        if features.enabled("ship"):
            out.append(Action("Call the ship to beam you up", lambda: BeamScene(self)))
        return out

    def know_species(self, sp) -> None:
        """Seeing an animal is enough to know its name; its look and ways go into the encyclopedia."""
        if sp.id in self.state.known_species or sp.id == "machine":
            return
        self.state.known_species.append(sp.id)
        when = sp.active if sp.active != "any" else "day and night"
        from .genesis import kin_of, of_world

        kin = kin_of(of_world(self.world), sp.kin)
        why = f" Of {kin.name}: {kin.why}" if kin is not None else ""  # how its world made it so (genesis.py)
        life = biology.animal_line(self.world, sp, self.eco)  # M30: its senses, blood and breath, where it stands
        self.codex.add(f"animal:{sp.id}", marks.plain(self._creature_name(sp)).capitalize(),
                       f"{sp.look().capitalize()}; {sp.temperament}; active by {when}.{why} {life}")

    def _creature_name(self, sp) -> str:
        """An animal as the text names it, marked as that animal: the one place its name is written in prose."""
        if self.codex is not None and sp.id != "machine":
            return marks.tag("animal", sp.id, self.codex.word(f"animal:{sp.id}"))
        return marks.tag("animal", sp.id, sp.name)

    def _move_label(self, f: Fact) -> str:
        """A short, direct move: where you go, not which way."""
        name = self._place_name(f)
        here = self.world.biome_at(*self.pos)
        if f.kind == "landmark":
            lm = self.world.landmarks.get(f.pos)
            if lm is not None and lm.kind in SETTLEMENTS:
                known = f"place:{lm.pos[0]},{lm.pos[1]}" in self.state.codex
                return f"Walk to {lm.name}" if known else f"Walk to the {name}"
            return f"Go to the {name}"
        if f.kind == "relief":
            return f"Reach the {name}" if f.subject == "hills" else f"Climb the {name}"
        if f.kind == "river":
            return f"Go to the {f.subject}" if f.subject else f"Go to the {name}"
        if f.kind == "road":
            return f"Go to the {name}"
        if f.subject == here and (self.codex is None or self.codex.land_name(f.pos) == self.codex.land_name(self.pos)):
            return f"Go deeper into the {name}"
        if f.subject in TALL_COVER:
            return f"Enter the {name}"
        return f"Walk into the {name}"

    def _dest(self, f: Fact) -> str:
        label = self._move_label(f)
        return "the " + label.split(" the ", 1)[1] if " the " in label else label.split(" ", 2)[-1]

    def queue_find(self, source: str, key: str, intro: str, shift: int = 0, degree: int | None = None) -> None:
        """A find waits to be opened (once per key): its rarity is rolled now, moved by how well you did."""
        key = marks.plain(key)  # a key is data: the names in it are plain words
        if key in self.state.claimed:
            return
        self.state.claimed.append(key)
        r = rng.stream(self.state.event_seed, "find-rarity", key)
        far = spoils.far(math.dist(self.pos, self.world.start) / 12)  # M38: rarity from the risk, not the distance
        rarity = finds.roll_rarity(source, r, self.character.mod("Luck"), far)
        if shift:
            rarity = finds.RARITIES[max(0, min(len(finds.RARITIES) - 2, finds.RARITIES.index(rarity) + shift))]
        self.state.pending_finds.append([source, key, rarity, intro] + ([] if degree is None else [degree]))

    def _arrival_loot(self) -> None:
        """What a new place gives you as you reach it: a find, once a day for each place."""
        if not self.survive:
            return
        if self.loot and spoils.on() and self.cycle:  # M38: no find for reaching a place; what you do there gives
            return
        if self.loot:
            day = clock.moment(self.state.turn).day
            r = rng.stream(self.state.event_seed, "find-intro", str(self.state.turn))
            intro = r.choice(["You look around the new place.", "Something here catches your eye.",
                              "You take stock of what this place offers.", "You poke around before moving on."])
            self.queue_find(finds.source_for(self.world, self.pos), f"find:{self.pos[0]},{self.pos[1]}:{day}", intro)
            return
        r = rng.stream(self.state.event_seed, "arrival", str(self.state.turn), f"{self.pos}")
        c = self.character
        luck = 0.05 * c.mod("Perception") + 0.04 * c.mod("Luck") + items.bonus(self.state.inventory, "snare") / 100
        if self.world.planet is None and self.pos in self.world.river_at and r.random() < 0.3 + 0.04 * c.mod("Agility"):
            fish = {"id": "food", "name": "river fish", "food": 4, "safe": True, "uses": 1}
            if pack.add_item(self.state, self.write, fish):
                self.write("Loot: a river fish, caught in the shallows.")
            return
        plants = [p for p in growing(self.world, self.flora, self.pos) if f"poison:{p.id}" not in self.state.knowledge]
        if plants and r.random() < 0.35 + luck:
            p = r.choice(plants)
            food = pack.food_from_plant(p, self.state, self.codex)
            if pack.add_item(self.state, self.write, food):
                tag = "" if food["safe"] else ", not sure it is safe"
                self.write(f"Loot: {items.name(food)} (+{food['food']} food{tag}).")
            return
        near = self.pos in self.world.roads or any(math.dist(self.pos, p) <= 2 for p in self.world.landmarks)
        if self.loot and r.random() < (0.12 if near else 0.05) + luck / 2:
            item = items.roll_item("wild", r, max(0, c.mod("Luck")))
            if pack.add_item(self.state, self.write, item):
                self.write(f"Loot: {items.with_article(item)}, left behind by someone.")
            return
        self.write("Loot: nothing here.")

    def _place_name(self, f: Fact) -> str:
        if self.codex is not None and f.pos is not None:
            if f.kind == "land":
                main, _ = self.codex.cover(f.pos)
                if main is not None:
                    return self.codex.ref(main)
            if f.kind == "landmark":
                lm = self.world.landmarks.get(f.pos)
                if lm is not None and f"place:{lm.pos[0]},{lm.pos[1]}" in self.state.codex and lm.kind != "signpost":
                    return lm.name if lm.kind in SETTLEMENTS else f"ruin of {lm.name}" if lm.kind == "ruin" else short_name(f)
        return short_name(f)

    def _river_steps(self, direction: int) -> list[tuple[int, int]]:
        river = self.world.river_at.get(self.pos)
        if river is None:
            return []
        i = river.path.index(self.pos)
        return river.path[i + 1 : i + 1 + TRAVEL_STEPS] if direction > 0 else river.path[max(0, i - TRAVEL_STEPS) : i][::-1]

    def _encyclopedia(self) -> None:
        lines = self.codex.lines() if self.codex else []
        if not lines:
            self.write("Your encyclopedia is still empty.")
            return
        self.write("Your encyclopedia:")
        for line in lines:
            self.write(f"  * {line}")

    def _find_food(self, chance: float) -> None:
        """While you explore, you may spot something to eat (or something you think you can eat)."""
        if not self.survive:
            return
        r = rng.stream(self.state.event_seed, "find", str(self.state.turn), f"{self.pos}")
        c = self.character
        if self.world.planet is None and self.pos in self.world.river_at and r.random() < 0.25 + 0.04 * c.mod("Agility"):
            self.write("In the shallows something with too many fins thrashes; you catch it. A fish.")
            pack.add_item(self.state, self.write, {"id": "food", "name": "river fish", "food": 4, "safe": True, "uses": 1})
            return
        plants = [p for p in growing(self.world, self.flora, self.pos) if f"poison:{p.id}" not in self.state.knowledge]
        luck = 0.06 * c.mod("Perception") + 0.04 * c.mod("Luck") + items.bonus(self.state.inventory, "snare") / 100
        if not plants or r.random() > chance + luck:
            return
        p = r.choice(plants)
        name = plant_ref(self.codex, p)
        self.write(f"As you go you pick some {name}: they look like they could be eaten.")
        pack.add_item(self.state, self.write, pack.food_from_plant(p, self.state, self.codex))

    def _move_targets(self, facts: list[Fact]) -> list[Fact]:
        """Where the player can head: landmarks and rivers first, then relief, then other land.

        Landmarks and rivers always get their own action; the rest is one per direction.
        """
        here = self.world.biome_at(*self.pos)
        priority = {"landmark": 0, "river": 1, "road": 1, "relief": 2, "land": 3}
        candidates = [
            f
            for f in facts
            if f.direction and f.pos and f.kind in priority
            and not (f.kind == "relief" and f.subject == here)
        ]
        candidates.sort(key=lambda f: (priority[f.kind], f.distance))
        chosen: list[Fact] = []
        used: set[tuple] = set()
        for f in candidates:  # each kind of land once per direction: the hills and the forest to the north are two ways
            if f.kind in ("landmark", "river", "road") or (f.direction, f.subject) not in used:
                chosen.append(f)
                used.add((f.direction, f.subject))
        return chosen[:12]

    def _cost_word(self) -> str:
        return "1 attention" if self.state.attention > 0 else "no attention left"

    # --- actions ----------------------------------------------------------
    def _spend_attention(self) -> bool:
        if self.state.attention <= 0:
            self.write("You are too tired to take it all in again. Rest first.")
            return False
        self.state.attention -= 1
        return True

    def _saga_check(self) -> None:
        """After an event of the saga: the goal reached, or no way left."""
        if self.saga is not None and not self.state.over:
            pr = self.saga.saga.problem
            for line in timing.tick(self.saga, self):  # M26: what you began has taken
                self.write(line)
                self._note(line)
            from .sim import quests as sim_quests

            done = sim_quests.settled(self, self.saga) if not self.saga.won() else ""
            if done:  # M44: the living world says it is over, and you had a hand in it
                self.write(done)
                self._note(done)
                self.state.saga_cleared.append(self.saga.saga.goal)
            if self.saga.won():
                self.write("")
                self.write("== THE END ==")
                self.write(pr.win if pr is not None and pr.win else f"{self.saga.saga.goal_text}: it is done.")
                for line in self._root_news(pr, "")[2] + inquiry.after_win(self.saga) + people.after_win(self.saga) + works.after_win(self.saga, self) + strange.after_win(self.saga, self) + sim_history.after_win(self.saga, self):  # M24, M25, M27, M28, M46
                    self.write(line)
                self.state.ending = "mended"
                if pr is not None and pr.tag:
                    from . import titles

                    t = titles.make(pr.tag, pr.place or self.world.name, self.state.build_seed, pr.people)
                    self.state.earned = t.to_dict()
                    self.state.title = t.name
                    self.write(f"They will call you {t.name} from now on. The title stays with this body: it helps with "
                               f"{titles.TAGS[t.tag][3]}, more on this planet, most among the people who gave it.")
                else:
                    self.state.title = title_for(self.state, "mended")
                self.state.journal.append(f"Ending: mended. Title: {self.state.title}.")
                self._settle(pr, *self._root_news(pr, pr.win if pr is not None else "")[:2])
                self.state.over = True
            elif self.saga.lost():
                self.write("")
                self.write("== THE END ==")
                late = twists.overdue(self.saga)  # M23: the day it had to be done by
                self.write(f"Time has run out: it had to be done {twists.of(self.saga).get('until') or 'by now'}." if late
                           else inquiry.lost_line(self.saga) or "No way on is left open to you.")
                if pr is not None and pr.lose:
                    self.write(pr.lose)
                self.state.ending = "failed"
                self.state.journal.append("Ending: failed. " + ("Time ran out." if late else "No way left."))
                self._settle(pr, pr.lose if pr is not None else "")
                self.state.over = True

    def _root_news(self, pr, news: str) -> tuple[str, list, list[str]]:
        """A win at the root of the trouble settles it for good (and what it caused); a win on the symptom leaves the cause:
        (the news the planet keeps, the other troubles settled, the lines to say)."""
        links = self.saga.links() if self.saga is not None else []
        if self.state.saga_root and self.state.saga_root <= len(links):
            lk = links[self.state.saga_root - 1]
            return (news + f" It was mended at the root: {lk.short}.", [list(map(str, k)) for k in lk.also],
                    [f"And it will not come back: you went to the root of it, {lk.short}."])
        lk = next((lk for lk in links if lk.fix is not None), None)
        if lk is not None:
            still = "are" if marks.plain(lk.short).split()[-1].endswith("s") and not marks.plain(lk.short).endswith("ss") else "is"
            return news + f" But {lk.short} {still} still there.", [], [f"But you never went to the root of it: {lk.short} {still} still there."]
        return news, [], []

    def _settle(self, pr, news: str, also: list | None = None) -> None:
        """What the planet will remember of this quest: it will not come up again, and the next landing hears of it.
        `also`: other troubles mended with it at the root (causes.py)."""
        if pr is not None:
            people = list(pr.key[1:3]) if pr.key[0] in ("feud", "wedding") else pr.people
            pos = next((list(f.act.pos) for f in pr.fixes if f.act.pos is not None), None)  # where it was (changes.py)
            self.state.settled = {"key": "|".join(map(str, pr.key)), "news": news, "also": ["|".join(k) for k in (also or [])],
                                  "people": people, "pos": pos,
                                  "chose": list(self.state.twist.get("after", [])) + (timing.leftover(self.saga) if self.saga is not None else []),  # M24: what your choices left
                                  "built": works.built(self.saga) if self.saga is not None else None,  # M25: the work that stands
                                  "strange": strange.keep(pr)}  # M28: what was brought back, the changed

    # --- CHOOSE (flag "cycle"): every turn is a place to go to ------------------------------------
    def _cycle_actions(self) -> list[Action]:
        out: list[Action] = [] if self.state.over else self._go_moves()
        if not self.state.over and self.state.attention > 0:  # Carlo, 2026-12-18: ⟲ to take the place in again
            out.append(Action(f"⟲ Look around again (1h, 1 attention, {self.state.attention} left)", self._then_resume(self._look_again)))
        if game_mod.UI["hud"]:
            return out  # the pack, the encyclopedia and the journal are on keys (B, J)
        out.append(Action("Open your pack", lambda: pack.PackScene(self.state, self.write, self, self.flora, self.codex)))
        if self.codex is not None:
            out.append(Action("Read your encyclopedia", self._encyclopedia))
        out.append(Action("Check yourself and your journal", self._sheet))
        return out

    def place_label(self, pos) -> str:
        lm = self.world.landmarks.get(pos)
        if lm is not None and lm.kind != "signpost":
            if mind.knows_place(self.state, pos) or mind.heard_from(self.state, pos) is not None:
                return f"the ruin of {lm.name}" if lm.kind == "ruin" else f"the stone {lm.name}" if lm.kind == "stone" else lm.name
            return f"the {marks.tag('place', f'{pos[0]},{pos[1]}', NOUN.get(lm.kind, lm.kind))}"
        biome = self.world.biome_at(*pos)
        if self.codex is not None and biome in ("forest", "jungle", "taiga", "grassland", "tundra", "swamp", "savanna", "mangrove", "badlands", "glacier"):
            main, _ = self.codex.cover(pos)
            if main is not None:
                return f"the {self.codex.ref(main)}"
        return f"the {marks.tag('land', biome, biome)}"

    def _arrow(self, target) -> str:
        """Which way a place lies, as an arrow (Carlo: on every move, all eight directions, no words)."""
        return ARROWS.get(self.world.direction_to(self.pos, tuple(target)) or "", "·")

    def located(self, pos) -> bool:
        """You know where a place is (not just that it exists): seen, walked, noted, read on a sign, or shown the way."""
        moving = twists.located(self.saga, pos) if getattr(self, "saga", None) is not None else None  # M23: a target that moves
        if moving is not None:
            return moving
        return mind.knows_place(self.state, pos) or bool(self.knows_tile(pos)) or plan.orbit_known(self.state, pos) or \
            (plan.charted(self.state) and mind.heard_from(self.state, pos) is not None)  # M36: told of it, on a charted land

    def kind_of(self, pos) -> str:
        """What a place is, with its name once you were told of it (Carlo: who tells you which way names it too)."""
        lm = self.world.landmarks.get(tuple(pos))
        if lm is not None and lm.kind != "signpost":
            if lm.name and (mind.knows_place(self.state, lm.pos) or mind.heard_from(self.state, lm.pos) is not None):
                return named(lm)
            return f"a {marks.tag('place', f'{lm.pos[0]},{lm.pos[1]}', NOUN.get(lm.kind, lm.kind))}"
        biome = self.world.biome_at(*pos)
        return f"a place in the {marks.tag('land', biome, biome)}"

    def where_text(self, pos) -> str:
        """Where a place is, as far as you know: in sight or known, only which way, or nothing."""
        if self.located(pos):
            d = self.world.bearing(self.pos, tuple(pos))
            return f"{self.place_label(tuple(pos))}, to the {d}" if d else "right here"
        origin = mind.heard_from(self.state, pos)
        if origin is None:
            return "you do not know where"
        d = self.world.bearing(origin, tuple(pos)) or "here"
        of = "" if origin == self.pos else f" of {self.place_label(origin)}"
        return f"somewhere to the {d}{of}; you do not know where"

    def tell_steps(self) -> list[str]:
        """Which way the next steps of the quest lie, told from here: that they exist and their direction, not where."""
        out = []
        if self.saga is None:
            return out
        for n in self.saga.open_next():
            if n.pos is None:
                continue
            known = self.located(n.pos) and not plan.orbit_only(self.state, n.pos)
            if known or not mind.hear(self.state, n.pos, self.pos):
                continue
            d = self.world.bearing(self.pos, n.pos)
            out.append(marks.cap(self.kind_of(n.pos)) + (f" to the {d} has to do with the way on; you do not know how far."
                                                         if d else ", right here, has to do with the way on."))
        return out

    def _detail(self, f: Fact) -> str:
        """What the roll lets you notice about a place in sight, beyond the land itself."""
        if not f.detailed or self.codex is None or f.kind not in ("relief", "land"):
            return ""
        main, _ = self.codex.cover(f.pos)
        if main is None or (f.kind == "land" and self._place_name(f) == self.codex.ref(main)):
            return ""
        return f" [{'they look' if f.kind == 'relief' else 'it looks'} covered in {self.codex.ref(main)}]"

    def _go_moves(self) -> list[Action]:
        """Where you can go (Carlo): back where you came from, the places of your quest you know the way to, everything
        in sight, the places you know, and a short walk in each of the eight directions. Every move shows its arrow."""
        out: list[tuple[str, tuple[int, int], str]] = []  # label, target, name
        taken: set[tuple[int, int]] = {self.pos}
        back = tuple(self.state.last_path[0]) if self.state.last_path else None
        if back is not None and back != self.pos and self.world.inside(*back):
            name = self.place_label(back)
            out.append((f"Go back to {name}", back, name))
            taken.add(back)
        lander = tuple(self.world.start)
        if lander not in taken and needs.wants_lander(self.state):  # M31: your gear runs low; the lander charges it
            out.append(("Go back to your lander to charge your gear", lander, "your lander"))
            taken.add(lander)
        elif lander not in taken and lander != tuple(self.pos) and self.state.locker > 0 and self.state.food <= 4 \
                and math.dist(lander, self.pos) <= 10:  # M32: hungry, and the lander's locker is not far
            out.append((f"Go back to your lander to eat from its locker ({self.state.locker} left)", lander, "your lander"))
            taken.add(lander)
        if self.saga is not None:
            spots = [p for n in self.saga.open_next() for p in self.saga.places(n)]  # a cause: every place it can be found out
            for pos in sorted(dict.fromkeys(spots), key=lambda p: math.dist(p, self.pos)):
                if pos in taken or not self.located(pos):
                    continue  # you leave after a SOLVE; and you cannot head for a place you do not know where it is
                if plan.orbit_only(self.state, pos) and mind.heard_from(self.state, pos) is None and \
                        not mind.knows_place(self.state, pos):
                    continue  # M36: a mark on the scan, but nobody told you it has to do with your quest
                name = self.place_label(pos)
                out.append((f"Go to {name}", pos, name))
                taken.add(pos)
        here = self.world.biome_at(*self.pos)
        told = self.current()  # what the description told you: you can only head for what you were told of
        sights = [f for f in self._move_targets(told)
                  if f.kind in ("landmark", "relief", "river", "road", "land") and f.pos not in taken
                  and not (f.kind == "land" and f.subject == here)]
        for f in sights:
            out.append((self._move_label(f) + self._detail(f), f.pos, self._dest(f)))
            taken.add(f.pos)
        known = [lm for lm in self.world.landmarks.values()
                 if lm.pos not in taken and lm.kind != "signpost"
                 and mind.knows_place(self.state, lm.pos)]
        known.sort(key=lambda lm: math.dist(lm.pos, self.pos))
        for lm in known[:4]:
            out.append((f"Walk to {self.place_label(lm.pos)}", lm.pos, self.place_label(lm.pos)))
            taken.add(lm.pos)
        if plan.charted(self.state):  # M36: what the scan marked, and where word says your quest's things are had
            for text, pos in plan.leads(self):
                if pos not in taken and self.world.walkable(*pos):
                    out.append((f"Go where you could {text}", pos, self.place_label(pos)))
                    taken.add(pos)
            marked = sorted((lm for lm in self.world.landmarks.values() if lm.pos not in taken
                             and plan.orbit_only(self.state, lm.pos)), key=lambda lm: math.dist(lm.pos, self.pos))
            for lm in marked[:3]:
                name = self.place_label(lm.pos)
                out.append((f"Make for {name} the scan marked", lm.pos, name))
                taken.add(lm.pos)
        # Every way you can set foot (Carlo): toward what the description told of that way, by the name it told;
        # where it told nothing, you can still walk on that way, toward nothing named.
        told = [f for f in told if f.direction and f.pos and f.kind in ("land", "relief", "road", "river", "landmark")]
        ways = {self._arrow(target) for _label, target, _name in out}
        for d, (dx, dy) in DIRS.items():
            if ARROWS[d] in ways:
                continue
            # what was told of that way, and lies that way by the arrow too (a sector of the view is wider than an arrow)
            there = sorted((f for f in told if f.direction == d and f.pos not in taken and self._arrow(f.pos) == ARROWS[d]),
                           key=lambda f: f.distance)
            if there:
                f = there[0]
                out.append((self._move_label(f) + self._detail(f), f.pos, self._dest(f)))
                taken.add(f.pos)
                ways.add(ARROWS[d])
                continue
            # nothing told: a short walk that way, two tiles, or one where water starts after it
            for t in ((self.pos[0] + 2 * dx, self.pos[1] + 2 * dy), (self.pos[0] + dx, self.pos[1] + dy)):
                if t not in taken and self.world.walkable(*t):
                    out.append(("Walk on that way", t, f"the land to the {marks.direction(d)}"))
                    taken.add(t)
                    ways.add(ARROWS[d])
                    break
        same: set[tuple[str, str]] = set()  # one move per arrow and destination: no "Reach the hills" and "Walk into the hills" both
        kept = []
        for label, target, name in out:
            key = (self._arrow(target), marks.plain(name).lower())  # the destination as it reads
            if key in same and not label.startswith(("Go back", "Go to")):
                continue
            same.add(key)
            kept.append((label, target, name))
        actions = []
        self.routes = []  # for the map: every way CHOOSE offers from here
        for label, target, name in kept:
            path = self._plan(target)
            if not path:
                continue
            way = " by the way you know" if all(self.knows_tile(t) == "walked" for t in path) and not self.state.unsure else ""
            actions.append(Action(f"{self._arrow(target)} {label}{way}{self._time_label(path)}", self._travel(target, name)))
            self.routes.append({"label": actions[-1].label, "path": [list(self.pos)] + [list(t) for t in path]})
        actions += self._road_moves()
        if not actions:  # nothing in sight, nothing known: you can only strike out and see
            actions.append(Action("Strike out blind, looking for a way on", self._wander))
        return actions

    def _road_moves(self) -> list[Action]:
        """On a road, "Follow the road" each way it runs on (Carlo, 2026-12-18): the arrow is where the road goes from
        here, and you walk it as far as you can see it (to a place on it, or to a fork). It is not "go that way": a road
        may turn before it gets to what you saw there."""
        if not self.cycle or self.pos not in self.world.roads:
            return []
        out = []
        for tiles in self.world.road_ahead(self.pos, visible_tiles(self.world, self.pos, self._radius())):
            first = tiles[0]
            d = next(k for k, (dx, dy) in DIRS.items() if (self.pos[0] + dx, self.pos[1] + dy) == first)
            end = tiles[-1]
            lm = self.world.landmarks.get(end)
            name = self.place_label(end) if lm is not None and lm.kind != "signpost" else f"the road to the {marks.direction(d)}"
            label = f"{ARROWS[d]} Follow the road {marks.direction(d)}" + (f", to {name}" if lm is not None and lm.kind != "signpost" else "")
            way = " by the way you know" if all(self.knows_tile(t) == "walked" for t in tiles) and not self.state.unsure else ""
            out.append(Action(f"{label}{way}{self._time_label(tiles)}", self._travel(end, name, tiles)))
            self.routes.append({"label": out[-1].label, "path": [list(self.pos)] + [list(t) for t in tiles]})
        return out

    def titles(self) -> list:
        from . import titles

        return [titles.Title.from_dict(t) for t in self.state.titles]

    def known_mark(self, kind: str, key: str) -> tuple[str, str] | None:
        """What follows a word in the HUD (marks.known): a plant you know is safe to eat ✓, one you know is not ✗."""
        if kind != "plant":
            return None
        if f"safe:{key}" in self.state.knowledge:
            return (" ✓", "g")
        if f"poison:{key}" in self.state.knowledge:
            return (" ✗", "Mk")
        return None

    def described_plants(self) -> list:
        """The plants the description of this place names: only those can be gathered or learned about here."""
        if self.codex is None:
            return growing(self.world, self.flora, self.pos)[:2]
        main, under = self.codex.cover(self.pos)
        night = features.enabled("time") and clock.moment(self.state.turn).period == "night"
        return [p for p in ((main,) if night else (main, under)) if p is not None]

    def place_title(self) -> str:
        label = self.place_label(self.pos)
        return marks.cap(label.removeprefix("the "))

    def _quest_try(self, hid: int):
        def run() -> None:
            assert self.play is not None
            self.state.turn += self.quest_hours
            r = rng.stream(self.state.event_seed, "questplay", str(hid), str(self.state.turn))
            ok_before = len(self.state.qg_solved)
            for line in self.play.attempt(hid, self.character.stats, r):
                self.write(line)
                self._note(line)
            got = self.play.material_item(self.play.q.hows[hid])
            if got is not None and len(self.state.qg_solved) > ok_before and pack.add_item(self.state, self.write, got):
                self.write(f"You pack the {items.name(got)} ({items.describe(got).split('(', 1)[1]}.")
            for line in self.play.check_pack():
                self.write(line)
                self._note(line)
            if self.play.won():
                self.write(f"{self.play.q.whats[self.play.q.root].text}: it is done. Word of it will travel further than you ever will.")
                self.state.ending = "mended"
                self.state.title = title_for(self.state, "mended")
                self.write(f"Your avatar earns a title: {self.state.title}.")
                self.state.journal.append(f"Ending: mended. Title: {self.state.title}.")
                self.state.over = True
            elif self.play.lost():
                self.write("There is no way left to reach your goal. Your lander waits; there is nothing more to do here.")
                self.state.ending = "failed"
                self.state.journal.append("Ending: failed. No way left.")
                self.state.over = True
            self._new_roll()

        return run

    def _reroll(self) -> None:
        if self._spend_attention():
            self.state.rerolls_used += 1
            if self.survive:
                self.state.turn += self.act_hours
                self.write("You spend an hour searching the area." if self.act_hours == 1 else f"You spend {self.act_hours} hours searching the area.")
                if self.loot:
                    self.queue_find(finds.source_for(self.world, self.pos), f"search:{self.pos[0]},{self.pos[1]}:{self.state.roll_count}",
                                    "Searching closely, you turn something up.")
                else:
                    self._find_food(0.5)
            else:
                self.write("You take a slower look around.")
            self._new_roll()

    def _look_again(self) -> None:
        """Look the place over again: the longer you stay, the more you notice. What you saw stays; a new roll may add to
        it or show more of it. Where there is nothing more, you have only spent the hour and your attention."""
        if not self._spend_attention():
            return
        self.state.turn += 1
        before = self.state.rolls[self.state.roll_ptr]["facts"]
        self._new_roll()
        new = self.state.rolls[-1]["facts"]
        seen = {f.rstrip("+"): f.endswith("+") for f in before}
        merged = dict(seen)
        for f in new:
            merged[f.rstrip("+")] = merged.get(f.rstrip("+"), False) or f.endswith("+")
        self.state.rolls[-1]["facts"] = [k + ("+" if v else "") for k, v in merged.items()]
        if merged == seen:
            self.write("You take your time and look again, but there is nothing more to see here.")
        else:
            self.write("You take your time and look again. You notice more than before.")

    def _back(self) -> None:
        if self.state.roll_ptr > 0 and self._spend_attention():
            self.state.roll_ptr -= 1
            self.write("You call back what you saw before.")

    def _rest(self) -> None:
        self.state.turn += REST_TURNS
        if self.survive:
            self._slept = REST_TURNS
            self.state.energy = min(survival.FULL, self.state.energy + 2)
        self.state.attention = self.character.attention_max
        if self.life:
            self.state.hp = min(self.character.hp_max, self.state.hp + 3)
        self.write("You rest for a while. Your mind feels clear again.")

    def _sleep(self) -> None:
        hours = clock.hours_until(self.state.turn, 6)
        self.state.turn += hours
        self.state.attention = self.character.attention_max
        if self.survive:
            self._slept = hours
            self._sleep_outdoors(hours)
        else:
            if self.life:
                self.state.hp = self.character.hp_max
            self.write("You find shelter and sleep until dawn.")
        self.state.rolls = []
        self._new_roll()

    def _sleep_outdoors(self, hours: int) -> None:
        biome = self.world.biome_at(*self.pos)
        lm = self.world.landmarks.get(self.pos)
        sheltered = biome in cycle.WOODS or (lm is not None and lm.kind == "ruin")
        gain = (3 if sheltered else 1) + items.bonus(self.state.inventory, "bedroll") + hours  # a night's sleep sets you up for a day
        self.state.energy = min(survival.FULL, self.state.energy + gain)
        heal = 2 + gain // 2
        if self.life:
            self.state.hp = min(self.character.hp_max, self.state.hp + heal)
        where = "under cover" if sheltered else "on the open ground"
        rest = "well" if gain >= 7 else "badly" if gain <= 4 else "fitfully"
        self.write(f"You sleep {where}, and sleep {rest}.")

    def _nap(self) -> None:
        self.state.turn += 6
        self._slept = 6
        self._sleep_outdoors(6)
        self.state.attention = self.character.attention_max
        self.state.rolls, self.state.roll_ptr = [], 0
        self._new_roll()

    def _kin(self, lm) -> bool:
        return any(self.world.cultures[p].name == self.character.race for p in lm.peoples)

    def _stranger(self, lm) -> str:
        if self._kin(lm):
            return f"They see a {self.character.race} body and smile: you look like one of their own."
        return "They stare at your body: it is not one of theirs, and they keep their children close."

    def _speaker(self, lm, r) -> str:
        if not lm.peoples:
            return ""
        c = self.world.cultures[r.choice(lm.peoples)]
        who = r.choice(["An old woman", "A trader", "A child", "A tired guard", "A net-mender", "A priest"])
        return f"{who} of the {c.name}, in {c.dress},"

    def _streets_key(self) -> str:
        return f"streets:{self.pos[0]},{self.pos[1]}:{clock.moment(self.state.turn).day}"

    def _streets(self) -> None:
        """An hour among the houses: the deeper look at a place and its people."""
        lm = self.world.landmarks.get(self.pos)
        if lm is None or not lm.peoples:
            return
        self.state.turn += self.act_hours
        self.state.claimed.append(self._streets_key())
        r = rng.stream(self.state.event_seed, "streets", self._streets_key())
        c = self.character
        details = []
        for p in lm.peoples:
            k = self.world.cultures[p]
            details.append(f"The {k.name} here {r.choice(k.customs)}.")
            details.append(f"In the market the {k.name} sell {k.craft}.")
        if lm.story:
            details.append(lm.story)
        planet = self.world.planet
        if planet and self.codex is not None:
            main, _ = self.codex.cover(self.pos)
            if main is not None:
                details.append(f"Children chase each other between the {self.codex.ref(main)}; "
                               f"nobody here looks twice at the {planet.sky} sky.")
        r.shuffle(details)
        n = 1 + (r.random() + 0.07 * c.mod("Perception") >= 0.4) + (r.random() + 0.07 * c.mod("Intellect") >= 0.6)
        self.write("You spend an hour walking among the houses.")
        for line in details[:n]:
            self.write(line)
            if line != lm.story:
                self._note(f"{lm.name}: {line}")

    def _talk_key(self) -> str:
        return f"talk:{self.pos[0]},{self.pos[1]}:{clock.moment(self.state.turn).day}"

    def _sheet(self) -> None:
        c = self.character
        self.write(f"{c.name}, one of the {c.race}: {c.looks()}.")
        for line in c.sheet():
            self.write(f"  {line}")
        if self.titles():
            self.write("Titles: " + "; ".join(t.label() for t in self.titles()))
        if self.survive:
            pen = survival.penalties(self.state)
            if pen:
                self.write("Hunger and tiredness hold you back: " + ", ".join(f"{s} {v:+d}" for s, v in pen.items()) + ".")
            self.write(f"You are {survival.words(self.state)} (food {self.state.food}/10, energy {self.state.energy}/10).")
        goals = self.objectives()
        if goals:
            self.write("Goals:")
            for g in goals:
                self.write(f"  * {g}")
        if self.life:
            names = [c["id"] for c in self.character.cards]
            if names:
                self.write("Cards: " + ", ".join(names))
        if mind.on() and self.state.legs:
            self.write("Ways you know:")
            for line in mind.legs_text(self.state):
                self.write(f"  - {line}")
        if self.state.folk_known:  # M47: the folk and towns you know of
            from .sim import known

            self.write("People you know:")
            for line in known.lines(self.state):
                self.write(f"  {line}")
        self.write("Journal:")
        for line in self.state.journal[-8:]:
            self.write(f"  - {line}")

    def _arrive(self, hours: int) -> Scene | None:
        self.state.turn += max(hours, 1)
        self.state.rolls = []
        self.state.roll_ptr = 0
        if not self.life:
            self._new_roll()
            return None
        period = clock.moment(self.state.turn).period if features.enabled("time") else "day"
        r = rng.stream(self.state.event_seed, "spawn", str(self.state.roll_count))
        seen = visible_tiles(self.world, self.pos, self._radius())
        if self.cycle:
            self.learn_tiles(seen)
        calm = self.state.turn < 36  # the first day and a half is quiet: no hunters near the landing site
        if self.cycle:
            self.state.creatures = [
                {"id": h.id, "species": sp.id, "pos": list(p), "hp": SIZES[sp.size]["hp"]}
                for h, sp, p in self.herds_near(self.pos, self._radius())
                if p in seen and p != self.pos and not (calm and sp.temperament == "aggressive")]
        else:
            self.state.creatures = spawn(self.world, list(self.species.values()), self.pos, seen - {self.pos}, period, r, calm)
        if not self.cycle:
            self._arrival_loot()
        self._spawn_story_creatures()
        self._spawn_travellers()
        self._new_roll()
        lm = self.world.landmarks.get(self.pos)
        if lm:
            self.notify("reach", quest.key(self.pos))
        if self.story and math.dist(self.pos, self.story.spire) <= 1.5:
            self.notify("reach", quest.key(self.story.spire))
            if self.state.ending == "pending":
                return self.resume()
        if self.cycle:
            if lm and lm.kind in SETTLEMENTS and f"village:{lm.pos}" not in self.state.claimed and self.state.reputation > 0:
                self.write(f"{FOLK[lm.kind].capitalize()} run out to meet you: they remember {self.character.name}! "
                           f"Welcome back to {lm.name}.")
                self._note(f"Reached the {lm.kind} {lm.name}.")
                self.queue_find("village", f"village:{lm.pos}", "They bring out gifts for the stranger.")
            return None
        if lm and lm.kind in SETTLEMENTS and f"village:{lm.pos}" not in self.state.claimed:
            if self.state.reputation > 0:
                self.write(f"{FOLK[lm.kind].capitalize()} run out to meet you: they remember {self.character.name}! "
                           f"Welcome back to {lm.name}.")
            elif lm.peoples:
                main = self.world.cultures[lm.peoples[0]]
                self.write(f"{main.name} in {main.dress} come out to meet you. This is {lm.name}. {self._stranger(lm)}"
                           + ("" if self.loot else " They give you food and a small gift."))
            else:
                self.write(f"{FOLK[lm.kind].capitalize()} come out to meet you. This is {lm.name}."
                           + ("" if self.loot else " They give you food and a small gift."))
            self._note(f"Reached the {lm.kind} {lm.name}.")
            self.state.hp = self.character.hp_max
            if self.loot:
                self.queue_find("village", f"village:{lm.pos}", "They bring out gifts for the stranger.")
                return None
            return reward_scene(self.state, self.write, "village", f"village:{lm.pos}", self)
        return None if self.cycle else self._ambush()

    # --- the cycle's helpers (flag "cycle") ------------------------------------------
    @property
    def act_hours(self) -> int:
        """Hours an ordinary action takes: longer in the cycle, so food and daylight matter."""
        return cycle.ACT_HOURS if self.cycle else 1

    @property
    def quest_hours(self) -> int:
        return questplay.HOURS * (2 if self.cycle else 1)
    def season(self) -> str:
        return clock.season(self.state.turn, self.state.event_seed)

    def herds_near(self, tile: tuple[int, int], radius: float):
        period = clock.moment(self.state.turn).period
        season = self.season()
        for h in self.herds:
            if f"killed:{h.id}" in self.state.claimed:
                continue
            sp = self.species[h.species]
            if not cycle.awake(sp, period):
                continue
            p = cycle.herd_pos(self.world, h, self.state.turn, season)
            if math.dist(p, tile) <= radius:
                yield h, sp, p

    # --- the mental map: ways you know are faster ----------------------------------
    def _tid(self, t) -> int:
        return t[1] * self.world.width + t[0]

    def knows_tile(self, t) -> str:
        i = self._tid(t)
        return "walked" if i in self._walked else "seen" if i in self._seen else ""

    def walk_factor(self, t) -> float:
        """How much longer or shorter a tile takes for what you know of it (and your boots): the hours really walked."""
        k = self.knows_tile(t)
        base = cycle.KNOWN if k == "walked" else cycle.SEEN if k == "seen" else cycle.UNKNOWN
        return base * (1 - items.bonus(self.state.inventory, "boots") / 100)

    def tile_factor(self, t) -> float:
        """The cost a route weighs a tile by: a slope you could not climb is shunned (×30), so ways go round it."""
        return self.walk_factor(t) * (30 if f"{t[0]},{t[1]}" in self.state.blocked else 1)

    def lost_factor(self, t) -> float:
        return {"walked": 0.2, "seen": 0.8}.get(self.knows_tile(t), 1.5)

    def learn_tiles(self, tiles, walked: bool = False) -> None:
        for t in tiles:
            i = self._tid(t)
            if walked and i not in self._walked:
                self._walked.add(i)
                self.state.map_walked.append(i)
            if i not in self._seen:
                self._seen.add(i)
                self.state.map_seen.append(i)

    def learn_road(self, a, b) -> int:
        """A sign or a local tells you the road from a to b: you know it as if you had walked it."""
        def on_road(t):
            return 1.0 if t in self.world.roads else 6.0

        path = cycle.route(self.world, a, b, on_road)
        new = [t for t in path if self.knows_tile(t) != "walked"]
        self.learn_tiles(path, walked=True)
        return len(new)

    def creature_word(self, sp) -> str:
        return self._creature_name(sp)

    def place_words(self, pos) -> str:
        d = self.world.bearing(self.pos, pos)
        biome = self.world.biome_at(*pos)
        return f"the {biome}" + (f" to the {d}" if d else "")

    def nearest_people(self, pos) -> int | None:
        towns = [lm for lm in self.world.landmarks.values() if lm.kind in SETTLEMENTS and (lm.peoples or lm.culture is not None)]
        if not towns or not self.world.cultures:
            return None
        lm = min(towns, key=lambda t: math.dist(t.pos, pos))
        return lm.peoples[0] if lm.peoples else lm.culture

    def knows_people(self, people: int) -> bool:
        """You have been among them: you have walked into one of their towns."""
        return any(f"place:{lm.pos[0]},{lm.pos[1]}" in self.state.codex and people in (lm.peoples or [lm.culture])
                   for lm in self.world.landmarks.values() if lm.kind in SETTLEMENTS)

    def rumour(self, r) -> None:
        self._rumour(r)

    def find_source(self) -> str:
        return finds.source_for(self.world, self.pos)

    def _journey(self, path: list[tuple[int, int]]) -> Scene | None:
        """MOVE: walk the whole way, tile by tile, hour by hour; stop where something needs solving. Every step is told
        in order (Carlo: an event log of the way), and the way walked is kept for the map (`state.last_path`)."""
        self.write("== MOVE ==")
        start, total, prev = self.state.turn, 0.0, self.pos
        origin = self.pos
        walked: list[tuple[int, int]] = []
        met: set[str] = set()
        seen_herds: dict[str, str] = {}
        seen_plants: dict[str, str] = {}
        enc = None
        tired = ""
        dead_gear = ""  # M32: a piece of gear that ran dry on the way
        st = self.state
        log: list[str] = []
        drained = 0
        rested = 0  # hours of the trip spent asleep or eating, told apart from the walking
        pace = st.pace if st.pace in cycle.PACES else "walk"
        slow = cycle.PACES[pace][1] * (0.85 if cycle.companion_size(self) == "large" else 1.0)  # a big beast carries you
        eager = pace in ("stroll", "forage")  # rest as soon and as long as you can
        picked: set[str] = set()
        dest, self._dest_name = getattr(self, "_dest_name", ""), ""

        def at(hours: float, text: str, kind: str = "step") -> str:
            """A line of the trip's timeline, at the exact time into the trip (h:mm): each starts where the last ended."""
            m = round(hours * 60)
            return marks.block(kind, text, f"{m // 60}:{m % 60:02d}")

        thinking = self.cycle and mind.on()
        before = set(self._walked)  # the ways you knew before this trip: walking one again tells you where you are
        guessed = mind.guess(self, path, slow) if thinking else (0.0, True)
        sure_at_start = st.unsure == 0
        from_name = self._leg_name(origin) if sure_at_start else (f"somewhere near {st.last_sure}" if st.last_sure else "")
        # hours from the start to each tile of the way: what is left decides how long you rest
        cost, acc, p0 = [], 0.0, self.pos
        for t in path:
            acc += cycle.tile_hours(self.world, t) * self.walk_factor(t) * math.dist(p0, t) * slow * transport.factor(self, t, pace) * twists.factor(self)
            cost.append(acc)
            p0 = t
        for i, tile in enumerate(path):
            if not self.world.walkable(*tile) and not fluids.afloat(self, tile, pace) and pace != "ferry":
                break
            # the body pays as you go: eat when hungry, sleep when spent
            if walked:
                if st.energy <= (3 if eager else 1):
                    slept, enc = self._sleep_out()
                    log.append(at(total, slept[0], "rest"))
                    total += slept[1]
                    rested += slept[1]
                    drained += slept[1]
                    self.state.turn = start + int(total)
                    if enc is not None or st.over:
                        tired = "you wake from a dream" if enc is not None and enc.title == "A dream" else "while you slept, something came"
                        break
                hunger_key = f"starving:{st.turn // (12 if st.hp > self.character.hp_max // 3 else 4)}"  # weak, it stops you sooner
                if st.food <= 0 and st.hp <= 2 and not st.over:  # M46: the next stretch would be the last: stop while you can
                    hunger_key = f"dying:{st.turn}"
                if st.food <= 0 and hunger_key not in st.claimed:  # M35: every 12h, then you push on, weaker
                    st.claimed.append(hunger_key)
                    tired = "you have nothing left to eat and no strength to go on"
                    enc = cycle.starving(self)
                    break
                early_key = f"hungry:{clock.moment(st.turn).day}"
                food = [i for i in st.inventory if i["id"] == "food"]
                if 0 < st.food <= 3 and food and not any(i.get("safe") for i in food) and early_key not in st.claimed:
                    st.claimed.append(early_key)  # M35: hungry, carrying only food you never tried
                    tired = "you are hungry, and you are not sure of anything you carry"
                    enc = cycle.starving(self, early=True)
                    break
            if pace not in transport.PASSENGER and pace != "fly" and self.world.walkable(*tile) and not self._step_ok(tile):  # carried, someone else finds the way
                tired = f"the {self.world.biome_at(*tile)} ahead rises too steeply to walk"
                enc = cycle.slope(self, tile)
                break
            step = cycle.tile_hours(self.world, tile) * self.walk_factor(tile) * math.dist(prev, tile) * slow * transport.factor(self, tile, pace) * twists.factor(self)
            when = total
            total += step
            self.state.pos = list(tile)
            here: list[str] = []
            if thinking:
                here += self._bearings(tile, before, i)
            self.learn_tiles([tile], walked=not st.unsure)  # lost, you do not learn the way you take
            self.state.turn = start + int(total)
            walked.append(tile)
            night_key = f"nightwalk:{clock.moment(st.turn).day}"
            if clock.moment(st.turn).period == "night" and night_key not in st.claimed:  # deeds.py: Nightwalker
                st.claimed.append(night_key)
                st.deeds.append("night")
            if int(total) > drained:
                if pace == "rush":  # rushing tires you half as much again
                    st.tired_clock += (int(total) - drained) // 2
                body = survival.drain(st, int(total) - drained)
                here += body
                dead_gear = next((ln.split(" is dead:")[0].removeprefix("Your ") for ln in body if " is dead: " in ln), dead_gear)
                drained = int(total)
                here += pack.auto_eat(st)
                here += transport.on_tile(self, tile, pace, step)  # M21: your mount grazes, your vehicle burns
                here += fluids.on_tile(self, tile, pace, step)  # M29: your boat comes with you
                here += twists.on_tile(self, tile, pace, step)  # M23: your charge eats and knocks, the front burns
                if st.food <= 0 and st.companion:  # nothing to share: it goes to find its own
                    sp = self.species.get(st.companion)
                    st.companion = ""
                    if sp is not None:
                        here.append(f"Your {self.creature_word(sp)} wanders off to find its own food, and does not come back.")
            if eager:
                here += self._pick_food(tile, pace, picked)
            if pace != "rush":  # rushing, you notice nothing on the way
                before_h, before_p = set(seen_herds), set(seen_plants)
                signs = self._spot(tile, seen_herds, seen_plants)
                saw = [seen_herds[k] for k in seen_herds if k not in before_h and seen_herds[k]] + [seen_plants[k] for k in seen_plants if k not in before_p]
                if saw:
                    here.append("You see " + ", ".join(x.split(" growing in ")[0].split(" in the ")[0] for x in saw) + ".")
                here += signs
                mark = readsigns.spot(self, tile)  # M39: the robbers' marks on a watched stretch
                if mark:
                    here.append(mark)
                if thinking:
                    here += self._notice(tile)
            log.append(at(when, f"{self._step_words(tile, prev)} ({_span(step)})." + ("" if not here else " " + " ".join(dict.fromkeys(here)))))
            rest = self._wayside(tile, path, cost, i, eager)
            if rest:
                log.append(at(total, rest[0], "rest"))
                total += rest[1]
                rested += rest[1]
                drained += rest[1]
                self.state.turn = start + int(total)
            if st.hp <= 0 and not st.over:
                st.hp, st.over = 0, True
                st.journal.append("Starved to death on the road.")
            if i == len(path) - 1:
                break  # arrived: the place itself is the SOLVE
            if dead_gear and not st.over:  # M32: what kept you alive has given out: you stop to think what to do
                tired = f"your {dead_gear} is dead"
                break
            if pace == "hunt":
                enc = self._quarry(tile)
                if enc is not None:
                    tired = "you see game near the way and go after it"
                    break
            enc = self.events.roll(tile, prev, i, met, pace)
            prev = tile
            if enc is not None or self.state.over:
                if enc is not None and not tired:
                    tired = _stops(enc.title)
                break
        st.last_path = [list(origin)] + [list(t) for t in walked]  # for the map
        self.state.turn = start
        how = cycle.PACES[pace][0].lower()
        self.write(marks.block("trip", f"You set out for {dest or 'your goal'} ({how})."))
        for line in log:
            self.write(line)
        if not walked:
            if enc is None or st.over:
                self.write("You cannot find a way forward.")
                self.state.turn += 1
                return None
            self.state.turn = start + int(total)
            self.write(at(total, f"You stop: {tired}.", "stop"))
            self.write(self.status())
            return cycle.EncounterScene(self.state, self.write, self, enc)
        rough = sum(1 for t in walked if self.world.biome_at(*t) in ROUGH)
        heavy = self.world.planet is not None and self.world.planet.gravity > 1.25
        self.state.tired_clock += rough + (len(walked) // 2 if heavy else 0)
        h = max(1, round(total))
        hrs = _span(total)
        if rested:
            hrs += f" ({_span(total - rested)} on foot, {rested}h resting)"
        if st.over:
            starved = bool(st.journal) and st.journal[-1].startswith("Starved")
            self.write(at(total, "With nothing left to eat, you fall by the way and do not get up again." if starved
                          else "You fall by the way and do not get up again.", "stop"))
            return None
        thought = f" You had thought it would take {mind.say(*guessed)}." if thinking and not guessed[1] else ""
        if len(walked) == len(path) and enc is None:
            self.write(at(total, f"You reach {dest}. In all, {hrs}.{thought}", "arrive") if dest else at(total, f"You stop. In all, {hrs}.", "stop"))
            if thinking:
                to_name = self._leg_name(self.pos)
                mind.note_leg(st, from_name, to_name, total - rested, sure_at_start and not st.unsure)
                if not st.unsure and to_name:
                    st.last_sure = to_name
        else:
            self.write(at(total, f"You stop: {tired or 'something is in the way'}. In all, {hrs}.", "stop"))
        from .sim import play as sim_play

        for line in sim_play.follower_trip(self, total) + transport.arrived(self, pace, total - rested) + fluids.arrived(self, pace):  # M44, M21, M29
            self.write(line)
        self._predrained = drained
        seen = [v for v in seen_herds.values() if v][:3] + list(seen_plants.values())[:2]
        if seen:
            self._note("On the way: " + ", ".join(seen) + ".")
        self._arrive(h)
        if self.state.over:
            return None
        for line in twists.arrive(self):  # M23: word of the target, the sickness in town
            self.write(line)
        self._saga_check()  # the day it had to be done by may have come
        if self.state.over:
            return None
        if enc is None:
            enc = cycle.place_encounter(self)  # every MOVE ends in a SOLVE, wherever you stopped
        if enc is not None and not self.state.over:
            # the place, as you see it now: only then what it asks of you, and what it gives
            self.write(self.status())
            self.write(self.view())
            return cycle.EncounterScene(self.state, self.write, self, enc)
        return None

    def _step_words(self, tile, prev) -> str:
        """One step of the way, in a few words: where you go and over what."""
        w = self.world
        d = w.bearing(tuple(prev), tuple(tile)) or "on"
        lm = w.landmarks.get(tuple(tile))
        if lm is not None and lm.kind in SETTLEMENTS:
            ground = f"through {lm.name}"
        elif lm is not None and lm.kind == "ruin":
            ground = f"past the ruin of {lm.name}" if f"place:{tile[0]},{tile[1]}" in self.state.codex else "past an old ruin"
        elif tuple(tile) in w.camps:
            ground = "past a camp by the road"
        elif tuple(tile) in w.roads:
            ground = f"along the road through the {marks.tag('land', w.biome_at(*tile), w.biome_at(*tile))}"
        else:
            ground = f"across the {marks.tag('land', w.biome_at(*tile), w.biome_at(*tile))}"
        river = w.river_at.get(tuple(tile))
        if river is not None and tuple(tile) not in w.roads:
            ground += f", wading the {river.name}"
        return marks.cap(f"{d}, {ground}")

    def _rest_spot(self, tile, known_only: bool = False) -> str:
        """A place to eat and sleep safely: a village or town, or a camp by the road ("" if none)."""
        t = tuple(tile)
        lm = self.world.landmarks.get(t)
        if lm is not None and lm.kind in SETTLEMENTS:
            from .sim import play as sim_play

            banned = (f"banned:{lm.name!s}" in self.state.claimed and not people.passes(self, lm.peoples[0] if lm.peoples else lm.culture)
                      or sim_play.shunned(self, lm))  # M44: a town that knows what you did
            return "" if banned else lm.name  # cast out by a trial (deeds.py), unless they take you for one of their own (M27)
        if t in self.world.camps and (not known_only or self.knows_tile(t)):
            return "a camp by the road"
        if self.state.lander and list(t) == list(self.state.lander):
            return "your lander"  # M32: a bunk, its air, its locker
        return ""

    def _leg_name(self, pos) -> str:
        """A place a leg can start or end at: a place with a name, or ground you can tell apart."""
        if tuple(pos) == tuple(self.world.start):
            return "your lander"
        lm = self.world.landmarks.get(tuple(pos))
        if lm is not None and lm.kind != "signpost":
            return self.place_label(tuple(pos))
        if tuple(pos) in self.world.camps:
            return "a camp by the road"
        name = self.place_label(tuple(pos))
        return f"{name} ({self.world.bearing(self.world.start, tuple(pos))} of your lander)" if name else ""

    def _bearings(self, tile, before: set[int], i: int) -> list[str]:
        """mind.py: on each step you may lose your bearings (trees, night, fog) or find them again."""
        st = self.state
        known = mind.recognised(self, tile, before)
        if known:
            if st.unsure:
                st.unsure = 0
                st.last_sure = self._leg_name(tile) or st.last_sure
                return [f"You know where you are again: {known}."]
            return []
        if mind.confusing(self, tile) and mind.drift(self, tile, i):
            st.unsure += 1
            if st.unsure == 1:
                return ["You lose sight of anything you know: you are no longer sure where you are."]
        return []

    def _notice(self, tile) -> list[str]:
        """mind.py: what you note on the way, to find it again: places in sight, and the signs you pass."""
        st = self.state
        out = []
        reach = 1 if self.world.biome_at(*tile) in mind.CANOPY else 3
        for lm in self.world.landmarks.values():
            if math.dist(lm.pos, tile) > reach or lm.pos == tuple(tile):
                continue
            if lm.kind == "signpost":
                if math.dist(lm.pos, tile) <= 1.5 and lm.points_to and f"sign-read:{lm.pos}" not in st.claimed:
                    st.claimed.append(f"sign-read:{lm.pos}")
                    out.append(self._sign_on_way(lm))
                continue
            if mind.knows_place(st, lm.pos):
                continue
            st.knowledge.append(f"noted:{lm.pos[0]},{lm.pos[1]}")
            what = marks.tag("place", f"{lm.pos[0]},{lm.pos[1]}", NOUN.get(lm.kind, lm.kind))
            out.append(f"You note a {what} to the {self.world.bearing(tile, lm.pos)}.")
        lm = self.world.landmarks.get(tuple(tile))
        if lm is not None and lm.kind == "signpost" and lm.points_to and f"sign-read:{lm.pos}" not in st.claimed:
            st.claimed.append(f"sign-read:{lm.pos}")
            out.append(self._sign_on_way(lm))
        return out

    def _sign_on_way(self, lm) -> str:
        """A sign by the way: where it points, and the usual time by the road (if you can read it)."""
        st = self.state
        r = rng.stream(st.event_seed, "sign-way", f"{lm.pos}")
        if r.random() + 0.08 * self.character.mod("Intellect") < 0.45:
            return "You pass a signpost, but its letters mean nothing to you."
        name = self._target_name(lm)
        d = self.world.bearing(lm.pos, lm.points_to)
        x, y = lm.points_to
        if f"gossip:{x},{y}" not in st.knowledge:
            st.knowledge.append(f"gossip:{x},{y}")
        self.learn_road(lm.pos, lm.points_to)
        road = cycle.route(self.world, lm.pos, lm.points_to, lambda t: 1.0 if t in self.world.roads else 6.0)
        hours = sum(cycle.tile_hours(self.world, t) for t in road) if road else 0.0
        if hours:
            mind.note_leg(st, self._leg_name(lm.pos) or "a signpost", name, hours, True, "sign")
            return f"A signpost points {d} to {name}: {mind.say(hours, True)} by the road."
        return f"A signpost points {d} to {name}."

    def _wayside(self, tile, path, cost, i, eager: bool = False) -> tuple[str, int] | None:
        """A village or a camp on the way (Carlo): eat if hungry, and sleep just as long as the rest of the way needs.
        If the way ends in a village you sleep only what gets you there; if not (or you do not know), you sleep until
        rested, unless a rest spot you know further on is within reach."""
        st = self.state
        where = self._rest_spot(tile)
        if not where:
            return None
        if i == len(path) - 1 or eager:  # the way ends here (or you take every rest you find): rest in full
            need = survival.FULL
        else:
            per = survival.energy_hours(st)
            left = cost[-1] - cost[i]
            reach = st.energy * per
            ahead = [cost[j] - cost[i] for j in range(i + 1, len(path) - 1) if self._rest_spot(path[j], known_only=True)]
            if reach >= left * 1.2 or any(h <= reach for h in ahead):
                need = st.energy  # enough for the way, or for the next rest you know of
            elif self._rest_spot(path[-1]):
                need = min(survival.FULL, math.ceil(left * 1.2 / per) + 1)
            else:
                need = survival.FULL
        sleep = max(0, need - st.energy)
        hp_max = self.character.hp_max
        if self.life and st.hp < hp_max * 0.7 and (i == len(path) - 1 or eager):
            sleep = max(sleep, 8)  # M32: hurt, at the end of the way, you take a night in a bed to mend
        hungry = st.food <= 6
        lander = where == "your lander"
        if lander and hungry:  # M32: the lander feeds you from its locker while it lasts
            hungry = st.locker > 0
            if hungry:
                st.locker -= 1
        if not sleep and not hungry:
            return None
        hours = (1 if hungry else 0) + sleep
        if sleep:
            survival.drain(st, sleep, sleeping=True)
            st.energy, st.tired_clock = min(survival.FULL, st.energy + sleep), 0
            if self.life:  # M32: a bed and a roof mend you (the open ground less: _sleep_out)
                st.hp = min(hp_max, st.hp + 2 + sleep // 2)
        if hungry:  # a meal when you wake
            st.food, st.hunger_clock = survival.FULL, 0
        if lander:
            where = "in your lander"
            what = "eat from its locker and sleep" if hungry and sleep else "eat from its locker" if hungry else "sleep"
            left = f"; {st.locker} meal{'s' * (st.locker != 1)} left in it" if hungry else ""
            return f"You stop in your lander to {what}{left}. ({hours}h)", hours
        where = f"in {where}" if where[0].isupper() else f"at {where}"
        what = "eat and sleep" if hungry and sleep else "eat" if hungry else "sleep"
        then = "" if i == len(path) - 1 else ", then go on"
        return f"You stop {where} to {what}{then}. ({hours}h)", hours

    def _pick_food(self, tile, pace: str, picked: set[str]) -> list[str]:
        """Strolling you pick food as you go and eat to stay fed; foraging you also take one of every plant you pass,
        and eat from your pack only what you have more of, or what grows right here."""
        st = self.state
        out: list[str] = []
        here = growing(self.world, self.flora, tuple(tile))
        for p in here:
            name = plant_ref(self.codex, p)
            safe = f"safe:{p.id}" in st.knowledge and p.edible
            if safe and st.food < survival.FULL:
                survival.eat(st, p.food)
                st.hunger_clock = 0
                out.append(f"You pick {name} as you go, and eat.")
            if (pace == "forage" and p.id not in picked and not any(i.get("plant") == p.id for i in st.inventory)
                    and pack.add_item(st, lambda _t: None, pack.food_from_plant(p, st, self.codex), ask=False)):
                picked.add(p.id)
                out.append(f"You take some {name} along.")
        if pace == "forage" and st.food <= 6:
            grows = {p.id for p in here}
            for item in [i for i in st.inventory if i["id"] == "food" and i.get("safe")]:
                same = sum(1 for i in st.inventory if i.get("plant") == item.get("plant") and item.get("plant"))
                if st.food <= 6 and (same > 1 or item.get("plant") in grows):
                    st.inventory.remove(item)
                    survival.eat(st, item["food"])
                    out.append(f"You eat the {items.name(item)}, knowing where to find more.")
        return out

    def _quarry(self, tile) -> cycle.Encounter | None:
        """Hunting as you go: any creature near the way is worth a try (hours, and it can hurt you)."""
        st = self.state
        day = clock.moment(st.turn).day
        for herd, sp, _p in self.herds_near(tile, 2):
            key = f"hunted:{herd.id}:{day}"
            if sp.temperament == "aggressive" or sp.id == "machine" or key in st.claimed or sp.id not in self.species:
                continue
            st.claimed.append(key)
            self.know_species(sp)
            name = self._creature_name(sp)
            return cycle._k("beast", cycle.hunt(self, {"id": f"herd{herd.id}", "species": sp.id}, name))
        return None

    def _sleep_out(self) -> tuple[tuple[str, int], cycle.Encounter | None]:
        """Spent far from any rest: you sleep where it is safest, with what your pack holds; the hours asleep
        draw what prowls (more with hunters about, at night, in the open; less under cover or in a bedroll)."""
        st = self.state
        biome = self.world.biome_at(*self.pos)
        cover = biome in cycle.WOODS
        bedroll = items.bonus(st.inventory, "bedroll")
        hunters = sum(1 for _h, sp, _p in self.herds_near(self.pos, 4) if sp.temperament == "aggressive")
        hours = survival.FULL - st.energy
        fire = items.bonus(st.inventory, "firekit")  # a fire keeps the prowlers off (crafting.py)
        risk = 0.08 + 0.18 * min(hunters, 2) + 0.01 * hours - (0.06 if cover else 0) - (0.06 if bedroll else 0) - (0.08 if fire else 0)
        r = rng.stream(st.event_seed, "sleep-out", str(st.turn), f"{self.pos}")
        how = "under the trees" if cover else "in the lee of a rock" if biome in ("hills", "mountain", "peak") else "in the open"
        if bedroll:
            how += ", rolled in your bedroll"
        if fire:
            how += ", by a small fire"
        survival.drain(st, hours, sleeping=True)
        from . import deeds

        deeds.did(st, "slept_out")
        if r.random() < max(0.03, risk):
            woke = r.randint(1, max(1, hours - 1))
            st.energy, st.tired_clock = min(survival.FULL, st.energy + woke), 0
            return (f"Spent, you lie down {how}.", woke), cycle.woken(self, f"You sleep {woke} hour{'s' * (woke != 1)}.")
        st.energy, st.tired_clock = survival.FULL, 0
        dream = deeds.dream(self) if r.random() < 0.3 else None  # asleep under the sky, the land may speak (deeds.py)
        return (f"Spent, you lie down {how}{',' if bedroll else ''} and sleep {hours} hours. ({hours}h)", hours), dream

    def _far_moves(self, moves: list[Fact]) -> list[Action]:
        """CHOOSE: places you know of but cannot see, and the places your quest asks you to go."""
        out: list[Action] = []
        near = {f.pos for f in moves}
        known = [lm for lm in self.world.landmarks.values()
                 if lm.pos != self.pos and lm.pos not in near and lm.kind != "signpost"
                 and mind.knows_place(self.state, lm.pos)]
        known.sort(key=lambda lm: math.dist(lm.pos, self.pos))
        for lm in known[:6]:
            path = self._plan(lm.pos)
            if path:
                name = f"the ruin of {lm.name}" if lm.kind == "ruin" else f"the stone {lm.name}" if lm.kind == "stone" else lm.name
                way = " by the way you know" if all(self.knows_tile(t) == "walked" for t in path) and not self.state.unsure else ""
                out.append(Action(f"Walk to {name}{way}{self._time_label(path)}", self._travel(lm.pos, name)))
        if self.saga is not None:
            nxt = [n for n in self.saga.open_next() if n.pos and math.dist(n.pos, self.pos) > 1.5 and n.pos not in near]
            for n in sorted(nxt, key=lambda n: math.dist(n.pos, self.pos))[:3]:
                path = self._plan(n.pos)
                if path:
                    out.append(Action(f"Set out to {marks.uncap(n.text)}{self._time_label(path)}",
                                      self._travel(n.pos, "the place")))
        if self.play is not None:
            spots = []
            for hid in self.play.ready():
                h = self.play.q.hows[hid]
                if h.act.pos and math.dist(h.act.pos, self.pos) > questplay.NEAR and h.act.pos not in near:
                    spots.append(h)
            spots.sort(key=lambda h: math.dist(h.act.pos, self.pos))
            for h in spots[:2]:
                path = self._plan(h.act.pos)
                if path:
                    out.append(Action(f"Set out to {marks.uncap(h.text)}{self._h(self._hours(path))}",
                                      self._travel(h.act.pos, "the place")))
        return out

    def _spot(self, tile, herds: dict, plants: dict) -> list[str]:
        """What you see as you pass: herds near the way, plants you walk through (in bloom, in fruit); and what the land
        tells of the beasts you do not see (ecology.py): their tracks and the marks of their ground, the empty grounds of
        herds gone elsewhere for the season, their calls at dawn and dusk. Returns those signs, in words."""
        season = self.season()
        for h, sp, p in self.herds_near(tile, 3):
            if h.id not in herds and sp.temperament != "aggressive":
                name = self._creature_name(sp) if sp.id in self.state.known_species else marks.tag("animal", sp.id, sp.short())
                herds[h.id] = f"{h.count} {cycle.plural(name)} in the {self.world.biome_at(*p)}" if h.count > 1 else f"a {name} in the {self.world.biome_at(*p)}"
        for pl in growing(self.world, self.flora, tile):
            if pl.id not in plants and len(plants) < 4:
                now = self.eco.plant_now(pl.id, season) if self.eco is not None else ""
                if now in ("in bloom", "in fruit") and not biology.can_see(self.world, self.state):
                    now = ""  # M30: its colours lie where your eyes cannot see
                if now and self.codex is not None:
                    self.codex.note(pl.id, f"Seen {now} in {season}.")
                plants[pl.id] = f"{plant_ref(self.codex, pl)}{f' {now}' if now else ''} growing in the {self.world.biome_at(*tile)}"
        return self._signs(tile, herds, season) if self.eco is not None else []

    def _signs(self, tile, herds: dict, season: str) -> list[str]:
        st, c, out = self.state, self.character, []
        period = clock.moment(st.turn).period
        for h in self.herds:
            sp = self.species[h.species]
            ways = self.eco.ways.get(sp.id)
            if ways is None or f"killed:{h.id}" in st.claimed or h.id in herds or f"sign:{h.id}" in herds:
                continue
            ground = cycle.herd_ground(h, season)
            name = self.creature_word(sp)
            r = rng.stream(st.event_seed, "signs", h.id, str(st.turn))
            knows = f"signs:{sp.id}" in st.knowledge
            if math.dist(ground, tile) <= 1.5 and r.random() < 0.35 + 0.08 * c.mod("Perception") + 0.08 * c.mod("Smell") + 0.25 * knows:
                herds[f"sign:{h.id}"] = ""
                self._learn_ways(sp, "signs")
                self._found_den(h, ground)
                out.append(f"You cross {ways.track} and {ways.sign}: the ground of {cycle.plural(name)}" +
                           (", and it is their breeding season." if self.eco.breeding(sp.id, season) else "."))
            elif h.away is not None and season == h.season and math.dist(h.home, tile) <= 1.5 and r.random() < 0.5 + 0.08 * c.mod("Instinct"):
                herds[f"sign:{h.id}"] = ""
                self._learn_ways(sp, "ways")
                d = self.world.bearing(h.home, h.away) or "far"
                out.append(f"The ground of the {cycle.plural(name)} lies empty; old tracks lead off to the {d}: they spend the {season} elsewhere.")
            elif (period in ("dawn", "dusk") and math.dist(ground, tile) <= (7 if biology.senses(self.world, sp, self.eco).hearing == "far" else 5)
                  and cycle.awake(sp, period)  # M30: a thick air carries low calls further
                  and f"call:{h.id}:{st.turn // 24}" not in st.claimed and r.random() < 0.3 + 0.08 * c.mod("Hearing")):
                st.claimed.append(f"call:{h.id}:{st.turn // 24}")
                herds[f"sign:{h.id}"] = ""
                known = f"call:{sp.id}" in st.knowledge or sp.id in st.known_species
                d = self.world.bearing(tile, ground) or "near"
                self._learn_ways(sp, "call")
                out.append(f"From the {d} comes {ways.call}" + (f": {cycle.plural(name)}." if known else ", from something you do not know."))
        return out

    def _learn_ways(self, sp, what: str) -> None:
        """What you learn of a beast's ways goes into the encyclopedia under its name."""
        st = self.state
        key = f"{what}:{sp.id}"
        if key in st.knowledge:
            return
        st.knowledge.append(key)
        ways = self.eco.ways[sp.id]
        eats = self.eco.eats_text(sp.id, lambda p: plant_ref(self.codex, p), lambda a: cycle.plural(self.creature_word(a)))
        line = {"signs": f"Its signs: {ways.track}; its ground is marked by {ways.sign}. {eats}".strip(), "call": f"Its call: {ways.call}.",
                "ways": f"Its herds go to other grounds in {ways.away}." if ways.away else f"It breeds in {ways.breeds}."}[what]
        if self.codex is not None:
            self.codex.add(f"animal:{sp.id}", str(self._creature_name(sp)), line)

    def _found_den(self, herd, ground) -> None:
        """Where a beast lives, found on the land: you can go there, and a quest step that asks for it is done."""
        st = self.state
        for k in (f"den:{herd.species}", f"noted:{ground[0]},{ground[1]}"):
            if k not in st.knowledge:
                st.knowledge.append(k)

    def _spawn_story_creatures(self) -> None:
        """Story creatures (a guardian, silver hunters) appear when you come near their lair."""
        if not self.story:
            return
        done = set(self.state.quest_done)
        for sp in self.story.spawns:
            if sp["after"] not in done or f"defeat|{sp['id']}" in self.state.quest_events:
                continue
            if any(k["id"] == sp["id"] for k in self.state.creatures):
                continue
            if math.dist(self.pos, sp["pos"]) > 4:
                continue
            gx, gy = sp["pos"]
            spots = [t for t in self.world.neighbours(gx, gy) if self.world.walkable(*t) and t != self.pos] or [(gx, gy)]
            self.state.creatures.append(
                {"id": sp["id"], "species": sp["species"], "pos": list(spots[0]), "hp": sp["hp"], "guardian": True}
            )

    def _spawn_travellers(self) -> None:
        self.state.travellers = []
        if not self.world.roads or not self.world.cultures:
            return
        seen = visible_tiles(self.world, self.pos, self._radius())
        road = sorted(t for t in seen if t in self.world.roads and t != self.pos)
        r = rng.stream(self.state.event_seed, "travellers", str(self.state.roll_count))
        if not road or r.random() > 0.35:
            return
        tile = r.choice(road)
        towns = [lm for lm in self.world.landmarks.values() if lm.kind in SETTLEMENTS]
        culture = min(towns, key=lambda lm: math.dist(tile, lm.pos)).culture or 0 if towns else 0
        self.state.travellers.append({"id": f"t{self.state.roll_count}", "kind": r.choice(list(TRAVELLERS)),
                                      "pos": list(tile), "culture": culture})

    def _road_ways(self) -> list[tuple[str, tuple[int, int]]]:
        out, seen_dirs = [], set()
        for n in self.world.neighbours(*self.pos):
            if n in self.world.roads:
                d = self.world.direction_to(self.pos, n)
                if d and d not in seen_dirs:
                    seen_dirs.add(d)
                    out.append((marks.direction(d), n))
        return out[:3]

    def _follow_road(self, first: tuple[int, int]):
        def run() -> Scene | None:
            path, prev, cur = [first], self.pos, first
            for _ in range(ROAD_STEPS - 1):
                if cur in self.world.landmarks:
                    break
                nxt = [n for n in self.world.neighbours(*cur) if n in self.world.roads and n != prev and n not in path]
                if not nxt:
                    break
                # keep going the same way when the road forks
                heading = (cur[0] - prev[0], cur[1] - prev[1])
                nxt.sort(key=lambda n: -((n[0] - cur[0]) * heading[0] + (n[1] - cur[1]) * heading[1]))
                prev, cur = cur, nxt[0]
                path.append(cur)
            moved = 0
            for tile in path:
                if not self.world.walkable(*tile):
                    break
                self.state.pos = list(tile)
                moved += 1
            self.write("You follow the road." if moved > 1 else "You take a few steps along the road.")
            return self._arrive(self._hours(path[:moved], road=True))

        return run

    def _meet(self, tid: str):
        def run() -> Scene | None:
            t = next((t for t in self.state.travellers if t["id"] == tid), None)
            if t is None:
                return None
            self.state.turn += self.act_hours
            self.state.pos = list(t["pos"])
            people = self.world.cultures[t["culture"]].name
            r = rng.stream(self.state.event_seed, "meet", tid)
            self.state.travellers.remove(t)
            if t["kind"] == "caravan" and self.life:
                self.state.hp = min(self.character.hp_max, self.state.hp + 4)
                survival.eat(self.state, 3)
                self.write(f"The {people} merchants share bread and water with you.")
            else:
                self.write(f"The {people} travellers stop to talk.")
            if features.enabled("peoples"):
                c = self.world.cultures[t["culture"]]
                self.write(f"They are {c.look()}. Like all the {c.name}, they {r.choice(c.customs)}.")
            if self.loot:
                pack.teach(self, r, None, 1)
                self.queue_find("traveller", f"meet:{tid}", "They open their packs and offer to trade.")
            else:
                self._rumour(r)
            self.state.rolls, self.state.roll_ptr = [], 0
            self._new_roll()
            return None

        return run

    def _rumour(self, r) -> None:
        unseen = [lm for lm in self.world.landmarks.values()
                  if lm.kind in SETTLEMENTS | {"ruin"} and lm.name not in " ".join(self.state.journal)]
        if unseen and r.random() < 0.7:
            lm = r.choice(unseen)
            d = self.world.bearing(self.pos, lm.pos) or "here"
            what = "the ruin of" if lm.kind == "ruin" else f"the {lm.kind} of"
            self.write(f"They tell you of {what} {lm.name}, to the {d}.")
            self._note(f"Travellers spoke of {what} {lm.name}, to the {d}.")
        else:
            from . import tales

            if tales.events(self.world):  # M34: the folk of this town tell it their way, travellers as outsiders
                from .pack import _teller

                lm = self.world.landmarks.get(self.pos)
                if not tales.tell(self, _teller(self), str(lm.name) if lm is not None else ""):
                    self.write("They have no news you have not heard.")
                return
            line = self._next_history()
            if line:
                self.write(f"They tell an old story: {line}")
                self._note(f"History: {line}")
            else:
                self.write("They have no news you have not heard.")

    def _next_history(self) -> str | None:
        from . import tales

        if tales.events(self.world):
            from .pack import _teller

            lm = self.world.landmarks.get(self.pos)
            i = tales.next_for(self, _teller(self), str(lm.name) if lm is not None else "")
            return self.world.chronicle[i] if i is not None else None
        return next((line for line in self.world.chronicle if f"History: {line}" not in self.state.journal), None)

    def _history(self) -> None:
        from . import tales

        self.state.turn += self.act_hours
        if tales.events(self.world):  # M34: the old ones of this town tell it their way
            from .pack import _teller

            lm = self.world.landmarks.get(self.pos)
            tales.tell(self, _teller(self), str(lm.name) if lm is not None else "", "An old one remembers")
            return
        line = self._next_history()
        if line:
            self.write(f"An old man remembers: {line}")
            self._note(f"History: {line}")

    def _ambush(self) -> Scene | None:
        c = self.character
        for k in self.state.creatures:
            sp = self.species[k["species"]]
            fierce = sp.temperament == "aggressive" or k.get("guardian")
            if not fierce or math.dist(self.pos, k["pos"]) > 2.5:
                continue
            r = rng.stream(self.state.event_seed, "ambush", k["id"], str(self.state.roll_count))
            if r.random() + 0.07 * c.mod("Stealth") < 0.35:
                return CombatScene(self.state, self.write, k, sp, self, ambush=True)
        return None

    def _creature(self, cid: str) -> dict | None:
        return next((k for k in self.state.creatures if k["id"] == cid), None)

    def _observe(self, cid: str):
        def run() -> None:
            k = self._creature(cid)
            if k is None:
                return
            sp = self.species[k["species"]]
            self.state.turn += self.act_hours
            r = rng.stream(self.state.event_seed, "observe", cid, str(self.state.roll_count))
            if r.random() + 0.07 * self.character.mod("Perception") >= 0.4:
                self.state.known_species.append(sp.id)
                name = self._creature_name(sp)
                when = sp.active if sp.active != "any" else "day and night"
                if self.codex is not None:
                    self.codex.add(f"animal:{sp.id}", name.capitalize(), f"{sp.look().capitalize()}; {sp.temperament}; active by {when}.")
                    self.write(f"You watch it closely: {sp.look()}. It seems {sp.temperament}. "
                               f"The {self.codex.race} word for it comes to you: {name}.")
                else:
                    self._note(f"The {sp.name}: {sp.look()}, {sp.temperament}, active by {when}.")
                    self.write(f"You watch it closely: {sp.look()}. It seems {sp.temperament}. You will remember it as the {sp.name}.")
            else:
                self.write("You watch, but it keeps to the shadows and you learn little.")

        return run

    def _approach(self, cid: str):
        def run() -> Scene | None:
            k = self._creature(cid)
            if k is None:
                return None
            sp = self.species[k["species"]]
            target = (k["pos"][0], k["pos"][1])
            path, cur = [], self.pos
            for _ in range(TRAVEL_STEPS):
                if math.dist(cur, target) <= 1.5:
                    break
                options = [t for t in self.world.neighbours(*cur) if self.world.walkable(*t) and t != target]
                if not options:
                    break
                nxt = min(options, key=lambda t: math.dist(t, target))
                if math.dist(nxt, target) >= math.dist(cur, target):
                    break
                path.append(nxt)
                cur = nxt
            moved = 0
            for tile in path:
                if not self._step_ok(tile):
                    self.write("The slope is too steep here. You slip back and have to stop.")
                    break
                self.state.pos = list(tile)
                moved += 1
            self.state.turn += self._hours(path[:moved]) if moved else 1
            r = rng.stream(self.state.event_seed, "approach", cid, str(self.state.turn))
            sneaky = r.random() + 0.08 * self.character.mod("Stealth")
            if sp.temperament == "skittish" and sneaky < 0.6:
                self.write(f"The {sp.short()} notices you and bolts away.")
                self.state.creatures.remove(k)
            elif sp.temperament == "aggressive" and sneaky < 0.5:
                self.state.rolls, self.state.roll_ptr = [], 0
                self._new_roll()
                return CombatScene(self.state, self.write, k, sp, self, ambush=True)
            else:
                self.write(f"You creep closer to the {sp.short()}.")
            self.state.rolls, self.state.roll_ptr = [], 0
            self._new_roll()
            if k in self.state.creatures:  # you are watching it: it stays in the view, whatever the roll
                fid = f"creature:{k['id']}"
                ids = self.state.rolls[-1]["facts"]
                if fid not in ids and any(f.id == fid for f in self._facts()):
                    ids.append(fid)
            return None

        return run

    def _attack(self, cid: str):
        def run() -> Scene | None:
            k = self._creature(cid)
            if k is None:
                return None
            return CombatScene(self.state, self.write, k, self.species[k["species"]], self, ambush=False)

        return run

    def _talk(self) -> None:
        lm = self.world.landmarks.get(self.pos)
        if lm is None:
            return
        self.state.turn += self.act_hours
        before = len(self.state.quest_done)
        self.notify("talk", quest.key(self.pos))
        if len(self.state.quest_done) > before:
            return
        r = rng.stream(self.state.event_seed, "talk", str(self.state.turn))
        from .sim import play as sim_play

        for line in sim_play.square(self):  # M42: what people here are really saying
            self.write(line)
        if self.loot:
            self.state.claimed.append(self._talk_key())
            kin = 0.1 if self._kin(lm) else 0.0
            count = 1 + (r.random() + 0.08 * self.character.mod("Presence") + 0.05 * self.state.reputation + kin >= 0.6)
            if not pack.teach(self, r, lm.name, count, self._speaker(lm, r)):
                self.write("They have nothing to tell you that you do not already know.")
            return
        if r.random() + 0.08 * self.character.mod("Presence") + 0.05 * self.state.reputation < 0.45:
            self.write(f"The {FOLK.get(lm.kind, 'locals')} answer politely, but tell you nothing of use.")
            return
        ruins = [x for x in self.world.landmarks.values() if x.kind == "ruin" and f"Found the ruin {x.name}." not in self.state.journal]
        if not ruins:
            self.write("They have no more stories you have not heard.")
            return
        ruin = min(ruins, key=lambda x: math.dist(self.pos, x.pos))
        d = self.world.bearing(self.pos, ruin.pos)
        self.write(f"An old woman tells you of the ruin of {ruin.name}, somewhere to the {d}. Nobody goes there anymore.")
        self._note(f"In {lm.name} they speak of the ruin {ruin.name}, to the {d}.")

    def _inn(self) -> None:
        hours = clock.hours_until(self.state.turn, 8) if features.enabled("time") else REST_TURNS
        self.state.turn += hours
        self.state.attention = self.character.attention_max
        self.state.hp = self.character.hp_max
        if self.survive:
            self._slept = hours
            self.state.energy = survival.FULL
            self.state.food = survival.FULL
            self.write("You eat a hot meal and sleep in a real bed for the first time since you landed.")
        else:
            self.write("You sleep in a real bed for the first time since you landed.")
        self.state.rolls, self.state.roll_ptr = [], 0
        self._new_roll()

    def _step_ok(self, tile: tuple[int, int]) -> bool:
        """Entering steep ground takes an Agility roll."""
        biome = self.world.biome_at(*tile)
        if biome not in STEEP:
            return True
        r = rng.stream(self.state.event_seed, "climb", str(self.state.turn), f"{tile}")
        rope = items.bonus(self.state.inventory, "rope") / 100
        return r.random() + 0.07 * self.character.mod("Agility") + rope >= STEEP[biome]

    def _walk(self, path: list[tuple[int, int]]) -> Scene | None:
        if self.cycle:
            return self._journey(path)
        moved = 0
        slipped = False
        for tile in path:
            if not self.world.walkable(*tile):
                break
            if not self._step_ok(tile):
                self.write("The slope is too steep here. You slip back and have to stop.")
                slipped = True
                fall = rng.stream(self.state.event_seed, "fall", str(self.state.turn)).random() < 0.5
                if fall and self.world.planet and self.world.planet.gravity > 1.25 and self.life:
                    self.state.hp -= 2
                    self.write("In this gravity the fall hurts.")
                    if self.state.hp <= 0:
                        self.state.hp, self.state.over = 0, True
                        self.state.journal.append("Killed by a fall.")
                break
            self.state.pos = list(tile)
            moved += 1
        if moved == 0:
            if not slipped:
                self.write("You cannot find a way forward.")
            self.state.turn += 1
            return None
        walked = path[:moved]
        if self.survive:
            rough = sum(1 for t in walked if self.world.biome_at(*t) in ROUGH)
            heavy = self.world.planet is not None and self.world.planet.gravity > 1.25
            self.state.tired_clock += rough + (len(walked) // 2 if heavy else 0)  # hard ground and heavy limbs tire you
        dest, self._dest_name = getattr(self, "_dest_name", ""), ""
        if dest and self.survive:
            arrived = len(walked) == len(path)
            self.write(f"You reach {dest}." if arrived else f"You head for {dest} and stop on the way.")
        else:
            self.write("You walk on." if moved > 1 else "You take a few careful steps.")
        return self._arrive(self._hours(walked))

    def _travel(self, target: tuple[int, int], dest: str = "", way: list[tuple[int, int]] | None = None):
        """Go to `target` by the quickest way you know, or by `way` (a road you follow)."""
        def run() -> Scene | None:
            self._dest_name = dest
            if self.cycle:
                path = list(way) if way else self._plan(target)
                if path:
                    return PaceScene(self, path, dest)  # CHOOSE: where, then how (Carlo)
            return self._walk(self._plan(target))

        return run

    def _follow_river(self, direction: int):
        def run() -> Scene | None:
            steps = self._river_steps(direction)
            if not steps:
                self.write("The river goes no further this way.")
                return None
            return self._walk(steps)

        return run

    def _wander(self) -> Scene | None:
        r = rng.stream(self.state.event_seed, "wander", str(self.state.turn))
        x, y = self.pos
        ways = [(x + dx, y + dy) for dx, dy in DIRS.values() if self.world.inside(x + dx, y + dy)]  # never off the edge of the map
        if not ways:
            return None
        t = r.choice(ways)
        self._dest_name = f"the {self.world.biome_at(*t)} to the {self.world.bearing(self.pos, t)}"
        return self._walk([t])

    def _inspect(self) -> Scene | None:
        lm = self.world.landmarks.get(self.pos)
        if lm is None:
            return None
        c = self.character
        r = rng.stream(self.state.event_seed, "inspect", f"{lm.pos}", str(self.state.turn))
        self.state.turn += self.act_hours
        lang = self.world.language_of(lm)
        if lm.kind == "signpost":
            text = lang.translate(lm.inscription)
            self.write(f'The arm reads: "{text}".')
            known = any(marks.plain(line).startswith("A signpost points") and marks.plain(line).endswith(f"{self._target_name(lm)!s}.")
                        for line in self.state.journal)
            if known or r.random() + 0.08 * c.mod("Intellect") >= 0.5:
                d = self.world.bearing(lm.pos, lm.points_to) if lm.points_to else "nowhere"
                name = self._target_name(lm)
                kind = lm.inscription[0] if lm.inscription else "ruin"
                self.write(f"You puzzle it out: it points {d}, toward a {kind} called {name}.")
                self._note(f"A signpost points {d} toward the {kind} {name}.")
                if self.cycle and lm.points_to:
                    x, y = lm.points_to
                    if f"gossip:{x},{y}" not in self.state.knowledge:
                        self.state.knowledge.append(f"gossip:{x},{y}")
                    if self.learn_road(lm.pos, lm.points_to):
                        self.write(f"Scratched under the letters is the way there: you will know the road to {name}.")
                self.notify("read", quest.key(lm.pos))
            else:
                self.write("The letters mean nothing to you yet.")
        elif lm.kind == "stone":
            words = lang.translate(["stone", lm.name.lower(), "remember"])
            self.write(f'Worn marks circle the stone: "{words}".')
            if r.random() + 0.08 * c.mod("Intellect") >= 0.6:
                self.write(f"You recognise a name among them: {lm.name}.")
                self._note(f"A standing stone bears the name {lm.name}.")
                self.notify("decipher", quest.key(lm.pos))
            else:
                self.write("Whatever it remembers, it keeps to itself.")
        else:
            if r.random() + 0.05 * c.mod("Perception") + 0.05 * c.mod("Luck") >= 0.55:
                if lm.ancient:
                    self.write(f"Under the rubble you find a carved lintel. One word repeats on it: {lm.name}.")
                else:
                    self.write(f"Under the ash you find a burnt sign. {lm.story}")
                self._note(f"Found the ruin {lm.name}.")
                before = len(self.state.quest_done)
                self.notify("search", quest.key(lm.pos))
                if len(self.state.quest_done) > before:
                    self.state.claimed.append(f"ruin:{lm.pos}")  # the quest reward replaces the ruin's
                    return None
                if self.loot:
                    self.queue_find("ruin", f"ruin:{lm.pos}", "Under the rubble lies a cache, untouched for years.")
                    return None
                if self.life:
                    self.write("Behind the lintel, something old and humming is waiting for you.")
                    return reward_scene(self.state, self.write, "ruin", f"ruin:{lm.pos}", self)
            else:
                self.write("You search the rubble but find only dust and broken stone.")
        return None

    def _gift(self, source: str, key: str, food: bool = True) -> None:
        """Loot from a place or people: a rolled item, and food from a settlement."""
        r = rng.stream(self.state.event_seed, "loot", key)
        item = items.roll_item(source, r, max(0, self.character.mod("Luck")))
        got = [item]
        if food and item["id"] != "rations":
            got.insert(0, items.make("rations", "common"))
        names = []
        for it in got:
            if pack.add_item(self.state, self.write, it):
                names.append(items.with_article(it))
        if names:
            giver = {"village": "They give you", "ruin": "Among the rubble you find", "traveller": "They trade you"}[source]
            self.write(f"{giver} {' and '.join(names)}.")

    def _target_name(self, lm) -> str:
        target = self.world.landmarks.get(lm.points_to) if lm.points_to else None
        return target.name if target else "?"

    def _note(self, line: str) -> None:
        if line not in self.state.journal:
            self.state.journal.append(line)


ENDING_TITLES = {
    "wake": "Herald", "silence": "Keeper", "rewrite": "Archivist",
    "shatter": "Liberator", "command": "Envoy", "restore": "Reconciler", "keep": "Keeper",
    "peace": "Peacemaker", "truth": "Truthteller", "side": "Champion",
    "trophy": "Slayer", "feast": "Provider", "rites": "Ritualist", "mended": "Mender",
}
EPITHETS = {
    "Vigor": "the Strong", "Agility": "the Swift", "Perception": "the Watchful", "Intellect": "the Learned",
    "Presence": "the Beloved", "Luck": "the Lucky", "Attention": "the Patient", "Stealth": "the Unseen",
    "Endurance": "the Tireless", "Hearing": "the Listener", "Smell": "the Keen-Nosed", "Instinct": "the Wary",
    "Memory": "the Rememberer", "Tongues": "of Many Tongues", "Craft": "the Maker", "Empathy": "the Kind",
    "Courage": "the Bold", "Calm": "the Still",
}


def title_for(state: RunState, ending: str) -> str:
    """A title from the ending and the build: what kind of explorer the run made."""
    assert state.character is not None
    c = Character.from_dict(state.character)
    defeats = sum(line.startswith("Defeated") for line in state.journal)
    if defeats >= 5:
        epithet = "Beastbane"
    elif len(state.known_species) >= 5:
        epithet = "the Naturalist"
    elif sum(1 for card in c.cards if card["id"] in ("berserker", "gambler")) >= 2:
        epithet = "the Cursed"
    else:
        best = max(c.stats, key=lambda k: (c.stats[k], k))
        epithet = EPITHETS[best]
    return f"{ENDING_TITLES[ending]} {epithet}"


class EndingScene(Scene):
    def __init__(self, state: RunState, write: Write, world: World, back: Scene) -> None:
        super().__init__(state, write)
        self.world = world
        self.back = back

    def header(self) -> str:
        return f"[{self.story.stage}]"

    def describe(self) -> str:
        return self.story.finale

    @property
    def story(self) -> quest.Story:
        story = getattr(self.back, "story", None)
        assert story is not None
        return story

    def actions(self) -> list[Action]:
        stats = self.back.character.stats
        return [
            Action(c.label, self._end(c))
            for c in self.story.choices
            if c.needs is None or stats[c.needs[0]] >= c.needs[1]
        ]

    def _end(self, choice: quest.Choice):
        def run() -> None:
            ending = choice.key
            self.state.ending = ending
            self.state.title = title_for(self.state, ending)
            day = clock.moment(self.state.turn).day
            self.write(choice.text)
            self.write(f"After {day} days on {self.world.name}, your avatar earns a title: {self.state.title}.")
            self.state.journal.append(f"Ending: {ending}. Title: {self.state.title}.")
            self.state.over = True

        return run


class BeamScene(Scene):
    """Giving up a landing: the body goes back to the ship and keeps what it had, but nothing of this landing."""

    def __init__(self, back: WorldScene) -> None:
        super().__init__(back.state, back.write)
        self.back = back

    def header(self) -> str:
        return "[Calling the ship]"

    def describe(self) -> str:
        return ("The ship can lift you out now. This body goes back to the cradle as it was when it landed, with its "
                "titles; everything this landing gave you, and all you did here, is lost.")

    def actions(self) -> list[Action]:
        return [Action("Beam up and give up this landing", self._beam), Action("Stay on the planet", lambda: self.back)]

    def _beam(self) -> Scene:
        st = self.state
        self.write("A column of light comes down around you, and the planet falls away.")
        st.over, st.ending = True, "recalled"
        st.journal.append("Called the ship and gave up the landing.")
        return self.back


class PaceScene(Scene):
    """CHOOSE, second half: how you go there (cycle.PACES)."""

    def __init__(self, back: WorldScene, path: list[tuple[int, int]], dest: str, way: str = "") -> None:
        super().__init__(back.state, back.write)
        self.back, self.path, self.dest = back, path, dest
        self.way = way  # M36: "" the quickest way, else which other way this is
        self.others: list[tuple[str, list]] = []
        if plan.on() and not way and path and all(back.world.walkable(*t) for t in path):
            target = tuple(path[-1])
            safe = plan.safer(back, target, path)
            if safe:
                self.others.append(("the safer way", safe))
            rest = plan.by_rest(back, target, path)
            if rest:
                self.others.append((f"the way by {rest[0]}", rest[1]))

    def header(self) -> str:
        return f"== CHOOSE ==\n[The way to {self.dest or 'the place'}]"

    def describe(self) -> str:
        text = f"How do you go to {self.dest or 'the place'}" + (f", by {self.way}?" if self.way else "?")
        if plan.on() and self.path:
            text += "\n" + "\n".join(plan.card(self.back, self.path))
        return text

    def _other(self, name: str, path):
        return lambda: PaceScene(self.back, path, self.dest, way=name)

    def actions(self) -> list[Action]:
        base = self.back._hours(self.path)
        out = []
        dead = mysteries.dead(self.back.world)
        ws = self.back
        target = tuple(self.path[-1]) if self.path else ws.pos
        over = [(pid, label, what, p) for pid, label, what, p in fluids.ways(ws, self.path, target)]  # M29: by liquid, by air
        wet = any(not ws.world.walkable(*t) for t in self.path)
        for pid, label, what, p in over:
            h, prev = 0.0, ws.pos
            for t in p:
                h += cycle.tile_hours(ws.world, t) * (ws.walk_factor(t) if ws.world.walkable(*t) else 1.0) * math.dist(prev, t) * \
                    (transport.factor(ws, t, pid) if pid == "ferry" else fluids.factor(ws, t, pid))
                prev = t
            out.append(Action(f"{label} (about {max(1, round(h))}h): {what}", self._go(pid, p)))
        if wet:  # the way crosses the liquid: on foot it cannot be done
            out.append(Action("Choose another place", lambda: self.back))
            return out
        for pid, (name, slow, what) in cycle.PACES.items():
            if dead and pid in ("forage", "hunt"):  # M19: nothing out there to eat or to hunt for meat
                continue
            if dead and pid == "stroll":
                what = "slower; you rest whenever you can"
            if pid in transport.PACES or pid in fluids.PACES:
                continue  # offered below, when you have one or there is one to take
            when = mind.say(*mind.guess(self.back, self.path, slow)) if mind.on() else f"{max(1, math.ceil(base * slow))}h"
            out.append(Action(f"{name} ({when}): {what}", self._go(pid)))
        out = out[:len(over)] + self._carried() + out[len(over):]
        for name, path in self.others:  # M36: the other ways there, told by what they avoid or where they rest
            hours, exact = mind.guess(self.back, path)
            d = plan.risks(self.back, path)
            what = ("dangers you know of: " + "; ".join(d)) if d else "no danger you know of"
            out.append(Action(f"Look at {name} ({marks.plain(mind.say(hours, exact))}): {what}", self._other(name, path)))
        if self.way:
            out.append(Action("Look at the quickest way again", lambda: PaceScene(self.back, self.back._plan(tuple(self.path[-1])), self.dest)))
        out.append(Action("Choose another place", lambda: self.back))
        return out

    def _carried(self) -> list[Action]:
        """M21: ride, drive, or pay a fare (transport.py)."""
        ws, st = self.back, self.state
        dest_lm = ws.world.landmarks.get(tuple(self.path[-1])) if self.path else None
        ways = []
        if st.mount and transport.mount_of(ws) is not None:
            ways.append(("ride", f"Ride your {transport.mount_word(ws)}", cycle.PACES["ride"][2]))
        if st.vehicle:
            v = st.vehicle
            dry = v.get("fuel_need") and v.get("fuel", 0) <= 0
            ways.append(("drive", f"Drive the {v['name']}", "its tank is dry: you would push it" if dry else cycle.PACES["drive"][2]))
        for sid in transport.services(ws, self.path, dest_lm):
            label, what = transport.SERVICES[sid][0], transport.SERVICES[sid][1]
            c = transport._people(ws, ws.world.landmarks.get(ws.pos))
            ways.append((sid, label.format(P=c.name if c else "locals"), f"{what}; {transport.fare_text(ws, sid, self.path)}"))
        out = []
        p0 = ws.pos
        for pid, label, what in ways:
            h, prev = 0.0, p0
            for t in self.path:
                h += cycle.tile_hours(ws.world, t) * ws.walk_factor(t) * math.dist(prev, t) * transport.factor(ws, t, pid)
                prev = t
            out.append(Action(f"{label} (about {max(1, round(h))}h): {what}", self._go(pid)))
        return out

    def _go(self, pace: str, path=None):
        path = path or self.path

        def run() -> Scene:
            if not transport.board(self.back, pace, self.dest or "the place", path):  # a fare is paid before you go
                return self
            self.state.pace = pace
            self.back._dest_name = self.dest
            return self.back._then_resume(lambda: self.back._walk(path))() or self.back

        return run
