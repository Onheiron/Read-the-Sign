"""Playing the questgen graph in a run (feature flag "questgen").

The graph is generated at landing from the seeds, so the save keeps only what happened:
the WHATs solved and the HOWs closed for good. A HOW can be tried when every need
under it is solved and you stand where it happens (or anywhere, if it has no place).
Trying it takes two hours and a check on one stat: success solves its WHAT, failure
closes that HOW. The run is won when the goal is solved and lost when the goal has
no way left.
"""

from __future__ import annotations

import math
import random

from . import questgen
from .fauna import Species
from .state import RunState
from .world import World

HOURS = 2
NEAR = 1.5


class Play:
    def __init__(self, world: World, species: list[Species], state: RunState) -> None:
        self.world = world
        self.state = state
        self.q = questgen.generate(world, species, state.event_seed)

    # --- what the save says ---------------------------------------------------
    @property
    def solved(self) -> set[int]:
        return set(self.state.qg_solved)

    @property
    def closed(self) -> set[int]:
        return set(self.state.qg_closed)

    def what_lost(self, wid: int, path: frozenset = frozenset()) -> bool:
        if wid in self.solved:
            return False
        if wid in path:
            return True
        return all(self.how_dead(h, path | {wid}) for h in self.q.whats[wid].hows)

    def how_dead(self, hid: int, path: frozenset = frozenset()) -> bool:
        if hid in self.closed:
            return True
        return any(not b.circular and self.what_lost(b.what, path) for b in self.q.hows[hid].buts)

    def how_ready(self, hid: int) -> bool:
        h = self.q.hows[hid]
        return hid not in self.closed and all(b.circular or b.what in self.solved for b in h.buts)

    def won(self) -> bool:
        return self.q.root in self.solved

    def lost(self) -> bool:
        return not self.won() and self.what_lost(self.q.root)

    def open_whats(self) -> list[int]:
        """The unsolved WHATs that still matter: the goal, and the needs of its live HOWs, all the way down."""
        out: list[int] = []
        seen: set[int] = set()
        todo = [self.q.root]
        while todo:
            wid = todo.pop(0)
            if wid in seen or wid in self.solved:
                continue
            seen.add(wid)
            out.append(wid)
            for hid in self.q.whats[wid].hows:
                if self.how_dead(hid):
                    continue
                todo.extend(b.what for b in self.q.hows[hid].buts if not b.circular and b.what is not None)
        return out

    def ready(self) -> list[int]:
        """HOWs you can try now; one per action, even if it serves several WHATs."""
        out, seen = [], set()
        for wid in self.open_whats():
            for hid in self.q.whats[wid].hows:
                h = self.q.hows[hid]
                if self.how_ready(hid) and (h.text, h.act.pos) not in seen:
                    seen.add((h.text, h.act.pos))
                    out.append(hid)
        return out

    @staticmethod
    def odds(stat: int, dc: int) -> str:
        c = questgen.chance(stat, dc)
        return "sure" if c >= 0.9 else "good odds" if c >= 0.7 else "even odds" if c >= 0.45 else "poor odds"

    def here(self, pos: tuple[int, int]) -> list[int]:
        return [hid for hid in self.ready() if self.q.hows[hid].act.pos is None or math.dist(self.q.hows[hid].act.pos, pos) <= NEAR]

    def what_of(self, hid: int) -> int:
        return next(w.id for w in self.q.whats.values() if hid in w.hows)

    # --- text --------------------------------------------------------------------
    def intro(self) -> list[str]:
        root = self.q.whats[self.q.root]
        return [root.why, f"New goal: {root.text}."]

    def goals(self, pos: tuple[int, int]) -> list[str]:
        out = []
        for hid in self.ready():
            h = self.q.hows[hid]
            where = ""
            if h.act.pos is not None and math.dist(h.act.pos, pos) > NEAR:
                d = World.direction_to(pos, h.act.pos)
                where = f", {round(math.dist(h.act.pos, pos))} leagues {d}"
            out.append(f"{h.text} [{h.stat}{where}]  -> {self.q.whats[self.what_of(hid)].text}")
        return out

    # --- the pack: materials you carry ------------------------------------------------
    @staticmethod
    def covers(inventory: list[dict], reqs) -> list[dict] | None:
        """The materials in the pack that meet a "have" WHAT: one that has it all, or one for each property."""
        mats = [i for i in inventory if i["id"] == "material"]
        for m in mats:
            if all(m["props"].get(p, 0) >= n for p, n in reqs):
                return [m]
        if len(reqs) == 2:
            a = [m for m in mats if m["props"].get(reqs[0][0], 0) >= reqs[0][1]]
            b = [m for m in mats if m["props"].get(reqs[1][0], 0) >= reqs[1][1] and m not in a[:1]]
            if a and b:
                return [a[0], b[0]]
        return None

    def check_pack(self) -> list[str]:
        """Every open "have" WHAT that something in your pack already answers is solved."""
        lines = []
        for wid in self.open_whats():
            w = self.q.whats[wid]
            if w.key[0] != "have":
                continue
            used = self.covers(self.state.inventory, w.key[1:])
            if used:
                self.state.qg_solved.append(wid)
                lines.append(f"The {' and the '.join(m['name'] for m in used)} in your pack will do: {w.text[0].lower()}{w.text[1:]}, done.")
        return lines

    def material_item(self, h) -> dict | None:
        m = self.q.materials.get(h.act.ref)
        if m is None:
            return None
        return {"id": "material", "mat": m.id, "name": m.name, "props": dict(m.props), "rarity": "uncommon", "uses": 1}

    # --- trying a HOW ------------------------------------------------------------------
    def attempt(self, hid: int, stats: dict[str, int], r: random.Random) -> list[str]:
        h = self.q.hows[hid]
        lines: list[str] = []
        for b in h.buts:
            if b.circular:
                if r.random() < questgen.chance(stats[b.stat], b.dc):
                    lines.append(f"{b.text.split(' But ')[0]} You find a way round it.")
                else:
                    self.state.qg_closed.append(hid)
                    lines.append(f"{b.text.split(' But ')[0]} You go round in circles, and this way is closed to you.")
                    return lines
        if r.random() < questgen.chance(stats[h.stat], h.dc):
            same = [o.id for o in self.q.hows.values() if o.text == h.text and o.act.pos == h.act.pos and self.how_ready(o.id)]
            done = [w for w in dict.fromkeys(self.what_of(o) for o in same) if w not in self.solved]
            self.state.qg_solved.extend(done)
            lines.append(f"{h.text}: it works. ({'; '.join(self.q.whats[w].text for w in done)}: done.)")
        else:
            same = [o.id for o in self.q.hows.values() if o.text == h.text and o.act.pos == h.act.pos and o.id not in self.closed]
            self.state.qg_closed.extend(same)
            lines.append(f"{h.text}: it fails, and there is no trying that again.")
            wid = self.what_of(hid)
            if self.what_lost(wid) and wid != self.q.root:
                lines.append(f"There is no way left to {self.q.whats[wid].text[0].lower()}{self.q.whats[wid].text[1:]}.")
        return lines
