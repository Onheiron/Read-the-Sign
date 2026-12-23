"""The ship between runs: choose a planet (new or visited) and an avatar (new or worn before).

After a run ends, the ship records what happened: the avatar's title and
standing on the planet, what the planet remembers, how much of it is done.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from . import features, marks, rng
from .character import Character
from .fauna import generate_species
from .game import Action, Scene, Write
from .profile import Avatar, PlanetRecord, Profile, save_profile
from .quest import ARCS, places
from .save import load_run, save_run
from .scenes import CreationScene, land, start_scene
from .space import FITTINGS
from .state import RunState
from .system import SHAPES, Body, Site, System, site_of, system, world_for
from .world import World

SIDE_QUESTS = ("bounty", "old_stone")
# The workshop: what credits buy, for every landing after (id, name, cost, what it does)
UNLOCKS = [
    ("rations", "Ration locker", 4, "land with two more ration packs"),
    ("scanner", "Town scanner", 6, "the ship marks the nearest town before you land"),
    ("rerolls", "Second look", 8, "every find shows you one thing more"),
    ("medbay", "Cradle medbay", 10, "every body you grow is a little tougher (+2 health)"),
    ("stabilisers", "Lander stabilisers", 12, "landings are steadier (+2 on the landing roll)"),
]
UNLOCKS += FITTINGS  # M33: the ship's own fittings (space.py)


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
    past = len([k for k in state.knowledge if k.startswith(("era:", "kin:"))])
    if past:
        out.append((f"The deep past, for the ship's archive: {past}", 2 * past))
    from . import economy

    cash = economy.recap_credits(state)
    if cash:
        out.append((f"Money brought back, sold to the ship's traders: {sum(economy.purse(state).values())}", cash))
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


def planet_key(state: RunState) -> str:
    """The planet a run was on, as reputation counts it: a site's planet, or a lone island's seed."""
    site = site_of(state.site)
    return site.body.ref if site is not None else str(state.build_seed)


TALES = 60  # tales the log keeps


def record_run(profile: Profile, state: RunState, world: World, arc: str | None) -> None:
    record = profile.planet(state.build_seed)
    if record is None:
        site = site_of(state.site)
        record = PlanetRecord(state.build_seed, str(world.name), planet=site.body.ref if site else "")
        profile.planets.append(record)
    profile.days += state.turn / 24
    record.left = profile.days  # M32: when the scout epoch last saw this site
    if state.ending != "recalled":  # the ship's charts keep what the landing saw (giving up keeps nothing)
        record.charted = sorted(set(record.charted) | set(state.map_seen) | set(state.map_walked))
        reached = [k.split(":", 1)[1] for k in state.codex if k.startswith("place:")]
        record.places += [p for p in reached if p not in record.places]
    record.visits += 1
    if state.ending != "recalled":  # what the site keeps (deeds.py): standing, and what grows from what was left undone
        from . import deeds

        record.news += deeds.settle_site(record, state)
        from . import changes

        record.news += changes.record(record, state, world)  # and what it did to the land (changes.py)
    if state.settled.get("key") and state.settled["key"] not in record.done:
        record.done.append(state.settled["key"])
        if state.settled.get("news"):
            record.news.append(state.settled["news"])
        record.done += [k for k in state.settled.get("also", []) if k not in record.done]  # mended with it, at the root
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
        from . import deeds

        state.earned_more = deeds.earned(state, record.name, avatar.tags)  # titles of what you did (deeds.py)
        avatar.tags += [dict(t) for t in state.earned_more]
        key = planet_key(state)
        for p, n in state.standing.items():  # how each people takes this body stays with it, on this planet
            avatar.standing[f"{key}:{p}"] = n
        gain = sum(q in state.quest_done for q in ("elder", "bounty", "old_stone"))
        key = planet_key(state)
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
        from .sim import store

        store.folder = Path(profile_path).parent  # M45: the sites' living worlds are kept beside the profile
        self.new_seed = new_seed
        self.quit = False
        self.system: System | None = None
        self.courses: dict[str, int] = {}  # choice label -> planet, so the map follows the cursor
        if features.enabled("system"):
            if not profile.system_seed:  # the first start with a star system: the lone islands of before stay behind
                profile.system_seed = new_seed()
                profile.planets = [p for p in profile.planets if p.planet]
                save_profile(profile, profile_path)
            self.system = system(profile.system_seed)

    def header(self) -> str:
        if self.system is not None:
            return f"== SHIP ==\n[The bridge: the {self.system.name} system]"
        return "[Aboard your ship]"

    def _pending_run(self) -> RunState | None:
        if not self.run_path.exists():
            return None
        state = load_run(self.run_path)
        return None if state.over else state

    def describe(self) -> str:
        if self.system is not None:
            return self._bridge()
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
            out.append(Action(f"Resume the landing on {world_for(pending).name}", self._resume(pending)))
        if self.system is not None:
            self.courses = {}
            for b in self.system.bodies:
                way = "in orbit" if b.index == self.profile.at else f"{travel_days(self.system, self.profile.at, b.index, self.profile.days)} days away"
                label = f"Set course for {b.name}, the {_nth(b.index)} planet ({b.kind}; {way})"
                self.courses[label] = b.index
                out.append(Action(label, self._orbit(b)))
            if any(u[0] not in self.profile.unlocks for u in UNLOCKS):
                out.append(Action("Visit the workshop", lambda: WorkshopScene(self)))
            out.append(Action("Visit the galactic exchange (gear for bodies on other worlds)", lambda: ShopScene(self)))
            if self.profile.tales:
                out.append(Action(f"Read the ship's log ({len(self.profile.tales)} tales)", lambda: LogScene(self)))
            out.append(Action("Leave the ship for now (quit)", self._leave))
            return out
        out.append(Action("Set course for a new planet", self._go(None)))
        for p in self.profile.planets[-6:]:
            done, total = completion(World(p.seed), p)
            out.append(Action(f"Return to {p.name} ({100 * done // total}% explored)", self._go(p.seed)))
        if any(u[0] not in self.profile.unlocks for u in UNLOCKS):
            out.append(Action("Visit the workshop", lambda: WorkshopScene(self)))
        if self.profile.tales:
            out.append(Action(f"Read the ship's log ({len(self.profile.tales)} tales)", lambda: LogScene(self)))
        out.append(Action("Leave the ship for now (quit)", self._leave))
        return out

    # --- the star system (M11) -------------------------------------------------------------------
    def _bridge(self) -> str:
        sysm = self.system
        assert sysm is not None
        lines = [f"The {sysm.name} system: {_stars(sysm)}. Seven planets circle it."]
        for b in sysm.bodies:
            lines.append(f"  {b.index + 1}. {b.name}, {b.blurb()}. {_facts(b)}. {self._visits(b)}")
        alive = [a for a in self.profile.avatars if not a.lost]
        lines.append("Avatars in the cradle: " + (", ".join(f"{a.name}, one of the {a.race}" for a in alive) or "none yet") + ".")
        lines.append(f"Credits: {self.profile.credits}. Fuel {self.profile.fuel}/100, hull {self.profile.hull}/10."
                     + (f" Fitted: {', '.join(u[1] for u in UNLOCKS if u[0] in self.profile.unlocks)}." if self.profile.unlocks else ""))
        pending = self._pending_run()
        if pending:
            lines.append(f"A landing is still in progress at {world_for(pending).name}.")
        return "\n".join(lines)

    def records(self, body: Body) -> list[PlanetRecord]:
        return [p for p in self.profile.planets if p.planet == body.ref]

    def _visits(self, body: Body) -> str:
        recs = self.records(body)
        n = sum(r.visits for r in recs)
        return f"Landings: {n}." if n else "Never scanned."

    def _orbit(self, body: Body):
        def run() -> Scene:
            if body.index != self.profile.at:  # M32: the way between planets takes days of the scout epoch, not of yours
                assert self.system is not None
                from .space import VoyageScene  # M33: and things happen on the way

                return VoyageScene(self, body, travel_days(self.system, self.profile.at, body.index, self.profile.days))
            return PlanetScene(self, body)

        return run

    def hud_top(self) -> tuple[list, list]:
        from .hud_ship import STAR_STYLE, _colour

        sysm = self.system
        assert sysm is not None
        star = sysm.stars[0]
        alive = len([a for a in self.profile.avatars if not a.lost])
        top = [("✶ ", STAR_STYLE.get(_colour(star), "S")), (_stars(sysm), ""), (f"  ·  scout epoch: day {int(self.profile.days) + 1}", "d")]
        low = [("Credits ", "d"), (str(self.profile.credits), "S"), ("  ·  fuel ", "d"), (str(self.profile.fuel), "b"),
               ("  ·  hull ", "d"), (f"{self.profile.hull}/10", "b"), ("  ·  avatars in the cradle ", "d"), (str(alive), "b"),
               ("  ·  landings ", "d"), (str(sum(p.visits for p in self.profile.planets)), "b")]
        return top, low

    def hud_draw(self, f, x: int, y: int, w: int, h: int, chosen: str) -> None:
        from .hud_ship import card, heading, kind_style, para, system_map

        sysm = self.system
        assert sysm is not None
        cw = max(30, w * 2 // 5)
        mw = w - cw - 3
        pick = self.courses.get(chosen)
        system_map(f, x, y, mw, h, sysm, self.profile.days, pick)
        rows = [heading("Planets", cw)]
        for b in sysm.bodies:
            on = b.index == pick
            rows.append([("● ", kind_style(b)), (f"{b.index + 1} {b.name}", "t" if on else ""), (f"  {b.kind}", "d")])
        rows.append([])
        if pick is not None:
            b = sysm.bodies[pick]
            rows.append(heading(str(b.name), cw))
            rows += para(marks_cap(b.blurb()) + ".", cw)
            rows += para(_facts(b) + ".", cw, "d")
            if b.genesis is not None:
                rows += para(b.genesis.summary()[-1], cw, "d")
            rows += para(self._visits(b), cw, "d")
        else:
            rows += para("Choose a planet to set course for it: the ship scans it from orbit for the places where help is needed.", cw, "d")
        card(f, x + mw + 3, y, cw, h, rows)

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


def travel_days(sysm: System, at: int, to: int, epoch: float) -> int:
    """M32: days the ship takes to cross to a planet, from where the planets stand at this point of the scout epoch
    (from the system's edge if it orbits none yet)."""
    import math

    from .hud_ship import where

    b = sysm.bodies[to]
    if at < 0 or at >= len(sysm.bodies):
        far = max(o.orbit for o in sysm.bodies) * 1.2
        return max(3, round(4 + 14 * (far - b.orbit)))
    a = sysm.bodies[at]
    pa, pb = where(a, epoch), where(b, epoch)
    d = math.dist((a.orbit * math.cos(pa), a.orbit * math.sin(pa)), (b.orbit * math.cos(pb), b.orbit * math.sin(pb)))
    return max(2, round(2 + 14 * d))


def _nth(i: int) -> str:
    return ["first", "second", "third", "fourth", "fifth", "sixth", "seventh", "eighth"][i]


def marks_cap(text: str) -> str:
    return text[:1].upper() + text[1:]


def _stars(sysm: System) -> str:
    near = [s for s in sysm.stars if s.kind != "wide"]
    out = f"the {near[0].colour} star {near[0].name}"
    if len(near) > 1:
        out += f" and its close twin {near[1].name}"
    wide = [s for s in sysm.stars if s.kind == "wide"]
    if wide:
        out += f", with the far {wide[0].colour} companion {wide[0].name}"
    if getattr(sysm, "hole", None) is not None:
        out += f"; and far out, the black hole {sysm.hole.name}, a ring of fire round nothing"
    return out


def _facts(b: Body) -> str:
    p = b.planet
    moons = f"{len(p.moons)} moon{'s' * (len(p.moons) != 1)}" if p.moons else "no moons"
    return f"A {b.size} world: a year of {p.year_days} days, a day of {p.day_hours} hours, gravity {p.gravity}, {p.air} air, {moons}"


class PlanetScene(Scene):
    """In orbit above a planet: the ship scans it for the sites where your help is needed (Carlo, M11)."""

    in_run = False

    def __init__(self, ship: ShipScene, body: Body) -> None:
        super().__init__(None, ship.write)  # type: ignore[arg-type]
        self.ship = ship
        self.body = body
        self.landings: dict[str, int] = {}
        from . import space

        for site in body.sites:  # M33: what went on down there while the ship was away
            rec = ship.profile.planet(site.seed)
            for line in space.age(ship.profile, rec) if rec is not None else []:
                self.write(f"{site.name}: {line}")
        save_profile(ship.profile, ship.profile_path)

    def header(self) -> str:
        return f"== SCAN ==\n[In orbit above {self.body.name}]"

    def record(self, site: Site) -> PlanetRecord | None:
        return self.ship.profile.planet(site.seed)

    def scan(self, site: Site) -> Scan:
        rec = self.record(site)
        return scan_of(site, rec)

    def describe(self) -> str:
        b = self.body
        lines = [f"{b.name} turns below you: {b.blurb()}. {_facts(b)}."] + past_lines(b)
        if not b.sites:
            lines.append("No minds came out of its past: nobody down there needs your help.")
            return "\n".join(lines)
        if not b.peoples:  # M19: nobody lives there, but something is worth going down for
            lines += ["Nobody lives there now. The scanner finds places worth going down to:"]
        else:
            lines += [f"Peoples: {', '.join(str(c.name) for c in _cultures(b))}.",
                      "The scanner finds places where help is needed:"]
        for site in b.sites:
            sc = self.scan(site)
            who = f" Peoples: {sc.peoples}." if site.peoples else ""
            lines.append(f"  {site.index + 1}. {site.name}: {sc.where}. Land: {sc.land}.{who}")
            if sc.ages:
                lines.append(f"     {marks_cap(sc.ages)}. {sc.feel}")
            lines.append(f"     {sc.stake}")
        return "\n".join(lines)

    def actions(self) -> list[Action]:
        out = []
        self.landings = {}
        for site in self.body.sites:
            label = f"Land at {site.name} ({site.climate()}, {_shape_word(site.shape)})"
            self.landings[label] = site.index
            out.append(Action(label, self._land(site)))
        from . import space

        living = [a for a in self.ship.profile.avatars if not a.lost]
        for moon in space.moons_of(self.body)[:3]:  # M33: an airless moon, an expedition in the ship's vacuum gear
            for a in living[:3]:
                out.append(Action(f"Send {a.name} down to the moon {moon.name} (an expedition)", self._moon(moon, a)))
        out.append(Action("Back to the bridge", lambda: self.ship))
        return out

    def _moon(self, moon, avatar: Avatar):
        def run() -> Scene:
            from . import space

            return space.moon_trip(self.ship, self.body, moon, avatar, self)

        return run

    def _land(self, site: Site):
        def run() -> Scene:
            return AvatarScene(self.ship, site.seed, site)

        return run

    def hud_top(self) -> tuple[list, list]:
        from .hud_ship import kind_style

        b = self.body
        top = [("● ", kind_style(b)), (f"{marks_cap(b.blurb())}", "")]
        low = [(_facts(b), "d")]
        return top, low

    def hud_draw(self, f, x: int, y: int, w: int, h: int, chosen: str) -> None:
        from .hud_ship import card, heading, para, surface_map
        from .system import MAP_H, MAP_W

        cw = max(28, w - MAP_W - 2)
        mw = min(MAP_W, w - cw - 2)
        mh = min(MAP_H, h)
        pick = self.landings.get(chosen)
        surface_map(f, x, y, mw, mh, self.body, pick, self.body.sites)
        rows = [heading("Sites", cw)]
        for site in self.body.sites:
            on = site.index == pick
            rows.append([(f"{site.index + 1} ", "Mu" if on else "Mq"), (str(site.name), "t" if on else ""),
                         (f"  {site.climate()}", "d")])
        rows.append([])
        if pick is not None:
            site = self.body.sites[pick]
            sc = self.scan(site)
            rows.append(heading(str(site.name), cw))
            rows += para(marks_cap(sc.where) + ".", cw)
            rows += para("Land: " + sc.land + ".", cw, "d")
            rows += para("Peoples: " + sc.peoples + ".", cw, "d")
            if sc.ages:
                rows += para(marks_cap(sc.ages) + ".", cw, "d")
                rows += para(sc.feel, cw)
            rows.append([])
            rows += para(sc.told, cw, "a")
            rec = self.record(site)
            if rec and rec.history:
                last = rec.history[-1]
                rows += para(f"Last landing: {ENDING_VERBS.get(last.get('ending') or '', 'did not come back')}.", cw, "d")
        else:
            for line in past_lines(self.body):
                rows += para(line, cw, "d")
            rows.append([])
            rows += para("Choose a site: the scan shows its land, its peoples and what is wrong there." if self.body.peoples
                         else "Nobody lives there now. Choose a site: the scan shows its land and what is strange there."
                         if self.body.sites else "No minds came out of its past: nobody down there needs your help.", cw, "d")
        card(f, x + mw + 2, y, cw, h, rows)


def past_lines(b: Body) -> list[str]:
    """What the ship reads of a planet's past from orbit (genesis.py): its make, air, seas and life, and the eras that
    show from above (the rest is in its rocks, and in what its peoples remember)."""
    g = b.genesis
    if g is None:
        return []
    from .genesis import when

    out = list(g.summary())
    seen = [e for e in g.eras if e.seen == "orbit" and e.kind != "formed"]  # its forming is in the summary
    if seen:
        out.append("From orbit: " + " ".join(f"{e.title} ({when(e.ago)})." for e in seen))
    return out


def _shape_word(shape: str) -> str:
    return {"island": "an island", "archipelago": "islands", "coast": "a coast", "inland": "inland", "highland": "highlands"}[shape]


def _cultures(body: Body) -> list:
    from .system import planet_cultures

    return planet_cultures(body)


class Scan:
    """What the ship's scanner tells of a site: where it lies, its land, its peoples, what is wrong there."""

    def __init__(self, where: str, land: str, peoples: str, stake: str, ages: str = "", feel: str = "") -> None:
        self.where, self.land, self.peoples, self.told = where, land, peoples, stake
        self.ages, self.feel = ages, feel  # M18: how far its peoples have come (tech.py), how it feels from orbit (moods.py)
        self.stake = marks.plain(stake)  # as data and in plain text; `told` keeps its marks for the HUD


BIOME_WORDS = {"grassland": "plains", "forest": "forest", "jungle": "jungle", "taiga": "taiga", "tundra": "tundra",
               "swamp": "marsh", "desert": "desert", "beach": "shores", "hills": "hills", "mountain": "mountains",
               "peak": "peaks", "lake": "lakes", "glacier": "glaciers", "savanna": "savanna",
               "badlands": "badlands", "mangrove": "mangroves"}


_SCANS: dict[tuple, Scan] = {}
_LAND: dict[tuple, list[dict]] = {}


def scan_of(site: Site, rec: PlanetRecord | None) -> Scan:
    """The scan of a site as its record leaves it: what was done there, what grew, what changed on the land."""
    land = tuple((c["kind"], *c["pos"]) for c in rec.changes) if rec else ()
    _LAND[(tuple(site.ref), land)] = [dict(c) for c in rec.changes] if rec else []
    return scan(site, rec.visits if rec else 0, tuple(rec.done) if rec else (), tuple(rec.push) if rec else (), land)


def _land_of(site: Site, land: tuple) -> list[dict]:
    return _LAND.get((tuple(site.ref), land), [])


def scan(site: Site, visits: int, done: tuple[str, ...], push: tuple[str, ...] = (), land: tuple = ()) -> Scan:
    """`land`: what earlier landings left on it (changes.py), as (kind, x, y) keys of the record's changes."""
    key = (tuple(site.ref), visits, done, push, land)
    if key not in _SCANS:
        from . import changes, questgen

        world = changes.apply(World(site.seed, site), _land_of(site, land))
        counts: dict[str, int] = {}
        for row in world.biome:
            for b in row:
                if b in BIOME_WORDS:
                    counts[b] = counts.get(b, 0) + 1
        land = ", ".join(BIOME_WORDS[b] for b, _n in sorted(counts.items(), key=lambda kv: -kv[1])[:4])
        peoples = ", ".join(str(c.name) for c in world.cultures) or "nobody"
        q = questgen.generate(world, generate_species(world), site.event_seed(visits), frozenset(done), frozenset(push))
        pr = q.problem
        stake = pr.stake if pr is not None and pr.stake else str(q.whats[q.root].text) + "."
        where = f"{site.climate()}, {SHAPES[site.shape]}, " + ("near the equator" if abs(site.lat) < 0.25 else
                 f"far to the {'north' if site.lat < 0 else 'south'}" if abs(site.lat) > 0.6 else
                 f"in the {'north' if site.lat < 0 else 'south'}")
        from . import moods, tech

        _SCANS[key] = Scan(where, land, peoples, stake, tech.summary(world.cultures) if world.cultures else "", moods.feel(world))
    return _SCANS[key]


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


class ShopScene(Scene):
    """M31 the galactic exchange: gear for bodies on worlds they were not made for, bought with the ship's credits; it
    stays in the ship's stores and goes down with the bodies that need it (needs.py)."""

    in_run = False

    def __init__(self, ship: ShipScene) -> None:
        super().__init__(None, ship.write)  # type: ignore[arg-type]
        self.ship = ship

    def header(self) -> str:
        return "== SHIP ==\n[The galactic exchange]"

    def describe(self) -> str:
        from .needs import CELL_PRICE, GEAR

        p = self.ship.profile
        lines = [f"Traders from a dozen ships hang their wares in the dock. You have {p.credits} credits."]
        for gid, (name, _covers, hours, cost, what) in GEAR.items():
            have = p.gear.get(gid, 0)
            lines.append(f"  {name} ({cost} credits; {hours}h on a charge{f'; the ship has {have}' if have else ''}): {what}.")
        cells = p.gear.get("cell", 0)
        lines.append(f"  spare cell ({CELL_PRICE} credits{f'; the ship has {cells}' if cells else ''}): charges one piece of gear anywhere.")
        return "\n".join(lines)

    def actions(self) -> list[Action]:
        from .needs import CELL_PRICE, GEAR

        p = self.ship.profile
        out = [Action(f"Buy a {name} ({cost} credits)", self._buy(gid, cost))
               for gid, (name, _c, _h, cost, _w) in GEAR.items() if cost <= p.credits]
        if CELL_PRICE <= p.credits:
            out.append(Action(f"Buy a spare cell ({CELL_PRICE} credits)", self._buy("cell", CELL_PRICE)))
        from .space import TraderScene

        if p.fuel < 100 or p.hull < 10 or p.relics:  # M33: the yard fills the tanks, mends the hull, buys relics
            out.append(Action(f"Go to the yard (fuel {p.fuel}/100, hull {p.hull}/10)", lambda: TraderScene(self, p)))
        out.append(Action("Back to the bridge", lambda: self.ship))
        return out

    def _buy(self, gid: str, cost: int):
        def run() -> Scene:
            p = self.ship.profile
            p.credits -= cost
            p.gear[gid] = p.gear.get(gid, 0) + 1
            save_profile(p, self.ship.profile_path)
            self.write("It is stowed in the ship's stores, for any body that needs it.")
            return self

        return run


class AvatarScene(Scene):
    in_run = False

    def __init__(self, ship: ShipScene, seed: int, site: Site | None = None) -> None:
        super().__init__(None, ship.write)  # type: ignore[arg-type]
        self.ship = ship
        self.seed = seed
        self.site = site
        self.record = ship.profile.planet(seed)
        from . import changes

        self.world = changes.apply(World(seed, site), self.record.changes if self.record else [])
        self.key = site.body.ref if site is not None else str(seed)  # reputation is the planet's
        self.wearers: dict[str, Avatar | None] = {}  # choice label -> the avatar it wears (None: grow a new one)
        self.mods: list[str] | None = None  # M32: rebirth modifiers chosen here (None: each body's preset)

    def header(self) -> str:
        if self.site is not None:
            return f"== SHIP ==\n[Above {self.site.name}, on {self.site.body.name}]"
        return f"[In orbit above {self.world.name}]"

    def describe(self) -> str:
        lines = [f"{self.world.name} turns below you, blue and green and grey."] if self.site is None else \
            [f"The lander is ready above {self.site.name}: {scan_of(self.site, self.record).stake}"]
        if self.record:
            for h in self.record.history[-3:]:
                who = self.ship.profile.avatar(h.get("avatar"))
                name = who.name if who else "someone"
                did = ENDING_VERBS.get(h.get("ending") or "", "did not come back")
                lines.append(f"Log: {name} {did} here, after {h.get('days', '?')} days.")
        else:
            lines.append("Nobody from your ship has ever been down there.")
        lines.append("Which avatar will you wear?")
        return "\n".join(lines)

    def mods_for(self, a: Avatar | None) -> list[str]:
        """M32: the rebirth modifiers a body would be grown with: chosen here, else its preset."""
        from . import needs

        if self.mods is not None:
            return list(self.mods)
        return needs.preset(self.ship.profile, a.id if a is not None else "", self.key)

    def home_of(self, a: Avatar) -> dict:
        from . import needs

        return needs.reborn(needs.home_for(a), self.mods_for(a))

    def needs_of(self, a: Avatar) -> list[tuple[str, str, bool]]:
        """M31: what this body would need down there, and whether the ship has the gear for it."""
        from . import needs

        return needs.plan(self.home_of(a), needs.env_of(self.world), self.ship.profile.gear)

    def actions(self) -> list[Action]:
        from . import needs

        living = [a for a in self.ship.profile.avatars if not a.lost]
        grow = "Grow a new avatar" if self.world.cultures else "Grow a ship-born body"
        # M31 (Carlo): where no people lives, the cradle has nobody to grow a body from: you wear one you have
        out = [Action(grow, self._new)] if self.world.cultures or not living else []
        self.wearers: dict[str, Avatar | None] = {grow: None} if out else {}
        for a in living:
            rep = a.reputation.get(self.key, 0)
            known = f", known here ({rep})" if rep else ""
            titles = ", ".join(t["name"] for t in a.tags) or ", ".join(a.titles) or "no titles"
            plan = self.needs_of(a)
            missing = [n for n, _g, ok in plan if not ok]
            fit = "" if not plan else f"; needs {len(plan)} gear, {len(missing)} missing" if missing else "; the ship has its gear"
            if missing and needs.deadly(missing):
                fit += f", would last ~{needs.deadly(missing)}h"
            label = f"Wear {a.name} ({titles}{known}{fit})"
            self.wearers[label] = a
            out.append(Action(label, self._wear(a)))
        if self.site is not None:
            mods = self.mods_for(None)
            told = ", ".join(needs.MODS[m][0] for m in mods) or "none"
            out.append(Action(f"Set the rebirth modifiers (now: {told})", lambda: ModScene(self)))
        out.append(Action("Back to the bridge", lambda: self.ship))
        return out

    def hud_top(self) -> tuple[list, list]:
        from .hud_ship import kind_style

        if self.site is None:
            return [("Above ", "d"), (str(self.world.name), "b")], []
        site, b = self.site, self.site.body
        top = [("Above ", "d"), (str(site.name), "Mq"), (", on ", "d"), ("● ", kind_style(b)), (str(b.name), "b"),
               (f"  ·  {site.climate()}, {_shape_word(site.shape)}", "d")]
        n = self.record.visits if self.record else 0
        low = [("Landings here ", "d"), (str(n), "b"), ("  ·  avatars in the cradle ", "d"),
               (str(len([a for a in self.ship.profile.avatars if not a.lost])), "b")]
        return top, low

    def hud_draw(self, f, x: int, y: int, w: int, h: int, chosen: str) -> None:
        from .hud_panels import stat_rows
        from .hud_ship import card, heading, para
        from .ui.frame import wrap

        lw = max(30, min(48, w * 2 // 5))
        rw = w - lw - 3
        left: list = []
        site = self.site
        if site is not None:  # the site as the scan told it, then the ship's log
            rec = self.record
            sc = scan_of(site, rec)
            left.append(heading(str(site.name), lw))
            left += para(marks_cap(sc.where) + ".", lw)
            left += para("Land: " + sc.land + ".", lw, "d")
            names = [str(marks.tag("people", str(c.index), str(c.name))) for c in self.world.cultures]
            left += para("Peoples: " + (", ".join(names) or "nobody") + ".", lw)
            if sc.ages:
                left += para(marks_cap(sc.ages) + ".", lw, "d")
                left += para(sc.feel, lw)
            left.append([])
            left.append(heading("What is wrong", lw))
            left += para(sc.told, lw, "a")
            left.append([])
            left.append(heading("Ship's log", lw))
            log = self.memory()
            for line in log or ["Nobody from your ship has ever been down there."]:
                left += para(("· " if log else "") + line, lw, "" if log else "d")
        else:
            left += para(f"{self.world.name} turns below you, blue and green and grey.", lw)
        right: list = [heading("Who goes down", rw)]
        pick = None
        for label, a in self.wearers.items():
            on = label == chosen
            pick = a if on else pick
            name = "Grow a new avatar" if a is None else f"{a.name}, one of the {a.race}"
            right.append([("▸ " if on else "  ", "t"), (name, "t" if on else ""),
                          ("" if a is None else f"  {len(a.tags)} title{'s' * (len(a.tags) != 1)}", "d")])
        right.append([])
        if chosen in self.wearers and pick is None:
            right.append(heading("A new body", rw))
            right += para("The cradle grows a body of one of the peoples below: you choose the people, then one of three "
                          "bodies. It starts with no titles and no name here." if self.world.cultures else
                          "Nobody lives below to grow a body from: the cradle grows a ship-born body, made for the ship's "
                          "own air, and it will need gear down there.", rw, "d")
        elif pick is not None:
            c = pick.character()
            right.append(heading(pick.name, rw))
            right += para(marks.cap(c.looks()) + ".", rw)
            rep = pick.reputation.get(self.key, 0)
            right += para(f"Landings: {pick.runs}  ·  known on this planet: {rep or 'not at all'}  ·  {pick.bonus_text()}.", rw, "d")
            from . import needs

            home = self.home_of(pick)
            plan = self.needs_of(pick)
            grown = home.get("mods", [])
            right += para(f"Grown for {home.get('world', 'another world')}" + (", reborn with " + ", ".join(needs.MODS[m][0] for m in grown)
                                                                              if grown else "") + ".", rw, "d")
            if not plan:
                right += para("Its body can live down there as it is.", rw, "g")
            for n, gid, ok in plan:  # each need on its own lines, wrapped: what is missing must be read whole
                text = marks.cap(needs.NEEDS[n][0]) + f": {needs.GEAR[gid][0]}" + ("" if ok else f" (not aboard, {needs.GEAR[gid][3]} credits)")
                for i, line in enumerate(wrap(text, rw - 2)):
                    right.append([(("✓ " if ok else "✗ ") if i == 0 else "  ", "g" if ok else "Mk"), (line, "" if ok else "d")])
            missing = [n for n, _g, ok in plan if not ok]
            if missing and needs.deadly(missing):
                right += para(f"Without the missing gear it would last about {needs.deadly(missing)}h.", rw, "a")
            for t in pick.tags:
                right.append([("✦ ", "a"), (str(t.get("name", "")), "b")])
            right.append([])
            right += stat_rows(c.stats, rw)
        card(f, x, y, lw, h, left)
        card(f, x + lw + 3, y, rw, h, right)

    def _state(self) -> RunState:
        history = self.record.endings() if self.record else []
        visits = self.record.visits if self.record else 0
        rec = self.record
        state = RunState(build_seed=self.seed, event_seed=self.site.event_seed(visits) if self.site else self.ship.new_seed(),
                         site=self.site.ref if self.site else [], planet_history=history,
                         planet_done=list(rec.done) if rec else [],
                         planet_push=list(rec.push) if rec else [],
                         site_changes=[dict(c) for c in rec.changes] if rec else [],
                         standing=dict(rec.standing) if rec else {},
                         planet_news=self.memory() if self.site else list(rec.news) if rec else [],
                         unlocks=list(self.ship.profile.unlocks))
        if rec is not None and self.site is not None:  # the ship's charts: what earlier landings saw, the places they reached
            state.map_seen = list(rec.charted)
            state.knowledge += [f"noted:{p}" for p in rec.places]
        return state

    def _alive(self, state: RunState) -> None:
        """M45: the site's living world, taken up where the last landing left it, has lived through the days since."""
        from .sim import play as sim_play
        from .sim import store

        if self.site is None or not sim_play.on():
            return
        from .fauna import generate_species
        from .flora import generate_flora

        news = store.advance(state, self.world, generate_species(self.world), generate_flora(self.world),
                             self.ship.profile.days, self.ship.run_path)
        state.planet_news = list(state.planet_news) + [n for n in news if n not in state.planet_news]

    def memory(self) -> list[str]:
        """What the ship's log tells at a landing on a site: who came here before and how it ended, what changed here,
        word from the planet's other sites (the same peoples live there), and the charts it keeps."""
        rec, site = self.record, self.site
        assert site is not None
        out = []
        for h in (rec.history[-2:] if rec else []):
            who = self.ship.profile.avatar(h.get("avatar"))
            did = ENDING_VERBS.get(h.get("ending") or "", "did not come back")
            out.append(f"{who.name if who else 'Someone from your ship'} {did} here, after {h.get('days', '?')} days.")
        if rec is not None and rec.left >= 0 and self.ship.profile.days - rec.left >= 1:
            out.append(f"{int(self.ship.profile.days - rec.left)} days of the scout epoch have gone by since the last landing here.")
        out += rec.news[-2:] if rec else []
        for other in self.ship.profile.planets:
            if other.planet == site.body.ref and other.seed != site.seed and other.news:
                out.append(f"Word from {other.name}: {marks.uncap(other.news[-1])}")
        if rec and (rec.charted or rec.places):
            n = len(rec.places)
            out.append("Your ship's charts keep the land your earlier landings saw"
                       + (f", and {n} place{'s' * (n != 1)} they reached." if n else "."))
        return out[:6]

    def _new(self) -> Scene:
        state = self._state()
        self._alive(state)

        def created(character: Character) -> None:
            from . import needs

            avatar = self.ship.profile.new_avatar(character)
            if self.site is not None and self.world.cultures:  # M31: the world it is grown for is the one below
                avatar.home = f"{self.site.system_seed}:{self.site.planet}:{self.site.heat}"
            state.avatar_id = avatar.id
            for line in needs.equip(state, needs.home_for(avatar), self.world, self.ship.profile, self.mods_for(None)):
                self.write(line)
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
            self._alive(state)  # M45: after avatar_id, so the folk know this body's face
            state.reputation = avatar.reputation.get(self.key, 0)
            for k, n in avatar.standing.items():  # what each people of the planet remembers of this body (deeds.py)
                planet, _, p = k.rpartition(":")
                if planet == self.key:
                    state.standing[p] = max(-3, min(3, state.standing.get(p, 0) + n))
            state.pos = list(self.world.start)
            state.attention = c.attention_max
            state.journal.append(f"Landed on {self.world.name} wearing {avatar.name} again.")
            from . import needs

            for line in needs.equip(state, needs.home_for(avatar), self.world, self.ship.profile, self.mods_for(avatar)):  # M31, M32
                self.write(line)
            save_profile(self.ship.profile, self.ship.profile_path)
            save_run(state, self.ship.run_path)
            return land(state, self.write, self.world)

        return run


class ModScene(Scene):
    """M32 rebirth modifiers (Carlo, 2026-12-22): the cradle grows every body anew at a landing, and can grow it a little
    otherwise for the world below. Choose up to two; keep them as a preset for every body, for one avatar or for this
    planet (needs.MODS, needs.preset)."""

    in_run = False

    def __init__(self, back: AvatarScene) -> None:
        super().__init__(None, back.write)  # type: ignore[arg-type]
        self.back = back
        if back.mods is None:
            back.mods = back.mods_for(None)

    def header(self) -> str:
        return "== SHIP ==\n[The cradle: rebirth modifiers]"

    def living(self) -> list[Avatar]:
        return [a for a in self.back.ship.profile.avatars if not a.lost]

    def describe(self) -> str:
        from . import needs

        mods = self.back.mods or []
        lines = [("The cradle grows each body anew for a landing. It can grow it a little otherwise, for the world below; "
                  f"each change costs the body something. Up to {needs.MAX_MODS}.")]
        lines.append("Now: " + (", ".join(needs.MODS[m][0] for m in mods) or "none") + ".")
        env = needs.env_of(self.back.world)
        for a in self.living():
            left = [needs.NEEDS[n][0] for n in needs.check(self.back.home_of(a), env)]
            lines.append(f"  {a.name}, so grown: " + ("; ".join(left) if left else "needs nothing down there") + ".")
        return "\n".join(lines)

    def actions(self) -> list[Action]:
        from . import needs

        mods = self.back.mods or []
        env = needs.env_of(self.back.world)
        out = []
        for mid, (name, what, cost) in needs.MODS.items():
            price = ", ".join(f"{v} {s}" for s, v in cost.items())
            if mid in mods:
                out.append(Action(f"Grow without {name}", self._toggle(mid)))
                continue
            if len(mods) >= needs.MAX_MODS:
                continue
            helps = [a.name for a in self.living()
                     if needs.answers(needs.reborn(needs.home_for(a), mods), env, mid)]
            out.append(Action(f"Grow with {name}: {what} ({price})" + (f"; it helps {', '.join(map(str, helps[:2]))} down there" if helps else ""),
                              self._toggle(mid)))
        out.append(Action("Keep these for every body", self._keep("all")))
        out.append(Action("Keep these for this planet", self._keep(f"planet:{self.back.key}")))
        for a in self.living()[:4]:
            out.append(Action(f"Keep these for {a.name}", self._keep(f"avatar:{a.id}")))
        out.append(Action("Back to who goes down", lambda: self.back))
        return out

    def _toggle(self, mid: str):
        def run() -> Scene:
            mods = list(self.back.mods or [])
            self.back.mods = [m for m in mods if m != mid] if mid in mods else [*mods, mid]
            return self

        return run

    def _keep(self, key: str):
        def run() -> Scene:
            p = self.back.ship.profile
            p.presets[key] = list(self.back.mods or [])
            save_profile(p, self.back.ship.profile_path)
            what = "every body is grown so, unless an avatar or a planet has its own." if key == "all" else "they come first for it from now on."
            self.write("The cradle keeps them: " + what)
            return self

        return run


def keep_tale(profile: Profile, state: RunState, world: World, run_path: Path) -> None:
    """The run told as a tale goes into the ship's log (chronicle.py); it is read there, never shown unasked."""
    from . import chronicle

    text = chronicle.finish(run_path)
    if not text:
        return
    avatar = profile.avatar(state.avatar_id)
    site = site_of(state.site)
    ending = "died" if state.hp <= 0 and state.ending != "recalled" else state.ending or "ended"
    profile.tales.append({
        "avatar": avatar.name if avatar else "", "race": avatar.race if avatar else "",
        "site": str(world.name), "planet": site.body.name if site else "", "ending": ending,
        "title": state.title or "", "days": state.turn // 24 + 1, "epoch": round(profile.days), "text": text,
    })
    del profile.tales[:-TALES]


def tale_label(t: dict) -> str:
    where = t["site"] + (f", {t['planet']}" if t.get("planet") else "")
    how = {"mended": f"won as {t['title']}" if t.get("title") else "won", "failed": "the quest was lost",
           "died": "died there", "faded": "faded", "recalled": "called back"}.get(t["ending"], t["ending"])
    return f"{t['avatar'] or 'A body'} on {where}: {how} ({t['days']} days, epoch day {t['epoch']})"


class LogScene(Scene):
    """The ship's log: every landing told as a tale, newest first."""

    in_run = False

    def __init__(self, ship: ShipScene) -> None:
        super().__init__(None, ship.write)  # type: ignore[arg-type]
        self.ship = ship

    def header(self) -> str:
        return "== SHIP ==\n[The ship's log]"

    def describe(self) -> str:
        n = len(self.ship.profile.tales)
        return f"The log keeps the tale of every landing: {n} so far. Which do you read?"

    def actions(self) -> list[Action]:
        out = [Action("Back to the bridge", lambda: self.ship)]
        tales = self.ship.profile.tales
        for i in range(len(tales) - 1, -1, -1):
            out.append(Action(tale_label(tales[i]), lambda i=i: TaleScene(self, tales[i])))
        return out


class TaleScene(Scene):
    in_run = False

    def __init__(self, log: LogScene, tale: dict) -> None:
        super().__init__(None, log.write)  # type: ignore[arg-type]
        self.log, self.tale = log, tale

    def header(self) -> str:
        return f"== SHIP ==\n[{self.tale['avatar'] or 'A body'} on {self.tale['site']}]"

    def describe(self) -> str:
        return tale_label(self.tale) + ".\n\n" + self.tale["text"]

    def actions(self) -> list[Action]:
        return [Action("Back to the log", lambda: self.log), Action("Back to the bridge", lambda: self.log.ship)]


def after_run(ship: ShipScene, state: RunState) -> Scene:
    """Back aboard: record the run, clear the landing, show the bridge."""
    world = world_for(state)
    arc = None
    if state.ending:
        from .quest import generate

        arc = generate(world, generate_species(world), state.event_seed, state.planet_history).arc
    record_run(ship.profile, state, world, arc)
    from .sim import store

    store.keep_site(state, world, ship.profile.days)  # M45: the site's living world goes on without you
    store.drop(ship.run_path)
    keep_tale(ship.profile, state, world, ship.run_path)
    avatar = ship.profile.avatar(state.avatar_id)
    if avatar is not None and not avatar.lost:  # M31: the gear that came back goes into the stores
        from . import needs

        needs.stow(state, ship.profile)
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
    if avatar and not avatar.lost and state.ending != "recalled":
        from .titles import BAD, TAGS

        for t in state.earned_more:  # what you did down there, as they will remember it
            dark = t["tag"] in BAD
            ship.write(f"{'Word goes round' if dark else 'They will remember'}: {t['name']}"
                       f" ({'held against you there' if dark else 'helps with ' + TAGS[t['tag']][3]}).")
    elif avatar and avatar.lost:
        ship.write(f"{avatar.name} died down there. That body is gone for good, and the cradle will never grow it again.")
    elif avatar:
        ship.write(f"{avatar.name} wakes in the cradle.")
    return ship
