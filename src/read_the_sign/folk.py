"""The folk of a site (M12, Carlo: "peoples with wants, persons with a name"): who lives in each village and town.

Every settlement has a few persons, made once from the world's seed: a name in their people's tongue, a role (the
elder, a healer, a hunter...) that says what they know of the land, a temper, and something they want for themselves
(a property they would take as a gift). What a person thinks about the quest's problem comes from the cause chain
(causes.py): those whose role sees that part of the world know it; the others believe something, often wrong.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from . import marks, rng, tech

# role: what it means, what it sees of the world (causes.Link.role), what they say when asked about themselves
ROLES = {
    "elder": ("keeps the law and the memory of the town", "history"),
    "healer": ("knows the plants that cure and the ones that kill", "plants"),
    "hunter": ("follows the beasts of the land", "beasts"),
    "herder": ("keeps the herds and knows the pastures", "herds"),
    "trader": ("walks the roads and hears everything", "roads"),
    "keeper": ("keeps the old songs and the tongue", "lore"),
    "ferryman": ("lives by the river and knows its moods", "water"),
    "smith": ("works stone, bone and metal", "craft"),
}
TEMPERS = {
    "proud": "stands very straight and speaks only when it suits them",
    "kind": "smiles at you before they know who you are",
    "wary": "keeps their hands where you can see them, and watches yours",
    "greedy": "looks first at what you carry",
    "pious": "touches the ground before they speak",
    "weary": "has not slept well in a long time",
    "curious": "asks you three questions for every one you ask",
    "stubborn": "has made up their mind about most things long ago",
    "fearful": "jumps at every noise",
    "cheerful": "laughs easily, even now",
}
WANTS = ["glowing", "hard", "soft", "warm", "scented", "healing", "resonant", "sharp", "nutritious", "fibrous", "buoyant"]


@dataclass
class Person:
    id: str
    name: marks.Name
    people: int
    role: str
    town: str  # the town's name (plain)
    pos: tuple[int, int]
    temper: str
    want: str  # a property they would gladly take as a gift
    job: str = ""  # what their trade is called among a people of their level (tech.JOBS): an engineer, not a smith
    does: str = ""

    def label(self) -> str:
        """"Ama, the healer of Ostal" (marked)."""
        return f"{self.name}, the {self.job or self.role} of {marks.Name(self.town, 'place', f'{self.pos[0]},{self.pos[1]}')}"

    def sees(self) -> str:
        return ROLES[self.role][1]

    def look(self, culture=None) -> str:
        who = f"{culture.look()}, who " if culture is not None else "someone who "
        return f"{marks.cap(who)}{TEMPERS[self.temper]}. As {self.job or self.role}, they {self.does or ROLES[self.role][0]}."


def town_folk(world, lm) -> list[Person]:
    """The persons of one settlement, always the same for the same world."""
    r = rng.stream(world.seed, "folk", f"{lm.pos[0]},{lm.pos[1]}")
    people = lm.peoples[0] if lm.peoples else (lm.culture or 0)
    cultures = world.cultures
    roles = ["elder"]
    near = {world.biome_at(x, y) for x in range(lm.pos[0] - 4, lm.pos[0] + 5) for y in range(lm.pos[1] - 4, lm.pos[1] + 5)
            if world.inside(x, y)}
    if any(math.dist(lm.pos, q) <= 3 for q in world.river_at):
        roles.append("ferryman")
    if lm.pos in world.roads or any(math.dist(lm.pos, q) <= 1.5 for q in world.roads):
        roles.append("trader")
    roles += ["healer", "hunter" if near & {"forest", "jungle", "taiga", "hills", "mountain", "swamp", "mangrove"} else "herder"]
    roles.append("keeper" if lm.kind == "town" else r.choice(["herder", "smith"]))
    if lm.kind == "town":
        roles.append("smith")
    out, used = [], set()
    for i, role in enumerate(dict.fromkeys(roles)):
        who = people
        if lm.peoples and len(lm.peoples) > 1 and i >= 3:  # a mixed town: some of the others too
            who = lm.peoples[i % len(lm.peoples)]
        lang = cultures[who].language if cultures else None
        name = lang.name(r, 2, 3) if lang else f"Person{i}"
        while name in used and lang:
            name = lang.name(r, 2, 3)
        used.add(name)
        pid = f"{lm.pos[0]},{lm.pos[1]}:{i}"
        c = cultures[who] if cultures else None
        out.append(Person(pid, marks.Name(name, "folk", pid), who, role, str(lm.name), lm.pos,
                          r.choice(sorted(TEMPERS)), r.choice(WANTS), tech.job(role, c), tech.does(role, c, ROLES[role][0])))
    return out


def everyone(world) -> list[Person]:
    if not hasattr(world, "_folk"):
        world._folk = [p for lm in sorted(world.landmarks.values(), key=lambda x: x.pos)
                       if lm.kind in ("village", "town") for p in town_folk(world, lm)]
    return world._folk


def by_id(world, pid: str) -> Person | None:
    return next((p for p in everyone(world) if p.id == pid), None)


def at(world, pos) -> list[Person]:
    return [p for p in everyone(world) if p.pos == pos]


def knower(world, sees: str, pos, people: int | None = None, reach=None) -> Person | None:
    """Who would know this part of the world: the nearest person whose role sees it (of the people, if given), among
    those you can walk to (`reach`)."""
    every = [p for p in everyone(world) if reach is None or p.pos in reach]
    folk = [p for p in every if p.sees() == sees and (people is None or p.people == people)]
    folk = folk or [p for p in every if p.sees() == sees]
    folk = folk or [p for p in every if p.role == "elder"]
    return min(folk, key=lambda p: (math.dist(p.pos, pos), p.id)) if folk else None
