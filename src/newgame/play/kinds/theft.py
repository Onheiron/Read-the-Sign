"""A theft in play: the thief found out and named before the elder, or the loss made good."""

from __future__ import annotations

from ...core.actions import Beat, Choice, View, action
from ...core.events import Event, effect
from ...core.known import Source
from ..deeds import do
from ..folk import town_here
from ..steps import TOPICS, Play, carried, known_quests, playing, says, step_for


def _gifts(view, qid, tid, have) -> list[Choice]:
    sid = step_for(view, "give", item="food")
    if sid and carried(view, "food") >= int(view.known.get(sid, "roles")["amount"]):
        house = view.known.get(sid, "roles")["to"]
        return [Choice(("give", "food", house, qid), "Give the robbed house food to make good their loss (1h)", "quest",
                       1.0, rank=0, glyph="♦")]
    return []


playing(Play("theft", title="A theft in {town}", gifts=_gifts))
TOPICS.update(glimpse=lambda view, qid: "what they saw the night of the theft",
              house=lambda view, qid: "where the stolen food was carried",
              named=lambda view, qid: "what came into their house that night")


@says("ask glimpse")
def _look(w) -> str:
    return f"ask {w.n('person', 'someone')} what they saw the night of the theft"


@says("ask house")
def _house(w) -> str:
    return f"ask {w.n('person', 'someone')} where the stolen food was carried"


@says("ask named")
def _named(w) -> str:
    return f"ask {w.n('person', 'someone')} what came into their house that night"


@says("accuse thief")
def _accuse(w) -> str:
    return f"name the thief before the elder of {w.n('to', 'the town')}"


@says("give food")
def _give(w) -> str:
    return f"give {w.n('to', 'the robbed house')} {w.r.get('amount')} meals of food for what they lost"


@action
class Accuse:
    name = "accuse"

    def offer(self, view: View) -> list[Choice]:
        k = view.known
        tid = town_here(view)
        out = []
        for qid in known_quests(view):
            if k.get(qid, "trouble") != "theft" or k.get(qid, "town") != tid or k.get(qid, "accused"):
                continue
            look, house, named = k.get(qid, "glimpse"), k.get(qid, "house"), k.get(qid, "named")
            if not (look or house or named):
                continue
            pool = [named] if named else [p for p in k.of_kind("person") if k.get(p, "town") == tid
                                         and (not house or k.get(p, "house") == house)
                                         and (not look or k.get(p, "look") == look)]
            for p in pool[:4]:
                out.append(Choice(("accuse", p, qid), f"Name {k.get(p, 'name')} as the thief, before the elder (1h)", "quest",
                                  1.0, rank=0 if (named or (look and house)) else 3, glyph="⚖"))
        return out

    def perform(self, game, choice: Choice) -> list[Beat]:
        world, known = game.world, game.known
        _, pid, qid = choice.key
        q = world.quests[qid]
        game.apply_hours(1.0)
        do(game, "accused", {"quest": qid, "theft": q.trouble.event}, person=pid, to=q.town)
        known.learn(qid, "accused", pid, Source("seen", world.hour))
        right = q.trouble.roles["thief"] == pid
        if not right:
            for s in q.steps.values():
                if s.verb == "accuse":
                    do(game, "closed", quest=qid, step=s.id)
        return [Beat("accused", {"name": known.get(pid, "name"), "right": "yes" if right else "no"})]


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
