"""The world of one site: its planet, its land, its store of things, and the hour.

The world changes only by Events (``World.apply``); generation makes it from the seed.
"""

from __future__ import annotations

from dataclasses import dataclass

from .core.events import Event, effect
from .core.rng import stream
from .core.store import Store
from .gen import biomes as B
from .gen import land as landgen
from .gen import places
from .gen.cosmos import Planet, Sky, make_planet, sky_at
from .gen.land import Land


@dataclass
class World:
    seed: int
    planet: Planet
    latitude: float
    shape: str
    land: Land
    store: Store
    start: float          # the planet's hour count at the landing
    hour: float = 0.0     # hours since the landing

    def sky(self) -> Sky:
        return sky_at(self.planet, self.latitude, self.hour, self.start)

    def you(self) -> tuple[int, int]:
        return self.store.get("you", "x"), self.store.get("you", "y")


def _landing(seed: int, land: Land) -> tuple[int, int]:
    rng = stream(seed, "landing")
    n = land.w
    good = []
    for y in range(6, n - 6):
        for x in range(6, n - 6):
            b = int(land.biome[y, x])
            if land.water[y, x] or land.relief[y, x] > 1 or not B.BIOMES[b].open or b in (B.ICE, B.MARSH):
                continue
            near_river = any(land.river[y + dy, x + dx] for dx in range(-3, 4) for dy in range(-3, 4))
            centre = abs(x - n / 2) + abs(y - n / 2)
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
    x, y = _landing(seed, land)
    store.put("you", kind="body", x=x, y=y)
    start = (rng.uniform(0, planet.year_days) // 1 + 0.3) * planet.day_hours
    return World(seed, planet, latitude, shape, land, store, start)


@effect("moved")
def _moved(world: World, event: Event) -> None:
    world.store.put(event.actor, x=event.data["x"], y=event.data["y"])


@effect("passed")
def _passed(world: World, event: Event) -> None:
    world.hour += event.data["hours"]
