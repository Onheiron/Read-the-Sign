"""The game: one site, one body, the log of what was chosen.

The front ends see only ``text``, ``choices()`` and ``choose()``. A run is saved as its
seed and the keys of the choices made; loading plays them again, so the same seed and the
same choices make the same game, to the letter.
"""

from __future__ import annotations

import json
from pathlib import Path

from . import VERSION
from . import world as worldgen
from .core.actions import ACTIONS, Beat, Choice, View
from .core.events import EFFECTS, Event, Log
from .core.known import Known, Source
from .core.rng import stream
from .data import lines as _lines  # noqa: F401  (registers the rules)
from .data.quests import HEALTH
from .data.words import NOUN, WORDS
from .narrate.rules import Narrator, check
from .narrate.tell import Teller
from .play import folk as _folk  # noqa: F401  (registers the actions)
from .play import olddays as _olddays  # noqa: F401
from .play import past as _past  # noqa: F401
from .play import quest as _quest  # noqa: F401
from .play import steps as quests
from .play import walk as _walk  # noqa: F401
from .play.body import roll_stats
from .play.deeds import DEEDS  # noqa: F401  (registers the deeds' effects)
from .play.director import Director
from .sense.sight import Sight, look

GROUPS = ("quest", "folk", "move", "look", "rest")

_problems = check(WORDS)
if _problems:
    raise RuntimeError("the narrator's rules are broken:\n" + "\n".join(_problems))


class Game:
    def __init__(self, seed: int) -> None:
        self.seed = seed
        self.world = worldgen.build(seed)
        land = self.world.land
        self.known = Known(land.w, land.h)
        self.log = Log()
        self.commands: list[list] = []
        self.stats = roll_stats(seed)
        self.sky_news: dict[str, object] = {}
        self.new_plants: list[str] = []
        self.last_sight = Sight()
        self.director = Director(seed)
        scan = Source("scan", 0.0)
        p = self.world.planet
        for attr, value in (("star", p.star), ("day", p.day_hours), ("moons", len(p.moons)), ("gravity", p.gravity)):
            self.known.learn("planet", attr, value, scan)
        for cls, nouns in NOUN.items():
            if cls not in ("heights", "mountains"):
                self.known.learn("lexicon", cls, stream(seed, "lexicon", cls).choice(nouns), Source("self", 0.0))
        for name, value in self.stats.items():
            self.known.learn("you", name, value, Source("seen", 0.0))
        self.world.store.set("you", "health", HEALTH)
        self.known.learn("you", "health", HEALTH, Source("seen", 0.0))
        self.teller = Teller(Narrator(WORDS, self.known.told), self._rng)
        sight = self.look()
        landing = Beat("landing", {"star": p.star, "day": str(p.day_hours), "moons": str(len(p.moons)),
                                   "gravity": str(p.gravity)})
        self.text = self._tell([landing], sight, here=True)

    # what the front ends use -----------------------------------------------------
    def view(self) -> View:
        return View(self.known, self.world.hour)

    @property
    def over(self) -> bool:
        return self.world.store.get("you", "health", HEALTH) <= 0

    def choices(self) -> list[Choice]:
        if self.over:
            return []
        view = self.view()
        out = [c for a in ACTIONS.values() for c in a.offer(view)]
        return sorted(out, key=lambda c: (GROUPS.index(c.group), c.rank, c.label))

    def choose(self, key: tuple | list) -> list[str]:
        key = tuple(key)
        found = [c for c in self.choices() if c.key == key]
        if not found:
            raise KeyError(f"no choice {key!r} now")
        choice = found[0]
        self.commands.append(list(key))
        self.sky_news = {}
        self.new_plants = []
        self.last_sight = Sight()
        beats = ACTIONS[key[0]].perform(self, choice)
        beats += quests.update(self)
        if self.over:
            beats.append(Beat("fallen", {}))
        arrived = key[:2] == ("walk", "to") and any(b.about.get("arrived") == "yes" for b in beats)
        self.text = self._tell(beats, self.last_sight, here=arrived)
        return self.text

    # what actions use ----------------------------------------------------------
    def apply(self, event: Event) -> None:
        self.log.add(event)
        EFFECTS[event.verb](self.world, event)

    def apply_hours(self, hours: float) -> None:
        """Time passes where you stand: the world goes on, and you see what changed."""
        self.apply(Event("passed", self.world.hour, "you", data={"hours": hours}))
        self.last_sight = self.look()

    def look(self, careful: bool = False) -> Sight:
        sight = look(self.world, self.known, self.stats["Perception"], careful)
        self.sky_news.update(sight.sky)
        self.new_plants += sight.new_plants
        return sight

    def rng(self, *name: object):
        return stream(self.seed, "run", len(self.commands), *name)

    def _rng(self, concept: str, n: int):
        return stream(self.seed, "say", len(self.commands), concept, n)

    def _tell(self, beats: list[Beat], sight: Sight, here: bool) -> list[str]:
        """Tell what happened; where you stand only when the land underfoot is not what was last told."""
        k = self.known
        ground = f"{k.get('you', 'on')}:{k.get('you', 'relief')}"
        if ground != k.get("you", "told_ground"):
            here = True
        if here:
            k.learn("you", "told_ground", ground, Source("seen", self.world.hour))
        return self.teller.tell(self.view(), beats, sight.learned, sight.new_places, self.sky_news, here,
                                self.new_plants, sight.herds, sight.folk)

    # saving ------------------------------------------------------------------
    def save(self, path: str | Path) -> None:
        Path(path).write_text(json.dumps({"version": VERSION, "seed": self.seed, "commands": self.commands}))

    @classmethod
    def load(cls, path: str | Path) -> Game:
        data = json.loads(Path(path).read_text())
        if data.get("version") != VERSION:
            raise ValueError(f"a save of {data.get('version')}, not {VERSION}")
        game = cls(data["seed"])
        for key in data["commands"]:
            game.choose(key)
        return game
