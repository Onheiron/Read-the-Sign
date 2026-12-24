"""Your deeds: what you get, give and do among the folk, as Events the world and the sim answer.

Each deed is one Event with an effect: here the ones every kind shares; a kind's own deeds, and
what giving and agreeing mean for it (``GIVING``, ``AGREED``), are in play/kinds. The world keeps every deed (``world.deeds``),
so the story can tell a step done in the world's own terms; the sim answers it (food in the
granary, a healer on the road, two who speak again) and its folk tell of it.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from ..core.events import Event, effect
from ..core.known import Source
from ..data import quests as D

DEEDS = ("got", "gave", "persuaded", "hurt", "hunted", "closed", "quest given", "quest ended")   # and each kind's own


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


@dataclass
class Giving:
    """What giving means for a kind of trouble: what the deed carries, whether it is a gift, how it is told,
    and what it does in the world."""
    data: Callable | None = None        # (world, of, to, town) -> more data for the deed
    gift: bool = True                   # the one given to thinks of it as a gift
    said: Callable | None = None        # (game, of, to, town, qid, data) -> beats, or None for the usual
    effect: Callable | None = None      # (world, event) -> None, after the thing has left your pack


@dataclass
class Agreed:
    """What it means when someone agrees to do something (persuade ``what``)."""
    effect: Callable | None = None      # (world, event) -> None
    after: Callable | None = None       # (game, step) -> None, in play once it is done


GIVING: dict[str, Giving] = {}          # kind of trouble -> Giving
AGREED: dict[str, Agreed] = {}          # what they agreed to -> Agreed


@effect("gave")
def _gave(world, e: Event) -> None:
    sim = world.sim
    item, to = e.roles["item"], e.roles["to"]
    t = sim.town_of[e.roles["town"]]
    meals = _take(world, e.data.get("take", item), int(e.data.get("count", 1)))
    if to.startswith(("place:", "house:")):
        sim.gave(t, meals, whom=to if to.startswith("house:") else "")
    qid = e.data.get("quest")
    how = GIVING.get(world.quests[qid].kind) if qid else None
    if how is not None and how.effect is not None:
        how.effect(world, e)
    world.deeds.append(e)


def warm(world, people: str, t: int, by: float) -> None:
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
    then = AGREED.get(e.roles["what"])
    if then is not None and then.effect is not None:
        then.effect(world, e)
    world.deeds.append(e)


def nearest_town(world, at: str) -> int:
    st, sim = world.store, world.sim
    near = min(sim.towns, key=lambda x: (st.get(x, "x") - st.get(at, "x")) ** 2 + (st.get(x, "y") - st.get(at, "y")) ** 2)
    return sim.town_of[near]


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
