"""An old wrong in play: the wronged tell it first; both sides heard, it is owned, or mourned in stone."""

from __future__ import annotations

from ...core.actions import Beat, Choice, View, action
from ...core.events import Event, effect
from ...core.known import Source
from ...core.rolls import roll
from ...data import quests as D
from ...story import tellings
from ...story.progress import ready
from ..deeds import AGREED, Agreed, do, mend, nearest_town, warm
from ..steps import TOLD, TOPICS, Play, cap, name_of, open_steps, playing, rolled, says, words
from ..told import telling_beats


def deed_place(view: View, qid: str) -> str:
    k = view.known
    return str(k.get(k.get(k.get(qid, "deed"), "at"), "name") or "the old town")


def _story(game, pid: str, tr) -> list[Beat]:
    """The one who asks tells you first how it was, as their side tells it."""
    world, known = game.world, game.known
    said = Source("told", world.hour, by=pid, sure=False)
    tid = tellings.learn(world, known, tellings.telling(world, pid, tr.roles["deed"]), pid, said)
    return telling_beats(game.view(), tid, name_of(game.view(), pid))


def _fields(view: View, qid: str) -> dict:
    k = view.known
    return {"place": deed_place(view, qid), "doers": str(k.get(k.get(k.get(qid, "deed"), "a"), "name"))}


playing(Play("wrong", title="An old wrong in {town}", story=_story, fields=_fields))
TOPICS["telling"] = lambda view, qid: f"how it went at {deed_place(view, qid)}, in their people's telling"
TOLD["telling"] = lambda game, qid, pid, value, teller: telling_beats(game.view(), f"telling:{value}:{pid}", teller)


@says("ask telling")
def _ask(w) -> str:
    return f"hear from {w.n('person', 'someone')} how it went at {deed_place(w.view, w.qid)}"


@says("persuade amends")
def _amends(w) -> str:
    return f"ask {w.n('person', 'someone')} to make amends for what was done at {deed_place(w.view, w.qid)}"


@says("carve deed")
def _carve(w) -> str:
    return f"cut a stone of mourning at {w.n('at', 'the place')}, in both tongues"


def _owned(world, e: Event) -> None:
    st, sim = world.store, world.sim
    d = e.roles["deed"]
    t = sim.town_of[e.roles["to"]]
    mend(world, st.get(d, "a"), st.get(d, "b"), D.AMENDS)
    sim.event("amends made", e.roles["person"], whom=st.get(d, "b"), town=t, witnesses=sim.present(t)[:20])
    warm(world, st.get(d, "b"), t, D.RELIC_WARMTH)


AGREED["amends"] = Agreed(effect=_owned)


@action
class Carve:
    """Cut a stone of mourning where the wrong was done, telling it as both sides tell it."""
    name = "carve"

    def offer(self, view: View) -> list[Choice]:
        k = view.known
        out = []
        for _, sid, r in open_steps(view, "carve"):
            at = r.get("at")
            if at and (k.get(at, "x"), k.get(at, "y")) == view.here:
                out.append(rolled(("carve", sid), cap(words(view, sid)), k.get(sid, "stat"), k.get(sid, "dc"), view,
                                  k.get(sid, "hours"), "✎"))
        return out

    def perform(self, game, choice: Choice) -> list[Beat]:
        world, known = game.world, game.known
        sid = choice.key[1]
        qid = known.get(sid, "quest")
        q = world.quests[qid]
        s = q.steps[sid]
        game.apply_hours(s.hours)
        if not ready(world, known, q, s, q.closed):
            return [Beat("carve.early", {})]
        r = roll(game.rng("carve"), s.stat, game.stats[s.stat], 0, s.dc)
        beats = [Beat("roll", {"stat": s.stat, "degree": r.word})]
        if r.done:
            do(game, "carved", {"quest": qid}, deed=s.roles["deed"], at=s.roles["at"])
            return beats + [Beat("carved", {"place": deed_place(game.view(), qid)})]
        if r.degree == 0:
            do(game, "closed", quest=qid, step=sid)
            return beats + [Beat("carve.spoiled", {})]
        known.learn(sid, "refused", int(world.hour // 24), Source("seen", world.hour))
        return beats + [Beat("carve.failed", {})]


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
    t = nearest_town(world, at)
    sim.event("stone of mourning", "you", whom=b, town=t, witnesses=sim.present(t)[:12])
    warm(world, b, t, D.RELIC_WARMTH)
    world.deeds.append(e)
