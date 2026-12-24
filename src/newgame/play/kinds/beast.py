"""A beast in play: faced, or led away with meat it eats; either way it leaves the town's land."""

from __future__ import annotations

import math

from ...core.actions import Beat, Choice, View, action
from ...core.events import Event, effect
from ...core.rolls import roll
from ...data import quests as D
from ..deeds import _take, do
from ..steps import Play, hurt, known_quests, name_of, near_herds, playing, rolled, says

playing(Play("beast", title="A beast near {town}"))


@says("face beast")
def _face(w) -> str:
    return f"face {w.n('herd', 'the beast')}"


@says("lure beast")
def _lure(w) -> str:
    return f"lead {w.n('herd', 'the beast')} away with meat it eats"


@action
class Face:
    name = "face"

    def offer(self, view: View) -> list[Choice]:
        k = view.known
        out = []
        beasts = {k.get(q, "beast") for q in known_quests(view)}
        for h in near_herds(view, ("hunter", "any")):
            if h not in beasts:
                continue
            sid = k.get(h, "species")
            q = next(q for q in known_quests(view) if k.get(q, "beast") == h)
            out.append(rolled(("face", h, q), f"Face the {k.get(sid, 'name')}", "Courage",
                              D.BEAST_DC[k.get(sid, "size")], view, 2.0, "⚔"))
            for meat in [i for i in k.of_kind("item") if k.get(i, "holder") == "you" and str(k.get(i, "of")).startswith("meat:")
                         and k.get(i, "count")]:
                prey = k.get(meat, "of")[5:]
                if prey in (k.get(sid, "eats") or ()):
                    out.append(rolled(("lure", h, q, k.get(meat, "of")),
                                      f"Lead the {k.get(sid, 'name')} away with the {k.get(meat, 'name')}",
                                      "Calm", D.STEPS["lure"][1], view, 3.0, "↝"))
        return out

    def perform(self, game, choice: Choice) -> list[Beat]:
        world = game.world
        st = world.store
        verb, h, qid = choice.key[:3]
        q = world.quests[qid]
        sid = st.get(h, "species")
        name = game.known.get(sid, "name")
        game.apply_hours(2.0 if verb == "face" else 3.0)
        x, y = world.you()
        if st.get(h, "count") <= 0 or math.hypot(st.get(h, "x") - x, st.get(h, "y") - y) > 2.5:
            return [Beat("hunt.gone", {"name": name})]
        stat, dc = ("Courage", D.BEAST_DC[st.get(sid, "size")]) if verb == "face" else ("Calm", D.STEPS["lure"][1])
        r = roll(game.rng(verb), stat, game.stats[stat], 0, dc)
        beats = [Beat("roll", {"stat": stat, "degree": r.word})]
        if r.done:
            if verb == "face":
                do(game, "faced", {"quest": qid}, herd=h, to=q.town)
            else:
                do(game, "lured", {"quest": qid, "item": choice.key[3]}, herd=h, to=q.town, bait=choice.key[3])
            return beats + [Beat(verb, {"name": name, "town": name_of(game.view(), q.town)})]
        if verb == "face":
            beats += hurt(game, 6 if r.degree == 0 else 3, f"the {name}")
        return beats + [Beat(f"{verb}.failed", {"name": name})]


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


