"""M26 the hour, the season, the way (Carlo, 2026-12-21, pieces 2, 3, 8, 31 of `docs/quest-proposal.md`).

**A way that waits for a moment** (`questgen.Fix.when` → `saga.Way.when`): only at dawn, at dusk, by night, when both
moons are up, when the far sun lights the night, in a season, or on the day something comes ("at:<hours from landing>");
several joined by commas must all hold. The moments come from the planet's own sky (`clock`, `alien.Planet`). Such a way
says when (`words`) and how long until (`until`); where you stand you can wait for it (`wait`: the hours go by, you eat
from your pack, you sleep when spent, the clock of your body runs).

**A way that ripens** (`Fix.ripen` days → `Way.ripen`): it is done now, but its step is done only days later (`plant`,
`state.twist["ripen"]`, `tick` in `WorldScene._saga_check`); left when the run ends, it comes as news (`leftover`).

New troubles: vigil (the old word at a standing stone, at the planet's own moment), bloom (a flower that opens one season,
by night, for a cure), pass (the high halls reached only in summer), pilgrimage (the stones of the songs in their order,
each kept by night); the eclipse comes on its day; swarm, migration, marsh and drought get slow ways that heal the land.
"""

from __future__ import annotations

import math

from . import clock, marks, rng

STORIES = {
    "vigil": ("lorekeeper", "Nobody has spoken the old word at {thing} for a generation; the {P} of {place} say the land has felt it.",
              "The old word is spoken at {thing}, at its hour. The {P} of {place} say the land breathes easier.",
              "The hour passes with no word spoken at {thing}. The {P} of {place} stop going there."),
    "bloom": ("healer", "The sick of {place} can be cured only by the {thing}, and they open only by night, once a year.",
              "The cure from the {thing} is brewed, and the sick of {place} get up.",
              "The {thing} close again before anyone takes them. The sick of {place} wait another year, those who can."),
    "pass": ("pathfinder", "The halls of {thing} lie beyond the high pass, and the pass is open only in summer.",
             "You reach the halls of {thing} while the pass is open, and what you find there is told in {place} for years.",
             "The pass closes with the halls of {thing} unreached."),
    "pilgrimage": ("lorekeeper", "The songs of the {P} name the stones a pilgrim must keep by night, one after the other; nobody from {place} has walked it in a lifetime.",
                   "You keep every stone of the songs in its order, and sing the last verse in {place}. The {P} walk it again the next year.",
                   "The way of the songs is broken. {place} forgets another verse."),
}
NODE_KIND = {"vigil": "lore", "bloom": "food", "pass": "wild", "pilgrimage": "lore", "stop": "lore"}
ESCALATE = {"bloom": ("fever", "The sick of {town} were not cured, and the fever spread.")}
GROWS = {
    "vigil": ["The {P} of {place} speak of bad dreams.", "A stone near {place} cracked in the night."],
    "bloom": ["Another of the sick of {place} has died.", "The sick of {place} no longer leave their beds."],
    "pass": ["Snow was seen on the high pass.", "The herders are coming down from the pass early."],
    "pilgrimage": ["The last who knew the songs of {place} is failing.", "A verse of the songs was forgotten in {place}."],
}
FAMILY = {"vigil": "old", "bloom": "sick", "pass": "old", "pilgrimage": "old"}

WORDS = {"dawn": "at dawn", "dusk": "at dusk", "night": "by night", "day": "by day", "moons": "when both moons are up",
         "moon": "when the moon is up at night", "farsun": "when the far sun lights the night"}


def _planet():
    return clock._planet


def moment_for(seed: int, salt: str) -> str:
    """The planet's own hour for a rite: two moons, the far sun at night, a moon at night, else dawn."""
    p = _planet_of(seed)
    if p is not None and len(p.moons) >= 2:
        return "moons"
    if p is not None and any(s.kind == "wide" for s in p.stars):
        return "farsun"
    if p is not None and p.moons:
        return "moon"
    return "dawn" if rng.stream(seed, "moment", salt).random() < 0.5 else "dusk"


def _planet_of(seed: int):
    return _planet()


def soon(f, season: str, days: int = 40) -> bool:
    """Does that season come (or last) within the first days of this landing? (A body has 60.)"""
    p = getattr(f.world, "planet", None)
    seed = getattr(f, "event_seed", None)
    if p is None or seed is None:
        return False
    off = clock.year_offset(seed)
    return any(p.season(t, off) == season for t in range(0, days * p.day_hours, max(1, p.day_hours // 2)))


def now(scene, when: str, turn: int | None = None) -> bool:
    """Does it hold at this hour?"""
    st = scene.state
    t = st.turn if turn is None else turn
    for part in when.split(","):
        part = part.strip()
        if not part:
            continue
        if part.startswith("season:"):
            if clock.season(t, st.event_seed) != part.split(":", 1)[1]:
                return False
            continue
        if part.startswith("at:"):
            start = st.twist.get("start", 0) + int(part.split(":", 1)[1])
            if not start <= t < start + 8:
                return False
            continue
        p = _planet()
        period = clock.moment(t).period
        if part in ("dawn", "dusk", "night", "day"):
            if period != part:
                return False
        elif part == "moons":
            if p is None or len(p.moons_up(t)) < 2:
                return False
        elif part == "moon":
            if p is None or not p.moons_up(t) or period != "night":
                return False
        elif part == "farsun" and (p is None or period != "night" or not any(s.kind == "wide" for s in p.suns_up(t, clock._offset))):
            return False
    return True


def until(scene, when: str, limit: int = 24 * 80) -> int | None:
    """Hours until it holds (0 if it holds now), or None if not within the limit."""
    t = scene.state.turn
    for h in range(limit):
        if now(scene, when, t + h):
            return h
    return None


def words(when: str, scene=None) -> str:
    out = []
    for part in when.split(","):
        part = part.strip()
        if part.startswith("season:"):
            out.append(f"in {part.split(':', 1)[1]}")
        elif part.startswith("at:"):
            out.append("on the day it comes")
        elif part:
            out.append(WORDS.get(part, part))
    return " and ".join(out)


UNTIL = {"dawn": "dawn", "dusk": "dusk", "night": "night falls", "day": "it is day", "moons": "both moons are up",
         "moon": "the moon is up at night", "farsun": "the far sun lights the night"}


def until_words(when: str) -> str:
    """For "Wait here until ...": "night falls and summer comes"."""
    out = []
    for part in when.split(","):
        part = part.strip()
        if part.startswith("season:"):
            out.append(f"{part.split(':', 1)[1]} comes")
        elif part.startswith("at:"):
            out.append("the day comes")
        elif part:
            out.append(UNTIL.get(part, part))
    return " and ".join(out)


def span(hours: int) -> str:
    if hours < 30:
        return f"{hours}h"
    return f"{round(hours / clock.day_length())} days"


def wait_text(scene, when: str) -> str:
    h = until(scene, when)
    if h is None:
        return f"only {words(when)}, and that will not come again while you live"
    return f"only {words(when)}: in about {span(h)}"


def wait(scene, hours: int) -> list[str]:
    """The hours go by where you stand: you eat from your pack, you sleep when spent (scene._waited: already drained)."""
    from . import pack, survival

    st = scene.state
    slept = 0
    out: list[str] = []
    for _h in range(hours):
        st.turn += 1
        if st.energy <= 1:
            slept += 1
            survival.drain(st, 1, sleeping=True)
            st.energy = min(survival.FULL, st.energy + 1)
        else:
            survival.drain(st, 1)
        out += pack.auto_eat(st)
        if st.food <= 0 and not any(i["id"] == "food" for i in st.inventory):
            out.append("Your food is gone: you cannot wait any longer.")
            break
    scene._waited = getattr(scene, "_waited", 0) + _h + 1
    head = f"You wait {span(_h + 1)}" + (f", {slept} hour{'' if slept == 1 else 's'} of it asleep" if slept else "") + "."
    return [head] + list(dict.fromkeys(out))


# --- ripening ------------------------------------------------------------------------------------------------------------

def plant(play, node, way, scene) -> list[str]:
    """A slow way done: its step is done only in days."""
    st = play.state
    days = way.ripen
    st.twist.setdefault("ripen", []).append({"node": node.id, "at": st.turn + days * clock.day_length(), "text": marks.plain(node.text)})
    return [f"It is done, but it needs time: in about {days} days you will know if it took."]


def pending(play, node) -> int | None:
    """Hours until a ripening step is done, or None."""
    for r in play.state.twist.get("ripen", []):
        if r["node"] == node.id:
            return max(0, r["at"] - play.state.turn)
    return None


def tick(play, scene) -> list[str]:
    """Ripe steps are done."""
    st = play.state
    out = []
    for r in list(st.twist.get("ripen", [])):
        if st.turn >= r["at"]:
            st.twist["ripen"].remove(r)
            node = play.saga.nodes.get(r["node"])
            if node is None or play.done(node):
                continue
            st.saga_cleared.append(node.id)
            out.append(f"Word comes: it took. {marks.cap(node.text)}: done.")
            out += play._opened(node, scene) if node.id != play.saga.goal else []
    return out


def status(play, scene=None) -> list[str]:
    """What is ripening, and the hours the open ways wait for."""
    out = []
    for r in play.state.twist.get("ripen", []):
        left = max(0, r["at"] - play.state.turn)
        out.append(f"Taking its time: {r['text'][0].lower() + r['text'][1:]} (about {span(left)} more).")
    if scene is not None:
        whens = []
        for n in play.open_next() if hasattr(play, "open_next") else []:
            for i, w in enumerate(n.ways):
                if w.when and w.when not in whens and not play.way_closed(n, i):
                    whens.append(w.when)
        for when in whens[:2]:
            out.append(f"Some of it can be done {wait_text(scene, when)}.")
    return out


def leftover(play) -> list[dict]:
    """What was left to ripen when the run ended: it comes, as news."""
    return [{"news": f"What you began before you left took in the end: {r['text'].lower()}.", "always": True}
            for r in play.state.twist.get("ripen", [])]


# --- the troubles ----------------------------------------------------------------------------------------------------------

def _q():
    from . import questgen

    return questgen


def town(f, t, add, lair) -> None:
    """The troubles of one town that wait for an hour or a season (questgen.problems, after works.town)."""
    q = _q()
    Fix, Act, Need, Problem, have = q.Fix, q.Act, q.Need, q.Problem, q.have
    w = f.world
    p = f.people_of(t)
    P = f.name(p)
    stone = min((s for s in f.stones if 3 <= math.dist(s.pos, t.pos) <= 14), key=lambda s: (math.dist(s.pos, t.pos), s.pos), default=None)
    if stone is not None:  # the old word at a standing stone, at the planet's own hour
        when = moment_for(w.seed, str(t.name))
        add(Problem(("vigil", t.name), f"Speak the old word at {stone.name} {WORDS[when]}", f"Nobody has kept the hour at {stone.name}.", 0.8, [
            Fix(f"Speak the old word at {stone.name} {WORDS[when]}", "Memory", Act("read", str(stone.name), stone.pos),
                [Need(f"The word is in the {P} tongue.", ("know", f"tongue:{p}"))], when=when),
            Fix(f"Sing the {P} hour-song at {stone.name}", "Tongues", Act("talk", "the stone", stone.pos),
                [Need(f"The {P} must trust you with it.", ("trust", p))], when=when),
        ]), "vigil", p, place=t.name, P=P, thing=str(stone.name))
    eco = getattr(f, "eco", None)
    if eco is not None:  # a flower that opens one season, by night
        for pl in f.plants_near(t.pos, 6):
            y = eco.years.get(pl.id)
            if y is not None and y.blooms and soon(f, y.blooms):
                spot = next((x for x in sorted(f.where.get(pl.id, []), key=lambda x: (math.dist(x, t.pos), x)) if x in f.reach and 2 <= math.dist(x, t.pos) <= 8), None)
                if spot is None:
                    continue
                name = marks.plain(str(f.material(f"m:{pl.id}").name)) if f.material(f"m:{pl.id}") else "flowers"
                when = f"night,season:{y.blooms}"
                add(Problem(("bloom", t.name), f"Take the {name} in bloom for the sick of {t.name}", f"The sick of {t.name} wait for the {name} to open.", 0.8, [
                    Fix(f"Cut the {name} while they are open {WORDS['night']}", "Perception", Act("gather", name, spot),
                        [Need("A blade that cuts clean.", have(("sharp", 4)))], when=when),
                    Fix(f"Catch the dew of the {name} while they flower", "Calm", Act("gather", "the dew", spot),
                        [Need("Something to hold it.", have(("waterproof", 5)))], when=when),
                ]), "bloom", p, place=t.name, P=P, thing=name)
                break
    high = next((rn for rn in sorted(f.ancient, key=lambda x: (math.dist(x.pos, t.pos), x.pos))
                 if w.biome_at(*rn.pos) in ("mountain", "hills", "peak", "glacier") and math.dist(rn.pos, t.pos) <= 20), None)
    if high is not None and soon(f, "summer", 30):  # the high halls, only while the pass is open
        add(Problem(("pass", str(high.name)), f"Reach the high halls of {high.name} while the pass is open",
                    f"The pass to {high.name} is open only in summer.", 0.7, [
            Fix(f"Climb the pass to {high.name}", "Endurance", Act("reach", str(high.name), high.pos),
                [Need("A rope for the steep places.", have(("fibrous", 5), ("elastic", 3)))], when="season:summer"),
            Fix(f"Find the herders' way over the pass to {high.name}", "Instinct", Act("reach", str(high.name), high.pos),
                [Need(f"The {P} herders must trust you.", ("trust", p))], when="season:summer"),
        ]), "pass", p, place=t.name, P=P, thing=str(high.name))
    sites = sorted((x for x in f.stones + f.ancient if 4 <= math.dist(x.pos, t.pos) <= 22), key=lambda x: (math.dist(x.pos, t.pos), x.pos))
    if len(sites) >= 3 and t.kind == "town":  # the stones of the songs, in their order
        r = rng.stream(w.seed, "pilgrimage", str(t.name))
        way = sites[:5]
        r.shuffle(way)
        way = way[:3]
        stops = []
        for k, s in enumerate(way):
            needs = [Need(f"The songs keep {way[k - 1].name} first.", ("stop", k - 1))] if k else []
            stops.append({"text": f"Keep the night at {s.name}, {['first', 'second', 'third'][k]} of the songs",
                          "about": f"The songs of the {P} name {s.name} {['first', 'second', 'third'][k]}.",
                          "fixes": [Fix(f"Keep the night at {s.name}", "Calm", Act("tend", str(s.name), s.pos), needs, when="night"),
                                    Fix(f"Sing the verse of {s.name} there", "Tongues", Act("talk", str(s.name), s.pos),
                                        needs + [Need(f"The verse is in the {P} tongue.", ("know", f"tongue:{p}"))])]})
        order = ", then ".join(str(s.name) for s in way)
        add(Problem(("pilgrimage", t.name), f"Walk the way of the songs from {t.name}", f"The songs name {order}.", 0.7, [
            Fix(f"Sing the last verse in {t.name}", "Tongues", Act("talk", "the town", t.pos), [Need(f"The songs end at {way[-1].name}.", ("stop", len(way) - 1))]),
            Fix(f"Tell {t.name} the way of the songs, stone by stone", "Memory", Act("talk", "the keepers", t.pos), [Need(f"The songs end at {way[-1].name}.", ("stop", len(way) - 1))]),
        ], twist={"stops": stops}), "pilgrimage", p, place=t.name, P=P)


SLOW = {  # problem kind -> a slow way that heals the land (text, stat, verb, need, days)
    "swarm": ("Plant a bitter hedge the {thing} will not cross, and let it grow", "Craft", "plant", (("bitter", 5),), 4),
    "migration": ("Clear the herds' old way and let them find it again", "Instinct", "lead", (), 4),
    "marsh": ("Plant thirsty trees along the edge of the marsh, and let them drink", "Craft", "plant", (("absorbent", 5),), 5),
    "drought": ("Turn a hill stream toward the cisterns, and let them fill", "Endurance", "dig", (("hard", 5),), 3),
}


def shape(f, pr) -> None:
    """Old troubles that wait for a day or heal slowly (questgen.problems, for every problem)."""
    q = _q()
    kind = pr.key[0]
    goal = next((fx.act.pos for fx in pr.fixes if fx.act.pos), None)
    if kind == "eclipse" and goal is not None and not (pr.twist or {}).get("days"):  # it comes on its day
        day = 4 + rng.stream(f.world.seed, "eclipse", marks.plain(str(pr.place))).randrange(5)
        for fx in pr.fixes:
            fx.when = f"at:{day * 24}"  # in hours from landing, as the deadline counts them (twists.deadline)
        pr.twist = {**(pr.twist or {}), "days": day + 1, "until": "before the eclipse is over"}
    elif kind in SLOW and goal is not None:
        text, stat, verb, need, days = SLOW[kind]
        name = text.format(thing=marks.plain(str(pr.key[1])) if kind == "swarm" else "")
        needs = [q.Need("You need what it is made of.", q.have(*need))] if need else []
        if kind == "swarm":
            thing = next((fx.act.target for fx in pr.fixes if fx.act.verb == "trap"), "them")
            name = text.format(thing=marks.plain(str(thing)).removeprefix("the "))
        pr.fixes.append(q.Fix(name, stat, q.Act(verb, "the land", goal), needs, ripen=days))
