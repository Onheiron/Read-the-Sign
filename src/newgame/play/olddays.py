"""The old days: asking the old ones what happened, and reading what was carved in stone.

An old person tells you the deed they would tell first (of the ruin whose things you show
them, of this town, of their own people, wars first), as their side tells it; Known keeps
it as their telling, not as the truth, and says when another side told it otherwise.

Your translator learns a tongue by hearing it spoken: every talk and every telling among a
people. Once it has heard enough it reads their carvings; with less, a Tongues roll may get
the gist; a tongue it has never heard is only marks.
"""

from __future__ import annotations

from ..core.actions import Beat, Choice, View, action
from ..core.known import Source
from ..core.rolls import odds, roll
from ..story import tellings as T
from .folk import town_here
from .past import place_here
from .steps import faces, name_of, speak
from .told import telling_beats

READ = 3            # talks among a people before the translator reads their carvings
GIST_DC = 12
AGE_ORDER = {"old": 0, "grown": 1, "young": 2}


def hear(game, people: str, n: int = 1) -> None:
    """The translator hears a people's tongue spoken."""
    k = game.known
    if not people or game.world.store.get(people, "gone"):
        return
    k.learn(f"tongue:{people}", "heard", int(k.get(f"tongue:{people}", "heard") or 0) + n, Source("heard", game.world.hour))


def heard(view: View, people: str) -> int:
    return int(view.known.get(f"tongue:{people}", "heard") or 0)


def _teller(view: View) -> str:
    """The oldest of the folk about that you can see."""
    folk = [p for p in faces(view) if view.known.get(p, "age") in AGE_ORDER]
    folk.sort(key=lambda p: AGE_ORDER[view.known.get(p, "age")])
    return folk[0] if folk else ""


@action
class OldDays:
    name = "old days"

    def offer(self, view: View) -> list[Choice]:
        pid = _teller(view)
        if not pid:
            return []
        last = view.known.get(pid, "old_days")
        if last is not None and view.hour - last < 20:
            return []
        return [Choice(("old days", pid), f"Ask {name_of(view, pid)} about the old days (2h)", "folk", 2.0, rank=30,
                       glyph="☙")]

    def perform(self, game, choice: Choice) -> list[Beat]:
        world, known = game.world, game.known
        sim = world.sim
        pid = choice.key[1]
        view = game.view()
        tid = town_here(view)
        who = name_of(view, pid)
        game.apply_hours(2.0)
        i = sim.row[pid]
        if not sim.alive[i] or sim.where(i) != sim.town_of[tid]:
            return [Beat("talk.gone", {"who": who})]
        speak(game, pid)
        said = Source("told", world.hour, by=pid, sure=False)
        known.learn(pid, "old_days", world.hour, Source("seen", world.hour))
        hear(game, world.store.get(pid, "people"))
        shown = tuple(dict.fromkeys(known.get(it, "found_at") for it in known.of_kind("item")
                                    if known.get(it, "holder") == "you" and known.get(it, "found_at")))
        deed = T.next_for(world, known, pid, tid, shown)
        teller = name_of(game.view(), pid)
        if not deed:
            return [Beat("olddays.none", {"teller": teller})]
        known.learn(pid, "told_past", (*known.get(pid, "told_past", ()), deed), said)
        t = T.telling(world, pid, deed)
        beats = []
        if t["at"] in shown:
            thing = next(known.get(it, "name") for it in known.of_kind("item")
                         if known.get(it, "holder") == "you" and known.get(it, "found_at") == t["at"])
            beats.append(Beat("olddays.shown", {"teller": teller, "thing": str(thing)}))
        others = [e for e in T.tellings_of(known, deed) if known.get(e, "side") != t["side"]]
        tid_ = T.learn(world, known, t, pid, said)
        beats += telling_beats(game.view(), tid_, teller)
        if others:
            beats.append(Beat("telling.differs", {"other": name_of(game.view(), known.get(others[0], "by")),
                                                  "people": str(known.get(known.get(others[0], "by"), "name") or ""),
                                                  "key": tid_}))
        return beats


@action
class ReadCarving:
    name = "read"

    def offer(self, view: View) -> list[Choice]:
        k = view.known
        stone = place_here(view, "stone") or place_here(view, "ruin")
        if not stone or k.get(stone, "read") or k.get(stone, "fate") == "old":
            return []
        what = "the carving on the stone" if k.get(stone, "type") == "stone" else "the stone over the gate"
        p = odds(int(k.get("you", "Tongues") or 3), 0, GIST_DC)
        return [Choice(("read", stone), f"Read {what} [Tongues, {round(p * 100)}%] (1h)", "look", 1.0, rank=1, glyph="✎",
                       stat="Tongues", odds=p)]

    def perform(self, game, choice: Choice) -> list[Beat]:
        world, known = game.world, game.known
        st = world.store
        stone = choice.key[1]
        game.apply_hours(1.0)
        seen = Source("read", world.hour, by=stone)
        if st.get(stone, "type") == "stone":
            deed, by = st.get(stone, "deed"), st.get(stone, "by")
        else:
            deed = T.founding(world, stone)
            by = st.get(deed, "a") if deed else ""
        if not deed:
            known.learn(stone, "read", True, seen)
            return [Beat("carving.worn", {"key": stone})]
        n = heard(game.view(), by)
        if n == 0:
            return [Beat("carving.strange", {"key": stone})]
        known.learn(stone, "by", by, seen)
        if n >= READ:
            t = T.carving(world, deed, by)
            known.learn(stone, "read", True, seen)
            tid = T.learn(world, known, t, stone, seen)
            return telling_beats(game.view(), tid, "The carving")
        r = roll(game.rng("read", stone), "Tongues", game.stats["Tongues"], 0, GIST_DC)
        beats = [Beat("roll", {"stat": r.stat, "degree": r.word})]
        if not r.done:
            return beats + [Beat("carving.unread", {"people": str(known.get(by, "name") or ""), "key": stone})]
        known.learn(deed, "kind", "past", seen)
        for attr in ("verb", "at", "a", "b"):
            known.learn(deed, attr, st.get(deed, attr), seen)
        at = st.get(deed, "at")
        return beats + [Beat("carving.gist", {"verb": str(st.get(deed, "verb")), "people": str(known.get(by, "name") or ""),
                                              "place": str(known.get(at, "name") or ""), "key": stone})]
