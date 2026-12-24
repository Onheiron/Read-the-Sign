"""Hunger in play: food asked of a town with plenty, or the hunters told where game grazes."""

from __future__ import annotations

from ...core.actions import Beat, Choice, View, action
from ...core.events import Event, effect
from ...core.known import Source
from ..deeds import AGREED, Agreed, do
from ..folk import town_here
from ..steps import TOPICS, Play, carried, known_quests, name_of, playing, says

playing(Play("hunger", title="Hunger in {town}", topics={"ground": "where the game grazes"},
             gifts=lambda view, qid, tid, have: [
                 Choice(("give", "food", tid, qid), f"Give the food you carry to the granary of {view.known.get(tid, 'name')} (1h)",
                        "quest", 1.0, rank=2, glyph="♦")] if carried(view, "food") else []))

TOPICS["plenty"] = lambda view, qid: "where there is food to spare"


@says("ask plenty")
def _ask(w) -> str:
    return f"ask {w.n('person', 'someone')} where there is food to spare"


@says("persuade send")
def _send(w) -> str:
    return f"ask {w.n('person', 'someone')} to send food to {w.n('to', 'the town')}"


@says("await food")
def _await(w) -> str:
    return f"wait in {w.n('to', 'the town')} for the food to come"


@says("show game")
def _show(w) -> str:
    return f"tell the hunters of {w.n('to', 'the town')} where {w.n('herd', 'the game')} graze"


def _sent(world, e: Event) -> None:
    sim = world.sim
    sim.send_food(sim.town_of[e.roles["from"]], sim.town_of[e.roles["to"]], float(e.data["meals"]))


AGREED["send"] = Agreed(effect=_sent)


@action
class Show:
    """Tell the hunters of a hungry town where game grazes, once you know its ground."""
    name = "show"

    def offer(self, view: View) -> list[Choice]:
        k = view.known
        tid = town_here(view)
        out = []
        for qid in known_quests(view):
            if k.get(qid, "trouble") != "hunger" or k.get(qid, "town") != tid:
                continue
            for h in k.of_kind("herd"):
                sid = k.get(h, "species")
                if k.knows(h, "ground") and k.get(sid, "diet") in ("grazer", "browser") and not k.get(qid, f"showed:{h}"):
                    out.append(Choice(("show", h, qid), f"Tell the hunters of {k.get(tid, 'name')} where the {k.get(sid, 'name')} graze (1h)",
                                      "quest", 1.0, rank=1, glyph="★"))
        return out

    def perform(self, game, choice: Choice) -> list[Beat]:
        _, h, qid = choice.key
        game.apply_hours(1.0)
        do(game, "showed", {"quest": qid}, herd=h, to=game.world.quests[qid].town)
        game.known.learn(qid, f"showed:{h}", True, Source("seen", game.world.hour))
        return [Beat("showed", {"name": name_of(game.view(), game.known.get(h, "species"))})]


@effect("showed")
def _showed(world, e: Event) -> None:
    world.sim.show_herd(world.sim.town_of[e.roles["to"]], e.roles["herd"])
    world.deeds.append(e)
