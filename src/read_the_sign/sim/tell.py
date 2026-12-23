"""M42 the narrator of the living world: what you see and hear of the simulation right now (engine.py).

It never describes a place from a table: it looks at who is there and what they are doing this hour, what happened here
lately (the events the engine wrote), what people are saying to each other (their beliefs, passed on as talk), and how
the place differs from when you last saw it. It says nothing twice: every sentence it has told is kept (`told`), and a
place you saw before is told by what changed.

`Teller(sim, names)`: `names` turns the engine's ids into words (plants, beasts, peoples, places), so the text carries
the game's marks. `here(pos, sight)` is the scene; `news(person)` what someone tells you when you ask.
"""

from __future__ import annotations

import hashlib
import math
import random

from .beings import Person

NUM = ["no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve"]
DOING = {  # what an activity looks like: (alone, a group) ; {crop} {item} {who} filled in
    "sow": ("is sowing {crop} in the furrows", "are sowing {crop}, bent over the furrows in a line"),
    "weed": ("is pulling weeds from between the {crop}", "are weeding the {crop}, working down the rows"),
    "water": ("is carrying water to the {crop}", "are carrying water out to the thirsty {crop}"),
    "harvest": ("is cutting {crop} and binding it in sheaves", "are bringing in the {crop}, sheaf after sheaf"),
    "thresh": ("is threshing {crop} on a hide", "are threshing {crop}; the flails keep time"),
    "mend": ("is mending a fence", "are mending fences and roofs before the weather turns"),
    "herd": ("is watching over the herd", "are out with the herd"),
    "craft": ("is making {item}", "are making {item} in the doorways"),
    "sell": ("is laying out {item} for sale", "are laying out {item} for sale"),
    "haggle": ("is haggling over a price", "are haggling, voices rising and falling"),
    "tend": ("is bent over a sick bed", "go from one sick bed to the next"),
    "sit": ("sits in the doorway, watching the lane", "sit together in the shade, talking little"),
    "weave": ("is weaving, the shuttle going back and forth", "are weaving together, their shuttles clacking"),
    "play": ("is playing in the dust", "are playing a chasing game between the houses"),
    "fetch": ("is carrying {what} home", "are carrying {what} home"),
    "talk": ("is talking with a neighbour", "stand talking in small knots"),
    "rest": ("rests by the fire", "rest by the fires"),
    "eat": ("is eating", "are eating"),
    "mourn": ("sits apart, mourning", "sit together, mourning"),
    "lie sick": ("lies sick inside", "lie sick in their houses"),
    "trade": ("is trading", "are trading"),
    "judge": ("is hearing a case", "are hearing a case"),
    "settle": ("is trying to make peace between two neighbours", "are trying to make peace between two neighbours"),
    "send": ("is giving someone orders for the road", "are seeing someone off on the road"),
}
CAUSES = {"fever": "of the fever", "hunger": "of hunger", "age": "of old age", "wounds": "of their wounds",
          "a fight": "of a beating"}


def count(n: int) -> str:
    return NUM[n] if 0 <= n < len(NUM) else ("a dozen" if n < 16 else "some twenty" if n < 26 else "dozens of")


def ago(hours: int) -> str:
    if hours < 6:
        return "a few hours ago"
    if hours < 30:
        return "yesterday" if hours > 14 else "this morning"
    days = round(hours / 24)
    return f"{count(days)} days ago" if days < 10 else "some days ago"


class Teller:
    def __init__(self, sim, names) -> None:
        self.sim, self.names = sim, names
        self.told: set[str] = set()
        self.seen: dict[str, dict] = {}  # town key -> what it was like when you last saw it
        self.known: set[str] = set()  # persons whose names you know
        self.heard_events: set[str] = set()
        self.last: dict[str, int] = {}  # kind of line -> when it was last told

    # ------------------------------------------------------------------------------------------------ helpers
    def _r(self, *salt) -> random.Random:
        return random.Random(int(hashlib.sha256(repr((self.sim.seed, self.sim.t) + salt).encode()).hexdigest()[:12], 16))

    def _say(self, out: list[str], line: str, kind: str = "", every: int = 30) -> None:
        """Tell a line once; a line of a kind already told lately (someone walking home, a herd grazing) waits."""
        key = " ".join(line.lower().split())
        if not line or key in self.told:
            return
        if kind and self.sim.t - self.last.get(kind, -10**6) < every:
            return
        self.told.add(key)
        if kind:
            self.last[kind] = self.sim.t
        out.append(line)

    def who(self, p: Person, full: bool = True) -> str:
        """A person as you know them: by name once you know it, else by how they look."""
        if p.id in self.known:
            return f"{p.name} the {self._job(p)}" if full else str(p.name)
        return self.looks(p)

    def looks(self, p: Person) -> str:
        if p.age < 4:
            return "a small child"
        if p.age < 13:
            return "a girl" if p.sex == "f" else "a boy"
        old = p.age > 60
        if p.job in ("farmer", "old", "child", "gatherer") or old:
            return ("an old woman" if p.sex == "f" else "an old man") if old else ("a woman" if p.sex == "f" else "a man")
        young = "young " if p.age < 24 else ""
        return f"a {young}{self._job(p)}" if young else f"{'an' if self._job(p)[0] in 'aeiou' else 'a'} {self._job(p)}"

    def _job(self, p: Person) -> str:
        return {"old": "elder of the house", "child": "child", "crafter": self.names.craftsman(p)}.get(p.job, p.job)

    @staticmethod
    def he(p: Person) -> str:
        return "she" if p.sex == "f" else "he"

    @staticmethod
    def his(p: Person) -> str:
        return "her" if p.sex == "f" else "his"

    def _fill(self, phrase: str, town, what: dict) -> str:
        crop = self.names.plant(town.crop) if town and town.crop else "crop"
        item = self.names.craft(town.craft) if town else "their work"
        return phrase.format(crop=crop, item=item, what=what.get("what", "water"))

    # ------------------------------------------------------------------------------------------------ the scene
    def here(self, pos, sight=()) -> list[str]:
        """What you see and hear where you stand, this hour."""
        out: list[str] = []
        town = self.sim._town_at(pos)
        if town is not None:
            self._town(out, town)
        else:
            self._wild(out, pos)
        self._land(out, pos, sight, town)
        return out

    def _town(self, out: list[str], town) -> None:
        sim, r = self.sim, self._r("town", town.key)
        folk = [p for p in sim._townsfolk(town)]
        present = [p for p in folk if tuple(p.pos) == tuple(town.pos) and not p.path]
        before = self.seen.get(town.key)
        place = self.names.place(town.key)
        period = sim.period
        if before is None:
            self._say(out, self._first_sight(town, folk, present, place, period, r))
        else:
            for line in self._changed(town, folk, before, place):
                self._say(out, line)
        # what people are doing, grouped
        if period == "night":
            awake = [p for p in present if p.doing not in ("sleep", "lie sick")]
            if awake:
                p = awake[0]
                self._say(out, f"{self.who(p).capitalize()} is still up, {self._night_line(p, r)}.", "night", 60)
            sick = [p for p in present if p.doing == "lie sick"]
            if sick:
                self._say(out, f"From {count(min(len(sick), 12))} of the houses comes a dry cough, on and off through the dark.")
        else:
            groups: dict[str, list[Person]] = {}
            for p in present:
                if p.doing in DOING and p.doing not in ("eat",):
                    groups.setdefault(p.doing, []).append(p)
            ranked = sorted(groups.items(), key=lambda kv: (-_interest(kv[0]), -len(kv[1]), kv[0]))
            for doing, ps in ranked[:3]:
                self._say(out, self._group(doing, ps, town, r), f"do:{doing}", 0 if _interest(doing) >= 5 else 40)
            work = [p for p in folk if p.path or tuple(p.pos) != tuple(town.pos)]
            if work and period in ("day", "dawn"):
                self._say(out, self._away(work, town, r), "away", 72)
        for p in present:  # talk you overhear: what they believe, passed on
            if p.doing == "talk" and p.what.get("about") and r.random() < 0.7:
                b = p.beliefs.get(p.what["about"])
                q = sim.people.get(p.what.get("with", ""))
                if b and q and b["key"] not in self.heard_events:
                    self.heard_events.add(b["key"])
                    line = self.gossip(b, p, town)
                    if line:
                        self._say(out, f"{self.who(p).capitalize()} is telling {self.who(q, False) if q.id in self.known else self.looks(q)}: \"{line}\"")
                        break
        for e in sim.events:  # what happened here lately and can still be seen or is talked of
            if sim.t - e.t > 24 * 4 or math.dist(e.pos, town.pos) > 1.5 or e.weight < 2:
                continue
            line = self._trace(e, town)
            if line:
                self._say(out, line)
        self.seen[town.key] = self._snapshot(town, folk)

    def _first_sight(self, town, folk, present, place, period, r) -> str:
        n = len(folk)
        size = "a handful of houses" if n < 15 else "a few dozen houses" if n < 40 else "a crowd of houses"
        per = town.granary / max(1, n)
        if period == "night":
            mood = "asleep; here and there a fire still glows" if town.mood > -0.3 else "dark and silent; no fire burns long here"
        elif town.mood > 0.4:
            mood = "loud with work and children"
        elif town.mood > -0.2:
            mood = "busy, in a quiet way"
        elif per < 2:
            mood = "hushed; people move slowly, as the hungry do"
        else:
            mood = "subdued, as if waiting for bad news"
        return f"{place} is {size}, {mood}."

    def _night_line(self, p: Person, r) -> str:
        if p.grief:
            return f"sitting by a dead fire, {self.his(p)} face in {self.his(p)} hands"
        if p.hunger > 70:
            return "turning over and over, too hungry to sleep"
        return r.choice(["mending something by the light of the embers", "watching the sky", "walking the lane, restless"])

    def _group(self, doing: str, ps: list[Person], town, r) -> str:
        one, many = DOING[doing]
        what = ps[0].what
        if doing == "tend" and len(ps) == 1:
            q = self.sim.people.get(what.get("patient", ""))
            if q:
                herbs = " with crushed leaves" if what.get("herbs") else ", with nothing left to give"
                return f"{self.who(ps[0]).capitalize()} kneels by {self.who(q)}, who is burning with fever, {herbs.strip(', ')}."
        if doing == "mourn" and len(ps) == 1:
            d = self.sim.people.get(what.get("for", ""))
            rel = ps[0].kin.get(d.id, "") if d else ""
            if d:
                return f"{self.who(ps[0]).capitalize()} sits apart by a fresh grave: {self.his(ps[0])} {_rel(rel, d)} {d.name} lies there."
        if doing == "settle":
            a, b = (self.sim.people.get(x) for x in (what.get("who") or ["", ""])[:2])
            if a and b:
                return (f"{self.who(ps[0]).capitalize()} has {self.who(a)} and {self.who(b)} standing before {self.his(ps[0])} door, "
                        f"and is making them hear each other out.")
        if doing == "judge":
            t = self.sim.people.get(what.get("who", ""))
            if t:
                return f"A crowd stands round {self.who(ps[0])}, who is judging {self.who(t)}, caught stealing food."
        if len(ps) == 1:
            return f"{self.who(ps[0]).capitalize()} {self._fill(one, town, what)}."
        lead = _plural_of(ps, self)
        return f"{lead} {self._fill(many, town, what)}."

    def _away(self, work: list[Person], town, r) -> str:
        jobs = sorted({p.job for p in work if p.job in ("hunter", "herder", "gatherer", "trader", "farmer")})
        if not jobs:
            return ""
        words = {"hunter": "the hunters are out", "herder": "the herders have taken the herd out", "gatherer": "the gatherers are in the scrub",
                 "trader": "a trader is away on the road", "farmer": "most hands are in the fields"}
        return f"The lanes are half empty: {', '.join(words[j] for j in jobs[:3])}."

    def _snapshot(self, town, folk) -> dict:
        return {"t": self.sim.t, "n": len(folk), "granary": town.granary, "sick": sum(p.sick > 0 for p in folk),
                "dead": [p for p, _t in self.sim.graves.get(town.key, [])], "mood": town.mood, "ids": [p.id for p in folk]}

    def _changed(self, town, folk, before: dict, place: str) -> list[str]:
        out = []
        hours = self.sim.t - before["t"]
        if hours < 6:
            return out
        dead = [self.sim.people[p] for p in [p for p, _t in self.sim.graves.get(town.key, [])] if p not in before["dead"]]
        if dead:
            names = [d.name if d.id in self.known else self.looks(d) for d in dead[:3]]
            out.append(f"Since you were last in {place}, {count(len(dead))} of its people have died: "
                       f"{_and(names)}. {'The graves are fresh.' if len(dead) > 1 else 'The grave is fresh.'}")
        born = [p for p in folk if p.id not in before["ids"] and p.age == 0]
        if born:
            out.append(f"There {'is a new baby' if len(born) == 1 else f'are {count(len(born))} new babies'} in {place} since you left.")
        n = len(folk)
        per0, per = before["granary"] / max(1, before["n"]), town.granary / max(1, n)
        if per < per0 * 0.5 and per < 6:
            out.append(f"The granary of {place} is much lower than when you left: people look at it as they pass.")
        elif per > per0 * 1.6 and per > 6:
            out.append(f"The granary of {place} is fuller than when you left, and people are easier for it.")
        if town.mood < before["mood"] - 0.5:
            out.append(f"Something has gone out of {place} since you were here: fewer voices, fewer fires.")
        return out

    def _trace(self, e, town) -> str:
        """An event that happened here lately, as you would see it or hear it spoken of."""
        sim = self.sim
        key = f"{e.kind}:{e.t}:{e.who[:2]}"
        if key in self.heard_events:
            return ""
        self.heard_events.add(key)
        p = sim.people.get(e.who[0]) if e.who else None
        when = ago(sim.t - e.t)
        if e.kind == "death" and p:
            how = CAUSES.get(e.data.get("cause", ""), "")
            if e.data.get("cause", "").startswith("beast:"):
                how = f"under the claws of {self.names.beast(e.data['cause'][6:], 1)}"
            return f"People speak low of {self.who(p)}, who died {how} {when}."
        if e.kind == "cast out" and p:
            return f"{when.capitalize()} the elder cast {self.who(p)} out of {self.names.place(town.key)} for stealing; {self.he(p)} is somewhere out on the roads now."
        if e.kind == "quarrel" and len(e.who) > 1:
            q = sim.people.get(e.who[1])
            fight = " It came to blows." if e.data.get("fight") else ""
            return f"There was shouting {when} between {self.who(p)} and {self.who(q)}, over {_over(e.data.get('over'))}.{fight}" if q else ""
        if e.kind == "rationing":
            return "Everyone eats half a bowl now; the children ask for more and are hushed."
        if e.kind == "blight":
            return f"The {self.names.plant(town.crop)} in the fields of {self.names.place(town.key)} are grey and spotted with rot; this year's harvest will be thin."
        if e.kind == "food brought" and p:
            return f"{self.who(p).capitalize()} came back {when} with food from another town, and the granary is a little less bare."
        if e.kind == "sent for food" and len(e.who) > 1:
            q = sim.people.get(e.who[1])
            there = self.names.place(e.data.get("to", ""))
            return f"{when.capitalize()} {self.who(q) if q else 'someone'} was sent to {there} to beg food for the town." if q else ""
        if e.kind == "birth" and len(e.who) > 1:
            m = sim.people.get(e.who[1])
            return f"A baby was born {when} to {self.who(m)}; women come and go from the house with gifts." if m else ""
        if e.kind == "attacked" and p:
            return (f"{self.who(p).capitalize()} was attacked by {self.names.beast(e.data['species'], 1)} {when} on the way; "
                    f"{'they carried ' + ('her' if p.sex == 'f' else 'him') + ' home' if e.data.get('lived') else 'there was nothing to bring home'}.")
        if e.kind == "kill" and e.data.get("kept"):
            return f"{when.capitalize()} {self.names.beast(e.data['species'], 1)} took one of the town's {self.names.beast(e.data['prey'], 2)}."
        if e.kind == "robbed" and p:
            return f"{self.who(p).capitalize()} came in {when} with an empty pack: robbed on the road."
        if e.kind == "gored" and p:
            return (f"{self.who(p).capitalize()} limps about with a bound leg: {self.names.beast(e.data['species'], 1)} "
                    f"turned on {('her' if p.sex == 'f' else 'him')} in the hunt {when}.")
        if e.kind == "judged" and p:
            return f"{when.capitalize()} {self.who(p)} was made to pay back food {self.he(p)} took from a neighbour, before everyone."
        if e.kind == "theft" and e.data.get("seen") and p and len(e.who) > 1:
            q = sim.people.get(e.who[1])
            return f"Word goes round that {self.who(p)} was seen {when} taking food from the house of {self.who(q) if q else 'a neighbour'}."
        if e.kind == "fever" and e.data.get("first") and p:
            return f"The fever started {when} in the house of {self.who(p)}."
        return ""

    def _wild(self, out: list[str], pos) -> None:
        c = self.sim.carcasses.get(tuple(pos))
        if c:
            hours = self.sim.t - c["t"]
            by = self.sim.people.get(c["by"])
            what = self.names.beast(c["species"], 1)
            if by:
                self._say(out, f"Here a hunter has gutted {what}: the ground is dark with it, and the flies have found it.")
            else:
                left = "only bones and a stain" if hours > 48 else "what the hunter left"
                self._say(out, f"The remains of {what} lie here, {left}.")

    def _land(self, out: list[str], pos, sight, town) -> None:
        sim, r = self.sim, self._r("land", tuple(pos))
        tiles = set(map(tuple, sight)) | {tuple(pos)}
        herds = [h for h in sim.herds.values() if h.count > 0 and tuple(h.pos) in tiles and (h.wild or town is None)]
        herds.sort(key=lambda h: (math.dist(h.pos, pos), h.id))
        for h in herds[:3]:
            line = self._herd(h, pos, r)
            if line:
                self._say(out, line, f"herd:{h.id}:{h.doing}", 48)
        walkers = [p for p in sim.people.values() if p.alive and tuple(p.pos) in tiles and tuple(p.pos) != tuple(pos)
                   and (p.path or p.doing in ("hunt", "gather", "herd", "lurk"))]
        walkers.sort(key=lambda p: (math.dist(p.pos, pos), p.id))
        seen = 0
        for p in walkers:
            if seen >= 2:
                break
            line = self._walker(p, pos)
            if line:
                n = len(out)
                self._say(out, line, f"walker:{p.id if p.id in self.known else p.job}:{p.dest.split(':')[0] or p.doing}", 48)
                seen += len(out) - n
        for tile, c in sim.carcasses.items():
            if tile in tiles and tile != tuple(pos) and sim.t - c["t"] < 30:
                birds = self.names.scavenger(tile)
                self._say(out, f"{_where(pos, tile).capitalize()}, {birds} circle over something dead.", "carrion", 48)
                break

    def _herd(self, h, pos, r) -> str:
        s = self.sim.species[h.species]
        n = h.count
        name = self.names.beast(s.id, n)
        where = _where(pos, h.pos)
        many = "a lone" if n == 1 else count(n) if n < 13 else "a herd of" if s.temperament != "aggressive" else "a pack of"
        noun = name if n > 1 else self.names.beast(s.id, 1).removeprefix("a ").removeprefix("an ")
        lead = f"{many} {noun}" if n != 1 else f"a lone {noun}"
        young = f", with {count(min(h.young, 12))} young among them" if h.young and n > 2 else ""
        doing = {"grazing": "graze", "resting": "rest", "moving": "are on the move", "fleeing": "are running, scattered and wild-eyed",
                 "penned": "are penned for the night", "prowling": "prowl", "hunting": "are hunting", "stalking": "are stalking something",
                 "feeding": "are feeding on a kill"}.get(h.doing, "are there")
        if n == 1:
            doing = {"graze": "grazes", "rest": "rests", "prowl": "prowls"}.get(doing, doing.replace("are ", "is "))
        wary = ""
        if h.hunts >= 3 and s.temperament != "aggressive" and self.sim.t - self.last.get(f"wary:{h.id}", -10**6) > 24 * 6:
            self.last[f"wary:{h.id}"] = self.sim.t
            wary = " They lift their heads at every sound: they have been hunted lately."
        return f"{where.capitalize()}, {lead} {doing}{young}.{wary}"

    def _walker(self, p: Person, pos) -> str:
        where = _where(pos, p.pos)
        if p.outlaw:
            return f"{where.capitalize()} someone ragged keeps to the rocks above the road, watching it."
        if p.doing == "hunt" or p.dest.startswith("hunt:"):
            h = self.sim.herds.get(p.dest[5:] if p.dest.startswith("hunt:") else p.what.get("herd", ""))
            prey = f" after the {self.names.beast(h.species, 2)}" if h else ""
            return f"{where.capitalize()}, {self.who(p)} is moving low through the cover{prey}."
        if p.doing == "gather":
            return f"{where.capitalize()}, {self.who(p)} is gathering, a basket on {self.his(p)} hip."
        if p.doing == "herd":
            return f"{where.capitalize()}, {self.who(p)} watches the town's herd graze."
        if p.dest.startswith(("trade:", "fetch:")):
            there = self.names.place(p.dest.split(":", 1)[1])
            load = ", bent under a heavy pack" if p.carry else ""
            why = "to beg food" if p.dest.startswith("fetch:") else "with goods to sell"
            return f"{where.capitalize()}, {self.who(p)} is on the way to {there} {why}{load}."
        if p.dest in ("home", "bring"):
            home = self.names.place(p.town)
            load = " with a full sack on each shoulder" if p.dest == "bring" else ""
            return f"{where.capitalize()}, {self.who(p)} is walking home to {home}{load}."
        return ""

    # ------------------------------------------------------------------------------------------------ talk
    def gossip(self, b: dict, teller: Person, town=None) -> str:
        """A belief as someone says it."""
        sim, d = self.sim, b["data"]
        kind = d.get("kind", "")
        who = [sim.people.get(x) for x in d.get("who", [])]
        p = who[0] if who else None
        when = ago(sim.t - b["t"])
        far = d.get("at") and town is not None and math.dist(d["at"], town.pos) > 2
        place = self.names.near(tuple(d["at"])) if d.get("at") and d["at"][0] >= 0 else "out there"
        hearsay = " So they say." if b.get("hops", 0) >= 2 else ""
        if kind == "death" and p:
            how = CAUSES.get(d.get("cause", ""), "")
            if d.get("cause", "").startswith("beast:"):
                how = f"killed by {self.names.beast(d['cause'][6:], 1)}"
            return f"{p.name} is dead, {how}, {when}.{hearsay}"
        if kind == "attacked":
            return f"{self.names.beast(d.get('species', ''), 1).capitalize()} went for {p.name if p else 'someone'} {place}. Stay off that way at dusk.{hearsay}"
        if kind == "robbed" and p:
            return f"They robbed {p.name} on the road {place} and took everything {('he' if p.sex == 'm' else 'she')} carried.{hearsay}"
        if kind == "cast out" and p:
            return f"{p.name} was thrown out of {self.names.place(d.get('town', ''))} for a thief. Watch your pack.{hearsay}"
        if kind == "hunt" and d.get("left", 9) <= 3:
            return f"The {self.names.beast(d.get('species', ''), 2)} {place} are nearly gone. We hunted them too hard.{hearsay}"
        if kind == "gone":
            return f"There are no more {self.names.beast(d.get('species', ''), 2)} {place}. Not one.{hearsay}"
        if kind == "kill":
            return f"{self.names.beast(d.get('species', ''), 1).capitalize()} has been taking beasts {place}.{hearsay}"
        if kind == "fever" and p:
            return f"The fever is in {self.names.place(p.town)}. {p.name} has it.{hearsay}" if far else f"{p.name} has the fever."
        if kind == "blight":
            return f"The fields of {self.names.place(d.get('town', ''))} have the grey rot this year.{hearsay}"
        if kind == "rationing":
            return f"In {self.names.place(d.get('town', ''))} they are down to half bowls.{hearsay}"
        if kind == "theft" and p:
            return f"Someone saw {p.name} take food from a neighbour's house." if d.get("seen") else ""
        if kind == "quarrel" and len(who) > 1 and who[1]:
            return f"{p.name} and {who[1].name} are at each other's throats again, over {_over(d.get('over'))}."
        if kind == "birth" and len(who) > 1 and who[1]:
            return f"{who[1].name} has had a {'girl' if who[0].sex == 'f' else 'boy'}."
        if kind == "stranger":
            return f"A stranger came through {self.names.place(d.get('town', ''))}, from nobody knows where, asking questions.{hearsay}"
        if kind == "stranger fed":
            return (f"A stranger brought down {self.names.beast(d.get('species', ''), 1)} and gave it to "
                    f"{self.names.place(d.get('town', ''))}. We ate meat that night.{hearsay}")
        if kind == "stranger stole":
            what = "the granary" if d.get("what") == "granary" else "the market"
            return f"A stranger was seen stealing from {what} of {self.names.place(d.get('town', ''))}. If you see one, watch your stores.{hearsay}"
        if kind == "stranger robbed" and p:
            return f"A stranger robbed {p.name} on the road {place} and took all {('he' if p.sex == 'm' else 'she')} had.{hearsay}"
        if kind == "came home" and p:
            return f"{p.name} is back from walking with the stranger, with tales to tell.{hearsay}"
        if kind == "theft" and not p and d.get("town"):
            return f"Food went from the stores of {self.names.place(d['town'])} in the night, and nobody saw who took it.{hearsay}"
        if kind == "stranger gave":
            return f"A stranger brought food to the granary of {self.names.place(d.get('town', ''))}, and asked nothing for it.{hearsay}"
        if kind == "stranger healed" and p:
            return f"A stranger sat with the sick of {self.names.place(d.get('town', ''))}. {p.name} is up again.{hearsay}"
        if kind == "stranger hunted":
            few = " There are not many left." if d.get("left", 9) <= 3 else ""
            return f"A stranger has been hunting the {self.names.beast(d.get('species', ''), 2)} {place}.{few}{hearsay}"
        if kind == "food given":
            return f"{self.names.place(d.get('from', ''))} gave food to a runner who came begging.{hearsay}"
        return ""

    def news(self, p: Person, town=None, n: int = 2) -> list[str]:
        """What someone tells you when you ask what is happening: their weightiest, freshest beliefs (not the stranger:
        that is you, and they talk of you behind your back)."""
        bs = sorted((b for b in p.beliefs.values() if b["data"].get("kind") != "stranger"),
                    key=lambda b: (-b["data"].get("weight", 1), -b["heard"]))
        out = []
        for b in bs:
            line = self.gossip(b, p, town)
            if line and line not in out:
                out.append(line)
            if len(out) >= n:
                break
        return out


def _interest(doing: str) -> int:
    return {"judge": 9, "settle": 8, "mourn": 7, "tend": 7, "harvest": 5, "send": 5, "haggle": 3, "sell": 3, "craft": 3,
            "thresh": 3, "sow": 3, "weave": 2, "play": 2, "talk": 1}.get(doing, 1)


def _plural_of(ps: list[Person], teller: Teller) -> str:
    kids = [p for p in ps if p.age < 13]
    if len(kids) == len(ps):
        return f"{count(len(ps)).capitalize()} children"
    old = [p for p in ps if p.age > 60]
    if len(old) == len(ps):
        return f"{count(len(ps)).capitalize()} old people"
    known = [p for p in ps if p.id in teller.known]
    if known:
        rest = len(ps) - 1
        many = count(rest) if rest < 13 else "a crowd of"
        tail = f" and {many} others" if rest > 1 else " and one other" if rest == 1 else ""
        return f"{known[0].name}{tail}".replace("a crowd of others", "a crowd round them")
    women = sum(p.sex == "f" for p in ps)
    if women == len(ps):
        return f"{count(len(ps)).capitalize()} women"
    if women == 0:
        return f"{count(len(ps)).capitalize()} men"
    return f"{count(len(ps)).capitalize()} people"


def _rel(rel: str, d: Person) -> str:
    return {"partner": "wife" if d.sex == "f" else "husband", "child": "daughter" if d.sex == "f" else "son",
            "mother": "mother", "father": "father", "sibling": "sister" if d.sex == "f" else "brother"}.get(rel, "kin")


def _over(over) -> str:
    if not over or not isinstance(over, str) or ":" in over:
        return "something one of them heard"
    return over


def _and(xs: list[str]) -> str:
    xs = [str(x) for x in xs]
    return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " and " + xs[-1]


def _where(a, b) -> str:
    dx, dy = b[0] - a[0], b[1] - a[1]
    d = math.hypot(dx, dy)
    if d < 0.5:
        return "right here"
    ns = "north" if dy < -0.4 * d else "south" if dy > 0.4 * d else ""
    ew = "west" if dx < -0.4 * d else "east" if dx > 0.4 * d else ""
    way = ns + ew
    return f"close by to the {way}" if d < 1.5 else f"to the {way}" if d < 4 else f"far off to the {way}"
