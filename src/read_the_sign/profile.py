"""What carries over between runs: avatars, their titles and standing, and visited planets."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path

from .character import Character

PROFILE_VERSION = 1

# Each word of a title is worth +1 to a stat when the avatar lands again.
TITLE_BONUS = {
    "Herald": "Presence", "Keeper": "Stealth", "Archivist": "Intellect", "Liberator": "Vigor",
    "Envoy": "Presence", "Reconciler": "Presence",
    "Peacemaker": "Presence", "Truthteller": "Intellect", "Champion": "Vigor",
    "Slayer": "Vigor", "Provider": "Luck", "Ritualist": "Attention", "Mender": "Intellect",
    "the Strong": "Vigor", "the Swift": "Agility", "the Watchful": "Perception", "the Learned": "Intellect",
    "the Beloved": "Presence", "the Lucky": "Luck", "the Patient": "Attention", "the Unseen": "Stealth",
    "Beastbane": "Vigor", "the Naturalist": "Perception", "the Cursed": "Luck",
}


def title_bonuses(title: str) -> dict[str, int]:
    out: dict[str, int] = {}
    for word, stat in TITLE_BONUS.items():
        if word in title.split(" ", 1)[0:1] or title.endswith(word):
            out[stat] = out.get(stat, 0) + 1
    return out


def body_signature(stats: dict[str, int]) -> str:
    return ",".join(f"{k}={stats[k]}" for k in sorted(stats))


@dataclass
class Avatar:
    id: str
    name: str
    race: str
    stats: dict[str, int]  # as created, before titles
    sight_bonus: int = 0
    titles: list[str] = field(default_factory=list)
    reputation: dict[str, int] = field(default_factory=dict)  # planet (system.Body.ref, or a lone island's seed) -> standing
    runs: int = 0
    tags: list[dict] = field(default_factory=list)  # titles earned by mending problems (titles.Title)
    lost: bool = False  # faded when its days on a planet ran out: never worn again
    standing: dict[str, int] = field(default_factory=dict)  # "planet:people" -> how that people takes this body (deeds.py)
    home: str = ""  # M31: "system:planet:heat" of the world it was grown for ("": the ship's standard body)

    def character(self) -> Character:
        stats = dict(self.stats)
        for t in self.titles:
            for stat, n in title_bonuses(t).items():
                stats[stat] += n
        return Character(self.name, self.race, stats, self.sight_bonus)

    def bonus_text(self) -> str:
        total: dict[str, int] = {}
        for t in self.titles:
            for stat, n in title_bonuses(t).items():
                total[stat] = total.get(stat, 0) + n
        return ", ".join(f"+{n} {s}" for s, n in sorted(total.items())) or "no bonuses yet"


@dataclass
class PlanetRecord:
    seed: int
    name: str
    visits: int = 0
    history: list[dict] = field(default_factory=list)  # one entry per run: avatar, ending, quests
    found: dict[str, list[str]] = field(default_factory=dict)  # things done, for completion
    done: list[str] = field(default_factory=list)  # problem keys mended or lost: they do not come up again
    news: list[str] = field(default_factory=list)  # what runs changed here, told at the next landing
    planet: str = ""  # a site of the star system: its planet (system.Body.ref); "" for a lone island
    charted: list[int] = field(default_factory=list)  # tiles earlier landings saw or walked (y*W+x): the ship's charts
    places: list[str] = field(default_factory=list)  # "x,y" of the places earlier landings reached
    standing: dict[str, int] = field(default_factory=dict)  # people index -> how they take anyone from your ship (deeds.py)
    push: list[str] = field(default_factory=list)  # problems grown from what was left undone here (deeds.ESCALATE)
    changes: list[dict] = field(default_factory=list)  # what landings left on the land here (changes.py)
    aged: float = -1.0  # M33: the epoch when the site last went on without you (space.age)
    left: float = -1.0  # M32: the scout epoch (Profile.days) when the last landing here ended

    def endings(self) -> list[str]:
        return [h["ending"] for h in self.history if h.get("ending")]

    def add_found(self, kind: str, items: list[str]) -> None:
        have = self.found.setdefault(kind, [])
        for item in items:
            if item not in have:
                have.append(item)


@dataclass
class Profile:
    avatars: list[Avatar] = field(default_factory=list)
    planets: list[PlanetRecord] = field(default_factory=list)
    next_id: int = 1
    credits: int = 0  # earned after each run, spent in the ship's workshop
    unlocks: list[str] = field(default_factory=list)
    lost_bodies: list[str] = field(default_factory=list)  # stats of bodies lost for good: never grown again (Carlo)
    system_seed: int = 0  # the star system the ship sails (M11), made at the first start
    days: float = 0.0  # M32 the scout epoch: days gone by in the universe, on planets and between them (the planets move)
    gear: dict[str, int] = field(default_factory=lambda: {"rebreather": 1, "thermal": 1, "cell": 2})  # M31: the ship's stores (needs.GEAR)
    presets: dict[str, list[str]] = field(default_factory=dict)  # M32 rebirth modifiers: "all", "avatar:<id>", "planet:<ref>"
    fuel: int = 100  # M33 the ship itself (space.py): its tanks, its hull, what its hold keeps
    hull: int = 10
    relics: list[dict] = field(default_factory=list)
    rival: dict = field(default_factory=dict)  # the other scout ship: how often met, how it takes you
    moons: dict[str, int] = field(default_factory=dict)  # "planet:moon" -> expeditions made there
    at: int = -1  # M32: the planet the ship is orbiting (-1: the edge of the system, where it came in)
    tales: list[dict] = field(default_factory=list)  # the ship's log: every run told as a tale (chronicle.py), newest last

    def avatar(self, aid: str | None) -> Avatar | None:
        return next((a for a in self.avatars if a.id == aid), None)

    def planet(self, seed: int) -> PlanetRecord | None:
        return next((p for p in self.planets if p.seed == seed), None)

    def new_avatar(self, character: Character) -> Avatar:
        a = Avatar(f"a{self.next_id}", character.name, character.race, dict(character.stats), character.sight_bonus)
        self.next_id += 1
        self.avatars.append(a)
        return a

    def lose(self, avatar: Avatar) -> None:
        """A body dead or faded is gone for good; its stats are kept so that no body like it is ever grown again."""
        avatar.lost = True
        sig = body_signature(avatar.stats)
        if sig not in self.lost_bodies:
            self.lost_bodies.append(sig)

    def to_dict(self) -> dict:
        return {"version": PROFILE_VERSION, **asdict(self)}

    @classmethod
    def from_dict(cls, data: dict) -> Profile:
        return cls(
            avatars=[Avatar(**a) for a in data.get("avatars", [])],
            planets=[PlanetRecord(**p) for p in data.get("planets", [])],
            next_id=int(data.get("next_id", 1)),
            credits=int(data.get("credits", 0)),
            unlocks=[str(u) for u in data.get("unlocks", [])],
            lost_bodies=[str(b) for b in data.get("lost_bodies", [])],
            system_seed=int(data.get("system_seed", 0)),
            days=float(data.get("days", 0.0)),
            **({"gear": {str(k): int(v) for k, v in data["gear"].items()}} if "gear" in data else {}),
            presets={str(k): [str(m) for m in v] for k, v in data.get("presets", {}).items()},
            at=int(data.get("at", -1)),
            fuel=int(data.get("fuel", 100)), hull=int(data.get("hull", 10)),
            relics=[dict(x) for x in data.get("relics", [])], rival=dict(data.get("rival", {})),
            moons={str(k): int(v) for k, v in data.get("moons", {}).items()},
            tales=[dict(x) for x in data.get("tales", [])],
        )


def load_profile(path: Path) -> Profile:
    if not path.exists():
        return Profile()
    data = json.loads(path.read_text(encoding="utf-8"))
    if data.get("version") != PROFILE_VERSION:
        raise ValueError(f"Unsupported profile version: {data.get('version')!r}")
    return Profile.from_dict(data)


def save_profile(profile: Profile, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(profile.to_dict(), indent=2), encoding="utf-8")
    tmp.replace(path)
