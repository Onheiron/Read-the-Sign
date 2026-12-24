"""What the past left on the land: ruins to search, the things in them, the stones set up by the living.

A ruin is a place you see from afar (black walls, empty walls, or walls like nothing built
now). Searching it finds what lies there, the deepest things last: what its people made, and
any relic lost when it fell. Whose work a thing is you can tell only if you have seen that
people's craft; then Known keeps a guess of who lived there, not sure, until someone says.
"""

from __future__ import annotations

from ..core.actions import Beat, Choice, View, action
from ..core.known import Source
from ..core.rolls import odds, roll
from ..data import peoples as D
from .deeds import got

SEARCHES = 3        # searching finds nothing this many times: you stop being offered it


def place_here(view: View, kind: str) -> str:
    k = view.known
    for eid in k.of_kind("place"):
        if k.get(eid, "type") == kind and (k.get(eid, "x"), k.get(eid, "y")) == view.here:
            return eid
    return ""


@action
class Search:
    name = "search"

    def offer(self, view: View) -> list[Choice]:
        rid = place_here(view, "ruin")
        if not rid or (view.known.get(rid, "bare") or 0) >= SEARCHES:
            return []
        value = int(view.known.get("you", "Perception") or 3)
        dc = D.SEARCH_DC + 2 * int(view.known.get(rid, "searched") or 0)
        p = odds(value, 0, dc)
        return [Choice(("search", rid), f"Search the ruins [Perception, {round(p * 100)}%] (2h)", "look", 2.0, rank=0,
                       glyph="⌂", stat="Perception", odds=p)]

    def perform(self, game, choice: Choice) -> list[Beat]:
        world, known = game.world, game.known
        st = world.store
        rid = choice.key[1]
        game.apply_hours(2.0)
        sought = {known.get(q, "relic") for q in known.of_kind("quest") if known.get(q, "status") == "open"
                  and known.get(known.get(q, "relic"), "where") == rid}
        # what you were told lies here you look for first; the rest, the shallow things first
        found = sorted((f for f in st.where("at", rid) if st.get(f, "kind") == "find" and not st.get(f, "taken")),
                       key=lambda f: (st.get(f, "of") not in sought, st.get(f, "depth")))
        deep = int(known.get(rid, "searched") or 0)
        seen = Source("seen", world.hour)
        fate = str(known.get(rid, "fate") or "")
        if not found and deep:
            known.learn(rid, "bare", SEARCHES, seen)     # gone over once more, all of it: nothing is left
            return [Beat("search.none", {"fate": fate, "key": rid})]
        r = roll(game.rng("search", rid), "Perception", game.stats["Perception"], 0, D.SEARCH_DC + 2 * deep)
        beats = [Beat("roll", {"stat": r.stat, "degree": r.word})]
        n = (0, 0, 1, 2, 3)[r.degree]
        if not found or n == 0:
            known.learn(rid, "bare", int(known.get(rid, "bare") or 0) + 1, seen)
            return beats + [Beat("search.none", {"fate": fate, "key": rid})]
        for f in found[:n]:
            st.set(f, "taken", True)
            item = got(game, st.get(f, "of"), 1, 0.0, False, str(st.get(f, "name")))
            known.learn(item, "found_at", rid, seen)
            if st.get(f, "relic"):
                known.learn(st.get(f, "of"), "where", "you", seen)
            maker = st.get(f, "made_by")
            craft = known.get(maker, "craft")
            ours = bool(craft) and str(st.get(f, "of")).startswith(f"thing:{craft}:")
            if ours:
                known.learn(item, "made_by", maker, seen)
                known.learn(rid, "people", maker, Source("guessed", world.hour, by=item, sure=False))
            beats.append(Beat("search", {"name": str(st.get(f, "name")), "maker": str(known.get(maker, "name")) if ours else "",
                                         "relic": "yes" if st.get(f, "relic") else "no", "fate": fate, "key": f}))
        known.learn(rid, "searched", deep + 1, seen)
        return beats
