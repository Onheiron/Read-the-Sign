"""A relic in play: found where it lies, asked back or taken unseen, and given to the one who asked."""

from __future__ import annotations

from ...core.actions import Beat, Choice, View, action
from ...core.events import Event, effect
from ...core.known import Source
from ...core.rolls import roll
from ...data import quests as D
from ...story.kinds.relic import relic_place
from ..deeds import AGREED, GIVING, Agreed, Giving, do, got, warm
from ..folk import town_here
from ..steps import TOPICS, Play, cap, hurt, name_of, open_steps, pid_here, playing, rolled, says, words


def relic_words(view: View, qid: str) -> str:
    k = view.known
    return str(k.get(k.get(qid, "relic"), "gloss") or "the lost thing")


def _gifts(view, qid, tid, have) -> list[Choice]:
    k = view.known
    relic, giver = k.get(qid, "relic"), k.get(qid, "giver")
    if relic in have and pid_here(view, giver):
        return [Choice(("give", relic, giver, qid), f"Give {relic_words(view, qid)} back to {name_of(view, giver)} (1h)",
                       "quest", 1.0, rank=0, glyph="♦")]
    return []


playing(Play("relic", title="A relic far from {town}", fields=lambda view, qid: {"relic": relic_words(view, qid)},
             gifts=_gifts))
TOPICS["whereabouts"] = lambda view, qid: f"where {relic_words(view, qid)} is now"


def hand_over(game, relic: str, at: str) -> str:
    """The relic into your pack, from the hall that kept it."""
    st = game.world.store
    item = got(game, relic, 1, 0.0, False, str(st.get(relic, "name")))
    game.known.learn(relic, "where", "you", Source("seen", game.world.hour))
    game.known.learn(item, "found_at", at, Source("seen", game.world.hour))
    return item


# ------------------------------------------------------------------------------------------ giving it home
def _told(game, of, to, tid, qid, data) -> list[Beat]:
    game.known.learn(of, "where", tid, Source("seen", game.world.hour))
    return [Beat("gave.relic", {"relic": relic_words(game.view(), qid), "whom": name_of(game.view(), to), "key": qid})]


def _home(world, e: Event) -> None:
    st, sim = world.store, world.sim
    item = e.roles["item"]
    t = sim.town_of[e.roles["town"]]
    st.put(item, at=e.roles["town"], lost=False)
    sim.event("relic home", "you", whom=item, town=t, witnesses=sim.present(t)[:20])
    warm(world, st.get(item, "made_by"), t, D.RELIC_WARMTH)


GIVING["relic"] = Giving(gift=False, said=_told, effect=_home)


def _given_back(world, e: Event) -> None:
    world.store.put(e.roles["relic"], at="", lost=False)


AGREED["return"] = Agreed(effect=_given_back, after=lambda game, s: hand_over(game, s.roles["relic"], s.roles["from"]))


# ------------------------------------------------------------------------------------------ words
@says("ask whereabouts")
def _ask(w) -> str:
    return f"ask {w.n('person', 'someone')} where {relic_words(w.view, w.qid)} is now"


@says("have relic")
def _search(w) -> str:
    if w.r.get("ruin"):
        return f"search {w.n('ruin', 'a ruin')} for {relic_words(w.view, w.qid)}"
    return f"find out where {relic_words(w.view, w.qid)} lies"


@says("persuade return")
def _return(w) -> str:
    return f"ask {w.n('person', 'someone')} to give back {relic_words(w.view, w.qid)}"


@says("take relic")
def _take(w) -> str:
    return f"take {relic_words(w.view, w.qid)} back from {w.n('from', 'those who keep it')} unseen"


@says("give relic")
def _give(w) -> str:
    return f"bring {relic_words(w.view, w.qid)} home to {w.n('to', 'its keeper')}"


# ------------------------------------------------------------------------------------------ taking it unseen
@action
class Take:
    """Take a relic back from the hall that keeps it, unseen."""
    name = "take"

    def offer(self, view: View) -> list[Choice]:
        k = view.known
        tid = town_here(view)
        return [rolled(("take", sid), cap(words(view, sid)), k.get(sid, "stat"), k.get(sid, "dc"), view, k.get(sid, "hours"), "✋")
                for _, sid, r in open_steps(view, "take") if r.get("from") == tid]

    def perform(self, game, choice: Choice) -> list[Beat]:
        world, known = game.world, game.known
        sid = choice.key[1]
        qid = known.get(sid, "quest")
        s = world.quests[qid].steps[sid]
        game.apply_hours(s.hours)
        if relic_place(world, s.roles["relic"]) != s.roles["from"]:
            return [Beat("take.gone", {"relic": relic_words(game.view(), qid)})]
        r = roll(game.rng("take"), s.stat, game.stats[s.stat], 0, s.dc)
        beats = [Beat("roll", {"stat": s.stat, "degree": r.word})]
        if r.done:
            hand_over(game, s.roles["relic"], s.roles["from"])
            do(game, "took relic", {"quest": qid}, relic=s.roles["relic"], to=s.roles["from"])
            return beats + [Beat("took relic", {"relic": relic_words(game.view(), qid)})]
        do(game, "caught", {"quest": qid}, relic=s.roles["relic"], to=s.roles["from"])
        if r.degree == 0:
            do(game, "closed", quest=qid, step=sid)
            return beats + [Beat("caught", {"how": "badly"})] + hurt(game, 3, "the guards of the hall")
        known.learn(sid, "refused", int(world.hour // 24), Source("seen", world.hour))
        return beats + [Beat("caught", {"how": "seen"})]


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
