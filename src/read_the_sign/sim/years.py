"""M45 the planet remembers (Carlo, 2026-12-23, "Parti con M45"): a site's living world goes on while your ship is away.

At the end of a landing the sim is kept for its site (store.keep_site). At the next landing there (store.advance) it is
taken up again and the days of the scout epoch that went by are lived through (`pass_time`): the long stretch a day at a
time in broad strokes (`_coarse_day`: what the fields and the land give against the mouths to feed, fever, the old dying,
children born and growing up), the last `FULL` days hour by hour, so the world is in motion when you land. The same folk:
children grow up and take a trade (`day`: one year older every year of the planet), the dead stay dead, and whoever
held a place the quests know (folk.py) is followed in it by someone of their town (`heirs`; `folk_names` renames them in
the game). A town the land lost (changes.py: emptied, burned) sends its living to the nearest town of their people; a town
found empty is settled anew (`reconcile`).

What they think of you stays with your body (`depart`, `arrive_as`): who saw a body knows its face and remembers what it
did; a new body is a stranger, though the folk have heard of strangers who come down from the sky (`"ship"` in their
opinions). `digest` is the news at landing: who died that you knew, who leads now, how many were born, what is wrong.
"""

from __future__ import annotations

import math

from .engine import YOU

FULL = 20  # the last days before a landing are lived hour by hour
LONG = 720  # at most this many days pass a day at a time; beyond, the years were quiet ones
SUPPLY = {"autumn": 1.6, "summer": 1.0, "spring": 0.8, "winter": 0.5}  # what the fields give, by season
CAUSE = {"fever": "of fever", "hunger": "of hunger", "age": "of old age", "wounds": "of wounds",
         "with the stranger": "on the road with your ship's stranger"}


def year(sim) -> int:
    from .. import clock

    p = clock._planet
    return max(20, int(getattr(p, "year_days", 0) or 40))


def old_age(sim, p) -> float:
    """The chance a day that age takes someone: by the planet's years, not its days (M45: years now pass)."""
    return 0.0018 * max(0, p.age - 55) ** 1.5 / year(sim)


def births(sim) -> float:
    """The chance a day that a woman with a living partner has a child: about one in six a year of the planet."""
    return min(1 / 120, 0.17 / year(sim))


def day(sim) -> None:
    """Called every day of the sim: a year of the planet makes everyone a year older."""
    sim.lived = getattr(sim, "lived", 0) + 1
    if sim.lived % year(sim):
        return
    for p in sim.people.values():
        if not p.alive:
            continue
        p.age += 1
        town = sim.towns.get(p.town)
        if p.job == "child" and p.age >= 13 and town is not None:
            p.job = sim._trade(town, p)
            sim.event("grown", p.pos, [p.id], {"job": p.job, "town": p.town}, 1)
        elif p.age > 64 and p.job not in ("elder", "old", "keeper") and not p.named:
            p.job = "old"


def pass_time(sim, days: float) -> None:
    sim.defaults()
    sim.protected = set()
    for p in sim.people.values():  # whoever walked with you is home again; everyone starts the stretch at home
        town = sim.towns.get(p.town)
        if p.away:
            p.away = False
            sim.event("came home", town.pos if town else p.pos, [p.id], {"town": p.town}, 1)
        if p.alive:
            p.path, p.busy, p.doing = [], sim.t, "idle"
            if town is not None and not p.outlaw:
                p.pos = tuple(town.pos)
    days = max(0, int(days))
    sim._passed = days
    for _ in range(min(LONG, max(0, days - FULL))):
        _coarse_day(sim)
    end = sim.t + min(days, FULL) * 24
    while sim.t < end:
        sim.hour(quiet=True)


def _coarse_day(sim) -> None:
    from .. import clock

    sim.t += 24
    sim.season = clock.season(sim.t - sim.base, sim.seed) or sim.season
    for p in sim.people.values():
        if p.alive:
            p.hunger, p.fatigue = 30.0, 20.0
            p.health = min(100.0, p.health + 2)
    sim.day()
    for town in list(sim.towns.values()):
        folk = sim._townsfolk(town)
        if not folk:
            continue
        m = len(folk)
        supply = 0.75 + 0.45 * min(1.6, town.fields * 6 / m) * SUPPLY.get(sim.season, 1.0)
        town.granary = min(m * 30.0, town.granary + m * (supply - 1))
        if town.granary < 0:
            town.granary = 0.0
            if not sim._recent(town, "rationing", 24 * 10):
                sim.event("rationing", town.pos, [], {"town": town.key}, 2)
            for p in folk:
                p.hunger = 90.0
                if sim.r.random() < 0.004 * (2.5 if p.age < 5 or p.age > 64 else 1):
                    sim._die(p, "hunger")
        for p in folk:
            if p.alive and p.sick > 0 and sim.r.random() < 0.035 * (2 if p.age < 5 or p.age > 64 else 1):
                sim._die(p, "fever")
        for item, n in list(town.market.items()):
            town.market[item] = max(n, 6) if item == "food" and town.granary > m * 6 else n
    for h in sim.herds.values():
        h.hunger, h.fear = min(h.hunger, 40.0), 0.0
        if not h.wild and h.owner in sim.towns:
            h.pos = sim.towns[h.owner].pos


# ---------------------------------------------------------------------------------------------------- the land changed
def reconcile(sim, world) -> list[str]:
    """The world below as this landing finds it: towns lost to the land (changes.py) send their living to the nearest town
    of their people; a town new to the sim, or one with nobody left alive, is settled anew."""
    from .. import folk as folk_mod

    sim.world = world
    told: list[str] = []
    places = {f"{lm.pos[0]},{lm.pos[1]}": lm for lm in world.landmarks.values() if lm.kind in ("village", "town")}
    for key, town in list(sim.towns.items()):
        if key in places:
            continue
        dest = [t for k, t in sim.towns.items() if k in places]
        if not dest:
            continue
        to = min(dest, key=lambda t: (t.people != town.people, math.dist(t.pos, town.pos), t.key))
        for hid in town.houses:
            house = sim.houses[hid]
            house.town = to.key
            to.houses.append(hid)
            for m in house.members:
                p = sim.people[m]
                p.town, p.pos = to.key, tuple(to.pos)
        to.granary += town.granary
        if town.herd in sim.herds:
            sim.herds[town.herd].owner = to.key
            to.herd = to.herd or town.herd
        del sim.towns[key]
        sim.event("moved", to.pos, [], {"from": town.name, "town": to.key}, 2)
        told.append(f"Nobody lives in {town.name} now: its folk have gone to {to.name}.")
    held = {p.folk_id for p in sim.people.values() if p.alive and p.folk_id}
    named: dict[str, list] = {}
    for f in folk_mod.everyone(world):
        if f.id not in held:
            named.setdefault(f"{f.pos[0]},{f.pos[1]}", []).append(f)
    for key, lm in sorted(places.items()):
        town = sim.towns.get(key)
        new = town is None
        if new:
            town = sim._make_town(lm)
        elif sim._townsfolk(town):
            continue
        folks = named.get(key, [])
        for f in folks:
            _free(sim, f.id)
        before = set(sim.people)
        sim._people_of(town, list(folks), fresh=False)
        sim._acquainted([p for p in sim.people if p not in before])
        sim.event("settled", town.pos, [], {"town": town.key, "new": new}, 2)
        if not new:
            told.append(f"{town.name} had emptied; new folk have come to live in its houses.")
    return told


def _free(sim, folk_id: str) -> None:
    for p in sim.people.values():
        if p.folk_id == folk_id:
            p.folk_id = ""


def heirs(sim) -> None:
    """Who held a place the quests know (folk.py) and died is followed in it by someone of their town."""
    held = {p.folk_id for p in sim.people.values() if p.alive and p.folk_id}
    for p in sorted(sim.people.values(), key=lambda p: p.died):
        if p.alive or not p.folk_id or p.folk_id in held:
            continue
        town = sim.towns.get(p.town)
        folk = [q for q in (sim._townsfolk(town) if town else []) if 16 <= q.age <= 75 and not q.folk_id and not q.outlaw]
        if not folk:
            continue
        heir = max(folk, key=lambda q: (q.job == p.job, q.age if p.job == "elder" else 0, q.skill + q.kind, q.id))
        fid = p.folk_id
        _free(sim, fid)
        heir.folk_id, heir.named, heir.job = fid, True, p.job
        held.add(fid)
        sim.event("took up", heir.pos, [heir.id, p.id], {"job": p.job, "town": p.town}, 2)


def folk_names(sim) -> dict[str, str]:
    """folk.py id -> the name of who holds that place now."""
    return {p.folk_id: p.name for p in sim.people.values() if p.alive and p.folk_id}


# ---------------------------------------------------------------------------------------------------- your face
def depart(sim, aid: str) -> None:
    """The body goes back up: what each thought of it stays with it, and a little with the ship's strangers."""
    sim.defaults()
    for p in sim.people.values():
        v = p.opinion.pop(YOU, None)
        if v is None:
            continue
        if aid:
            p.opinion[f"you:{aid}"] = v
        p.opinion["ship"] = round(0.6 * p.opinion.get("ship", 0) + 0.4 * v)
    if aid:
        sim.faces.setdefault(aid, set()).update(sim.met)
        if sim.body != aid and sim.body in sim.walked:
            sim.walked.setdefault(aid, []).extend(i for i in sim.walked.pop(sim.body) if i not in sim.walked.get(aid, []))
    sim.met, sim.body = set(), ""


def arrive_as(sim, aid: str) -> None:
    """A body comes down: those who saw it before know its face; to everyone else it is a stranger, though they have heard
    of strangers who come down from the sky."""
    sim.defaults()
    sim.body = aid or ""
    known = sim.faces.get(aid, set()) if aid else set()
    for p in sim.people.values():
        p.opinion.pop(YOU, None)
        mine = p.opinion.get(f"you:{aid}") if aid else None
        heard = p.opinion.get(f"fame:{aid}", 0) if aid else 0  # M47: what word from the planet's other sites says of you
        if p.id in known and mine is not None:
            p.opinion[YOU] = mine
        elif p.opinion.get("ship") or heard:
            p.opinion[YOU] = round(0.3 * p.opinion.get("ship", 0) + heard)
    sim.met = set()


def knows_face(sim, p) -> bool:
    return bool(sim.body) and p.id in sim.faces.get(sim.body, set())


def walked_before(sim, p) -> bool:
    return bool(sim.body) and p.id in sim.walked.get(sim.body, [])


# ---------------------------------------------------------------------------------------------------- the news
def digest(sim, aid: str, alive: set, count: int, early: list, since: int = 0) -> list[str]:
    """What the ship hears at landing of the time down there: `alive` = who lived when it left, `count` = how many the sim
    had then (who came after were born), `early` = what reconcile did (moved, settled)."""
    out: list[str] = []
    known = sim.faces.get(aid, set()) if aid else set()
    walked = set(sim.walked.get(aid, [])) if aid else set()
    names = {t.key: t.name for t in sim.towns.values()}
    heirs_of = {e.who[1]: sim.people[e.who[0]] for e in sim.events if e.kind == "took up" and len(e.who) > 1}
    dead = sorted((sim.people[i] for i in alive if not sim.people[i].alive), key=lambda p: (p.died, p.id))
    told = sorted((p for p in dead if p.named or p.id in heirs_of or p.id in known or p.id in walked),
                  key=lambda p: (p.id not in walked, p.id not in known, p.job != "elder", p.died))[:3]
    for p in told:
        town = names.get(p.town, "")
        role = f"the {p.job} of {town}" if p.job not in ("child", "old", "") and town and p.id in heirs_of else f"of {town}" if town else ""
        why = CAUSE.get(p.cause, "")
        who = [x for x in (role, "who walked with you" if p.id in walked else "",
                           "who knew your face" if p.id in known and p.id not in walked else "") if x]
        line = f"{p.name}{''.join(', ' + x for x in who)}{',' if who else ''} has died" + (" " + why if why else "") + "."
        heir = heirs_of.get(p.id)
        if heir is not None and heir.alive:
            line += f" {heir.name} is the {heir.job}{' of ' + town if town else ''} now."
        out.append(line)
    for e in sim.events:  # a place left empty before: who holds it now
        if e.kind == "took up" and e.t >= since and len(e.who) > 1 and e.who[1] not in {p.id for p in told}:
            heir, was = sim.people[e.who[0]], sim.people[e.who[1]]
            town = names.get(heir.town, "")
            out.append(f"With {was.name} gone, {heir.name} is the {heir.job}{' of ' + town if town else ''} now.")
    deaths: dict[str, int] = {}
    births: dict[str, int] = {}
    for p in dead:
        deaths[p.town] = deaths.get(p.town, 0) + 1
    for i in range(count + 1, len(sim.people) + 1):
        p = sim.people.get(f"p{i}")
        if p is not None and any(rel == "mother" for rel in p.kin.values()) and p.age <= year_count(sim):
            births[p.town] = births.get(p.town, 0) + 1
    for key in sorted(set(deaths) | set(births), key=lambda k: (-(deaths.get(k, 0) + births.get(k, 0)), k))[:2]:
        if key not in names:
            continue
        d, b = deaths.get(key, 0), births.get(key, 0)
        parts = ([f"{_n(d)} {'has' if d == 1 else 'have'} died"] if d else []) + ([f"{_n(b)} {'was' if b == 1 else 'were'} born"] if b else [])
        out.append(f"In {names[key]}, " + " and ".join(parts) + " since your ship was last here.")
    out += early
    for town in sorted(sim.towns.values(), key=lambda t: t.key):
        for kind, d in sim.troubles(town):
            if kind == "hunger":
                out.append(f"{town.name} is short of food.")
            elif kind == "fever":
                out.append(f"The fever is in {town.name}: {_n(len(d['sick']))} sick.")
    for p in sorted((sim.people[i] for i in walked if i in sim.people), key=lambda p: p.id):
        if p.alive:
            out.append(f"{p.name}, who walked with you, still lives in {names.get(p.town, 'their town')}.")
    seen, kept = set(), []
    for line in out:
        if line not in seen:
            seen.add(line)
            kept.append(line)
    return kept[:7]


def year_count(sim) -> int:
    return 1 + getattr(sim, "_passed", 0) // year(sim)


def _n(n: int) -> str:
    return ["no one", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten"][n] if n <= 10 else str(n)
