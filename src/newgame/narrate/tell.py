"""Telling: Beats and the view become paragraphs, through the rules."""

from __future__ import annotations

import math
import random
from collections.abc import Callable

from ..core.actions import Beat, View
from . import living as L
from . import view as V
from .rules import Narrator

PLACE_NOUN = {
    "peak": "a peak", "lake": "a lake", "spring": "a spring", "fork": "a meeting of rivers",
    "mouth": "a river mouth", "falls": "a waterfall", "cave": "a cave mouth", "village": "a village", "town": "a town",
    "ruin": "ruins", "stone": "a standing stone",
}


def place_noun(view: View, eid: str) -> str:
    k = view.known
    noun = PLACE_NOUN[k.get(eid, "type")]
    if k.get(eid, "size") == "great" and k.get(eid, "type") in ("peak", "lake", "falls"):
        noun = noun.replace("a ", "a great ", 1)
    return noun


class Teller:
    def __init__(self, narrator: Narrator, rng: Callable[[str, int], random.Random]) -> None:
        self.narrator = narrator
        self.rng = rng
        self.n = 0

    def _say(self, view: View, concept: str, query: dict) -> str | None:
        self.n += 1
        return self.narrator.say(concept, query, self.rng(concept, self.n), view.hour)

    def tell(self, view: View, beats: list[Beat], learned: list[tuple[int, int, int]], new_places: list[str],
             sky: dict[str, object], here: bool, plants: list[str] = (), herds: list[str] = (),
             folk: str = "") -> list[str]:
        """Paragraphs: what happened, then the view of what was learnt."""
        k = view.known
        day = float(k.get("planet", "day") or 24.0)
        town = next((e for e in k.of_kind("place") if k.get(e, "type") in ("village", "town")
                     and (k.get(e, "x"), k.get(e, "y")) == view.here), "")
        out: list[str] = []
        trip: list[str] = []
        told_places: set[str] = set()
        for beat in beats:
            a = dict(beat.about)
            if beat.concept == "trip.sight":
                eid = a["place"]
                fx, fy = a["from"]
                px, py = view.known.get(eid, "x"), view.known.get(eid, "y")
                where = "close by" if math.hypot(px - fx, py - fy) < 1 else V.where([V.sector(fx, fy, px, py)])
                line = self._say(view, "trip.step", {"what": "sight", "noun": place_noun(view, eid), "where": where,
                                                     "time": a["time"]})
                told_places.add(eid)
            elif beat.concept == "tale":
                line = self._say(view, *L.tale(view, a["key"], day, town))
                if line and a.get("other"):
                    more = L.differs(view, a["key"], a["other"])
                    extra = self._say(view, *more) if more else None
                    if extra:
                        line += " " + extra
            else:
                line = self._say(view, beat.concept, a)
            if not line:
                continue
            (trip if beat.concept.startswith(("trip.", "road.")) else out).append(line)
        if trip:
            out.insert(0, "\n".join(trip))
        seen: list[str] = []
        if here:
            line = self._say(view, *V.here(view))
            if line:
                seen.append(line)
        for concept, query in V.around(view, learned):
            line = self._say(view, concept, query)
            if line:
                seen.append(line)
        for eid in new_places:
            if eid not in told_places:
                line = self._say(view, *V.place(view, eid))
                if line:
                    seen.append(line)
        for what in ("period", "weather", "season", "warmth", "moons"):
            if what in sky:
                value = sky[what]
                if value == "":
                    continue
                if what == "moons":
                    if not value:
                        continue
                    value = "up"
                line = self._say(view, "sky", {"what": what, "value": str(value), "key": what})
                if line:
                    seen.append(line)
        for pid in list(plants)[:2]:
            line = self._say(view, *L.plant(view, pid))
            if line:
                seen.append(line)
        for hid in list(herds)[:2]:
            line = self._say(view, *L.herd(view, hid))
            if line:
                seen.append(line)
        if folk:
            line = self._say(view, *L.folk(view, folk))
            if line:
                seen.append(line)
        if seen:
            out.append(" ".join(seen))
        elif not out or beats and beats[-1].concept in ("look", "wait"):
            line = self._say(view, "unchanged", {})
            if line:
                out.append(line)
        return out
