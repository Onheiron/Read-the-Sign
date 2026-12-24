"""The world of one site: its planet, its land, its store of things, and the hour.

The world changes only by Events (``World.apply``); generation makes it from the seed.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .core.events import Event, effect
from .core.rng import stream
from .core.store import Store
from .gen import biomes as B
from .gen import folk, history, life, peoples, places, tongue
from .gen import land as landgen
from .gen.cosmos import Planet, Sky, make_planet, sky_at
from .gen.land import Land
from .gen.life import Life
from .sim.engine import Sim


@dataclass
class World:
    seed: int
    planet: Planet
    latitude: float
    shape: str
    land: Land
    store: Store
    life: Life
    namer: tongue.Namer   # the tongue the land's things are named in (the first people's)
    start: float          # the planet's hour count at the landing
    hour: float = 0.0     # hours since the landing
    namers: dict = field(default_factory=dict)    # people -> its namer (towns, persons, things in its tongue)
    sim: Any = None       # the living site (sim.engine.Sim), made last
    deeds: list = field(default_factory=list)     # what you did, as Events (the story reads them)
    quests: dict = field(default_factory=dict)    # quest id -> story.quest.Quest, once given

    def sky(self) -> Sky:
        return sky_at(self.planet, self.latitude, self.hour, self.start)

    def you(self) -> tuple[int, int]:
        return self.store.get("you", "x"), self.store.get("you", "y")


def _landing(seed: int, land: Land, store: Store) -> tuple[int, int]:
    """Open lowland near a river, away from where folk live: a day's walk or so from a town."""
    rng = stream(seed, "landing")
    n = land.w
    towns = [(store.get(e, "x"), store.get(e, "y")) for e in store.of_kind("place")
             if store.get(e, "type") in ("village", "town")]
    good = []
    for y in range(6, n - 6):
        for x in range(6, n - 6):
            b = int(land.biome[y, x])
            if land.water[y, x] or land.relief[y, x] > 1 or not B.BIOMES[b].open or b in (B.ICE, B.MARSH):
                continue
            near_river = any(land.river[y + dy, x + dx] for dx in range(-3, 4) for dy in range(-3, 4))
            centre = abs(x - n / 2) + abs(y - n / 2)
            near = min((max(abs(x - a), abs(y - b)) for a, b in towns), default=8)
            if near < 4:
                continue
            centre += abs(near - 7) * 3
            good.append((-(near_river * 30) + centre + float(land.height[y, x]) / 40 + rng.random() * 25, x, y))
    if not good:
        good = [(0, x, y) for y in range(n) for x in range(n) if not land.water[y, x]]
    _, x, y = min(good)
    return x, y


def build(seed: int) -> World:
    planet = make_planet(seed)
    rng = stream(seed, "site")
    latitude = round(rng.uniform(-58, 58), 1)
    shape = rng.choices(landgen.SHAPES, weights=(3, 4, 2, 1.5))[0]
    land = landgen.build(seed, shape, latitude, planet.mean_temp)
    store = Store()
    places.find(seed, land, store)
    name = tongue.Namer(tongue.make(seed, "people:0"), stream(seed, "names"))
    alive = life.build(seed, land, store, planet.star, name)
    spots = history.sites(seed, land, folk.score(land))
    ids, namers = peoples.make_peoples(seed, store, history.peoples_for(seed, spots), name.used)
    past = history.build(seed, land, store, ids, namers, spots)
    town_ids = folk.build(seed, land, store, namers, past)
    history.write(seed, land, store, past, town_ids)
    x, y = _landing(seed, land, store)
    store.put("you", kind="body", x=x, y=y)
    start = (rng.uniform(0, planet.year_days) // 1 + 0.3) * planet.day_hours
    world = World(seed, planet, latitude, shape, land, store, alive, name, start, namers=namers)
    world.sim = Sim(world)
    return world


@effect("moved")
def _moved(world: World, event: Event) -> None:
    world.store.put(event.actor, x=event.data["x"], y=event.data["y"])


@effect("passed")
def _passed(world: World, event: Event) -> None:
    world.hour += event.data["hours"]
    if world.sim is not None:
        world.sim.run_to(world.hour)


@effect("arrived")
def _arrived(world: World, event: Event) -> None:
    world.store.set("you", "town", event.roles["town"])
