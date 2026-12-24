"""Among the folk: walking into a town, and talking to the people in it.

What a person tells you is their own version of what happened, as the sim's talk shaped it,
and it goes into Known as told by them: not sure, dated, with who said it. Their names, and
the names of those they speak of, are learnt the same way.
"""

from __future__ import annotations

import numpy as np

from ..core.actions import Beat, Choice, View, action
from ..core.events import Event
from ..core.known import Source

TOWNS = ("village", "town")
AGE_WORD = {"child": ("boy", "girl"), "young": ("young man", "young woman"), "grown": ("man", "woman"),
            "old": ("old man", "old woman")}


def town_here(view: View) -> str:
    k = view.known
    x, y = view.here
    for eid in k.of_kind("place"):
        if k.get(eid, "type") in TOWNS and (k.get(eid, "x"), k.get(eid, "y")) == (x, y):
            return eid
    return ""


def who(view: View, pid: str) -> str:
    """A person as you know them: by name and trade once met, else by what you see."""
    k = view.known
    name = k.get(pid, "name")
    if name and k.get(pid, "met"):
        trade = k.get(pid, "trade")
        return f"{name}, the {trade}" if trade and trade not in ("child", "old") else str(name)
    word = AGE_WORD.get(k.get(pid, "age"), ("man", "woman"))[k.get(pid, "sex") == "f"]
    return f"{'an' if word[0] in 'aeiou' else 'a'} {word}"


def arrive(game, tid: str) -> list[Beat]:
    """You walk into a town: someone tells you where you are; the folk about see a stranger."""
    world, known = game.world, game.known
    st = world.store
    hour = world.hour
    known.learn(tid, "name", st.get(tid, "name"), Source("told", hour, by="the folk"))
    sim = world.sim
    sim.stranger(sim.town_of[tid])
    game.apply(Event("arrived", hour, "you", {"town": tid}))
    beats = [Beat("town", {"name": known.get(tid, "name"), "type": known.get(tid, "type"),
                           "size": known.get(tid, "size", "middling"), "key": tid,
                           "first": "no" if known.get(tid, "visited") else "yes"})]
    return beats + meet_people(game, tid)


LOOKS = ("build", "skin", "feature", "dress", "homes", "craft")


def meet_people(game, tid: str) -> list[Beat]:
    """Who the folk of a town are: told their name, seen their looks, their homes, what their hands make."""
    world, known = game.world, game.known
    st = world.store
    hour = world.hour
    told, seen = Source("told", hour, by="the folk"), Source("seen", hour)
    pid = st.get(tid, "people")
    first_visit = not known.get(tid, "visited")
    known.learn(tid, "people", pid, told)
    beats = []
    if not known.get(pid, "name"):
        known.learn(pid, "name", st.get(pid, "name"), told)
        for attr in LOOKS:
            known.learn(pid, attr, st.get(pid, attr), seen)
        beats.append(Beat("people.first", {a: str(known.get(pid, a)) for a in ("name", *LOOKS)} | {"key": pid}))
        beats.append(Beat("craft", {"craft": str(known.get(pid, "craft")), "name": str(known.get(pid, "name")),
                                    "key": f"craft:{pid}"}))
    elif first_visit:
        beats.append(Beat("people.again", {"name": str(known.get(pid, "name")), "key": tid}))
    if first_visit:
        for other, share in st.get(tid, "mix", ()):
            if share < 0.1:
                continue
            known.learn(tid, "mix", (*known.get(tid, "mix", ()), other), seen)
            had = bool(known.get(other, "name"))
            for attr in ("build", "skin"):
                known.learn(other, attr, st.get(other, attr), seen)
            beats.append(Beat("people.among", {"name": str(known.get(other, "name") or ""), "known": "yes" if had else "no",
                                               "build": str(known.get(other, "build")), "skin": str(known.get(other, "skin")),
                                               "key": f"{tid}:{other}"}))
    return beats


@action
class Talk:
    name = "talk"

    def offer(self, view: View) -> list[Choice]:
        tid = town_here(view)
        if not tid:
            return []
        out = []
        for i, pid in enumerate(view.known.get(tid, "faces", ())):
            if view.known.get(pid, "age") == "child":
                continue
            out.append(Choice(("talk", pid), f"Talk to {who(view, pid)} (1h)", "folk", 1.0, rank=i, glyph="☻"))
        return out

    def perform(self, game, choice: Choice) -> list[Beat]:
        world, known = game.world, game.known
        st, sim = world.store, world.sim
        pid = choice.key[1]
        hour = world.hour
        i = sim.row[pid]
        if not sim.alive[i] or sim.where(i) != sim.town_of[town_here(game.view())]:
            return [Beat("talk.gone", {"who": who(game.view(), pid)})]
        before = who(game.view(), pid)
        said = Source("told", hour, by=pid)
        first = not known.get(pid, "met")
        for attr in ("name", "trade"):
            known.learn(pid, attr, st.get(pid, attr), said)
        known.learn(pid, "family", st.get(st.get(pid, "house"), "name"), said)
        known.learn(pid, "met", True, Source("seen", hour))
        known.learn(f"tongue:{st.get(pid, 'people')}", "heard",
                    int(known.get(f"tongue:{st.get(pid, 'people')}", "heard") or 0) + 1, Source("heard", hour))
        tell_want(world, known, pid, said)
        beats = [Beat("talk", {"who": before, "name": known.get(pid, "name"), "trade": known.get(pid, "trade"),
                               "family": known.get(pid, "family"), "first": "yes" if first else "no", "key": pid})]
        heard_from_them = set(known.get(pid, "told", ()))
        heard = {int(e.split(":")[1]) for e in known.of_kind("tale")}
        tale = sim.best_news(i, heard | heard_from_them) or sim.best_news(i, heard_from_them)
        game.apply(Event("passed", hour, "you", data={"hours": 1.0}))
        if tale is None:
            beats.append(Beat("tale.none", {"name": known.get(pid, "name")}))
            return beats
        tale = sim.retell(i, tale)
        known.learn(pid, "told", (*heard_from_them, tale.root), said)
        beats.append(self._learn(game, pid, tale, Source("told", hour, by=pid, sure=False)))
        return beats

    def _learn(self, game, pid: str, tale, said: Source) -> Beat:
        """Copy their version into Known, with the names they use."""
        world, known = game.world, game.known
        st = world.store
        tid = f"tale:{tale.root}:{pid}"
        for attr, value in (("verb", tale.verb), ("who", tale.who), ("whom", tale.whom), ("town", tale.town),
                            ("count", tale.count), ("hour", tale.hour), ("root", tale.root), ("by", pid)):
            known.learn(tid, attr, value, said)
        for eid in (tale.who, tale.whom, tale.town):
            if eid and ":" in eid and not known.get(eid, "name"):
                known.learn(eid, "name", st.get(eid, "name"), said)
                if eid.startswith("person:"):
                    known.learn(eid, "town", st.get(eid, "town"), said)
        others = [e for e in known.of_kind("tale") if known.get(e, "root") == tale.root and e != tid]
        return Beat("tale", {"key": tid, "other": others[0] if others else "", "teller": pid})


def tell_want(world, known, pid: str, said: Source) -> None:
    """What they value, said in passing, and where it grows if it is a plant of the land."""
    st = world.store
    want = st.get(pid, "want")
    if not want:
        return
    known.learn(pid, "want", want, said)
    if want == "meat":
        return
    for attr in ("name", "noun", "form", "food"):
        if not known.get(want, attr):
            known.learn(want, attr, st.get(want, attr), said)
    life = world.life
    k = life.plants.index(want)
    ys, xs = np.nonzero(life.grows[k])
    if len(xs) and not known.knows(f"spot:{want}", "x"):
        tx, ty = st.get(st.get(pid, "town"), "x"), st.get(st.get(pid, "town"), "y")
        j = int(np.argmin(np.hypot(xs - tx, ys - ty)))
        for attr, value in (("kind", "spot"), ("type", "plant"), ("of", want), ("x", int(xs[j])), ("y", int(ys[j]))):
            known.learn(f"spot:{want}", attr, value, said)


@action
class Rest:
    """Stopping in a town costs nothing but time; the folk go about their day round you."""
    name = "linger"

    def offer(self, view: View) -> list[Choice]:
        if not town_here(view):
            return []
        return [Choice(("linger",), "Watch the town go about its day (2h)", "look", 2.0, rank=5, glyph="◷")]

    def perform(self, game, choice: Choice) -> list[Beat]:
        game.apply(Event("passed", game.world.hour, "you", data={"hours": 2.0}))
        game.last_sight = game.look()
        return [Beat("linger", {})]
