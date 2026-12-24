"""Going somewhere: to a place you know of, or a little way in one direction.

A trip goes hour by hour: each tile is crossed at its true cost, you look about as you
go, and the way is planned again on what you have come to know. What you meet on the way
comes back as Beats.
"""

from __future__ import annotations

import math

from ..core.actions import Beat, Choice, View, action
from ..core.events import Event
from ..core.known import BROAD
from ..data.words import NOUN, SHORT
from ..gen import biomes as B
from ..gen.biomes import LAKE_WATER, SEA_WATER
from .folk import TOWNS, arrive, town_here
from .hours import guess, span
from .route import FORD, plan, step_hours, ways
from .steps import quest_places

ARROWS = ("↑", "↗", "→", "↘", "↓", "↙", "←", "↖")
DIRS = ((0, -1), (1, -1), (1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1))
PLACE_LABEL = {
    "peak": "the peak", "lake": "the lake", "spring": "the spring", "fork": "where the rivers meet",
    "mouth": "the river mouth", "falls": "the falls", "cave": "the cave", "ruin": "the ruins", "stone": "the standing stone",
}
MAX_PLACES = 5
MAX_STEPS = 60


def _arrow(x: int, y: int, tx: int, ty: int) -> str:
    angle = math.degrees(math.atan2(-(ty - y), tx - x))
    return ARROWS[round(((90 - angle) % 360) / 45) % 8]


def place_name(view: View, eid: str) -> str:
    k = view.known
    if k.get(eid, "type") in TOWNS:
        return str(k.get(eid, "name") or f"the {k.get(eid, 'type')}")
    if k.get(eid, "kind") == "spot":
        of = k.get(eid, "of")
        if k.get(eid, "type") == "herd":
            return f"where the {k.get(k.get(of, 'species'), 'name')} bed down"
        return f"where the {k.get(of, 'name')} grows"
    if k.get(eid, "type") == "ruin" and k.get(eid, "name"):
        return f"the ruins of {k.get(eid, 'name')}"
    name = PLACE_LABEL[k.get(eid, "type")]
    if k.get(eid, "size") == "great" and k.get(eid, "type") in ("peak", "lake", "falls"):
        name = name.replace("the ", "the great ")
    return name


def _exact(view: View, path: list[tuple[int, int]]) -> bool:
    return all(view.known.map.walked[y, x] for x, y in path)


def _direction_label(view: View, x: int, y: int, tx: int, ty: int) -> str:
    km = view.known.map
    if km.detail[ty, tx] < BROAD:
        sx, sy = x + (tx > x) - (tx < x), y + (ty > y) - (ty < y)
        if km.detail[sy, sx] < BROAD or (sx, sy) == (x, y) or km.water[sy, sx] in (SEA_WATER, LAKE_WATER):
            return "Walk on that way"
        tx, ty = sx, sy
    here_b, there_b = B.BIOMES[int(km.biome[y, x])], B.BIOMES[int(km.biome[ty, tx])]
    rise = float(km.height[ty, tx] - km.height[y, x])
    noun = SHORT[there_b.name]
    if km.river[ty, tx] and not km.river[y, x]:
        return "Go down to the " + ("stream" if km.river[ty, tx] == 1 else "river")
    if there_b.code == B.SHORE and here_b.code != B.SHORE:
        return "Walk down to the shore"
    if there_b.wooded and not here_b.wooded:
        return f"Enter the {noun}"
    if rise > 250:
        return "Climb toward the higher ground"
    if rise < -250:
        return "Go down the slope"
    if there_b.code == B.MARSH and here_b.code != B.MARSH:
        return "Wade into the marsh"
    if there_b.code != here_b.code:
        return f"Cross onto the {noun}"
    return f"Walk on through the {noun}" if there_b.wooded else f"Walk on across the {noun}"


SECTOR_NAMES = ("north", "northeast", "east", "southeast", "south", "southwest", "west", "northwest")


def _dest(view: View, x: int, y: int, goal: tuple[int, int], i: int) -> str:
    km = view.known.map
    gx, gy = goal
    if km.detail[gy, gx] >= BROAD:
        return f"the {SHORT[B.BIOMES[int(km.biome[gy, gx])].name]} to the {SECTOR_NAMES[i]}"
    return f"the land to the {SECTOR_NAMES[i]}"


@action
class Walk:
    name = "walk"

    def offer(self, view: View) -> list[Choice]:
        k = view.known
        x, y = view.here
        out: list[Choice] = []
        places = []
        for eid in k.of_kind("place") + k.of_kind("spot"):
            px, py = k.get(eid, "x"), k.get(eid, "y")
            if px is None or (px, py) == (x, y):
                continue
            places.append((math.hypot(px - x, py - y), eid, px, py))
        wanted = quest_places(view)
        places.sort()
        chosen = places[:MAX_PLACES] + [p for p in places[MAX_PLACES:] if p[1] in wanted]
        km = k.map
        targets = {}
        for i, (dx, dy) in enumerate(DIRS):
            for reach in (2, 1):
                tx, ty = x + dx * reach, y + dy * reach
                if 0 <= tx < km.w and 0 <= ty < km.h and km.water[ty, tx] not in (SEA_WATER, LAKE_WATER):
                    targets[i] = (tx, ty)
                    break
        found_all = ways(k, (x, y), {(px, py) for _d, _e, px, py in chosen} | set(targets.values()))
        for _d, eid, px, py in chosen:
            found = found_all.get((px, py))
            if found is None:
                continue
            path, hours = found
            out.append(Choice(("walk", "to", eid), f"Walk to {place_name(view, eid)} ({guess(hours, _exact(view, path))})",
                              "move", hours, rank=hours, glyph=_arrow(x, y, px, py)))
        for i, target in targets.items():
            found = found_all.get(target)
            if found is None:
                continue
            path, hours = found
            label = _direction_label(view, x, y, *target)
            out.append(Choice(("walk", "go", i), f"{label} ({guess(hours, _exact(view, path))})", "move", hours,
                              rank=100 + i, glyph=ARROWS[i]))
        return out

    def perform(self, game, choice: Choice) -> list[Beat]:
        world, known = game.world, game.known
        x, y = world.you()
        if choice.key[1] == "to":
            eid = choice.key[2]
            goal = (known.get(eid, "x"), known.get(eid, "y"))
            dest = place_name(game.view(), eid)
        else:
            dx, dy = DIRS[choice.key[2]]
            goal = None
            for reach in (2, 1):
                tx, ty = x + dx * reach, y + dy * reach
                if 0 <= tx < world.land.w and 0 <= ty < world.land.h and known.map.water[ty, tx] not in (SEA_WATER, LAKE_WATER):
                    goal = (tx, ty)
                    break
            dest = _dest(game.view(), x, y, goal, choice.key[2]) if goal else "that way"
        kind = choice.key[1]
        beats = [Beat("trip.start", {"dest": dest, "kind": kind})]
        if goal is None:
            return beats + [Beat("trip.end", {"dest": dest, "hours": span(0), "arrived": "no", "kind": kind})]
        return beats + self._trip(game, goal, dest, kind, choice.key[2] if kind == "to" else "")

    def _trip(self, game, goal: tuple[int, int], dest: str, kind: str, goal_place: str) -> list[Beat]:
        world, known = game.world, game.known
        land = world.land
        beats: list[Beat] = []
        spent = 0.0
        last_biome = int(land.biome[world.you()[1], world.you()[0]])
        dark_at_start = known.get("sky", "period") == "night"
        start_town = town_here(game.view())
        for _ in range(MAX_STEPS):
            x, y = world.you()
            if (x, y) == goal:
                break
            found = plan(known, (x, y), goal)
            if not found or not found[0]:
                break
            nx, ny = found[0][0]
            b, r = int(land.biome[ny, nx]), int(land.river[ny, nx])
            rise = float(land.height[ny, nx] - land.height[y, x])
            hours = step_hours(b, r, rise, nx != x and ny != y, bool(land.road[ny, nx] and land.road[y, x]))
            if hours is None:
                known.map.see(nx, ny, 3, world.hour, height=float(land.height[ny, nx]), biome=b,
                              water=int(land.water[ny, nx]), river=r, road=int(land.road[ny, nx]))
                continue
            game.apply(Event("moved", world.hour, "you", data={"x": nx, "y": ny}))
            game.apply(Event("passed", world.hour, "you", data={"hours": hours}))
            spent += hours
            was_walked = bool(known.map.walked[ny, nx])
            known.map.walked[ny, nx] = True
            sight = game.look()
            when = span(spent)
            if r and r in FORD and r >= 2:
                beats.append(Beat("trip.step", {"what": "swim" if r == 3 else "cross", "size": "river", "time": when}))
            elif r == 1:
                beats.append(Beat("trip.step", {"what": "cross", "size": "stream", "time": when}))
            if b != last_biome and B.BIOMES[b].name != B.BIOMES[last_biome].name:
                name = B.BIOMES[b].name
                beats.append(Beat("trip.step", {"what": "enter", "noun": known.get("lexicon", name) or NOUN[name],
                                                "time": when}))
            if rise > 350:
                beats.append(Beat("trip.step", {"what": "climb", "time": when}))
            last_biome = b
            for eid in sight.new_places:
                beats.append(Beat("trip.sight", {"place": eid, "time": when, "from": (nx, ny)}))
            game.last_sight = sight
            moment, stop = game.director.step(game, hours, was_walked)
            for m in moment:
                m.about["time"] = when
            beats += moment
            if stop and world.you() != goal:
                break
            if not dark_at_start and known.get("sky", "period") == "night" and world.you() != goal:
                beats.append(Beat("trip.step", {"what": "dark", "time": when}))
                break
        arrived = world.you() == goal
        if not (beats and beats[-1].about.get("what") == "dark"):
            beats.append(Beat("trip.end", {"dest": dest, "hours": span(spent), "arrived": "yes" if arrived else "no",
                                           "kind": kind}))
        town = town_here(game.view())
        if town and town != start_town:
            beats += arrive(game, town)
            known.learn(town, "visited", True, known.when(town, "name"))
        elif arrived and kind == "to":
            beats.append(Beat("at", {"key": goal_place, "type": known.get(goal_place, "type"),
                                     "size": known.get(goal_place, "size", "middling"),
                                     "fate": str(known.get(goal_place, "fate") or ""),
                                     "look": str(known.get(goal_place, "look") or "")}))
        return beats


@action
class Look:
    name = "look"

    def offer(self, view: View) -> list[Choice]:
        return [Choice(("look",), "Look around carefully (1h)", "look", 1.0, glyph="⟲")]

    def perform(self, game, choice: Choice) -> list[Beat]:
        game.apply(Event("passed", game.world.hour, "you", data={"hours": 1.0}))
        sight = game.look(careful=True)
        game.last_sight = sight
        found = "yes" if sight.learned or sight.new_places else "no"
        return [Beat("look", {"found": found})]


@action
class Wait:
    name = "wait"

    def offer(self, view: View) -> list[Choice]:
        out = [Choice(("wait", "hour"), "Wait an hour (1h)", "rest", 1.0, glyph="◷")]
        if view.known.get("sky", "period") in ("night", "dusk"):
            out.append(Choice(("wait", "sleep"), "Sleep until it is light", "rest", None, glyph="☾"))
        return out

    def perform(self, game, choice: Choice) -> list[Beat]:
        world = game.world
        if choice.key[1] == "sleep":
            hours = 0.0
            while hours < world.planet.day_hours and (world.sky().period in ("night", "dusk") or hours == 0):
                game.apply(Event("passed", world.hour, "you", data={"hours": 1.0}))
                hours += 1
            period = "night"
        else:
            hours = 1.0
            game.apply(Event("passed", world.hour, "you", data={"hours": hours}))
            period = world.sky().period
        game.last_sight = game.look()
        return [Beat("wait", {"hours": span(hours), "period": period})]

