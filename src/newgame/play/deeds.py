"""Your deeds: what you get, give and do among the folk, as Events the world and the sim answer.

Each deed is one Event with an effect here. The world keeps every deed (``world.deeds``),
so the story can tell a step done in the world's own terms; the sim answers it (food in the
granary, a healer on the road, two who speak again) and its folk tell of it.
"""

from __future__ import annotations

from ..core.events import Event, effect
from ..core.known import Source
from ..data import quests as D

DEEDS = ("got", "gave", "persuaded", "showed", "faced", "lured", "accused", "hurt", "closed", "quest given", "quest ended")


def do(game, verb: str, data: dict | None = None, **roles: str) -> Event:
    e = Event(verb, game.world.hour, "you", {k: str(v) for k, v in roles.items()}, data or {})
    game.apply(e)
    return e


def got(game, of: str, count: int, meals: float, food: bool, name: str) -> str:
    """Something into your pack; Known sees it."""
    do(game, "got", {"count": count, "meals": meals, "food": food, "name": name}, item=of)
    item = game.world.store.get("you", "last_item")
    seen = Source("seen", game.world.hour)
    for attr in ("of", "count", "meals", "food", "name", "holder"):
        game.known.learn(item, attr, game.world.store.get(item, attr), seen)
    return item


def carrying(game, of: str) -> list[str]:
    st = game.world.store
    return [i for i in st.where("holder", "you") if st.get(i, "of") == of and st.get(i, "count", 0) > 0]


def sync_pack(game) -> None:
    """Known sees your pack as it is."""
    st, k = game.world.store, game.known
    seen = Source("seen", game.world.hour)
    for item in st.of_kind("item"):
        for attr in ("count", "meals", "holder"):
            k.learn(item, attr, st.get(item, attr), seen)


@effect("got")
def _got(world, e: Event) -> None:
    st = world.store
    of = e.roles["item"]
    same = [i for i in st.where("holder", "you") if st.get(i, "of") == of]
    if same:
        i = same[0]
        st.set(i, "count", st.get(i, "count", 0) + e.data["count"])
        st.set(i, "meals", st.get(i, "meals", 0) + e.data["meals"])
    else:
        i = st.new("item", of=of, holder="you", count=e.data["count"], meals=e.data["meals"], food=e.data["food"],
                   name=e.data["name"])
    st.set("you", "last_item", i)
    world.deeds.append(e)


def _take(world, of: str, count: int) -> float:
    """Take helpings out of the pack; the meals they held."""
    st = world.store
    meals = 0.0
    for i in [i for i in st.where("holder", "you") if st.get(i, "of") == of or (of == "food" and st.get(i, "food"))]:
        have = st.get(i, "count", 0)
        if have <= 0 or count <= 0:
            continue
        k = min(have, count)
        per = st.get(i, "meals", 0) / have
        st.set(i, "count", have - k)
        st.set(i, "meals", st.get(i, "meals", 0) - per * k)
        meals += per * k
        count -= k
        if st.get(i, "count") <= 0:
            st.set(i, "holder", "")
    return meals


@effect("gave")
def _gave(world, e: Event) -> None:
    sim = world.sim
    item, to = e.roles["item"], e.roles["to"]
    t = sim.town_of[e.roles["town"]]
    count = int(e.data.get("count", 1))
    meals = _take(world, e.data.get("take", item), count)
    if to.startswith(("place:", "house:")):
        sim.gave(t, meals, whom=to if to.startswith("house:") else "")
    elif e.data.get("cure"):
        sick = [int(j) for j in (sim.row[p] for p in e.data["sick"])]
        sim.cure(sick, t)
    if str(item).startswith("relic:"):
        st = world.store
        st.put(item, at=e.roles["town"], lost=False)
        sim.event("relic home", "you", whom=item, town=t, witnesses=sim.present(t)[:20])
        _warm(world, st.get(item, "made_by"), t, D.RELIC_WARMTH)
    world.deeds.append(e)


def _warm(world, people: str, t: int, by: float) -> None:
    """Folk of a people think better of you for a deed done for them all."""
    sim, st = world.sim, world.store
    for j in range(len(sim.ids)):
        if sim.alive[j] and st.get(sim.ids[j], "people") == people:
            sim.opinion[j]["you"] = sim.opinion[j].get("you", 0) + (by if sim.home[j] == t else by / 2)


def mend(world, a: str, b: str, by: float) -> None:
    """Two peoples think better of each other: in the store's record and in the living sim."""
    st, sim = world.store, world.sim
    for x, y in ((a, b), (b, a)):
        st.set(x, f"feels:{y}", min(1.0, st.get(x, f"feels:{y}", 0.0) + by))
    if a in sim.peoples and b in sim.peoples:
        i, j = sim.peoples.index(a), sim.peoples.index(b)
        sim.feel[i, j] = st.get(a, f"feels:{b}")
        sim.feel[j, i] = st.get(b, f"feels:{a}")


@effect("persuaded")
def _persuaded(world, e: Event) -> None:
    sim = world.sim
    what, t = e.roles["what"], sim.town_of[e.roles["to"]]
    if what == "send":
        sim.send_food(sim.town_of[e.roles["from"]], t, float(e.data["meals"]))
    elif what == "come":
        sim.call_healer(sim.row[e.roles["person"]], t)
    elif what in ("peace", "judge"):
        sim.reconcile(e.roles["a"], e.roles["b"], t, by="you" if what == "peace" else e.roles["person"])
    elif what == "amends":
        st = world.store
        d = e.roles["deed"]
        mend(world, st.get(d, "a"), st.get(d, "b"), D.AMENDS)
        sim.event("amends made", e.roles["person"], whom=st.get(d, "b"), town=t, witnesses=sim.present(t)[:20])
        _warm(world, st.get(d, "b"), t, D.RELIC_WARMTH)
    elif what == "return":
        world.store.put(e.roles["relic"], at="", lost=False)
    world.deeds.append(e)


@effect("carved")
def _carved(world, e: Event) -> None:
    st, sim = world.store, world.sim
    d = e.roles["deed"]
    a, b = st.get(d, "a"), st.get(d, "b")
    mend(world, a, b, D.AMENDS)
    at = e.roles["at"]
    stone = st.new("place", type="stone", x=st.get(at, "x"), y=st.get(at, "y"), seen_by=st.get(at, "seen_by"),
                   size=0, height=st.get(at, "height"), deed=d, by="you")
    st.set(at, "mourned", stone)
    near = min(sim.towns, key=lambda x: (st.get(x, "x") - st.get(at, "x")) ** 2 + (st.get(x, "y") - st.get(at, "y")) ** 2)
    sim.event("stone of mourning", "you", whom=b, town=sim.town_of[near], witnesses=sim.present(sim.town_of[near])[:12])
    _warm(world, b, sim.town_of[near], D.RELIC_WARMTH)
    world.deeds.append(e)


@effect("took relic")
def _took_relic(world, e: Event) -> None:
    world.store.put(e.roles["relic"], at="", lost=False)
    world.deeds.append(e)


@effect("caught")
def _caught(world, e: Event) -> None:
    sim = world.sim
    t = sim.town_of[e.roles["to"]]
    for j in sim.present(t)[:20]:
        sim.opinion[j]["you"] = sim.opinion[j].get("you", 0) - 25
    sim.event("stranger caught stealing", "you", whom=e.roles["relic"], town=t, witnesses=sim.present(t)[:20])
    world.deeds.append(e)


@effect("showed")
def _showed(world, e: Event) -> None:
    world.sim.show_herd(world.sim.town_of[e.roles["to"]], e.roles["herd"])
    world.deeds.append(e)


def _drive(world, herd: str) -> None:
    """What is left of a herd of hunters takes itself off, far from every town."""
    st, land = world.store, world.land
    towns = [(st.get(t, "x"), st.get(t, "y")) for t in world.sim.towns]
    hx, hy = st.get(herd, "home_x"), st.get(herd, "home_y")
    best = None
    for r in range(12, 40, 3):
        for dx, dy in ((r, 0), (-r, 0), (0, r), (0, -r), (r, r), (-r, -r), (r, -r), (-r, r)):
            x, y = hx + dx, hy + dy
            if land.inside(x, y) and not land.water[y, x] and min(max(abs(x - a), abs(y - b)) for a, b in towns) >= 12:
                best = (x, y)
                break
        if best:
            break
    if best is None:
        st.set(herd, "count", 0)
        return
    st.put(herd, home_x=best[0], home_y=best[1], x=best[0], y=best[1])


@effect("faced")
def _faced(world, e: Event) -> None:
    st, sim = world.store, world.sim
    herd = e.roles["herd"]
    st.set(herd, "count", st.get(herd, "count") - 1)
    _drive(world, herd)
    t = sim.town_of[e.roles["to"]]
    sim.event("beast slain", "you", whom=st.get(herd, "species"), town=t, witnesses=sim.present(t)[:12])
    world.deeds.append(e)


@effect("lured")
def _lured(world, e: Event) -> None:
    st, sim = world.store, world.sim
    _take(world, e.roles["bait"], 1)
    _drive(world, e.roles["herd"])
    t = sim.town_of[e.roles["to"]]
    sim.event("beast driven off", "you", whom=st.get(e.roles["herd"], "species"), town=t, witnesses=sim.present(t)[:12])
    world.deeds.append(e)


@effect("accused")
def _accused(world, e: Event) -> None:
    sim = world.sim
    t = sim.town_of[e.roles["to"]]
    theft = sim.log.events[int(e.data["theft"])]
    who = e.roles["person"]
    if theft.data["thief"] == who:
        sim.judge(who, theft, t)
    else:
        for j in sim.present(t)[:14]:
            sim.opinion[j][who] = sim.opinion[j].get(who, 0) - 10
    world.deeds.append(e)


@effect("hurt")
def _hurt(world, e: Event) -> None:
    st = world.store
    st.set("you", "health", max(0, st.get("you", "health", D.HEALTH) - int(e.data["harm"])))
    world.deeds.append(e)


@effect("hunted")
def _hunted(world, e: Event) -> None:
    st = world.store
    herd = e.roles["herd"]
    st.set(herd, "count", max(0, st.get(herd, "count") - 1))
    world.deeds.append(e)


@effect("closed")
def _closed(world, e: Event) -> None:
    world.quests[e.roles["quest"]].closed.add(e.roles["step"])
    world.deeds.append(e)


@effect("quest given")
def _given(world, e: Event) -> None:
    q = e.data["quest"]
    world.quests[q.id] = q


@effect("quest ended")
def _ended(world, e: Event) -> None:
    world.quests[e.roles["quest"]].status = e.roles["how"]
