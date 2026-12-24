"""The living site: every person, house, town and herd, hour by hour.

Who people are (names, kin, trades, homes) is in the world store; how they are now (hungry,
tired, ill, where they are, what they are doing) is in arrays here, one row a person, so an
hour of the whole site is a few numpy steps. What happens (a birth, a fever, a theft, a beast
that strikes) is an Event in the sim's log; those who saw it believe it as a Tale, and tell
it at dusk to those who did not, a little changed with every mouth. Traders carry it from town
to town. Nothing here is chosen by a script: it comes from needs, the land and the season.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace

import numpy as np

from ..core.events import EFFECTS, Event, Log, effect
from ..core.rng import array_stream, stream
from ..data import folk as F
from ..data import rumours as R
from ..gen.cosmos import sky_at

TRADES = ("child", "farmer", "herder", "hunter", "gatherer", "fisher", "crafter", "trader", "healer", "elder", "old")
T = {t: i for i, t in enumerate(TRADES)}
OUTSIDE = np.array([t in ("farmer", "herder", "hunter", "gatherer", "fisher") for t in TRADES])
WORKS = np.array([t not in ("child", "old") for t in TRADES])
# Meals an hour of work brings home.
YIELD = np.array([{"farmer": 0.27, "herder": 0.2, "gatherer": 0.18, "fisher": 0.2}.get(t, 0.0) for t in TRADES])
SEASON = {"spring": 0.6, "summer": 1.0, "autumn": 1.6, "winter": 0.1, "": 0.8}
YEAR_H = 8766.0             # hours in a year of age (folk count years as their kind always has)
MEAL = 45.0                 # how much hunger a meal takes away
NEED = 24 * 2.0 / MEAL      # meals a person eats in 24 hours, near enough
PRE_DAYS = 20               # the site lives this long before the landing (so it has troubles of its own)
STARVE = 0.25               # health lost an hour with nothing to eat (some two weeks to die)
MEAT = {"small": 6, "medium": 18, "large": 40}

# what people are doing
SLEEP, HOME, WORK, CRAFT, SICK, AWAY, PLAY = range(7)
DOING = ("asleep", "at home", "at work outside", "at work in the town", "sick abed", "away", "about the town")


@dataclass(frozen=True)
class Trip:
    """Someone on the road between two towns."""
    to: int
    arrive: float       # the hour they get there
    carry: float        # meals they bring
    frm: int
    left: float         # the hour they set out
    why: str = "trade"  # trade, food (sent for), heal (called to the sick)


@dataclass(frozen=True)
class Tale:
    """One person's version of something that happened."""
    root: int           # the event it is about
    verb: str
    who: str            # a person, a species, "you", "someone"
    whom: str
    town: str           # where
    count: int
    hour: float         # when, as they believe
    hops: int           # mouths it went through: 0 = they saw it
    heard: float
    by: int             # the row of who told them, -1 if they saw it

    @property
    def weight(self) -> int:
        return R.NEWS[self.verb][0]


class Sim:
    def __init__(self, world) -> None:
        self.world = world
        st = world.store
        self.np = array_stream(world.seed, "sim")
        self.r = stream(world.seed, "sim", "choices")
        self.log = Log()
        self.towns = [e for e in st.of_kind("place") if st.get(e, "type") in ("village", "town")]
        self.town_of = {t: i for i, t in enumerate(self.towns)}
        self.houses = st.of_kind("house")
        self.house_of = {h: i for i, h in enumerate(self.houses)}
        self.ids = list(st.of_kind("person"))
        self.row = {p: i for i, p in enumerate(self.ids)}
        n = len(self.ids)
        g = self.np
        self.alive = np.ones(n, bool)
        self.age = np.array([st.get(p, "age") * YEAR_H + g.uniform(0, YEAR_H) for p in self.ids])
        self.trade = np.array([T[st.get(p, "trade")] for p in self.ids], np.int8)
        self.house = np.array([self.house_of[st.get(p, "house")] for p in self.ids], np.int32)
        self.home = np.array([self.town_of[st.get(p, "town")] for p in self.ids], np.int32)
        self.peoples = [p for p in st.of_kind("people") if not st.get(p, "gone")]
        self.folk = np.array([self.peoples.index(st.get(p, "people")) for p in self.ids], np.int8)
        k = len(self.peoples)
        self.feel = np.array([[st.get(a, f"feels:{b}", 0.0) if a != b else 1.0 for b in self.peoples]
                              for a in self.peoples]).reshape(k, k)
        self.mixed = [len(set(self.folk[self.home == t].tolist())) > 1 for t in range(len(self.towns))]
        self.at = self.home.copy()
        self.hunger = g.uniform(0, 40, n)
        self.fatigue = g.uniform(0, 40, n)
        self.health = np.full(n, 100.0)
        self.fever = np.zeros(n)
        self.immune = np.zeros(n)
        self.kind = g.beta(4, 3, n)          # how kind they are, 0..1
        self.chatty = g.beta(3, 3, n)
        self.doing = np.full(n, HOME, np.int8)
        self.last_meal = np.full(n, -1e9)
        self.beliefs: list[dict[int, Tale]] = [{} for _ in range(n)]
        self.opinion: list[dict[str, float]] = [{} for _ in range(n)]
        self.trips: dict[int, Trip] = {}
        self.shown: dict[int, tuple[str, float]] = {}   # town -> a herd shown to its hunters, until when
        self.stay: dict[int, float] = {}          # row -> hour a trader means to leave
        nt = len(self.towns)
        pops = np.bincount(self.home, minlength=nt).astype(float)
        self.food = np.array([len(st.get(h, "members", ())) * NEED * g.uniform(1, 6) for h in self.houses])
        self.house_town = np.array([self.town_of[st.get(h, "town")] for h in self.houses], np.int32)
        # what is stored depends on how long since the harvest
        sky = sky_at(world.planet, world.latitude, -PRE_DAYS * 24.0, world.start)
        lo, hi = {"autumn": (30, 90), "winter": (50, 110), "spring": (15, 60), "summer": (6, 40)}.get(sky.season, (15, 60))
        self.granary = pops * NEED * g.uniform(lo, hi, nt) * np.where(g.random(nt) < 0.3, 0.12, 1.0)
        self.fields = np.ones(nt)
        self.flock = np.array([6.0 * int(((self.trade == T["herder"]) & (self.home == i)).sum()) for i in range(nt)])
        self.told_short = np.full(nt, -1e9)
        self.links: dict[int, list[tuple[int, float]]] = {i: [] for i in range(nt)}
        for r in st.of_kind("road"):
            a, b, h = self.town_of[st.get(r, "a")], self.town_of[st.get(r, "b")], st.get(r, "hours")
            self.links[a].append((b, h))
            self.links[b].append((a, h))
        self.herds = st.of_kind("herd")
        self.cap = {h: st.get(h, "count") * 1.6 for h in self.herds}
        self.fruit = self._fruit()
        self.hour = -PRE_DAYS * 24.0
        self.period = ""
        self.season = ""
        world.sim = self
        self.run_to(0.0)

    # ---------------------------------------------------------------------------------------- time
    def run_to(self, hour: float) -> None:
        while self.hour + 1.0 <= hour + 1e-9:
            self.step()

    def step(self) -> None:
        w = self.world
        sky = sky_at(w.planet, w.latitude, self.hour, w.start)
        was, self.period, self.season = self.period, sky.period, sky.season
        if self.period == "dawn" and was != "dawn":
            self.day()
        self._hour()
        if self.period == "dusk" and was != "dusk":
            self.talk()
        if self.period == "night" and was != "night":
            self._thieves()
        self._arrivals()
        self.hour += 1.0

    def _hour(self) -> None:
        live = self.alive
        night = self.period == "night"
        away = np.zeros(len(live), bool)
        if self.trips:
            away[list(self.trips)] = True
        tired = (self.fatigue > 15) & night | (self.fatigue > 95)
        sick = (self.fever > 0) & (self.health < 70)
        adult = self.trade != T["child"]
        light = self.period in ("dawn", "day")
        works = WORKS[self.trade] & light & (self.health > 35) & ~sick & ~tired & ~away
        doing = np.where(works, np.where(OUTSIDE[self.trade], WORK, CRAFT), np.where(adult, HOME, PLAY))
        doing = np.where(sick, SICK, doing)
        doing = np.where(tired, SLEEP, doing)
        doing = np.where(away, AWAY, doing)
        self.doing = np.where(live, doing, SLEEP).astype(np.int8)
        awake = live & (self.doing != SLEEP)
        self.age[live] += 1.0
        self.hunger[live] += np.where(awake[live], 2.2, 1.1)
        self.fatigue[live] = np.clip(self.fatigue[live] + np.where(awake[live], 2.4, -7.0), 0, 100)
        self._work()
        self._eat(awake)
        self._body()

    def _work(self) -> None:
        working = self.alive & (self.doing == WORK)
        if not working.any():
            return
        rows = np.nonzero(working)[0]
        towns = self.at[rows]
        tr = self.trade[rows]
        rate = YIELD[tr].copy()
        farm = tr == T["farmer"]
        rate[farm] *= SEASON[self.season] * self.fields[towns[farm]]
        herd = tr == T["herder"]
        rate[herd] *= np.minimum(1.0, self.flock[towns[herd]] / 6.0)
        gather = tr == T["gatherer"]
        if gather.any():
            rate[gather] *= np.array([self.fruit[t].get(self.season, 0.1) for t in towns[gather]]) * 2.0
        np.add.at(self.food, self.house[rows], rate)

    def _eat(self, awake: np.ndarray) -> None:
        want = awake & (self.hunger > 55) & (self.hour - self.last_meal >= 5)
        if not want.any():
            return
        rows = [int(i) for i in np.nonzero(want)[0]]
        self.r.shuffle(rows)
        for i in rows:
            h = self.house[i]
            if self.food[h] >= 1.0:
                self.food[h] -= 1.0
            else:
                t = self.at[i]
                if self.granary[t] >= 1.0:
                    self.granary[t] -= 1.0
                elif self.r.random() < self.fruit[t].get(self.season, 0.05) * 0.5 + 0.05:
                    self.hunger[i] = max(0.0, self.hunger[i] - MEAL * 0.5)   # what the wild gives the hungry
                    self.last_meal[i] = self.hour
                    continue
                else:
                    continue
            self.hunger[i] = max(0.0, self.hunger[i] - MEAL)
            self.last_meal[i] = self.hour

    def _body(self) -> None:
        live = self.alive
        starving = live & (self.hunger >= 100)
        self.hunger = np.minimum(self.hunger, 110)
        ill = live & (self.fever > 0)
        frail = (self.age < 8 * YEAR_H) | (self.age > 65 * YEAR_H)
        healer = np.zeros(len(self.towns), bool)
        hl = live & (self.trade == T["healer"]) & (self.fever == 0) & (self.doing != AWAY)
        healer[self.at[hl]] = True
        harm = np.where(ill, 0.22 * np.where(frail, 1.5, 1.0) * np.where(healer[self.at], 0.5, 1.0)
                        * np.where(self.hunger > 70, 1.5, 1.0), 0.0)
        harm += np.where(starving, STARVE, 0.0)
        mend = np.where(live & ~ill & (self.hunger < 70), 0.35, 0.0)
        self.health = np.clip(self.health - harm + mend, 0, 100)
        self.fever = np.where(ill, self.fever - 1, self.fever)
        self.immune = np.maximum(self.immune - 1, 0)
        for i in np.nonzero(ill & (self.fever <= 0) & (self.health > 0))[0]:
            self.immune[i] = 24 * 40
            self.event("recovered", self.ids[i], town=self.at[i], witnesses=self._house(i))
        for i in np.nonzero(live & (self.health <= 0))[0]:
            cause = "fever" if self.fever[i] > 0 else "hunger" if self.hunger[i] >= 100 else "wounds"
            self.die(i, cause)

    # ---------------------------------------------------------------------------------------- the day
    def day(self) -> None:
        g = self.np
        nt = len(self.towns)
        live = self.alive
        need_house = np.bincount(self.house[live], minlength=len(self.houses)) * NEED
        surplus = self.food - need_house * 4
        give = np.where(surplus > 0, surplus * 0.5, 0.0)
        self.food -= give
        np.add.at(self.granary, self.house_town, give)
        self.fields = np.minimum(1.0, self.fields + 0.02)
        for t in range(nt):
            pop = int((live & (self.home == t)).sum())
            if not pop:
                continue
            days = self.granary[t] / (pop * NEED)
            if days < 4 and self.hour - self.told_short[t] > 24 * 10:
                self.told_short[t] = self.hour
                elder = self.world.store.get(self.towns[t], "elder")
                self.event("short of food", elder or "someone", town=t, count=round(days), witnesses=self._present(t, 12))
            if self.season in ("summer", "autumn") and g.random() < 0.003:
                self.fields[t] = 0.3
                self.event("blight", "", town=t, witnesses=self._present(t, 8))
        self._fevers()
        self._births_and_age()
        self._herds()
        self._hunts()
        self._traders()
        if int(self.hour) % (24 * 5) < 24:
            self._forget()

    def _fevers(self) -> None:
        g = self.np
        live = self.alive & (self.immune <= 0)
        for t in range(len(self.towns)):
            here = np.nonzero(live & (self.at == t) & (self.fever <= 0))[0]
            if not len(here):
                continue
            hungry = float((self.hunger[here] > 80).mean())
            if g.random() < 0.006 + 0.05 * hungry:
                self._fall_ill(int(g.choice(here)))
        for i in np.nonzero(self.alive & (self.fever > 0))[0]:
            kin = [j for j in np.nonzero((self.house == self.house[i]) & self.alive)[0] if j != i]
            folk = np.nonzero(self.alive & (self.at == self.at[i]))[0]
            others = list(g.choice(folk, size=min(3, len(folk)), replace=False)) if len(folk) else []
            for j in kin + others:
                p = 0.12 if j in kin else 0.02
                if self.fever[j] <= 0 and self.immune[j] <= 0 and g.random() < p:
                    self._fall_ill(int(j))

    def _fall_ill(self, i: int) -> None:
        self.fever[i] = 24 * self.np.uniform(3, 8)
        self.event("fell ill", self.ids[i], town=self.at[i], witnesses=self._house(i))

    def _births_and_age(self) -> None:
        g = self.np
        st = self.world.store
        live = np.nonzero(self.alive)[0]
        for i in live:
            years = self.age[i] / YEAR_H
            if years > 55 and g.random() < (years - 55) ** 2 / 600000:
                self.die(i, "old age")
                continue
            pid = self.ids[i]
            if st.get(pid, "sex") != "f" or not 18 <= years <= 42:
                continue
            mate = st.get(pid, "spouse")
            if not mate or not self.alive[self.row[mate]]:
                continue
            h = self.house[i]
            if self.food[h] < NEED * 3 or g.random() > 1 / 900:
                continue
            self.event("born", pid, whom="", town=self.home[i], witnesses=self._house(i) + self._present(self.home[i], 4))
        for i in np.nonzero(self.alive & (self.trade == T["child"]))[0]:
            if self.age[i] >= F.GROWN * YEAR_H:
                house_trades = [TRADES[self.trade[j]] for j in np.nonzero(self.house == self.house[i])[0]]
                trade = next((t for t in house_trades if t in ("farmer", "herder", "hunter", "fisher", "crafter")), "farmer")
                self.trade[i] = T[trade]
                st.set(self.ids[i], "trade", trade)

    def die(self, i: int, cause: str) -> None:
        self.alive[i] = False
        self.trips.pop(i, None)
        self.event("died", self.ids[i], town=self.at[i], cause=cause,
                   witnesses=self._house(i) + self._present(self.at[i], 6))

    # ---------------------------------------------------------------------------------------- beasts
    def _herds(self) -> None:
        st = self.world.store
        land = self.world.land
        g = self.np
        for h in self.herds:
            n = st.get(h, "count")
            if n <= 0:
                continue
            sid = st.get(h, "species")
            x, y = st.get(h, "x"), st.get(h, "y")
            hx, hy = st.get(h, "home_x"), st.get(h, "home_y")
            nx, ny = x + int(g.integers(-1, 2)), y + int(g.integers(-1, 2))
            if land.inside(nx, ny) and not land.water[ny, nx] and max(abs(nx - hx), abs(ny - hy)) <= 5:
                st.put(h, x=nx, y=ny)
            if self.season == st.get(sid, "breeds") and n < self.cap[h] and g.random() < 0.15:
                st.set(h, "count", n + max(1, round(n * 0.1)))
            if st.get(sid, "diet") == "hunter":
                self._prey(h, sid)

    def _prey(self, h: str, sid: str) -> None:
        st = self.world.store
        g = self.np
        x, y = st.get(h, "x"), st.get(h, "y")
        prey = [p for p in self.herds if st.get(p, "species") in st.get(sid, "eats") and st.get(p, "count") > 0
                and max(abs(st.get(p, "x") - x), abs(st.get(p, "y") - y)) <= 6]
        if prey and g.random() < 0.5:
            p = prey[int(g.integers(len(prey)))]
            st.set(p, "count", st.get(p, "count") - 1)
            st.set(h, "fed", self.hour)
            return
        hungry = self.hour - st.get(h, "fed", -24 * 3) > 24 * 3
        if not hungry or st.get(sid, "temper") == "shy" or st.get(sid, "size") == "small":
            return
        near = [t for t in range(len(self.towns))
                if max(abs(st.get(self.towns[t], "x") - x), abs(st.get(self.towns[t], "y") - y)) <= 5]
        if not near or g.random() > 0.3:
            return
        t = near[0]
        out = np.nonzero(self.alive & (self.home == t) & OUTSIDE[self.trade])[0]
        if self.flock[t] >= 1 and (g.random() < 0.6 or not len(out)):
            k = min(int(self.flock[t]), int(g.integers(1, 4)))
            self.flock[t] -= k
            self.event("beast struck", sid, whom="flock", town=t, count=k, witnesses=self._present(t, 6))
        elif len(out):
            i = int(g.choice(out))
            self.health[i] -= g.uniform(30, 80)
            self.event("beast struck", sid, whom=self.ids[i], town=t, count=1,
                       witnesses=self._house(i) + self._present(t, 6))
            if self.health[i] <= 0:
                self.die(i, "a beast")
        st.set(h, "fed", self.hour)

    def _hunts(self) -> None:
        st = self.world.store
        g = self.np
        hunters = np.nonzero(self.alive & (self.trade == T["hunter"]) & (self.health > 50) & (self.at == self.home))[0]
        for i in hunters:
            odds = 0.5 if int(self.home[i]) in self.shown and self.hour < self.shown[int(self.home[i])][1] else 0.12
            if i in self.trips or g.random() > odds:
                continue
            tid = self.towns[self.home[i]]
            tx, ty = st.get(tid, "x"), st.get(tid, "y")
            game = [h for h in self.herds if st.get(h, "count") > 0
                    and st.get(st.get(h, "species"), "diet") in ("grazer", "browser")
                    and max(abs(st.get(h, "x") - tx), abs(st.get(h, "y") - ty)) <= 8]
            shown = self.shown.get(int(self.home[i]))
            if shown and self.hour < shown[1] and st.get(shown[0], "count") > 0:
                h = shown[0]
            elif game:
                h = game[int(g.integers(len(game)))]
            else:
                continue
            sid = st.get(h, "species")
            st.set(h, "count", st.get(h, "count") - 1)
            meat = MEAT[st.get(sid, "size")]
            if h == (shown or ("",))[0]:
                self.granary[self.home[i]] += meat * 0.75     # the hunt was for the town: most goes to the stores
                meat *= 0.25
            self.food[self.house[i]] += meat
            self.event("hunted", self.ids[i], whom=sid, town=self.home[i], count=1, witnesses=self._house(i))

    # ---------------------------------------------------------------------------------------- folk
    def _thieves(self) -> None:
        g = self.np
        for t in range(len(self.towns)):
            here = np.nonzero(self.alive & (self.at == t) & (self.trade != T["child"]))[0]
            if len(here) < 4:
                continue
            want = [i for i in here if (self.hunger[i] > 70 and self.food[self.house[i]] < 1 and self.granary[t] < 1)
                    or (self.kind[i] < 0.15 and g.random() < 0.02)]
            for i in want[:1]:
                rich = [h for h in np.nonzero(self.house_town == t)[0] if h != self.house[i] and self.food[h] >= 3]
                if not rich:
                    continue
                h = max(rich, key=lambda k: self.food[k])
                took = min(self.food[h], float(g.integers(2, 7)))
                self.food[h] -= took
                self.food[self.house[i]] += took
                victims = list(np.nonzero((self.house == h) & self.alive)[0])
                seen = g.random() < 0.35
                head = self.ids[victims[0]] if victims else "someone"
                self.event("theft", self.ids[i] if seen else "someone", whom=head, town=t, count=round(took),
                           witnesses=victims[:3], data={"thief": self.ids[i], "house": self.houses[h]})
                if seen:
                    for v in victims:
                        self.opinion[v][self.ids[i]] = self.opinion[v].get(self.ids[i], 0) - 40

    def _traders(self) -> None:
        g = self.np
        for i in np.nonzero(self.alive & (self.trade == T["trader"]) & (self.health > 50))[0]:
            if i in self.trips or self.hour < self.stay.get(i, -1e9):
                continue
            home = int(self.home[i])
            if self.at[i] != home:
                links = [(home, h) for b, h in self.links[self.at[i]] if b == home] or [(home, 30.0)]
                self._set_out(i, *links[0])
                continue
            if not self.links[home] or g.random() > 0.35:
                continue
            short = {self.town_of[tl.town] for tl in self.beliefs[i].values() if tl.verb in ("short of food", "starving")}
            options = [lk for lk in self.links[home] if lk[0] in short] or self.links[home]
            self._set_out(i, *options[int(g.integers(len(options)))])

    def _set_out(self, i: int, to: int, hours: float) -> None:
        here = int(self.at[i])
        carry = 0.0
        pop = max(1, int((self.alive & (self.home == here)).sum()))
        if self.granary[here] > pop * NEED * 20:
            carry = min(40.0, self.granary[here] * 0.1)
            self.granary[here] -= carry
        self.trips[i] = Trip(to, self.hour + hours * 1.1, carry, here, self.hour)

    def _arrivals(self) -> None:
        for i, trip in list(self.trips.items()):
            if self.hour < trip.arrive:
                continue
            del self.trips[i]
            to = trip.to
            self.at[i] = to
            self.granary[to] += trip.carry
            self.stay[i] = self.hour + 30.0
            if trip.why == "heal":
                self._tend(i, to)
            elif trip.why == "food":
                self.event("sent food", self.ids[i], whom=self.towns[trip.frm], town=to, count=round(trip.carry),
                           witnesses=self._present(to, 12))
            elif to != self.home[i]:
                self.event("trader came", self.ids[i], whom=self.towns[trip.frm], town=to, count=round(trip.carry),
                           witnesses=self._present(to, 8))

    def add(self, pid: str, like: int) -> None:
        """A new person (a birth), in the house of row ``like``."""
        self.row[pid] = len(self.ids)
        self.ids.append(pid)
        for name, value in (("alive", True), ("age", 0.0), ("trade", T["child"]), ("house", self.house[like]),
                            ("folk", self.folk[like]),
                            ("home", self.home[like]), ("at", self.at[like]), ("hunger", 20.0), ("fatigue", 0.0),
                            ("health", 100.0), ("fever", 0.0), ("immune", 24.0 * 60), ("kind", self.np.beta(4, 3)),
                            ("chatty", self.np.beta(3, 3)), ("doing", HOME), ("last_meal", self.hour)):
            arr = getattr(self, name)
            setattr(self, name, np.append(arr, np.array([value], arr.dtype)))
        self.beliefs.append({})
        self.opinion.append({})

    def where(self, i: int) -> int:
        """The town a person is in, or -1 on the road."""
        return -1 if i in self.trips else int(self.at[i])

    # ---------------------------------------------------------------------------------------- news
    def _present(self, t: int, k: int) -> list[int]:
        rows = np.nonzero(self.alive & (self.at == t) & (self.doing != SLEEP) & (self.trade != T["child"]))[0]
        rows = [r for r in rows if r not in self.trips]
        if len(rows) > k:
            rows = list(self.np.choice(rows, size=k, replace=False))
        return [int(r) for r in rows]

    def _house(self, i: int) -> list[int]:
        return [int(j) for j in np.nonzero((self.house == self.house[i]) & self.alive)[0]]

    def event(self, verb: str, who: str, *, whom: str = "", town: int, count: int = 0, cause: str = "",
              witnesses: list[int] = (), data: dict | None = None) -> Event:
        place = self.towns[town] if town >= 0 else ""
        e = Event(verb, self.hour, who, {"whom": whom, "town": place}, {"count": count, "cause": cause, **(data or {})})
        root = self.log.add(e)
        fx = EFFECTS.get(f"sim:{verb}")
        if fx:
            fx(self.world, e)
            whom = e.roles.get("whom", whom)
        tale = Tale(root, verb, who, whom, place, count, self.hour, 0, self.hour, -1)
        for w in dict.fromkeys(witnesses):
            if self.alive[w] or verb == "died":
                self._believe(w, tale)
        return e

    def _believe(self, i: int, tale: Tale) -> None:
        if tale.root in self.beliefs[i]:
            return
        self.beliefs[i][tale.root] = tale
        if tale.verb in R.NEGATIVE and tale.who.startswith("person:") and tale.who != self.ids[i]:
            op = self.opinion[i]
            op[tale.who] = op.get(tale.who, 0) - tale.weight * (8 if tale.hops == 0 else 4)

    def talk(self) -> None:
        """At dusk folk meet in their town and pass on what they heard."""
        for t in range(len(self.towns)):
            rows = [i for i in np.nonzero(self.alive & (self.at == t) & (self.doing != SLEEP)
                                          & (self.trade != T["child"]))[0] if i not in self.trips]
            if len(rows) < 2:
                continue
            for _ in range(2):
                self.r.shuffle(rows)
                for a, b in zip(rows[::2], rows[1::2]):
                    if self.r.random() < 0.4 + 0.5 * self.chatty[a]:
                        self.share(a, b)
                    if self.r.random() < 0.4 + 0.5 * self.chatty[b]:
                        self.share(b, a)
            self._quarrels(rows, t)

    def best_news(self, i: int, heard: set[int] = frozenset()) -> Tale | None:
        """What a person would tell first: the weightiest fresh news the listener has not had."""
        fresh = self.hour - R.FRESH_DAYS * 24
        best, key = None, None
        for tl in self.beliefs[i].values():
            if tl.root in heard or tl.heard < fresh:
                continue
            k = (tl.weight, tl.heard)
            if key is None or k > key:
                best, key = tl, k
        return best

    def share(self, a: int, b: int) -> Tale | None:
        tl = self.best_news(a, self.beliefs[b].keys())
        if tl is None:
            return None
        told = self.retell(a, tl)
        self._believe(b, replace(told, hops=tl.hops + 1, heard=self.hour, by=a))
        return told

    def retell(self, a: int, tl: Tale) -> Tale:
        """The tale as this mouth tells it: it grows, names slip, the day drifts, blame finds a face."""
        r = self.r
        if tl.hops == 0 and r.random() > 0.5:
            return tl
        grows, worse = R.NEWS[tl.verb][1], R.NEWS[tl.verb][2]
        if grows and tl.count and r.random() < R.GROW:
            tl = replace(tl, count=max(tl.count + 1, round(tl.count * r.uniform(1.4, 2.0))))
        if worse and r.random() < R.WORSE:
            tl = replace(tl, verb=worse)
        if tl.who.startswith("person:") and tl.hops >= 1 and r.random() < R.VAGUE:
            tl = replace(tl, who="someone")
        if tl.who == "someone" and tl.verb in R.NEGATIVE:
            grudges = [p for p, v in self.opinion[a].items() if v < -30 and self.alive[self.row[p]]]
            if grudges and r.random() < R.BLAME:
                tl = replace(tl, who=r.choice(grudges))
        if r.random() < R.DRIFT:
            tl = replace(tl, hour=tl.hour + r.choice((-24.0, 24.0)))
        return tl

    def _quarrels(self, rows: list[int], t: int) -> None:
        mean = [i for i in rows if self.kind[i] < 0.35]
        if len(mean) >= 2 and self.r.random() < 0.08:
            a, b = self.r.sample(mean, 2)
            for x, y in ((a, b), (b, a)):
                self.opinion[x][self.ids[y]] = self.opinion[x].get(self.ids[y], 0) - 20
            self.event("quarrel", self.ids[a], whom=self.ids[b], town=t, witnesses=[a, b] + self._present(t, 4))
        if self.mixed[t] and len(rows) >= 2:
            # where two peoples live side by side, an old wrong between them flares up now and then
            a, b = self.r.sample(rows, 2)
            fa, fb = self.folk[a], self.folk[b]
            bad = min(self.feel[fa, fb], self.feel[fb, fa])
            if fa != fb and bad < -0.5 and self.r.random() < 0.05 * -bad:
                for x, y in ((a, b), (b, a)):
                    self.opinion[x][self.ids[y]] = self.opinion[x].get(self.ids[y], 0) - 25
                self.event("quarrel", self.ids[a], whom=self.ids[b], town=t, cause="old wrong",
                           witnesses=[a, b] + self._present(t, 4))

    def _forget(self) -> None:
        old = self.hour - R.FORGET_DAYS * 24
        for bl in self.beliefs:
            for root in [k for k, tl in bl.items() if tl.heard < old and tl.weight < 3]:
                del bl[root]

    # ---------------------------------------------------------------------------------------- the player
    def stranger(self, town: int) -> None:
        """You walked in: those about the town saw you."""
        self.event("stranger came", "you", town=town, witnesses=self._present(town, 10))

    def gave(self, town: int, meals: float, whom: str = "") -> None:
        """You put food into a town's stores, or into a house."""
        if whom and whom.startswith("house:"):
            self.food[self.house_of[whom]] += meals
        else:
            self.granary[town] += meals
        self.event("gave food", "you", whom=whom or self.towns[town], town=town, count=round(meals),
                   witnesses=self._present(town, 10))

    def send_food(self, frm: int, to: int, meals: float) -> int:
        """A town sends a load of food along the road: a trader of theirs, else a grown hand, carries it."""
        rows = [int(i) for i in np.nonzero(self.alive & (self.home == frm) & (self.at == frm) & (self.health > 50))[0]
                if i not in self.trips]
        rows.sort(key=lambda i: (self.trade[i] != T["trader"], self.trade[i] in (T["child"], T["old"], T["elder"])))
        if not rows:
            return -1
        i = rows[0]
        meals = min(meals, self.granary[frm])
        self.granary[frm] -= meals
        hours = next((h for b, h in self.links[frm] if b == to), None) or road_hours(self, frm, to)
        self.trips[i] = Trip(to, self.hour + hours * 1.1, meals, frm, self.hour, "food")
        return i

    def call_healer(self, i: int, to: int) -> None:
        """A healer sets out for a town where the sick need them."""
        frm = int(self.at[i])
        hours = next((h for b, h in self.links[frm] if b == to), None) or road_hours(self, frm, to)
        self.trips[i] = Trip(to, self.hour + hours * 1.1, 0.0, frm, self.hour, "heal")

    def _tend(self, i: int, t: int) -> None:
        """A healer come to a town tends every sick person in it."""
        sick = [int(j) for j in np.nonzero(self.alive & (self.at == t) & (self.fever > 0))[0]]
        for j in sick:
            self.fever[j] = 0.0
            self.immune[j] = 24 * 40
        self.event("healer came", self.ids[i], whom=self.towns[int(self.home[i])], town=t, count=len(sick),
                   witnesses=self._present(t, 12) + sick)

    def cure(self, rows: list[int], t: int) -> None:
        """You gave the sick something that breaks the fever."""
        for j in rows:
            self.fever[j] = 0.0
            self.immune[j] = 24 * 40
        self.event("cured", "you", whom=self.ids[rows[0]] if rows else "", town=t, count=len(rows),
                   witnesses=rows + self._present(t, 8))

    def show_herd(self, t: int, herd: str, days: float = 12.0) -> None:
        """You told the hunters of a town where a herd grazes; they hunt it for the town."""
        self.shown[t] = (herd, self.hour + days * 24)
        self.event("showed the herd", "you", whom=self.world.store.get(herd, "species"), town=t,
                   witnesses=self._present(t, 8))

    def reconcile(self, a: str, b: str, t: int, by: str = "you") -> None:
        ia, ib = self.row[a], self.row[b]
        self.opinion[ia][b] = max(10.0, self.opinion[ia].get(b, 0))
        self.opinion[ib][a] = max(10.0, self.opinion[ib].get(a, 0))
        self.event("made peace", a, whom=b, town=t, cause=by, witnesses=self._house(ia) + self._house(ib) + self._present(t, 6))

    def judge(self, thief: str, theft: Event, t: int) -> None:
        """The elder heard who stole: what is left is given back, and the town thinks ill of the thief."""
        i = self.row[thief]
        h = self.house_of[theft.data["house"]]
        back = min(self.food[self.house[i]], float(theft.data["count"]))
        self.food[self.house[i]] -= back
        self.food[h] += back
        for j in np.nonzero(self.alive & (self.home == t))[0]:
            if j != i:
                self.opinion[j][thief] = self.opinion[j].get(thief, 0) - 25
        self.event("judged", thief, whom=theft.roles.get("whom", ""), town=t, count=round(back),
                   witnesses=self._present(t, 14) + self._house(i))

    def granary_days(self, t: int) -> float:
        pop = int((self.alive & (self.home == t)).sum())
        return float(self.granary[t] / max(1, pop * NEED))

    def present(self, town: int) -> list[int]:
        """Who is about the town now and could be spoken to, in a steady order."""
        rows = [int(i) for i in np.nonzero(self.alive & (self.at == town) & np.isin(self.doing, (HOME, CRAFT, PLAY)))[0]
                if i not in self.trips]
        return sorted(rows, key=lambda i: math.sin(i * 12.9898 + int(self.hour // 6) * 78.233) % 1.0)

    def busy(self, t: int) -> tuple[tuple[str, int], ...]:
        """What the folk of a town are doing, as you would see it: how many at each thing."""
        rows = self.alive & (self.at == t)
        if self.trips:
            rows[list(self.trips)] = False
        out = []
        for code, name in ((PLAY, "children"), (CRAFT, "at work"), (HOME, "about"), (SICK, "sick"), (WORK, "out")):
            k = int((rows & (self.doing == code)).sum())
            if code == PLAY:
                k = int((rows & (self.doing == PLAY) & (self.trade == T["child"])).sum())
            if k:
                out.append((name, _few(k)))
        return tuple(out)

    def looks(self, i: int) -> dict[str, object]:
        """What you see of a person: a man or a woman, young or old, and their work if they are at it."""
        st = self.world.store
        years = self.age[i] / YEAR_H
        age = "child" if years < F.GROWN else "young" if years < 30 else "old" if years >= 60 else "grown"
        seen = {"sex": st.get(self.ids[i], "sex"), "age": age, "doing": DOING[self.doing[i]],
                "people": self.peoples[self.folk[i]]}
        if self.doing[i] == CRAFT:
            seen["trade"] = TRADES[self.trade[i]]
        return seen

    # ---------------------------------------------------------------------------------------- setup
    def _fruit(self) -> list[dict[str, float]]:
        """Per town, how much wild food the land round it bears in each season."""
        st = self.world.store
        life = self.world.life
        out = []
        for t in self.towns:
            x, y = st.get(t, "x"), st.get(t, "y")
            area = life.grows[:, max(0, y - 4):y + 5, max(0, x - 4):x + 5].mean(axis=(1, 2))
            by: dict[str, float] = {}
            for k, pid in enumerate(life.plants):
                if st.get(pid, "food") == "good":
                    s = st.get(pid, "fruits")
                    by[s] = by.get(s, 0.0) + float(area[k])
            out.append({s: min(1.0, v * 2) for s, v in by.items()})
        return out


def road_hours(sim: Sim, a: int, b: int) -> float:
    """Hours along the roads from one town to another (by the fewest hours), or a long way if none joins them."""
    best = {a: 0.0}
    todo = [(0.0, a)]
    while todo:
        todo.sort()
        d, t = todo.pop(0)
        if t == b:
            return d
        for n, h in sim.links[t]:
            if d + h < best.get(n, 1e9):
                best[n] = d + h
                todo.append((d + h, n))
    st = sim.world.store
    ta, tb = sim.towns[a], sim.towns[b]
    return 1.8 * max(abs(st.get(ta, "x") - st.get(tb, "x")), abs(st.get(ta, "y") - st.get(tb, "y")))


def _few(k: int) -> int:
    """A count as the eye takes it in."""
    return k if k <= 4 else 5 * round(k / 5) if k < 30 else 10 * round(k / 10)


@effect("sim:born")
def _born(world, event: Event) -> None:
    sim, st = world.sim, world.store
    mother = event.actor
    m = sim.row[mother]
    house = st.get(mother, "house")
    people = st.get(mother, "people")
    child = st.new("person", name=world.namers[people](), sex=sim.r.choice("fm"), age=0, house=house,
                   town=st.get(mother, "town"), mother=mother, father=st.get(mother, "spouse"), trade="child", people=people)
    st.set(house, "members", (*st.get(house, "members", ()), child))
    event.roles["whom"] = child
    sim.add(child, m)


@effect("sim:died")
def _died(world, event: Event) -> None:
    world.store.set(event.actor, "alive", False)


def troubles(sim: Sim, t: int) -> list[str]:
    """What is wrong in a town now, read from its state: the patterns the quests will grow from."""
    live = sim.alive & (sim.home == t)
    pop = int(live.sum())
    out = []
    if pop and sim.granary[t] / (pop * NEED) < 4:
        out.append("hunger")
    if (live & (sim.fever > 0)).sum() >= 2:
        out.append("fever")
    if any(e.verb == "beast struck" and e.roles.get("town") == sim.towns[t] and sim.hour - e.hour < 24 * 10
           for e in sim.log.events[-200:]):
        out.append("beast")
    if sim.fields[t] < 0.6:
        out.append("blight")
    return out
