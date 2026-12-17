"""The ship between runs: choose a planet (new or visited) and an avatar (new or worn before).

After a run ends, the ship records what happened: the avatar's title and
standing on the planet, what the planet remembers, how much of it is done.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from . import rng
from .character import Character
from .fauna import generate_species
from .game import Action, Scene, Write
from .profile import Avatar, PlanetRecord, Profile, save_profile
from .quest import ARCS, places
from .save import load_run, save_run
from .scenes import CreationScene, land, start_scene
from .state import RunState
from .world import World

SIDE_QUESTS = ("bounty", "old_stone")
# The workshop: what credits buy, for every landing after (id, name, cost, what it does)
UNLOCKS = [
    ("rations", "Ration locker", 4, "land with two more ration packs"),
    ("scanner", "Town scanner", 6, "the ship marks the nearest town before you land"),
    ("rerolls", "Second look", 8, "two more rerolls for finds each run"),
    ("medbay", "Cradle medbay", 10, "every body you grow is a little tougher (+2 health)"),
    ("stabilisers", "Lander stabilisers", 12, "landings are steadier (+2 on the landing roll)"),
]


def recap(state: RunState) -> list[tuple[str, int]]:
    """Credits for a run, counted after it: never earned inside the story (Carlo, 2026-12-16)."""
    out = []
    if state.ending == "recalled":
        return out  # giving up a landing loses all it gave you
    steps = len(state.saga_cleared)
    if steps:
        out.append((f"Steps of the quest: {steps}", steps))
    if state.ending == "mended":
        out.append(("The quest done", 10))
    elif state.ending == "failed":
        out.append(("Seen through to the end", 2))
    days = state.turn // 24
    if days >= 5:
        out.append((f"Days on the planet: {days}", days // 5))
    species = len([s for s in state.known_species if s != "machine"])
    if species >= 3:
        out.append((f"Creatures known: {species}", species // 3))
    places = len([k for k in state.codex if k.startswith("place:")])
    if places >= 2:
        out.append((f"Places reached: {places}", places // 2))
    return out
ENDING_VERBS = {
    "wake": "woke the signal", "silence": "silenced the signal", "rewrite": "rewrote the signal",
    "shatter": "shattered the spire", "command": "set the silver hunters to guard the village",
    "restore": "sang the spire back to life", "keep": "left the spire silent",
    "peace": "made two peoples swear peace", "truth": "told two peoples the truth of an old fire",
    "side": "took a side in an old feud", "trophy": "hung a beast's skull over a gate",
    "feast": "fed a village with the beast that hunted it", "rites": "buried a beast with the rites of its hunters",
    "mended": "mended what was broken", "failed": "found no way left",
    "recalled": "called the ship and gave up", "faded": "faded away when its days ran out",
}


def completion(world: World, record: PlanetRecord | None) -> tuple[int, int]:
    """Things to do on a planet: every story, every ruin, stone and species, the side quests."""
    pl = places(world)
    total = len(ARCS) + len(pl.ruins) + len(pl.stones) + len(generate_species(world)) + len(SIDE_QUESTS)
    if record is None:
        return 0, total
    f = record.found
    done = sum(min(len(f.get(k, [])), cap) for k, cap in (
        ("arcs", len(ARCS)), ("ruins", len(pl.ruins)), ("stones", len(pl.stones)),
        ("species", 10), ("sides", len(SIDE_QUESTS)),
    ))
    return done, total


def record_run(profile: Profile, state: RunState, world: World, arc: str | None) -> None:
    record = profile.planet(state.build_seed)
    if record is None:
        record = PlanetRecord(state.build_seed, world.name)
        profile.planets.append(record)
    record.visits += 1
    if state.settled.get("key") and state.settled["key"] not in record.done:
        record.done.append(state.settled["key"])
        if state.settled.get("news"):
            record.news.append(state.settled["news"])
    record.history.append({
        "avatar": state.avatar_id, "ending": state.ending, "arc": arc, "title": state.title,
        "quests": list(state.quest_done), "days": state.turn // 24 + 1,
    })
    if state.ending and arc:
        record.add_found("arcs", [arc])
    record.add_found("ruins", [e.split("|")[1] for e in state.quest_events if e.startswith("search|")])
    record.add_found("stones", [e.split("|")[1] for e in state.quest_events if e.startswith("decipher|")])
    record.add_found("species", [s for s in state.known_species if s != "machine"])
    record.add_found("sides", [q for q in state.quest_done if q in SIDE_QUESTS])
    avatar = profile.avatar(state.avatar_id)
    if avatar and (state.ending == "faded" or (state.hp <= 0 and state.ending != "recalled")):
        profile.lose(avatar)  # dead or faded: gone for good, never worn or grown again
    if avatar and state.ending == "recalled":
        avatar.runs += 1
        return  # back in the cradle as it landed: nothing of this landing stays
    if avatar:
        avatar.runs += 1
        if state.title and state.title not in avatar.titles:
            avatar.titles.append(state.title)
        if state.earned and all(t.get("name") != state.earned.get("name") for t in avatar.tags):
            avatar.tags.append(dict(state.earned))
        gain = sum(q in state.quest_done for q in ("elder", "bounty", "old_stone"))
        key = str(state.build_seed)
        avatar.reputation[key] = avatar.reputation.get(key, 0) + gain


class ShipScene(Scene):
    in_run = False

    def __init__(
        self, profile: Profile, profile_path: Path, run_path: Path, write: Write,
        new_seed: Callable[[], int] = rng.new_seed,
    ) -> None:
        super().__init__(None, write)  # type: ignore[arg-type]
        self.profile = profile
        self.profile_path = profile_path
        self.run_path = run_path
        self.new_seed = new_seed
        self.quit = False

    def header(self) -> str:
        return "[Aboard your ship]"

    def _pending_run(self) -> RunState | None:
        if not self.run_path.exists():
            return None
        state = load_run(self.run_path)
        return None if state.over else state

    def describe(self) -> str:
        lines = ["Stars turn slowly past the viewport. The ship's log is open."]
        if self.profile.planets:
            lines.append("Planets visited:")
            for p in self.profile.planets:
                done, total = completion(World(p.seed), p)
                lines.append(f"  {p.name}: {p.visits} visit(s), {100 * done // total}% explored")
        else:
            lines.append("No planet visited yet.")
        if any(not a.lost for a in self.profile.avatars):
            lines.append("Avatars in the cradle:")
            for a in [a for a in self.profile.avatars if not a.lost]:
                titles = ", ".join(t["name"] for t in a.tags) or ", ".join(a.titles) or "no titles"
                lines.append(f"  {a.name}, one of the {a.race}: {titles}")
        lines.append(f"Credits: {self.profile.credits}." + (f" Fitted: {', '.join(u[1] for u in UNLOCKS if u[0] in self.profile.unlocks)}."
                                                             if self.profile.unlocks else ""))
        pending = self._pending_run()
        if pending:
            lines.append(f"A landing is still in progress on {World(pending.build_seed).name}.")
        return "\n".join(lines)

    def actions(self) -> list[Action]:
        out = []
        pending = self._pending_run()
        if pending:
            out.append(Action(f"Resume the landing on {World(pending.build_seed).name}", self._resume(pending)))
        out.append(Action("Set course for a new planet", self._go(None)))
        for p in self.profile.planets[-6:]:
            done, total = completion(World(p.seed), p)
            out.append(Action(f"Return to {p.name} ({100 * done // total}% explored)", self._go(p.seed)))
        if any(u[0] not in self.profile.unlocks for u in UNLOCKS):
            out.append(Action("Visit the workshop", lambda: WorkshopScene(self)))
        out.append(Action("Leave the ship for now (quit)", self._leave))
        return out

    def _resume(self, state: RunState):
        def run() -> Scene:
            return start_scene(state, self.write)

        return run

    def _go(self, seed: int | None):
        def run() -> Scene:
            return AvatarScene(self, seed if seed is not None else self.new_seed())

        return run

    def _leave(self) -> None:
        save_profile(self.profile, self.profile_path)
        self.write("The ship drifts on. Until next time.")
        self.quit = True


class WorkshopScene(Scene):
    """Spend credits on things every later landing gets."""

    in_run = False

    def __init__(self, ship: ShipScene) -> None:
        super().__init__(None, ship.write)  # type: ignore[arg-type]
        self.ship = ship

    def header(self) -> str:
        return "[The workshop]"

    def describe(self) -> str:
        p = self.ship.profile
        lines = [f"You have {p.credits} credits."]
        for uid, name, cost, what in UNLOCKS:
            lines.append(f"  {name} ({'fitted' if uid in p.unlocks else f'{cost} credits'}): {what}.")
        return "\n".join(lines)

    def actions(self) -> list[Action]:
        p = self.ship.profile
        out = [Action(f"Fit the {name} ({cost} credits)", self._buy(uid, cost))
               for uid, name, cost, _ in UNLOCKS if uid not in p.unlocks and cost <= p.credits]
        out.append(Action("Back to the bridge", lambda: self.ship))
        return out

    def _buy(self, uid: str, cost: int):
        def run() -> Scene:
            p = self.ship.profile
            p.credits -= cost
            p.unlocks.append(uid)
            save_profile(p, self.ship.profile_path)
            self.write("The work is done. It will be there at every landing.")
            return self

        return run


class AvatarScene(Scene):
    in_run = False

    def __init__(self, ship: ShipScene, seed: int) -> None:
        super().__init__(None, ship.write)  # type: ignore[arg-type]
        self.ship = ship
        self.seed = seed
        self.world = World(seed)
        self.record = ship.profile.planet(seed)
        self._looked: set[str] = set()  # avatars whose people were looked for on known planets

    def header(self) -> str:
        return f"[In orbit above {self.world.name}]"

    def describe(self) -> str:
        lines = [f"{self.world.name} turns below you, blue and green and grey."]
        if self.record:
            for h in self.record.history[-3:]:
                who = self.ship.profile.avatar(h.get("avatar"))
                name = who.name if who else "someone"
                did = ENDING_VERBS.get(h.get("ending") or "", "did not come back")
                lines.append(f"Log: {name} {did} here, after {h.get('days', '?')} days.")
        else:
            lines.append("Nobody from your ship has ever been down there.")
        alive = [a for a in self.ship.profile.avatars if not a.lost]
        if alive:
            lines += ["", "Bodies waiting in the cradle:"]
            for a in alive:
                lines.append(f"- {a.name}, one of the {a.race}: {a.character().looks()}.")
                if self._race_text(a):
                    lines.append(f"  {self._race_text(a)}")
                titles = ", ".join(t["name"] for t in a.tags) or ", ".join(a.titles)
                if titles:
                    lines.append(f"  Titles: {titles}.")
            lines.append("")
            lines.append("Or grow a new body: you will choose among the peoples of this planet, then among three bodies.")
        lines.append("Which avatar will you wear?")
        return "\n".join(lines)

    def _race_text(self, a: Avatar) -> str:
        """What the avatar's people are like: kept since it was grown, or found again on a planet the ship knows."""
        if not a.race_text and a.id not in self._looked:
            self._looked.add(a.id)
            worlds = [self.world] + [World(p.seed) for p in self.ship.profile.planets if p.seed != self.seed]
            for w in worlds:
                race = next((c.race for c in w.cultures if c.race.name == a.race), None)
                if race is not None:
                    a.race_text = race.description()
                    save_profile(self.ship.profile, self.ship.profile_path)
                    break
        return a.race_text

    def actions(self) -> list[Action]:
        out = [Action("Grow a new avatar", self._new)]
        for a in [a for a in self.ship.profile.avatars if not a.lost]:
            rep = a.reputation.get(str(self.seed), 0)
            known = f", known here ({rep})" if rep else ""
            titles = ", ".join(t["name"] for t in a.tags) or ", ".join(a.titles) or "no titles"
            out.append(Action(f"Wear {a.name} ({titles}{known})", self._wear(a)))
        out.append(Action("Back to the bridge", lambda: self.ship))
        return out

    def _state(self) -> RunState:
        history = self.record.endings() if self.record else []
        return RunState(build_seed=self.seed, event_seed=self.ship.new_seed(), planet_history=history,
                        planet_done=list(self.record.done) if self.record else [],
                        planet_news=list(self.record.news) if self.record else [],
                        unlocks=list(self.ship.profile.unlocks))

    def _new(self) -> Scene:
        state = self._state()

        def created(character: Character) -> None:
            avatar = self.ship.profile.new_avatar(character)
            race = next((c.race for c in self.world.cultures if c.race.name == character.race), None)
            avatar.race_text = race.description() if race is not None else ""
            state.avatar_id = avatar.id
            save_profile(self.ship.profile, self.ship.profile_path)

        save_run(state, self.ship.run_path)
        return CreationScene(state, self.write, self.world, on_created=created, forbidden=set(self.ship.profile.lost_bodies))

    def _wear(self, avatar: Avatar):
        def run() -> Scene:
            state = self._state()
            c = avatar.character()
            state.character = c.to_dict()
            state.avatar_id = avatar.id
            state.titles = [dict(t) for t in avatar.tags]
            state.reputation = avatar.reputation.get(str(self.seed), 0)
            state.pos = list(self.world.start)
            state.attention = c.attention_max
            state.journal.append(f"Landed on {self.world.name} wearing {avatar.name} again.")
            save_run(state, self.ship.run_path)
            return land(state, self.write, self.world)

        return run


def after_run(ship: ShipScene, state: RunState) -> Scene:
    """Back aboard: record the run, clear the landing, show the bridge."""
    world = World(state.build_seed)
    arc = None
    if state.ending:
        from .quest import generate

        arc = generate(world, generate_species(world), state.event_seed, state.planet_history).arc
    record_run(ship.profile, state, world, arc)
    save_profile(ship.profile, ship.profile_path)
    if ship.run_path.exists():
        ship.run_path.unlink()
    ship.write("\n== RECAP ==")
    gained = recap(state)
    for line, n in gained:
        ship.write(f"  {line}: +{n}")
    total = sum(n for _, n in gained)
    ship.profile.credits += total
    ship.write(f"Credits earned: {total}. You have {ship.profile.credits}.")
    save_profile(ship.profile, ship.profile_path)
    avatar = ship.profile.avatar(state.avatar_id)
    if avatar and state.ending == "faded":
        ship.write(f"{avatar.name}'s place in the cradle is empty. That body is gone for good.")
    elif avatar and state.ending == "recalled":
        ship.write(f"{avatar.name} sleeps in the cradle again, as it was before the landing.")
    elif avatar and state.title:
        ship.write(f"{avatar.name} wakes in the cradle, carrying a new title: {state.title}.")
    elif avatar and avatar.lost:
        ship.write(f"{avatar.name} died down there. That body is gone for good, and the cradle will never grow it again.")
    elif avatar:
        ship.write(f"{avatar.name} wakes in the cradle.")
    return ship
