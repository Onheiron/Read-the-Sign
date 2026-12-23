"""How the sim's ids are said in the text (tell.py): the game's own names, from the encyclopedia's words (codex.py)."""

from __future__ import annotations

import math

from .. import marks


class Names:
    def __init__(self, sim, codex) -> None:
        self.sim, self.codex = sim, codex
        self.plants = {p.id: p for p in sim.flora}

    def place(self, key: str) -> str:
        t = self.sim.towns.get(key)
        if t is None:
            return "another town"
        lm = self.sim.world.landmarks.get(tuple(t.pos))
        return lm.name if lm is not None else t.name

    def near(self, pos) -> str:
        t = min(self.sim.towns.values(), key=lambda t: math.dist(t.pos, pos), default=None)
        if t is None:
            return "out there"
        d = math.dist(t.pos, pos)
        return f"in {self.place(t.key)}" if d < 1 else f"near {self.place(t.key)}" if d < 5 else f"out past {self.place(t.key)}"

    def plant(self, pid: str) -> str:
        p = self.plants.get(pid)
        if p is None:
            return "crop"
        return self.codex.ref(p) if self.codex else p.kind

    def beast(self, sid: str, n: int) -> str:
        s = self.sim.species.get(sid)
        if s is None:
            return "a beast" if n == 1 else "beasts"
        word = self.codex.word(f"animal:{sid}") if self.codex else s.name
        name = marks.tag("animal", sid, word)
        if n == 1:
            return f"{'an' if str(word)[:1].lower() in 'aeiou' else 'a'} {name}"
        return marks.plural(name)

    def scavenger(self, tile) -> str:
        small = [s for s in self.sim.species.values() if s.size == "small" and s.temperament != "aggressive"]
        return self.beast(min(small, key=lambda s: s.id).id, 2) if small else "carrion-eaters"

    def craft(self, craft: str) -> str:
        return craft or "their work"

    def craftsman(self, p) -> str:
        return "craftsman" if p.sex == "m" else "craftswoman"
