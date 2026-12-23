"""M42 the living world (Carlo, 2026-12-23: "a constant active simulation, a real leap; rewrite it if you must").

The world no longer waits for you. `Sim` runs every hour of every being of a site, whether you look or not:

- **Persons** (a whole population, not six names per town: households, kin, children and the old) each choose what to do
  from what they need and what they are: sleep, eat from the house or the granary, work their trade (sow, weed and
  harvest the fields, take the herd out, hunt a herd of the wild, gather, craft, carry goods to another town, tend the
  sick, settle quarrels, tell the old tales), sit together at dusk and talk. Hunger, tiredness, fever and grief are
  numbers that move; temper is numbers too (brave, greedy, kind, talkative, devout, quick to anger).
- **Talk carries beliefs.** What someone saw becomes a belief; when two talk, each passes on what the other has not
  heard, a little changed with every mouth (numbers grow, names get lost). Traders carry news from town to town, so
  what you hear is old, and sometimes wrong.
- **Nature has numbers.** Grazing on every tile grows by season and is eaten; herds graze, move to better ground, breed
  in their season, starve; hunters of the wild take them, leave carcasses that scavengers find; hunters of the towns
  take them too, and a herd hunted too hard dwindles and grows wary.
- **Towns have stores.** A granary filled at harvest and eaten through the winter, fields that grow, a kept herd, a
  market whose prices come from what is in it. Short of food, folk grow thin and quarrel; the greedy steal; a thief
  seen is judged by the elder and may be cast out, and an outlaw on the road robs the traders.
- **Fever spreads** from the sick to those around them, faster among the hungry; healers slow it; some die, and their
  kin mourn them.

Nothing here is a rolled table of "events": everything that happens is what someone did, written as an `Event` that the
narrator (tell.py) reads and that every witness remembers. A trouble of a town (troubles) is read from its state.
"""

from __future__ import annotations

import math
import random

from .. import rng
from ..cycle import place_fauna, route, tile_hours
from .beings import Belief, Event, Herd, House, Person, Town

SCALE = {"small": 6, "medium": 4, "large": 2}  # beasts in a herd of the sim per head counted by cycle.place_fauna
PER_TOWN = {"village": (4, 7), "town": (9, 15)}  # households
FORAGE_GROW = {"spring": 0.05, "summer": 0.035, "autumn": 0.015, "winter": 0.004}
RICH = {"grassland": 1.0, "savanna": 0.9, "forest": 0.8, "jungle": 0.9, "swamp": 0.7, "mangrove": 0.6, "hills": 0.7,
        "beach": 0.3, "taiga": 0.5, "tundra": 0.35, "desert": 0.15, "badlands": 0.2, "mountain": 0.25, "glacier": 0.02,
        "snow": 0.05, "peak": 0.02}
CROP_GROW = {"spring": 0.03, "summer": 0.045, "autumn": 0.0, "winter": 0.0}
MEMORY = 400  # events kept


def _hour_of(t: int):
    from .. import clock

    return clock.moment(t)


YOU = "you"  # M44: the key of the stranger in everyone's opinions
FEEL = {"stranger gave": 25, "stranger healed": 30, "stranger fed": 25, "stranger hunted": 2, "stranger stole": -45,
        "stranger robbed": -55, "came home": 15, "stranger made amends": 30}


class Sim:
    def __init__(self, world, species, flora, seed: int, t0: int = 0) -> None:
        self.world, self.seed, self.t = world, seed, t0
        self.r = random.Random(rng.derive_seed(seed, "sim"))
        self.species = {s.id: s for s in species if s.id != "machine"}
        self.flora = list(flora)
        self.people: dict[str, Person] = {}
        self.houses: dict[str, House] = {}
        self.towns: dict[str, Town] = {}
        self.herds: dict[str, Herd] = {}
        self.events: list[Event] = []
        self.forage: dict[tuple[int, int], float] = {}
        self.carcasses: dict[tuple[int, int], dict] = {}  # tile -> what lies there and since when
        self.graves: dict[str, list] = {}  # town -> [(person id, t)]
        self._routes: dict = {}
        self.season = ""
        self.protected: set[str] = set()  # folk ids that must live (play.protect)
        self.acts: list = []  # M43: what you did to this world, [t, kind, data], done again at its hour on every load
        self._done_acts = 0
        self.defaults()
        self._seed_land()
        self._seed_towns()
        self._seed_people()
        self._settle_in()

    def defaults(self) -> None:
        """M45: what a site keeps between landings (years.py), also set on a sim kept by an older version."""
        d = self.__dict__
        d.setdefault("base", 0)  # the sim's hour at which this landing's turn 0 falls
        d.setdefault("met", set())  # who saw you in person this landing
        d.setdefault("faces", {})  # avatar id -> who knows that body's face
        d.setdefault("walked", {})  # avatar id -> who walked with that body
        d.setdefault("body", "")  # the avatar down there now
        d.setdefault("lived", 0)  # days lived, for the years (years.py)

    # ---------------------------------------------------------------------------------------------------- the start
    def _seed_land(self) -> None:
        w = self.world
        for y in range(w.height):
            for x in range(w.width):
                if w.walkable(x, y):
                    self.forage[(x, y)] = 0.5 + 0.4 * RICH.get(w.biome_at(x, y), 0.4) * self.r.random()
        for h in place_fauna(w, list(self.species.values())):
            s = self.species.get(h.species)
            if s is None:
                continue
            n = max(1, h.count * SCALE[s.size] + self.r.randint(-2, 3))
            self.herds[h.id] = Herd(h.id, s.id, n, h.home, h.home)

    def _seed_towns(self) -> None:
        for lm in sorted(self.world.landmarks.values(), key=lambda x: x.pos):
            if lm.kind in ("village", "town"):
                self._make_town(lm)

    def _make_town(self, lm) -> Town:
        from ..flora import growing

        w = self.world
        key = f"{lm.pos[0]},{lm.pos[1]}"
        people = lm.peoples[0] if lm.peoples else (lm.culture or 0)
        c = w.cultures[people] if w.cultures else None
        near = [p for dx in range(-2, 3) for dy in range(-2, 3) if w.inside(lm.pos[0] + dx, lm.pos[1] + dy)
                for p in growing(w, self.flora, (lm.pos[0] + dx, lm.pos[1] + dy)) if p.edible]
        low = [p for p in near if p.layer in ("ground", "shrub")] or near  # fields are sown with what grows low
        crop = max(low, key=lambda p: (p.food, p.id)).id if low else ""
        t = Town(key, str(lm.name), lm.kind, lm.pos, people, crop=crop, craft=c.craft if c else "")
        self.towns[key] = t
        tame = sorted((s for s in self.species.values() if s.temperament != "aggressive" and s.size != "small"
                       and set(s.biomes) & {w.biome_at(*lm.pos)}), key=lambda s: s.id)
        if tame:
            s = tame[self.r.randrange(len(tame))]
            hid = f"kept-{key}"
            self.herds[hid] = Herd(hid, s.id, self.r.randint(8, 22), lm.pos, lm.pos, wild=False, owner=key)
            t.herd = hid
        return t

    def _seed_people(self) -> None:
        from .. import folk

        named = {}
        for p in folk.everyone(self.world):
            named.setdefault(f"{p.pos[0]},{p.pos[1]}", []).append(p)
        for key, town in self.towns.items():
            self._people_of(town, list(named.get(key, [])))
        # everyone knows everyone in their town a little
        by_town: dict[str, list[str]] = {}
        for p in self.people.values():
            by_town.setdefault(p.town, []).append(p.id)
        for ids in by_town.values():
            self._acquainted(ids)

    def _acquainted(self, ids: list[str]) -> None:
        for a in ids:
            pa = self.people[a]
            for b in self.r.sample(ids, min(len(ids), 8)):
                if b != a and b not in pa.opinion:
                    pa.opinion[b] = round(self.r.gauss(10, 25))

    def _people_of(self, town: Town, folks: list, fresh: bool = True) -> None:
        """The households of a town; `folks` are the persons of folk.py who live there (they are among them)."""
        w = self.world
        lang = w.cultures[town.people].language if w.cultures else None
        lo, hi = PER_TOWN[town.kind]
        for _ in range(self.r.randint(lo, hi)):
            hid = f"{town.key}/h{len(town.houses)}"
            while hid in self.houses:
                hid += "'"
            house = House(hid, town.key)
            self.houses[hid] = house
            town.houses.append(hid)
            ids = []
            for rel, sex, age in self._family():
                n = len(self.people) + 1
                pid = f"p{n}"
                job = "child" if age < 13 else "old" if age > 64 else ""
                p = Person(pid, lang.name(self.r, 2, 3) if lang else f"P{n}", sex, age, town.people, town.key, hid, job,
                           town.pos)
                for trait in ("brave", "greed", "kind", "talk", "pious", "anger", "skill"):
                    setattr(p, trait, round(min(1, max(0, self.r.gauss(0.5, 0.2))), 2))
                if not job and folks and rel in ("head", "partner"):  # the folk of folk.py are real persons here
                    f = folks.pop(0)
                    p.name, p.job, p.named, p.folk_id = str(f.name), _job_of(f.role), True, f.id
                    if f.role == "elder":
                        p.age = max(p.age, 52)
                self.people[pid] = p
                house.members.append(pid)
                ids.append((rel, pid))
            self._kin(ids)
            house.food = 4 + self.r.random() * 8
        for pid in [m for h in town.houses for m in self.houses[h].members]:
            p = self.people[pid]
            if not p.job:
                p.job = self._trade(town, p)
        # how well stocked the town begins: some towns are short (a trouble waiting to happen)
        mouths = sum(len(self.houses[h].members) for h in town.houses)
        town.fields = max(1, round(mouths / 6 * self.r.choice([0.6, 0.9, 1.0, 1.1, 1.3])))  # some towns sow too little
        town.granary = mouths * self.r.choice([1.5, 3, 4, 8, 12, 16, 22])  # some come out of a hard year
        if fresh and self.r.random() < 0.18:  # a fever already in a house when you come (M43: the quest may grow from it)
            ill = [m for h in town.houses[:1] for m in self.houses[h].members][:2]
            for pid in ill:
                self.people[pid].sick = self.r.randint(4, 8)
        town.market = {"food": self.r.randint(5, 20), town.craft or "goods": self.r.randint(3, 10), "herbs": self.r.randint(0, 5)}

    def _family(self) -> list[tuple[str, str, int]]:
        r = self.r
        out = []
        a = r.randint(20, 60)
        out.append(("head", r.choice("fm"), a))
        if r.random() < 0.8:
            out.append(("partner", "m" if out[0][1] == "f" else "f", max(18, a + r.randint(-6, 6))))
        for _ in range(r.choice([0, 1, 1, 2, 2, 3, 4]) if a < 50 else r.choice([0, 1])):
            out.append(("child", r.choice("fm"), max(0, min(a - 17, r.randint(0, 25)))))
        if r.random() < 0.25:
            out.append(("elder", r.choice("fm"), a + r.randint(20, 30)))
        return out

    def _kin(self, ids: list[tuple[str, str]]) -> None:
        rel = dict(ids)
        heads = [pid for k, pid in ids if k in ("head", "partner")]
        kids = [pid for k, pid in ids if k == "child"]
        if len(heads) == 2:
            self.people[heads[0]].kin[heads[1]] = "partner"
            self.people[heads[1]].kin[heads[0]] = "partner"
        for c in kids:
            for h in heads:
                self.people[c].kin[h] = "mother" if self.people[h].sex == "f" else "father"
                self.people[h].kin[c] = "child"
            for d in kids:
                if d != c:
                    self.people[c].kin[d] = "sibling"
        if "elder" in rel and heads:
            e = rel["elder"]
            self.people[e].kin[heads[0]] = "child"
            self.people[heads[0]].kin[e] = "mother" if self.people[e].sex == "f" else "father"
        for a in [pid for _k, pid in ids]:
            for b in self.people[a].kin:
                self.people[a].opinion[b] = 60 + self.r.randint(-20, 30)

    def _trade(self, town: Town, p: Person) -> str:
        r = self.r
        on_road = town.pos in self.world.roads or any(math.dist(town.pos, q) <= 1.5 for q in self.world.roads)
        weights = {"farmer": 6 if town.crop else 0, "herder": 2 if town.herd else 0, "hunter": 3, "gatherer": 2, "crafter": 2,
                   "trader": 1.5 if on_road and len(self.towns) > 1 else 0, "healer": 0.6}
        jobs = [j for j in weights if weights[j]]
        return r.choices(jobs, [weights[j] for j in jobs])[0]

    def _settle_in(self) -> None:
        """A few days run before you land, so the world is in motion when you arrive."""
        for _ in range(48):
            self.hour(quiet=True)
        self.events = [e for e in self.events if e.kind in ("attacked", "kill", "gored", "theft", "death", "blight", "rationing")]

    # ---------------------------------------------------------------------------------------------------- the clock
    def run(self, until: int) -> None:
        until += self.base  # the landing's turns, in the site's own hours (M45)
        while self.t < until:
            self._replay()
            self.hour()
        self._replay()

    # ---------------------------------------------------------------------------------------------------- what you do
    def _replay(self) -> None:
        while self._done_acts < len(self.acts) and self.acts[self._done_acts][0] <= self.t:
            _t, kind, data = self.acts[self._done_acts]
            self._done_acts += 1
            self._act(kind, data)

    def act(self, kind: str, data: dict) -> str:
        """Something you did, now: kept in `acts` so that the world rebuilt from its seed does it again at this hour."""
        self.acts.append([self.t, kind, dict(data)])
        self._done_acts = len(self.acts)
        return self._act(kind, data)

    def _act(self, kind: str, d: dict) -> str:
        pos = tuple(d.get("pos", (-1, -1)))
        if kind == "hunt":  # you brought down a beast of a wild herd: one fewer, and the hunters of the land notice
            herds = [h for h in self.herds.values() if h.wild and h.species == d["species"] and h.count > 0
                     and math.dist(h.pos, pos) <= 8]
            if not herds:
                return ""
            h = min(herds, key=lambda h: (math.dist(h.pos, pos), h.id))
            h.count -= 1
            h.hunts += 1
            h.fear = min(100, h.fear + 40)
            self.event("stranger hunted", pos, [], {"species": h.species, "left": h.count}, 2)
            if h.count <= 0:
                self.event("gone", pos, [], {"species": h.species}, 3)
            fed = self.towns.get(d.get("feed", ""))
            if fed is not None and d.get("meat"):  # M44: the town's hunters come out to carry it home
                fed.granary += d["meat"]
                self.event("stranger fed", fed.pos, [], {"town": fed.key, "n": d["meat"], "species": h.species}, 3)
            return h.id
        if kind in ("follow", "leave", "hurt", "rob"):  # one person: walks with you, comes home, is hurt, is robbed by you
            p = self.people.get(d.get("id", ""))
            if p is None or not p.alive:
                return ""
            if kind == "follow":
                p.away, p.path, p.doing = True, [], "away"
                self.met.add(p.id)
                if p.id not in self.walked.setdefault(self.body, []):
                    self.walked[self.body].append(p.id)
            elif kind == "leave":
                p.away, p.hunger, p.fatigue = False, min(p.hunger, 40.0), min(p.fatigue, 60.0)
                p.pos = tuple(self.towns[p.town].pos) if p.town in self.towns else pos
                self.event("came home", p.pos, [p.id], {"town": p.town}, 2)
            elif kind == "hurt":
                p.health -= d.get("n", 10)
                if p.health <= 0:
                    p.away = False
                    self._die(p, "with the stranger")
            else:
                took = {"coin": p.coin, **{k: v for k, v in p.carry.items()}}
                p.coin, p.carry = 0, {}
                self.event("stranger robbed", p.pos, [p.id], {"took": sorted(took)}, 3)
                return ",".join(f"{k}:{v}" for k, v in took.items() if v)
            return p.id
        if kind == "introduce":  # M47: a friend speaks of you to their own house
            p = self.people.get(d.get("id", ""))
            if p is None or not p.alive:
                return ""
            for kid in sorted(p.kin):
                k = self.people.get(kid)
                if k is not None and k.alive:
                    k.opinion[YOU] = k.opinion.get(YOU, 0) + 12 * (0.5 + p.talk)
            self.event("stranger introduced", p.pos, [p.id], {"town": p.town}, 1)
            return p.id
        if kind == "reconcile":  # M47: two houses at odds brought to one table
            a, b = self.people.get(d.get("a", "")), self.people.get(d.get("b", ""))
            if a is None or b is None:
                return ""
            for x, y in ((a, b), (b, a)):
                for xid in [x.id] + list(x.kin):
                    q = self.people.get(xid)
                    if q is not None:
                        for yid in [y.id] + list(y.kin):
                            if q.opinion.get(yid, 0) < 10:
                                q.opinion[yid] = 10
            self.event("made peace", a.pos, [a.id, b.id], {"town": a.town}, 3)
            return a.id
        if kind in ("amends", "seat"):  # M46: what a quest of the years settled (history.py)
            p = self.people.get(d.get("id", ""))
            if p is None or not p.alive:
                return ""
            if kind == "amends":
                p.opinion[YOU] = max(p.opinion.get(YOU, 0) + 90, 30)
                self.event("stranger made amends", p.pos, [p.id], {"town": p.town}, 3)
                return p.id
            was = self.people.get(d.get("was", ""))
            old = p.job
            if was is not None:  # they change places: the one unseated takes up the other's trade (and its place in folk.py)
                p.folk_id, was.folk_id = was.folk_id, p.folk_id
                p.named, was.named = bool(p.folk_id) or p.named, bool(was.folk_id)
                was.job = old if old not in ("elder", "child", "old") else "farmer"
            p.job = "elder"
            self.event("took up", p.pos, [p.id, d.get("was", "")], {"job": "elder", "town": p.town, "seated": True}, 2)
            return p.id
        town = self.towns.get(d.get("town", ""))
        if town is None:
            return ""
        if kind == "give":  # food into the granary
            town.granary += d["food"]
            town.mood = min(1.0, town.mood + 0.2)
            self.event("stranger gave", town.pos, [], {"town": town.key, "n": d["food"]}, 3)
            return town.key
        if kind == "heal":
            sick = sorted((p for p in self._townsfolk(town) if p.sick > 0), key=lambda p: (p.health, p.id))[: d.get("n", 1)]
            for p in sick:
                p.sick, p.health = -1, max(p.health, 40)
            if sick:
                self.event("stranger healed", town.pos, [p.id for p in sick], {"town": town.key}, 3)
            return ",".join(p.id for p in sick)
        if kind == "steal":  # M44: you took from their granary or their market; seen or not
            n = min(d.get("n", 4), town.granary if d.get("what") == "granary" else town.market.get("food", 0))
            if d.get("what") == "granary":
                town.granary -= n
            else:
                town.market["food"] = town.market.get("food", 0) - n
            if d.get("seen"):
                self.event("stranger stole", town.pos, [], {"town": town.key, "what": d.get("what")}, 3)
            else:
                self.event("theft", town.pos, [], {"seen": False, "what": "food", "town": town.key}, 2)
            return str(n)
        if kind == "market":  # food you sold to (+) or bought from (-) the market
            town.market["food"] = max(0, town.market.get("food", 0) + d["food"])
            return town.key
        return ""

    def hour(self, quiet: bool = False) -> None:
        from .. import clock

        m = _hour_of(self.t - self.base)
        self.period = m.period
        new_season = clock.season(self.t - self.base, self.seed)
        if new_season != self.season:
            if self.season:
                self.event("season", None, [], {"season": new_season, "was": self.season}, 1)
                for town in self.towns.values():  # a bad year comes to some fields
                    if town.crop and new_season == "summer" and self.r.random() < 0.25:
                        town.growth *= 0.4
                        self.event("blight", town.pos, [], {"town": town.key, "crop": town.crop}, 2)
            self.season = new_season
        if m.hour == 0 or not hasattr(self, "_day"):
            self._day = m.day
            self.day()
        if self.t % 2 == 0:
            for h in list(self.herds.values()):
                self._herd(h)
        for p in list(self.people.values()):
            if not p.alive or p.away:
                continue
            self._body(p)
            if p.path:
                self._walk(p)
                continue
            if p.busy <= self.t:
                self._decide(p)
        self.t += 1

    def day(self) -> None:
        s = self.season or "spring"
        for tile, v in self.forage.items():
            cap = RICH.get(self.world.biome_at(*tile), 0.4)
            self.forage[tile] = min(cap, v + FORAGE_GROW.get(s, 0.02) * cap)
        for town in self.towns.values():
            if town.crop:
                town.growth = min(1.0, town.growth + CROP_GROW.get(s, 0.0) * (0.8 + 0.4 * self.r.random()))
            self._fever(town)
            mouths = [p for p in self._townsfolk(town)]
            per = town.granary / max(1, len(mouths))
            town.mood = max(-1.0, min(1.0, (min(per, 20) - 6) / 14 - 0.15 * town.sick_days - 0.3 * bool(self._recent(town, "death", 72))))
            for item, n in list(town.market.items()):  # what is sold out comes back slowly, what piles up is eaten or rots
                town.market[item] = max(0, n + (1 if n < 4 and self.r.random() < 0.3 else 0))
        for h in self.herds.values():
            self._breed(h)
            h.hunts = max(0, h.hunts - 1)
        for tile, c in list(self.carcasses.items()):
            if self.t - c["t"] > 72:
                del self.carcasses[tile]
        from . import years

        years.day(self)
        for p in self.people.values():
            if p.alive:
                p.grief = max(0, p.grief - 1)
                if p.sick > 0:
                    p.sick -= 1
                    if p.sick == 0:
                        p.sick = -1
                        self.event("recovered", p.pos, [p.id], {}, 1)
                if self.r.random() < years.old_age(self, p):
                    self._die(p, "age")
        self._births()
        del self.events[:-MEMORY]

    # ---------------------------------------------------------------------------------------------------- events
    def event(self, kind: str, pos, who: list, data: dict, weight: int = 1) -> Event:
        e = Event(self.t, kind, tuple(pos) if pos else (-1, -1), list(who), dict(data), weight)
        self.events.append(e)
        if weight >= 2 and pos:  # those who saw it remember it
            mine = kind.startswith("stranger")  # M45: who saw you know your face
            for p in self.people.values():
                if p.alive and not p.path and math.dist(p.pos, pos) <= 1.5 and p.id not in who[:1]:
                    self._believe(p, e, "")
                    if mine:
                        self.met.add(p.id)
            for pid in who:
                if pid in self.people:
                    self._believe(self.people[pid], e, "")
                    if mine:  # M47: what a stranger did to one of a house, the house hears of that night
                        for kid in self.people[pid].kin:
                            k = self.people.get(kid)
                            if k is not None and k.alive:
                                self._believe(k, e, pid, 1)
        return e

    def _believe(self, p: Person, e: Event, source: str, hops: int = 0, data: dict | None = None) -> None:
        key = f"{e.kind}:{e.t}:{','.join(e.who[:2])}"
        if key in p.beliefs:
            return
        d = dict(data if data is not None else e.data)
        d.setdefault("kind", e.kind)
        d.setdefault("who", e.who[:3])
        d.setdefault("at", list(e.pos))
        d.setdefault("weight", e.weight)
        p.beliefs[key] = Belief(key, d, e.t, self.t, source, hops).__dict__
        feel = FEEL.get(d["kind"])
        if feel:  # M44: what they hear of you, they feel about you: most if they saw it, most of all if it was done to them
            near = 1.0 if hops == 0 else 0.5 if hops == 1 else 0.3
            kin = 1.3 if any(w in p.kin for w in d.get("who", [])[:3]) else 1  # M47: done to their own blood, they feel it too
            p.opinion[YOU] = p.opinion.get(YOU, 0) + feel * near * (1.6 if p.id in d.get("who", [])[:3] else kin)
        if len(p.beliefs) > 40:  # what matters least and is oldest is forgotten
            worst = min(p.beliefs.values(), key=lambda b: (b["data"].get("weight", 1), b["heard"]))
            del p.beliefs[worst["key"]]

    def regard(self, p: Person) -> float:
        """M44: what this person thinks of you (-100..100)."""
        return max(-100.0, min(100.0, p.opinion.get(YOU, 0)))

    def fondness(self, town: Town) -> float:
        """What the grown folk of a town think of you, on the whole."""
        folk = [p for p in self._townsfolk(town) if p.age > 14]
        return sum(self.regard(p) for p in folk) / len(folk) if folk else 0.0

    def _recent(self, town: Town, kind: str, hours: int) -> list[Event]:
        return [e for e in self.events if e.kind == kind and self.t - e.t <= hours and math.dist(e.pos, town.pos) <= 1.5]

    # ---------------------------------------------------------------------------------------------------- bodies
    def _body(self, p: Person) -> None:
        sleeping = p.doing == "sleep"
        p.hunger = min(100.0, p.hunger + (1.6 if not sleeping else 0.8))
        p.fatigue = max(0.0, p.fatigue - 9) if sleeping else min(100.0, p.fatigue + (2.2 if p.path else 1.4))
        if p.hunger >= 100:
            p.health -= 0.3
        if p.sick > 0:
            p.health -= 0.22 * (1.4 if p.hunger > 70 else 1.0) * (1.5 if p.age < 5 or p.age > 64 else 1.0)
        elif p.health < 100 and p.hunger < 70:
            p.health = min(100.0, p.health + 0.15)
        if p.health <= 0:
            self._die(p, "fever" if p.sick > 0 else "hunger" if p.hunger >= 100 else p.cause or "wounds")

    def _die(self, p: Person, cause: str) -> None:
        if not p.alive:
            return
        if p.folk_id and p.folk_id in self.protected:  # someone the quest needs: badly hurt, not dead
            p.health = 5.0
            return
        p.alive, p.died, p.cause, p.doing, p.path = False, self.t, cause, "dead", []
        self.event("death", p.pos, [p.id], {"cause": cause, "age": p.age, "job": p.job}, 3)
        self.graves.setdefault(p.town, []).append((p.id, self.t))
        for k, rel in p.kin.items():
            q = self.people.get(k)
            if q and q.alive:
                q.grief = 6 if rel in ("partner", "child", "mother", "father") else 3
        house = self.houses.get(p.house)
        if house and p.id in house.members:
            house.members.remove(p.id)

    def _births(self) -> None:
        from . import years

        for p in list(self.people.values()):
            if not (p.alive and p.sex == "f" and 18 <= p.age <= 40 and p.hunger < 60):
                continue
            if not any(rel == "partner" and self.people[k].alive for k, rel in p.kin.items()) or self.r.random() > years.births(self):
                continue
            house = self.houses[p.house]
            n = len(self.people) + 1
            lang = self.world.cultures[p.people].language if self.world.cultures else None
            kid = Person(f"p{n}", lang.name(self.r, 2, 3) if lang else f"P{n}", self.r.choice("fm"), 0, p.people, p.town,
                         p.house, "child", p.pos)
            self.people[kid.id] = kid
            house.members.append(kid.id)
            for k, rel in list(p.kin.items()):
                if rel == "partner":
                    kid.kin[k] = "father" if self.people[k].sex == "m" else "mother"
                    self.people[k].kin[kid.id] = "child"
            kid.kin[p.id] = "mother"
            p.kin[kid.id] = "child"
            self.event("birth", p.pos, [kid.id, p.id], {}, 2)

    def _fever(self, town: Town) -> None:
        folk = self._townsfolk(town)
        sick = [p for p in folk if p.sick > 0]
        hungry = sum(1 for p in folk if p.hunger > 70) / max(1, len(folk))
        if not sick:
            town.sick_days = 0
            if self.r.random() < 0.003 + 0.01 * hungry:
                p = self.r.choice(folk) if folk else None
                if p is not None and p.sick == 0:
                    p.sick = self.r.randint(4, 9)
                    self.event("fever", p.pos, [p.id], {"first": True}, 2)
            return
        town.sick_days += 1
        heal = any(p.job == "healer" and p.sick <= 0 for p in folk)
        for p in folk:
            if p.sick == 0 and self.r.random() < 1 - (1 - (0.025 if heal else 0.045) * (1 + hungry)) ** min(4, len(sick)):
                p.sick = self.r.randint(3, 8)
                self.event("fever", p.pos, [p.id], {}, 2)

    def _townsfolk(self, town: Town) -> list[Person]:
        return [self.people[m] for h in town.houses for m in self.houses[h].members if self.people[m].alive]

    # ---------------------------------------------------------------------------------------------------- walking
    def _go(self, p: Person, goal: tuple[int, int], why: str) -> bool:
        if tuple(p.pos) == tuple(goal):
            return False
        key = (tuple(p.pos), tuple(goal))
        if key not in self._routes:
            self._routes[key] = route(self.world, tuple(p.pos), tuple(goal))
            if len(self._routes) > 4000:
                self._routes.clear()
        path = list(self._routes[key])
        if not path:
            return False
        p.path, p.dest, p.doing = [list(t) for t in path], why, "walk"
        p.what = {"to": why, "from": list(p.pos), "prog": 0.0}
        return True

    def _walk(self, p: Person) -> None:
        p.what["prog"] = p.what.get("prog", 0.0) + 1.0
        while p.path:
            nxt = tuple(p.path[0])
            cost = tile_hours(self.world, nxt) * (1.3 if p.age < 12 or p.age > 64 else 1.0)
            if p.what["prog"] < cost:
                break
            p.what["prog"] -= cost
            p.pos = nxt
            p.path.pop(0)
            self._on_way(p)
            if not p.alive:
                return
        if not p.path:
            self._arrive(p)

    def _on_way(self, p: Person) -> None:
        """What can happen to someone on the road: a beast, an outlaw."""
        if p.outlaw:
            return
        for h in self.herds.values():
            s = self.species[h.species]
            if s.temperament == "aggressive" and h.wild and h.hunger > 60 and math.dist(h.pos, p.pos) <= 1 and self.r.random() < 0.15:
                hurt = self.r.randint(15, 45) if s.size != "small" else self.r.randint(5, 15)
                p.health -= hurt
                p.cause = f"beast:{s.id}"
                h.hunger -= 20
                self.event("attacked", p.pos, [p.id, h.id], {"species": s.id, "hurt": hurt, "lived": p.health > 0}, 3)
                if p.health <= 0:
                    self._die(p, f"beast:{s.id}")
                return
        if p.job == "trader" and p.carry:
            for o in self.people.values():
                if o.alive and o.outlaw and math.dist(o.pos, p.pos) <= 1 and self.r.random() < 0.4:
                    took = dict(p.carry)
                    p.carry, p.coin = {}, p.coin // 2
                    o.carry.update(took)
                    hurt = self.r.randint(0, 25) if p.brave > 0.6 else 0
                    p.health -= hurt
                    self.event("robbed", p.pos, [p.id, o.id], {"goods": took, "hurt": hurt}, 3)
                    return

    def _arrive(self, p: Person) -> None:
        why = p.dest
        p.dest, p.doing, p.what = "", "idle", {}
        p.busy = self.t
        if why.startswith("trade:"):
            self._sell(p, self.towns.get(why[6:]))
        elif why.startswith("hunt:"):
            self._hunt(p, self.herds.get(why[5:]))
        elif why.startswith("fetch:"):  # sent for food: they give what they can spare, and it is carried home
            there = self.towns.get(why[6:])
            if there is not None:
                spare = max(0.0, min(30.0, there.granary - 6 * max(1, len(self._townsfolk(there)))))
                there.granary -= spare
                p.carry["food"] = p.carry.get("food", 0) + round(spare)
                self.event("food given", there.pos, [p.id], {"from": there.key, "n": round(spare)}, 2 if spare else 1)
                self._do(p, "rest", 6, {})
                p.what["back"] = True
                home = self.towns.get(p.town)
                if home:
                    p.busy = self.t + 6
                    self._go(p, home.pos, "bring")
        elif why == "bring":
            home = self.towns.get(p.town)
            n = p.carry.pop("food", 0)
            if home and n:
                home.granary += n
                self.event("food brought", home.pos, [p.id], {"n": n}, 2)
        elif why.startswith("gather"):
            self._gather(p)
        elif why == "home" and p.carry:
                house = self.houses.get(p.house)
                if house is not None:
                    house.food += p.carry.pop("meat", 0) + p.carry.pop("food", 0)
                    for k, v in list(p.carry.items()):
                        if k != "goods-for-sale":
                            house.goods[k] = house.goods.get(k, 0) + v
                            del p.carry[k]

    # ---------------------------------------------------------------------------------------------------- choosing
    def _decide(self, p: Person) -> None:
        town = self.towns.get(p.town)
        home = town.pos if town else p.pos
        night = self.period == "night"
        if p.outlaw:
            return self._outlaw(p)
        if p.sick > 0:
            return self._do(p, "lie sick", 6, {})
        if p.hunger > 55 and self._eat(p):
            return
        if night or p.fatigue > 85:
            if tuple(p.pos) != tuple(home) and p.job != "trader" and self._go(p, home, "home"):
                return
            return self._do(p, "sleep", 8 if night else 4, {})
        if p.grief and self.r.random() < 0.3:
            return self._do(p, "mourn", 3, {"for": self._mourned(p)})
        if self.period == "dusk" and tuple(p.pos) == tuple(home):
            return self._gather_round(p, town)
        if tuple(p.pos) != tuple(home) and p.job not in ("trader", "hunter", "herder", "gatherer") and self._go(p, home, "home"):
            return
        if town and p.hunger > 60 and p.age >= 10 and p.job not in ("trader", "elder") and self.period in ("day", "dawn") \
                and town.granary < 2 * max(1, len(self._townsfolk(town))):
            return self._job_hunter(p, town) if (p.brave > 0.55 and self.r.random() < 0.5) else self._job_gatherer(p, town)
        work = getattr(self, f"_job_{p.job}", None)
        if work is not None and work(p, town) is not False:
            return
        self._do(p, "idle", 2, {})

    def _do(self, p: Person, doing: str, hours: int, what: dict) -> None:
        p.doing, p.what, p.busy = doing, what, self.t + max(1, hours)

    def _eat(self, p: Person) -> bool:
        house, town = self.houses.get(p.house), self.towns.get(p.town)
        if p.carry.get("meat") or p.carry.get("food"):
            k = "meat" if p.carry.get("meat") else "food"
            p.carry[k] -= 1
            if not p.carry[k]:
                del p.carry[k]
            return self._fed(p, "pack", 60)
        here = self._town_at(p.pos)
        if here is None:
            return False
        if here is not town:  # a guest: the market if they can pay, else what the town spares a traveller
            if here.market.get("food", 0) > 0 and p.coin >= self._price(here, "food"):
                p.coin -= self._price(here, "food")
                here.market["food"] -= 1
                return self._fed(p, "market", 60)
            if here.granary > 5 * len(self._townsfolk(here)):
                here.granary -= 1
                return self._fed(p, "guest", 50)
            return False
        lean = town.granary < 4 * max(1, len(self._townsfolk(town)))  # rationing: half a meal
        if house and house.food >= 1:
            house.food -= 1
            return self._fed(p, "house", 60)
        if town.granary >= 0.5:
            take = 0.5 if lean else min(town.granary, 3.0)
            town.granary -= take
            if house and not lean:
                house.food += take - 1
            if lean and not any(e.kind == "rationing" and self.t - e.t < 24 * 10 and e.pos == tuple(town.pos) for e in self.events):
                self.event("rationing", town.pos, [], {"town": town.key}, 2)
            return self._fed(p, "ration" if lean else "granary", 35 if lean else 60)
        if town.market.get("food", 0) > 0 and p.coin >= self._price(town, "food"):
            p.coin -= self._price(town, "food")
            town.market["food"] -= 1
            return self._fed(p, "market", 60)
        if p.hunger > 85 and p.greed > 0.6 and self.r.random() < 0.15:
            return self._steal(p, town)
        return False

    def _fed(self, p: Person, how: str, n: int) -> bool:
        p.hunger = max(0.0, p.hunger - n)
        self._do(p, "eat", 1, {"from": how})
        return True

    def _town_at(self, pos) -> Town | None:
        return self.towns.get(f"{pos[0]},{pos[1]}")

    def _mourned(self, p: Person) -> str:
        dead = [k for k in p.kin if not self.people[k].alive]
        return max(dead, key=lambda k: self.people[k].died) if dead else ""

    # ---------------------------------------------------------------------------------------------------- trades
    def _job_farmer(self, p: Person, town: Town):
        if not town or not town.crop:
            return False
        if self.period not in ("day", "dawn"):
            return False
        s = self.season
        if s == "autumn" and town.growth > 0.2:
            take = min(town.growth, 0.2)
            got = town.fields * take * 120 * (0.8 + 0.4 * p.skill)
            town.growth = max(0.0, town.growth - take)
            town.granary += got
            return self._do(p, "harvest", 5, {"crop": town.crop, "got": round(got)})
        work = {"spring": ("sow", 5), "summer": ("weed", 4), "winter": ("thresh", 3)}.get(s, ("mend", 3))
        if s == "summer" and town.growth > 0.6 and self.r.random() < 0.4:
            work = ("water", 3)
        return self._do(p, work[0], work[1], {"crop": town.crop})

    def _job_herder(self, p: Person, town: Town):
        h = self.herds.get(town.herd) if town else None
        if h is None or self.period not in ("day", "dawn"):
            return False
        best = max(((t, v) for t, v in self.forage.items() if math.dist(t, town.pos) <= 3), key=lambda tv: tv[1], default=None)
        if best and tuple(h.pos) != best[0]:
            h.pos, h.doing = best[0], "grazing"
            p.pos = best[0]
        else:
            p.pos = tuple(h.pos)
        if self.r.random() < 0.3:
            house = self.houses.get(p.house)
            if house:
                house.food += 0.8 * min(1.0, h.count / 10)
        return self._do(p, "herd", 4, {"herd": h.id, "count": h.count})

    def _job_hunter(self, p: Person, town: Town):
        if self.period not in ("day", "dawn") or p.carry.get("meat"):
            if p.carry.get("meat") and town and self._go(p, town.pos, "home"):
                return None
            return False
        game = [h for h in self.herds.values() if h.wild and h.count > 0 and self.species[h.species].temperament != "aggressive"
                and math.dist(h.pos, p.pos) <= 9]
        if not game:
            return False
        h = min(game, key=lambda g: (math.dist(g.pos, p.pos) + 3 * g.hunts, g.id))
        if math.dist(h.pos, p.pos) <= 1.0:
            self._hunt(p, h)
            return None
        if self._go(p, tuple(h.pos), f"hunt:{h.id}"):
            return None
        return False

    def _hunt(self, p: Person, h: Herd | None) -> None:
        if h is None or h.count <= 0 or not p.alive:
            return self._do(p, "idle", 1, {})
        s = self.species[h.species]
        chance = max(0.1, 0.3 + 0.4 * p.skill - 0.06 * h.hunts - (0.12 if s.temperament == "skittish" else 0))
        if self.r.random() < chance:
            h.count -= 1
            h.hunts += 1
            h.fear = 80
            meat = {"small": 2, "medium": 5, "large": 10}[s.size]
            p.carry["meat"] = p.carry.get("meat", 0) + meat
            self.carcasses[tuple(p.pos)] = {"t": self.t, "species": s.id, "by": p.id}
            self.event("hunt", p.pos, [p.id, h.id], {"species": s.id, "left": h.count}, 2 if h.count <= 2 else 1)
            if h.count <= 0:
                self.event("gone", p.pos, [h.id], {"species": s.id}, 2)
        else:
            h.fear = 60
            h.hunts += 1
            if s.size == "large" and self.r.random() < 0.25:
                hurt = self.r.randint(10, 35)
                p.health -= hurt
                p.cause = f"beast:{s.id}"
                self.event("gored", p.pos, [p.id, h.id], {"species": s.id, "hurt": hurt}, 3)
                if p.health <= 0:
                    return self._die(p, f"beast:{s.id}")
            else:
                self.event("missed", p.pos, [p.id, h.id], {"species": s.id}, 1)
        self._do(p, "hunt", 3, {"herd": h.id, "species": s.id})

    def _job_gatherer(self, p: Person, town: Town):
        if self.period not in ("day", "dawn"):
            return False
        if tuple(p.pos) == tuple(town.pos):
            near = [t for t in self.forage if 1 <= math.dist(t, town.pos) <= 3]
            if near and self._go(p, self.r.choice(sorted(near)), "gather"):
                return None
        self._gather(p)
        return None

    def _gather(self, p: Person) -> None:
        from ..flora import growing

        plants = [pl for pl in growing(self.world, self.flora, tuple(p.pos)) if pl.edible or p.job == "healer"]
        if not plants:
            return self._do(p, "idle", 1, {})
        pl = plants[self.r.randrange(len(plants))]
        if p.job == "healer":
            p.carry["herbs"] = p.carry.get("herbs", 0) + 1
        else:
            p.carry["food"] = p.carry.get("food", 0) + (1 if self.r.random() < 0.6 else 2)
        self._do(p, "gather", 4, {"plant": pl.id})
        if p.carry.get("food", 0) + p.carry.get("herbs", 0) >= 3:
            town = self.towns.get(p.town)
            if town:
                p.busy = self.t + 2
                self._go(p, town.pos, "home")

    def _job_crafter(self, p: Person, town: Town):
        if self.period not in ("day", "dawn") or not town:
            return False
        house = self.houses.get(p.house)
        item = town.craft or "goods"
        if house:
            house.goods[item] = house.goods.get(item, 0) + (1 if self.r.random() < 0.3 + 0.4 * p.skill else 0)
            if house.goods.get(item, 0) >= 3:
                house.goods[item] -= 2
                town.market[item] = town.market.get(item, 0) + 2
                p.coin += 2 * self._price(town, item)
                return self._do(p, "sell", 2, {"item": item})
        return self._do(p, "craft", 4, {"item": item})

    def _job_healer(self, p: Person, town: Town):
        if not town:
            return False
        sick = [q for q in self._townsfolk(town) if q.sick > 0 and q.id != p.id]
        if sick:
            q = min(sick, key=lambda x: x.health)
            herbs = p.carry.get("herbs", 0)
            if herbs:
                p.carry["herbs"] = herbs - 1
            q.health = min(100.0, q.health + (8 if herbs else 3))
            if herbs and self.r.random() < 0.3:
                q.sick = max(1, q.sick - 2)
            return self._do(p, "tend", 3, {"patient": q.id, "herbs": bool(herbs)})
        return self._job_gatherer(p, town)

    def _job_trader(self, p: Person, town: Town):
        if not town or self.period not in ("day", "dawn"):
            return False
        if tuple(p.pos) != tuple(town.pos):
            return self._go(p, town.pos, "home") or False
        others = [t for t in self.towns.values() if t.key != town.key]
        if not others or self.r.random() < 0.6:
            return self._do(p, "haggle", 3, {})
        dest = max(others, key=lambda t: (sum(self._price(t, k) for k in town.market if town.market[k] > 2)
                                          - math.dist(t.pos, town.pos) / 6 + self.r.random(), t.key))
        load = {k: min(3, n - 2) for k, n in town.market.items() if n > 2 and k != "food"}
        if town.granary > 30 and dest.granary < 30:
            load["food"] = 4
            town.granary -= 4
        for k, n in load.items():
            if k in town.market:
                town.market[k] -= n
        p.carry = {k: n for k, n in load.items() if n > 0}
        if not p.carry:
            return self._do(p, "haggle", 3, {})
        house = self.houses.get(p.house)
        if house and house.food >= 2:  # food for the road
            house.food -= 2
            p.carry["meat"] = p.carry.get("meat", 0) + 2
        if self._go(p, dest.pos, f"trade:{dest.key}"):
            self.event("caravan", p.pos, [p.id], {"to": dest.key, "goods": dict(p.carry)}, 1)
            return None
        return False

    def _sell(self, p: Person, town: Town | None) -> None:
        if town is None:
            return
        got = 0
        for k, n in p.carry.items():
            town.market[k] = town.market.get(k, 0) + n
            got += n * self._price(town, k)
        p.coin += got
        p.carry = {}
        self.event("trade", town.pos, [p.id], {"town": town.key, "coin": got}, 1)
        # news travels with the trader: what they carry in their head goes to those who meet them, and back
        here = [q for q in self._townsfolk(town) if tuple(q.pos) == tuple(town.pos)]
        for q in self.r.sample(here, min(4, len(here))):
            for _ in range(3):
                self._share(p, q)
                self._share(q, p)
        self._do(p, "trade", 10, {"town": town.key})
        p.busy = self.t + 14
        p.what["return"] = True

    def _job_elder(self, p: Person, town: Town):
        if not town:
            return False
        quarrel = [e for e in self._recent(town, "quarrel", 48) if not e.data.get("settled")]
        theft = [e for e in self._recent(town, "theft", 72) if e.data.get("seen") and not e.data.get("judged")]
        if theft:
            e = theft[0]
            thief = self.people.get(e.who[0])
            e.data["judged"] = True
            if thief and thief.alive:
                harsh = (1 - p.kind) + 0.4 * (len([b for b in thief.beliefs if b.startswith("theft")]) > 1)
                if harsh > 1.0 or (e.data.get("again") and harsh > 0.6):
                    self._cast_out(thief, town, p)
                else:
                    thief.opinion[p.id] = thief.opinion.get(p.id, 0) - 20
                    self.event("judged", town.pos, [thief.id, p.id], {"verdict": "pay", "from": e.who[1:2]}, 2)
            return self._do(p, "judge", 3, {"who": e.who[0]})
        if quarrel:
            e = quarrel[0]
            e.data["settled"] = True
            a, b = (self.people.get(x) for x in e.who[:2])
            if a and b:
                ok = self.r.random() < 0.3 + 0.5 * p.kind
                for x, y in ((a, b), (b, a)):
                    x.opinion[y.id] = x.opinion.get(y.id, 0) + (25 if ok else -10)
                self.event("settled", town.pos, [a.id, b.id, p.id], {"ok": ok, "over": e.data.get("over", "")}, 2)
            return self._do(p, "settle", 3, {"who": e.who[:2]})
        mouths = max(1, len(self._townsfolk(town)))
        if town.granary < 2 * mouths and not any(e.kind == "sent for food" and self.t - e.t < 24 * 8 and e.pos == tuple(town.pos)
                                                    for e in self.events):
            rich = [t for t in self.towns.values() if t.key != town.key and t.granary > 8 * max(1, len(self._townsfolk(t)))]
            runner = next((q for q in self._townsfolk(town) if q.job in ("trader", "hunter") and q.busy <= self.t and not q.path
                           and q.age >= 16), None)
            if rich and runner:
                dest = min(rich, key=lambda t: math.dist(t.pos, town.pos))
                runner.what = {}
                if self._go(runner, dest.pos, f"fetch:{dest.key}"):
                    self.event("sent for food", town.pos, [p.id, runner.id], {"to": dest.key}, 2)
                    return self._do(p, "send", 2, {"who": runner.id, "to": dest.key})
        return self._do(p, "sit", 3, {})

    def _job_keeper(self, p: Person, town: Town):
        return self._do(p, "sit", 3, {})

    def _job_child(self, p: Person, town: Town):
        if p.age >= 8 and self.r.random() < 0.4:
            return self._do(p, "fetch", 2, {"what": self.r.choice(["water", "wood", "dung for the fires"])})
        return self._do(p, "play", 2, {})

    def _job_old(self, p: Person, town: Town):
        if self.r.random() < 0.4:
            return self._do(p, "weave", 3, {})
        return self._do(p, "sit", 3, {})

    # ---------------------------------------------------------------------------------------------------- together
    def _gather_round(self, p: Person, town: Town | None) -> None:
        """Dusk at home: people sit together; they talk, pass on what they heard, and sometimes fall out."""
        if town is None:
            return self._do(p, "idle", 2, {})
        here = [q for q in self._townsfolk(town) if q.id != p.id and tuple(q.pos) == tuple(town.pos) and q.doing in ("talk", "idle", "sit")]
        if not here or self.r.random() > 0.3 + 0.6 * p.talk:
            return self._do(p, "rest", 2, {})
        q = max(here, key=lambda x: p.opinion.get(x.id, 0) + 30 * self.r.random())
        topic = self._share(p, q)
        mood = p.opinion.get(q.id, 0)
        stress = (p.hunger > 70) + (town.mood < -0.3) + (p.grief > 0)
        if mood < -25 and self.r.random() < p.anger * (0.3 + 0.25 * stress):
            over = topic or ("food" if p.hunger > 60 else self.r.choice(["a debt", "a fence", "the herd", "an old slight"]))
            for x, y in ((p, q), (q, p)):
                x.opinion[y.id] = x.opinion.get(y.id, 0) - self.r.randint(10, 25)
            fight = p.anger > 0.75 and p.brave > 0.5 and self.r.random() < 0.3
            if fight:
                q.health -= self.r.randint(5, 20)
                q.cause = "a fight"
            self.event("quarrel", town.pos, [p.id, q.id], {"over": over if isinstance(over, str) else "news", "fight": fight}, 2)
            self._do(p, "quarrel", 1, {"with": q.id})
            return
        p.opinion[q.id] = p.opinion.get(q.id, 0) + self.r.randint(0, 4)
        q.opinion[p.id] = q.opinion.get(p.id, 0) + self.r.randint(0, 4)
        self._do(p, "talk", 2, {"with": q.id, "about": topic})
        if q.busy <= self.t + 1:
            self._do(q, "talk", 2, {"with": p.id, "about": topic})

    def _share(self, p: Person, q: Person) -> str:
        """p tells q the weightiest, freshest thing q has not heard; it changes a little on the way."""
        news = [b for b in p.beliefs.values() if b["key"] not in q.beliefs and self.t - b["heard"] < 24 * 20]
        if not news:
            return ""
        b = max(news, key=lambda x: (x["data"].get("weight", 1), x["heard"]))
        data = dict(b["data"])
        if b["hops"] >= 1 and self.r.random() < 0.3:  # a retelling grows
            for k in ("hurt", "left", "coin"):
                if isinstance(data.get(k), int):
                    data[k] = max(0, data[k] + self.r.choice([-2, 2, 5, 10]))
            if self.r.random() < 0.3 and len(data.get("who", [])) > 1:
                data["who"] = data["who"][:1]
        e = Event(b["t"], data.get("kind", "news"), tuple(data.get("at", (-1, -1))), data.get("who", []), data, data.get("weight", 1))
        self._believe(q, e, p.id, b["hops"] + 1, data)
        return b["key"]

    def _steal(self, p: Person, town: Town | None) -> bool:
        if town is None:
            return False
        richest = max((self.houses[h] for h in town.houses if h != p.house), key=lambda h: h.food, default=None)
        if richest is None or richest.food < 2:
            return False
        richest.food -= 2
        p.carry["food"] = p.carry.get("food", 0) + 2
        owner = richest.members[0] if richest.members else ""
        seen = self.r.random() < 0.45
        again = any(b.startswith("theft") and p.id in self.people[p.id].beliefs[b]["data"].get("who", [])[:1] for b in p.beliefs)
        self.event("theft", town.pos, [p.id, owner], {"seen": seen, "again": again, "what": "food"}, 2 if seen else 1)
        if seen and owner in self.people:
            self.people[owner].opinion[p.id] = self.people[owner].opinion.get(p.id, 0) - 50
        self._do(p, "steal", 1, {"from": owner})
        return True

    def _cast_out(self, thief: Person, town: Town, elder: Person) -> None:
        thief.outlaw = True
        town.banned.append(thief.id)
        house = self.houses.get(thief.house)
        if house and thief.id in house.members:
            house.members.remove(thief.id)
        self.event("cast out", town.pos, [thief.id, elder.id], {"town": town.key}, 3)
        spots = sorted(t for t in self.world.roads if 4 <= math.dist(t, town.pos) <= 9)
        if spots:
            self._go(thief, self.r.choice(spots), "hide")

    def _outlaw(self, p: Person) -> None:
        if p.hunger > 60 and (p.carry.get("food") or p.carry.get("meat")):
            self._eat(p)
            return
        if p.hunger > 70:
            self._gather(p)
            return
        self._do(p, "lurk", 4, {})

    # ---------------------------------------------------------------------------------------------------- beasts
    def _herd(self, h: Herd) -> None:
        if h.count <= 0:
            return
        s = self.species[h.species]
        tile = tuple(h.pos)
        f = self.forage.get(tile, 0.0)
        need = 0.0015 * h.count * {"small": 0.3, "medium": 1, "large": 2.5}[s.size]
        eat = min(f, need)
        self.forage[tile] = f - eat
        h.hunger = max(0.0, min(100.0, h.hunger + 6 * (1 - 2 * eat / max(need, 1e-6))))
        h.fear = max(0.0, h.fear - 8)
        if s.temperament == "aggressive":
            return self._hunter(h, s)
        if h.fear > 40:
            h.doing = "fleeing"
            self._step(h, away_from=tile, wild=h.wild)
            return
        if not h.wild:
            if self.period == "night" and h.owner in self.towns:
                h.pos, h.doing = self.towns[h.owner].pos, "penned"
            return
        if f < 0.15 or self.r.random() < 0.1:
            h.doing = "moving"
            self._step(h, wild=True)
        else:
            h.doing = "grazing" if self.period != "night" or s.active == "night" else "resting"
        if h.hunger >= 100 and self.r.random() < 0.04:
            h.count -= 1
            self.event("starved", h.pos, [h.id], {"species": s.id, "left": h.count}, 1)

    def _hunter(self, h: Herd, s) -> None:
        if h.hunger < 50:
            h.doing = "resting" if self.r.random() < 0.6 else "prowling"
            if self.r.random() < 0.15:
                self._step(h, wild=True)
            return
        prey = [o for o in self.herds.values() if o.count > 0 and o.id != h.id and math.dist(o.pos, h.pos) <= 3
                and self.species[o.species].temperament != "aggressive"]
        if not prey:
            h.doing = "hunting"
            self._step(h, wild=True)
            return
        o = min(prey, key=lambda x: (math.dist(x.pos, h.pos), x.id))
        h.pos = tuple(o.pos)
        if self.r.random() < 0.35:
            o.count -= 1
            o.fear = 90
            h.hunger = max(0.0, h.hunger - 60)
            h.doing = "feeding"
            self.carcasses[tuple(o.pos)] = {"t": self.t, "species": o.species, "by": h.id}
            kept = not o.wild
            self.event("kill", o.pos, [h.id, o.id], {"species": s.id, "prey": o.species, "kept": kept, "left": o.count}, 2 if kept else 1)
        else:
            o.fear = 70
            h.doing = "stalking"

    def _step(self, h: Herd, away_from=None, wild: bool = True) -> None:
        x, y = h.pos
        options = [(x + dx, y + dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1) if (dx or dy)
                   and (x + dx, y + dy) in self.forage and math.dist((x + dx, y + dy), h.home) <= 5]
        if not options:
            return
        if away_from is not None:
            options.sort(key=lambda t: -math.dist(t, away_from))
            h.pos = options[0]
            return
        towns = [t.pos for t in self.towns.values()]
        h.pos = max(options, key=lambda t: self.forage[t] + 0.2 * self.r.random() - (0.5 if any(math.dist(t, q) < 2 for q in towns) else 0))

    def _breed(self, h: Herd) -> None:
        from .. import ecology

        if h.count <= 0:
            return
        s = self.species[h.species]
        eco = ecology.of(self.world, list(self.species.values()), self.flora)
        ways = eco.ways.get(s.id)
        if ways is None or ways.breeds != self.season:
            return
        room = {"small": 60, "medium": 30, "large": 8}[s.size]
        if h.count >= 2 and h.hunger < 60 and self.r.random() < 0.12 * (1 - h.count / room):
            n = max(1, round(h.count * {"small": 0.25, "medium": 0.12, "large": 0.08}[s.size]))
            h.count += n
            h.young += n
            self.event("young", h.pos, [h.id], {"species": s.id, "n": n}, 1)

    # ---------------------------------------------------------------------------------------------------- prices, troubles
    def _price(self, town: Town, item: str) -> int:
        base = {"food": 2, "herbs": 3, "meat": 3}.get(item, 4)
        stock = max(0, town.market.get(item, 0))
        short = 1.0 + (0.8 if item == "food" and town.granary < 3 * max(1, len(town.houses) * 4) else 0)
        return max(1, round(base * short * 6 / (stock + 3)))

    def troubles(self, town: Town) -> list[tuple[str, dict]]:
        """What is wrong in a town, read from what is: the seeds of the quests to come."""
        out = []
        folk = self._townsfolk(town)
        per = town.granary / max(1, len(folk))
        if per < 3 or (per < 5 and self.season in ("winter", "autumn", "spring")):
            out.append(("hunger", {"days": round(per, 1)}))
        sick = [p.id for p in folk if p.sick > 0]
        if len(sick) >= 2:
            out.append(("fever", {"sick": sick}))
        hurt = [e for e in self.events if e.kind in ("attacked", "kill") and self.t - e.t < 24 * 6 and math.dist(e.pos, town.pos) <= 5
                and (e.kind == "attacked" or e.data.get("kept"))]
        if hurt:
            out.append(("beast", {"species": hurt[-1].data["species"], "times": len(hurt)}))
        gone = [h for h in self.herds.values() if h.wild and h.count <= 2 and math.dist(h.home, town.pos) <= 8
                and self.species[h.species].temperament != "aggressive"]
        if gone:
            out.append(("game", {"herd": gone[0].id, "species": gone[0].species}))
        outlaws = [p.id for p in self.people.values() if p.alive and p.outlaw and math.dist(p.pos, town.pos) <= 10]
        if outlaws:
            out.append(("outlaw", {"who": outlaws}))
        feud = [(a.id, b) for a in folk for b, o in a.opinion.items() if o < -60 and b in self.people and self.people[b].alive
                and self.people[b].opinion.get(a.id, 0) < -40]
        if feud:
            out.append(("feud", {"pair": list(feud[0])}))
        return out


def _job_of(role: str) -> str:
    return {"elder": "elder", "healer": "healer", "hunter": "hunter", "herder": "herder", "trader": "trader",
            "keeper": "keeper", "ferryman": "gatherer", "smith": "crafter"}.get(role, "farmer")
