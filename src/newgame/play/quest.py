"""Taking on a trouble, and the deeds that mend it.

Every choice here is offered from Known: the folk you see, the quests you were told of and
the steps of them you know, what you carry, what you saw growing or grazing. What happens is
decided by the world: whether the one you ask truly knows, whether a herd is where you saw it,
whether the plant grows underfoot. Steps are done in the world's own terms (story.progress);
``update`` tells you what you can see of that after every choice.
"""

from __future__ import annotations

import math

from ..core.actions import Beat, Choice, View, action
from ..core.known import Source
from ..core.rolls import roll
from ..data import quests as D
from ..sim.engine import MEAT
from ..story import lore, tellings
from ..story.progress import alive_steps, mended, ready, step_done, why_lost
from ..story.quest import build, reach_from
from ..story.troubles import find
from ..story.truth import relic_place as relic_place_of
from ..story.validate import problems
from .deeds import do, got, sync_pack
from .folk import tell_want, town_here, who
from .told import telling_beats

NEAR_HOURS = 3.0         # a herd seen this recently, this near, can be gone after
TOPIC = {
    "cure": "what would ease the fever",
    "plenty": "where there is food to spare",
    "ground": "where the beasts bed down",
    "look": "what they saw the night of the theft",
    "house": "where the stolen food was carried",
    "named": "what came into their house that night",
    "side": "for their side of the quarrel",
    "whereabouts": "where the {relic} is now",
    "telling": "how it went at {place}, in their people's telling",
}


HOPELESS_HOURS = 24 * 6     # someone who told you nothing can be done is not asked again this soon


# ------------------------------------------------------------------------------------------ helpers
def known_quests(view: View, status: str = "open") -> list[str]:
    k = view.known
    return [q for q in k.of_kind("quest") if k.get(q, "status") == status]


def known_steps(view: View, qid: str) -> list[str]:
    k = view.known
    return [s for s in k.get(qid, "steps", ()) if not k.get(s, "done") and not k.get(s, "closed")]


def name_of(view: View, eid: str) -> str:
    k = view.known
    if str(eid).startswith("person:"):
        return str(k.get(eid, "name")) if k.get(eid, "name") else who(view, eid)
    if str(eid).startswith("herd:"):
        eid = k.get(eid, "species") or eid
    return str(k.get(eid, "name") or "someone")


def faces(view: View) -> list[str]:
    tid = town_here(view)
    return [p for p in view.known.get(tid, "faces", ()) if view.known.get(p, "age") != "child"] if tid else []


def near_herds(view: View, diets: tuple[str, ...]) -> list[str]:
    k = view.known
    x, y = view.here
    out = []
    for h in k.of_kind("herd"):
        if view.hour - (k.get(h, "seen") or -99) > NEAR_HOURS:
            continue
        if math.hypot(k.get(h, "x") - x, k.get(h, "y") - y) > 1.5:
            continue
        if k.get(k.get(h, "species"), "diet") in diets or (not k.get(k.get(h, "species"), "diet") and "any" in diets):
            out.append(h)
    return out


def carried(view: View, of: str) -> int:
    k = view.known
    return sum(int(k.get(i, "count") or 0) for i in k.of_kind("item")
               if k.get(i, "holder") == "you" and (k.get(i, "of") == of or (of == "food" and k.get(i, "food"))))


SAYS = {    # what you are told of a step when you learn of it; the rest only once you know it yourself
    "meet": ("person",), "ask": ("person", "fact"), "persuade": ("person", "what", "to", "a", "b", "meals"),
    "give": ("to", "favour", "amount"), "gather": ("amount",), "hunt": ("herd",), "face": ("herd", "to"),
    "lure": ("herd", "to"), "show": ("herd", "to"), "accuse": ("to",), "await": ("what", "to"),
    "search": ("relic",), "take": ("relic", "from"), "carve": ("deed", "at"),
}


def visible(world, known, s) -> dict:
    """The roles of a step as you can know them: what you were told, and what you have found out."""
    out = {}
    for role, value in s.roles.items():
        if role in SAYS.get(s.verb, ()) or _known_as(world, known, s, role, value):
            out[role] = value
    return out


def _known_as(world, known, s, role: str, value) -> bool:
    if not isinstance(value, str) or ":" not in value:
        return False
    if s.verb == "ask" and role == "about":
        return False
    if role in ("relic", "deed"):
        return True
    if s.verb == "search" and role == "ruin":
        return bool(known.get(s.roles["relic"], "where"))
    if s.verb == "accuse" or (s.verb == "give" and world.store.get(value, "heals") == "fever"):
        return bool(known.get(value, "heals")) if role == "item" else False
    if s.verb == "gather" and role in ("plant", "spot"):
        plant = s.roles["plant"]
        return bool(known.get(plant, "heals") or known.get(plant, "food") or known.knows(f"spot:{plant}", "x")
                    or any(known.get(p, "want") == plant for p in known.of_kind("person")))
    if s.verb == "persuade" and role == "from" or s.verb == "await" and role in ("from", "person"):
        return bool(known.get(value, "plenty") or known.get(value, "met"))
    return bool(known.get(value, "name"))


def reveal(game, qid: str, sids: list[str], src: Source) -> list[str]:
    """Learn of steps of a quest: what they ask, where, and what comes before them."""
    world, known = game.world, game.known
    q = world.quests[qid]
    new = []
    for sid in sids:
        s = q.steps[sid]
        if known.get(sid, "verb"):
            continue
        new.append(sid)
        roles = visible(world, known, s)
        at = s.at if s.at in roles.values() or s.at == q.town or known.get(s.at, "name") else ""
        for attr, value in (("kind", "step"), ("quest", qid), ("verb", s.verb), ("roles", roles), ("at", at),
                            ("needs", shown_needs(known, q, s)), ("way", s.way), ("stat", s.stat), ("dc", s.dc), ("hours", s.hours)):
            known.learn(sid, attr, value, src)
        for eid in roles.values():
            if isinstance(eid, str) and eid.split(":")[0] in ("person", "place", "species", "herd"):
                _learn_name(world, known, eid, src)
        if s.verb == "gather" and "plant" in roles:
            _spot_known(world, known, s, src)
    known.learn(qid, "steps", tuple(dict.fromkeys((*known.get(qid, "steps", ()), *new))), src)
    return new


def shown_needs(known, q, s) -> tuple:
    """What a step waits on as far as you can tell: a favour nobody has asked of you yet is not there."""
    hidden = {f for f in favours(q) if not known.get(f, "verb")}
    return tuple(tuple(n for n in alt if n not in hidden) for alt in s.needs)


def refresh(game, qid: str) -> None:
    """What you have found out since fills in the steps you knew of."""
    world, known = game.world, game.known
    q = world.quests[qid]
    seen = Source("seen", world.hour)
    for sid in known.get(qid, "steps", ()):
        s = q.steps[sid]
        needs = shown_needs(known, q, s)
        if needs != known.get(sid, "needs"):
            known.learn(sid, "needs", needs, seen)
        roles = visible(world, known, s)
        if roles != known.get(sid, "roles"):
            known.learn(sid, "roles", roles, seen)
            if not known.get(sid, "at") and (s.at in roles.values() or known.get(s.at, "name")):
                known.learn(sid, "at", s.at, seen)
            if s.verb == "gather" and "plant" in roles:
                _spot_known(world, known, s, seen)


def _spot_known(world, known, s, src: Source) -> None:
    plant = s.roles["plant"]
    if known.knows(f"spot:{plant}", "x"):
        return
    _learn_name(world, known, plant, src)
    known.learn(f"spot:{plant}", "kind", "spot", src)
    for attr, value in (("type", "plant"), ("of", plant), ("x", s.roles["spot"][0]), ("y", s.roles["spot"][1])):
        known.learn(f"spot:{plant}", attr, value, src)


ASK_WORDS = {
    "cure": "ask {p} what would ease the fever",
    "plenty": "ask {p} where there is food to spare",
    "ground": "ask {p} where {beast} bed down",
    "side": "hear {p}'s side of the quarrel",
    "look": "ask {p} what they saw the night of the theft",
    "house": "ask {p} where the stolen food was carried",
    "named": "ask {p} what came into their house that night",
    "whereabouts": "ask {p} where {relic} is now",
    "telling": "hear from {p} how it went at {place}",
}


def words(view: View, sid: str) -> str:
    """A step as you know it, in a few words: 'ask Ufiwu to hear Chaev and Faenouv'."""
    k = view.known
    r = k.get(sid, "roles") or {}
    verb = k.get(sid, "verb")

    def n(role: str, other: str) -> str:
        eid = r.get(role)
        if not eid:
            return other
        if str(eid).startswith("herd:"):
            return f"the {k.get(k.get(eid, 'species'), 'name')}"
        if str(eid).startswith("house:"):
            return f"the {k.get(eid, 'name')} house" if k.get(eid, "name") else "the robbed house"
        return name_of(view, eid)

    if verb == "meet":
        return f"find {n('person', 'someone')}"
    if verb == "ask":
        return ASK_WORDS[r["fact"]].format(p=n("person", "someone"), beast=n("about", "the beasts"),
                                           relic=relic_words(view, k.get(sid, "quest")), place=deed_place(view, k.get(sid, "quest")))
    if verb == "give":
        if r.get("favour"):
            what = "fresh meat" if r.get("item") == "meat" else f"some {n('item', 'of what they want')}"
            return f"bring {n('to', 'them')} {what}"
        if r.get("amount"):
            return f"give {n('to', 'the robbed house')} {r['amount']} meals of food for what they lost"
        if str(r.get("item", "")).startswith("relic:"):
            return f"bring {relic_words(view, k.get(sid, 'quest'))} home to {n('to', 'its keeper')}"
        return f"give {n('item', 'the cure')} to {n('to', 'the sick')}"
    if verb == "gather":
        return f"gather {n('plant', 'what is wanted')}"
    if verb == "hunt":
        return f"hunt {n('herd', 'game')}"
    if verb == "persuade":
        p = n("person", "someone")
        return {"send": f"ask {p} to send food to {n('to', 'the town')}",
                "come": f"ask {p} to come and tend the sick of {n('to', 'the town')}",
                "peace": f"ask {p} to make peace with {n('b', 'the other')}",
                "judge": f"ask {p} to hear {n('a', 'the one')} and {n('b', 'the other')} and judge between them",
                "return": f"ask {p} to give back {relic_words(view, k.get(sid, 'quest'))}",
                "amends": f"ask {p} to make amends for what was done at {deed_place(view, k.get(sid, 'quest'))}"}[r["what"]]
    if verb == "search":
        return f"search {n('ruin', 'a ruin')} for {relic_words(view, k.get(sid, 'quest'))}" if r.get("ruin") \
            else f"find out where {relic_words(view, k.get(sid, 'quest'))} lies"
    if verb == "take":
        return f"take {relic_words(view, k.get(sid, 'quest'))} back from {n('from', 'those who keep it')} unseen"
    if verb == "carve":
        return f"cut a stone of mourning at {n('at', 'the place')}, in both tongues"
    if verb == "await":
        return f"wait in {n('to', 'the town')} for the {'food' if r['what'] == 'food' else 'healer'} to come"
    if verb == "show":
        return f"tell the hunters of {n('to', 'the town')} where {n('herd', 'the game')} graze"
    if verb == "face":
        return f"face {n('herd', 'the beast')}"
    if verb == "lure":
        return f"lead {n('herd', 'the beast')} away with meat it eats"
    if verb == "accuse":
        return f"name the thief before the elder of {n('to', 'the town')}"
    return str(verb)


def relic_words(view: View, qid: str) -> str:
    k = view.known
    relic = k.get(qid, "relic")
    return str(k.get(relic, "gloss") or "the lost thing")


def deed_place(view: View, qid: str) -> str:
    k = view.known
    deed = k.get(qid, "deed")
    return str(k.get(k.get(deed, "at"), "name") or "the old town")


def speak(game, pid: str) -> None:
    """You speak with someone face to face: from now on you know them by name and trade."""
    world, known = game.world, game.known
    src = Source("seen", world.hour)
    _learn_name(world, known, pid, src)
    for attr in ("house", "trade"):
        if not known.get(pid, attr):
            known.learn(pid, attr, world.store.get(pid, attr), src)
    known.learn(pid, "met", True, src)


def _learn_name(world, known, eid: str, src: Source) -> None:
    st = world.store
    kind = eid.split(":")[0]
    if kind == "herd":
        sid = st.get(eid, "species")
        known.learn(eid, "species", sid, src)
        _learn_name(world, known, sid, src)
        return
    if not known.get(eid, "name") and st.get(eid, "name"):
        known.learn(eid, "name", st.get(eid, "name"), src)
    if kind == "person":
        for attr in ("town", "trade", "sex"):
            if not known.get(eid, attr):
                known.learn(eid, attr, st.get(eid, attr), src)
    if kind == "place" and not known.knows(eid, "x"):
        for attr in ("type", "x", "y", "size", "height"):
            known.learn(eid, attr, st.get(eid, attr), src)
    if kind == "species":
        for attr in lore.BEAST_LOOKS + ("diet",):
            known.learn(eid, attr, st.get(eid, attr), src)
    if kind == "plant":
        for attr in ("name", "noun", "form"):
            if not known.get(eid, attr):
                known.learn(eid, attr, st.get(eid, attr), src)


def _step_for(view: View, verb: str, **roles: object) -> str:
    """A known open step of this kind, with these roles."""
    k = view.known
    for qid in known_quests(view):
        for sid in known_steps(view, qid):
            r = k.get(sid, "roles") or {}
            if k.get(sid, "verb") == verb and all(r.get(a) == v for a, v in roles.items()):
                return sid
    return ""


def quest_places(view: View) -> set[str]:
    """Where the steps you know of are done: the towns, and the spots you were told of."""
    k = view.known
    out: set[str] = set()
    for qid in known_quests(view):
        out.add(k.get(qid, "town"))
        for sid in known_steps(view, qid):
            at = k.get(sid, "at") or ""
            r = k.get(sid, "roles") or {}
            if at.startswith("place:"):
                out.add(at)
            if r.get("person") and k.get(r["person"], "town"):
                out.add(k.get(r["person"], "town"))
            for key in ("plant", "herd"):
                if r.get(key):
                    out.add(f"spot:{r[key]}")
    return out


def known_ready(view: View, sid: str) -> bool:
    """As far as you know, everything it waits on is done."""
    k = view.known
    return any(all(k.get(n, "done") for n in alt) for alt in (k.get(sid, "needs") or ((),)))


def _refused(view: View, sid: str) -> bool:
    """Not again yet: refused today, or told to come back at a later hour."""
    k = view.known
    day = k.get(sid, "refused")
    return (day is not None and int(view.hour // 24) == day) or view.hour < (k.get(sid, "until") or -1.0)


# ------------------------------------------------------------------------------------------ taking it on
@action
class AskTrouble:
    name = "trouble"

    def offer(self, view: View) -> list[Choice]:
        out = []
        for i, pid in enumerate(faces(view)):
            asked = view.known.get(pid, "asked")
            if asked is not None and view.hour - asked < 24:
                continue
            hopeless = view.known.get(pid, "hopeless")
            if hopeless is not None and view.hour - hopeless < HOPELESS_HOURS:
                continue
            out.append(Choice(("trouble", pid), f"Ask {name_of(view, pid)} what troubles the folk here (1h)", "folk", 1.0,
                              rank=10 + i, glyph="?"))
        return out

    def perform(self, game, choice: Choice) -> list[Beat]:
        world, known = game.world, game.known
        pid = choice.key[1]
        hour = world.hour
        tid = town_here(game.view())
        said = Source("told", hour, by=pid)
        known.learn(pid, "asked", hour, Source("seen", hour))
        game.apply_hours(1.0)
        sim = world.sim
        i = sim.row[pid]
        if not sim.alive[i] or sim.where(i) != sim.town_of[tid]:
            return [Beat("talk.gone", {"who": who(game.view(), pid)})]
        speak(game, pid)
        here = [t for t in find(sim) if t.town == tid]
        taken = {world.quests[q].trouble.key for q in world.quests}
        for tr in here:
            if tr.giver == pid and tr.key not in taken:
                return self._give(game, pid, tr)
        for tr in here:
            if tr.giver != pid and tr.key not in taken:
                _learn_name(world, known, tr.giver, said)
                known.learn(tr.giver, "troubled", tr.kind, said)
                return [Beat("trouble.elsewhere", {"teller": name_of(game.view(), pid), "kind": tr.kind,
                                                   "giver": name_of(game.view(), tr.giver), "key": tr.key})]
        return [Beat("trouble.none", {"teller": name_of(game.view(), pid)})]

    def _give(self, game, pid: str, tr) -> list[Beat]:
        world, known = game.world, game.known
        qid = f"quest:{len(world.quests)}"
        said = Source("told", world.hour, by=pid, sure=False)
        story: list[Beat] = []
        if tr.kind == "wrong":
            tid = tellings.learn(world, known, tellings.telling(world, pid, tr.roles["deed"]), pid, said)
            story = telling_beats(game.view(), tid, name_of(game.view(), pid))
        q = build(world, known, tr, qid)
        if q is None or problems(world, known, q, reach_from(world)):
            known.learn(pid, "hopeless", world.hour, said)
            return story + [Beat("trouble.hopeless", {"teller": name_of(game.view(), pid), "kind": tr.kind})]
        do(game, "quest given", {"quest": q}, quest=qid)
        said = Source("told", world.hour, by=pid)
        for attr, value in (("kind", "quest"), ("trouble", tr.kind), ("town", tr.town), ("giver", pid), ("status", "open"),
                            ("ways", tuple(q.ways)), ("given", world.hour)):
            known.learn(qid, attr, value, said)
        for role, eid in tr.roles.items():
            if role in ("sick", "a", "b", "victim", "beast", "relic", "deed"):
                known.learn(qid, role, eid, said)
                _learn_name(world, known, eid, said)
            if role == "relic":
                for attr in ("gloss", "made_by", "what"):
                    known.learn(eid, attr, world.store.get(eid, attr), said)
                known.learn(eid, "kind", "relic", said)
        if "sick" in tr.roles:
            known.learn(tr.roles["sick"], "sick", True, said)
        reveal(game, qid, list(q.ways.values()), said)
        reveal(game, qid, knowable(game, q), said)
        extra = {}
        if tr.kind == "relic":
            extra = {"relic": relic_words(game.view(), qid)}
        if tr.kind == "wrong":
            extra = {"place": deed_place(game.view(), qid), "doers": str(known.get(world.store.get(tr.roles["deed"], "a"), "name"))}
        return story + [Beat("quest.given", {"teller": name_of(game.view(), pid), "kind": tr.kind, "key": qid, **extra,
                                     **{r: name_of(game.view(), e) for r, e in tr.roles.items()
                                        if r in ("sick", "a", "b", "beast", "victim")}})]


@action
class Seek:
    """Ask for someone by name in the town where they live."""
    name = "seek"

    def offer(self, view: View) -> list[Choice]:
        tid = town_here(view)
        if not tid:
            return []
        k = view.known
        here = set(k.get(tid, "faces", ()))
        wanted = []
        for qid in known_quests(view):
            for sid in known_steps(view, qid):
                p = (k.get(sid, "roles") or {}).get("person")
                if p and k.get(p, "town") == tid and p not in here and not k.get(p, "dead") \
                        and (known_ready(view, sid) or k.get(sid, "verb") == "meet"):
                    wanted.append(p)
        given = {k.get(q, "giver") for q in k.of_kind("quest")}
        for p in k.of_kind("person"):
            if k.get(p, "troubled") and k.get(p, "town") == tid and p not in here and p not in given \
                    and view.hour - (k.get(p, "asked") or -99) >= 24:
                wanted.append(p)
        out = []
        for i, p in enumerate(dict.fromkeys(wanted)):
            if _refused(view, f"seek:{p}"):
                continue
            out.append(Choice(("seek", p), f"Ask for {k.get(p, 'name')} (1h)", "folk", 1.0, rank=20 + i, glyph="☻"))
        return out[:4]

    def perform(self, game, choice: Choice) -> list[Beat]:
        world, known = game.world, game.known
        sim = world.sim
        pid = choice.key[1]
        tid = town_here(game.view())
        game.apply_hours(1.0)
        i = sim.row[pid]
        said = Source("told", world.hour, by="the folk")
        name = known.get(pid, "name")
        if not sim.alive[i]:
            known.learn(pid, "dead", True, said)
            return [Beat("seek", {"name": name, "where": "dead"})]
        if i in sim.trips:
            to = sim.towns[sim.trips[i].to]
            _learn_name(world, known, to, said)
            known.learn(f"seek:{pid}", "refused", int(world.hour // 24), said)
            return [Beat("seek", {"name": name, "where": "away", "place": name_of(game.view(), to)})]
        if sim.at[i] != sim.town_of[tid]:
            known.learn(f"seek:{pid}", "refused", int(world.hour // 24), said)
            return [Beat("seek", {"name": name, "where": "away", "place": name_of(game.view(), sim.towns[int(sim.at[i])])})]
        doing = sim.doing[i]
        if doing in (0, 2):          # asleep, or out at work: back later
            known.learn(f"seek:{pid}", "until", world.hour + (4.0 if doing == 0 else 2.0), said)
            return [Beat("seek", {"name": name, "where": "asleep" if doing == 0 else "out"})]
        for attr, value in sim.looks(i).items():
            known.learn(pid, attr, value, Source("seen", world.hour))
        known.learn(tid, "faces", tuple(dict.fromkeys((pid, *known.get(tid, "faces", ())))), Source("seen", world.hour))
        known.learn(pid, "sought", world.hour, Source("seen", world.hour))
        speak(game, pid)
        return [Beat("seek", {"name": name, "where": "here"})]


# ------------------------------------------------------------------------------------------ asking
@action
class Ask:
    name = "ask"

    def offer(self, view: View) -> list[Choice]:
        k = view.known
        out = []
        for qid in known_quests(view):
            topics = lore.topics(k, qid)
            for pid in faces(view):
                for fact in topics:
                    if not self._worth(view, qid, pid, fact):
                        continue
                    sid = _step_for(view, "ask", person=pid, fact=fact)
                    if sid and (_refused(view, sid) or not known_ready(view, sid)):
                        continue
                    label = TOPIC[fact].format(relic=relic_words(view, qid), place=deed_place(view, qid))
                    if fact == "ground" and k.get(qid, "beast"):
                        label = f"where the {k.get(k.get(k.get(qid, 'beast'), 'species'), 'name')} beds down"
                    if fact == "ground" and k.get(qid, "trouble") == "hunger":
                        label = "where the game grazes"
                    out.append(Choice(("ask", pid, qid, fact), f"Ask {name_of(view, pid)} {label} (1h)", "quest", 1.0,
                                      rank=0 if sid else 5, glyph="★" if sid else "?"))
        return out

    def _worth(self, view: View, qid: str, pid: str, fact: str) -> bool:
        k = view.known
        if k.get(qid, f"asked:{pid}:{fact}"):
            return False
        if fact == "side":
            return pid in (k.get(qid, "a"), k.get(qid, "b")) and not k.get(pid, "side")
        if fact in ("look", "house", "named"):
            return not k.get(qid, fact) and pid != k.get(qid, "giver")
        if fact == "cure":
            return not any(k.get(p, "heals") for p in k.of_kind("plant"))
        if fact == "plenty":
            return not any(k.get(t, "plenty") for t in k.of_kind("place"))
        if fact == "whereabouts":
            return not k.get(k.get(qid, "relic"), "where") and pid != k.get(qid, "giver")
        if fact == "telling":
            deed = k.get(qid, "deed")
            people = view.known.get(pid, "people")
            if people not in (k.get(deed, "a"), k.get(deed, "b")):
                return False
            side = "doer" if people == k.get(deed, "a") else "done to"
            return not any(k.get(t, "side") == side for t in tellings.tellings_of(k, deed))
        return True

    def perform(self, game, choice: Choice) -> list[Beat]:
        world, known = game.world, game.known
        _, pid, qid, fact = choice.key
        q = world.quests[qid]
        sim = world.sim
        view = game.view()
        teller = name_of(view, pid)
        game.apply_hours(1.0)
        i = sim.row[pid]
        if not sim.alive[i] or sim.where(i) != sim.town_of[town_here(view)]:
            return [Beat("talk.gone", {"who": teller})]
        speak(game, pid)
        said = Source("told", world.hour, by=pid)
        step = next((s for s in q.steps.values() if s.verb == "ask" and s.roles["person"] == pid
                     and s.roles["fact"] == fact), None)
        # a favour first?
        if step is not None:
            favour = next((s for s in q.steps.values() if s.verb == "give" and s.roles["to"] == pid
                           and s.roles.get("favour") and s.id in {n for alt in step.needs for n in alt}), None)
            if favour is not None and not step_done(world, known, q, favour):
                tell_want(world, known, pid, said)
                new = reveal(game, qid, [favour.id] + [n for alt in favour.needs for n in alt], said)
                return [Beat("ask.favour", {"teller": teller, "want": name_of(view, favour.roles["item"])
                                            if favour.roles["item"] != "meat" else "fresh meat", "new": len(new)})]
        value = lore.answer(world, q, pid, fact)
        if value is not None and step is not None and step.stat:
            r = roll(game.rng("ask"), step.stat, game.stats[step.stat], 0, step.dc)
            if not r.done:
                known.learn(step.id, "refused", int(world.hour // 24), Source("seen", world.hour))
                return [Beat("ask.refused", {"teller": teller, "degree": r.word})]
        known.learn(qid, f"asked:{pid}:{fact}", True, Source("seen", world.hour))
        if value is None:
            beat = Beat("ask.nothing", {"teller": teller, "fact": fact})
            other = self._who_knows(game, q, fact, pid)
            if other:
                beat.about["other"] = name_of(game.view(), other)
                beat.about["place"] = name_of(game.view(), world.store.get(other, "town"))
                theirs = [st.id for st in q.steps.values() if st.verb in ("ask", "meet") and st.roles["person"] == other
                          and st.id not in favours(q) and (st.verb == "meet" or st.roles["fact"] == fact)]
                reveal(game, qid, theirs, said)
            return [beat]
        lore.teach(world, known, q, pid, fact, value)
        known.learn(qid, f"heard:{fact}", pid, said)
        if fact == "telling":
            return telling_beats(game.view(), f"telling:{value}:{pid}", teller)
        return [Beat("ask.told", {"teller": teller, "fact": fact, "what": name_of(game.view(), value), "key": f"{qid}:{fact}"})]

    def _who_knows(self, game, q, fact: str, pid: str) -> str:
        """Someone who does know, of those the quest was cast with: they point you to them."""
        for s in q.steps.values():
            if s.verb == "ask" and s.roles["fact"] == fact and s.roles["person"] != pid:
                _learn_name(game.world, game.known, s.roles["person"], Source("told", game.world.hour, by=pid))
                _learn_name(game.world, game.known, game.world.store.get(s.roles["person"], "town"),
                            Source("told", game.world.hour, by=pid))
                return s.roles["person"]
        return ""


# ------------------------------------------------------------------------------------------ getting
@action
class Gather:
    name = "gather"

    def offer(self, view: View) -> list[Choice]:
        k = view.known
        x, y = view.here
        out = []
        wanted = {k.get(p, "want") for p in k.of_kind("person") if k.get(p, "want")}
        for pid in k.get(f"tile:{x},{y}", "plants", ()):
            if not (k.get(pid, "heals") or k.get(pid, "food") == "good" or pid in wanted or _step_for(view, "gather", plant=pid)):
                continue
            out.append(Choice(("gather", pid), f"Gather the {k.get(pid, 'name')} {k.get(pid, 'noun')} (2h)", "quest", 2.0,
                              rank=1, glyph="✿"))
        return out

    def perform(self, game, choice: Choice) -> list[Beat]:
        world = game.world
        pid = choice.key[1]
        x, y = world.you()
        game.apply_hours(2.0)
        life = world.life
        if not life.grows[life.plants.index(pid), y, x]:
            return [Beat("gather.none", {"name": world.store.get(pid, "name")})]
        food = world.store.get(pid, "food") == "good"
        got(game, pid, D.HELPINGS, float(D.HELPINGS) if food else 0.0, food, str(world.store.get(pid, "name")))
        return [Beat("gather", {"name": game.known.get(pid, "name"), "noun": game.known.get(pid, "noun"),
                                "bears": game.known.get(pid, "bears")})]


@action
class Hunt:
    name = "hunt"

    def offer(self, view: View) -> list[Choice]:
        k = view.known
        out = []
        for h in near_herds(view, ("grazer", "browser")):
            sid = k.get(h, "species")
            dc = D.HUNT_DC[k.get(sid, "size")]
            out.append(_rolled(("hunt", h), f"Hunt the {k.get(sid, 'name')}", "Agility", dc, view, 3.0, "⚔"))
        return out

    def perform(self, game, choice: Choice) -> list[Beat]:
        world = game.world
        st = world.store
        h = choice.key[1]
        sid = st.get(h, "species")
        game.apply_hours(3.0)
        x, y = world.you()
        name = game.known.get(sid, "name")
        if st.get(h, "count") <= 0 or math.hypot(st.get(h, "x") - x, st.get(h, "y") - y) > 2.5:
            return [Beat("hunt.gone", {"name": name})]
        r = roll(game.rng("hunt"), "Agility", game.stats["Agility"], 0, D.HUNT_DC[st.get(sid, "size")])
        beats = [Beat("roll", {"stat": r.stat, "degree": r.word})]
        if r.done:
            do(game, "hunted", herd=h)
            meat = MEAT[st.get(sid, "size")] * (0.5 if r.degree == 2 else 1.0)
            got(game, f"meat:{sid}", 1, meat, True, f"{st.get(sid, 'name')} meat")
            return beats + [Beat("hunt", {"name": name, "degree": r.word})]
        if r.degree == 0:
            beats += hurt(game, 2, "the hunt")
        return beats + [Beat("hunt.missed", {"name": name})]


def _rolled(key, label: str, stat: str, dc: int, view: View, hours: float, glyph: str, bonus: int = 0) -> Choice:
    from ..core.rolls import odds
    value = int(view.known.get("you", stat) or 3)
    p = odds(value, bonus, dc)
    return Choice(key, f"{label} [{stat}, {round(p * 100)}%] ({hours:g}h)", "quest", hours, rank=1, glyph=glyph,
                  stat=stat, odds=p)


def hurt(game, harm: int, what: str) -> list[Beat]:
    do(game, "hurt", {"harm": harm, "by": what})
    hp = game.world.store.get("you", "health", D.HEALTH)
    game.known.learn("you", "health", hp, Source("seen", game.world.hour))
    return [Beat("hurt", {"harm": str(harm), "left": "low" if hp <= 3 else "some", "by": what})]


# ------------------------------------------------------------------------------------------ deeds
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
            out.append(_rolled(("face", h, q), f"Face the {k.get(sid, 'name')}", "Courage",
                               D.BEAST_DC[k.get(sid, "size")], view, 2.0, "⚔"))
            for meat in [i for i in k.of_kind("item") if k.get(i, "holder") == "you" and str(k.get(i, "of")).startswith("meat:")
                         and k.get(i, "count")]:
                prey = k.get(meat, "of")[5:]
                if prey in (k.get(sid, "eats") or ()):
                    out.append(_rolled(("lure", h, q, k.get(meat, "of")),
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
        hours = 2.0 if verb == "face" else 3.0
        game.apply_hours(hours)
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


@action
class Give:
    name = "give"

    def offer(self, view: View) -> list[Choice]:
        k = view.known
        tid = town_here(view)
        if not tid:
            return []
        out = []
        mine = {k.get(i, "of"): i for i in k.of_kind("item") if k.get(i, "holder") == "you" and k.get(i, "count")}
        for pid in faces(view):
            want = k.get(pid, "want")
            if want and not k.get(pid, "gift") and (want in mine or (want == "meat" and any(str(o).startswith("meat:") for o in mine))):
                of = want if want in mine else next(o for o in mine if str(o).startswith("meat:"))
                out.append(Choice(("give", of, pid), f"Give {name_of(view, pid)} the {k.get(mine[of], 'name')} (1h)", "quest",
                                  1.0, rank=0, glyph="♦"))
        for qid in known_quests(view):
            if k.get(qid, "town") != tid:
                continue
            kind = k.get(qid, "trouble")
            if kind == "hunger" and carried(view, "food"):
                out.append(Choice(("give", "food", tid, qid), f"Give the food you carry to the granary of {k.get(tid, 'name')} (1h)",
                                  "quest", 1.0, rank=2, glyph="♦"))
            if kind == "fever":
                for of, item in mine.items():
                    if k.get(of, "heals") == "fever":
                        out.append(Choice(("give", of, k.get(qid, "sick"), qid),
                                          f"Give the {k.get(item, 'name')} to the sick (1h)", "quest", 1.0, rank=0, glyph="♦"))
            relic = k.get(qid, "relic")
            if kind == "relic" and pid_here(view, k.get(qid, "giver")):
                held = next((i for i in k.of_kind("item") if k.get(i, "holder") == "you" and k.get(i, "count")
                             and k.get(i, "of") == relic), "")
                if held:
                    out.append(Choice(("give", relic, k.get(qid, "giver"), qid),
                                      f"Give {relic_words(view, qid)} back to {name_of(view, k.get(qid, 'giver'))} (1h)",
                                      "quest", 1.0, rank=0, glyph="♦"))
            sid = _step_for(view, "give", item="food")
            if kind == "theft" and sid and carried(view, "food") >= int(k.get(sid, "roles")["amount"]):
                house = k.get(sid, "roles")["to"]
                out.append(Choice(("give", "food", house, qid), "Give the robbed house food to make good their loss (1h)",
                                  "quest", 1.0, rank=0, glyph="♦"))
        return out

    def perform(self, game, choice: Choice) -> list[Beat]:
        world = game.world
        sim = world.sim
        _, of, to = choice.key[:3]
        qid = choice.key[3] if len(choice.key) > 3 else ""
        tid = town_here(game.view())
        game.apply_hours(1.0)
        if to.startswith("person:"):
            i = sim.row[to]
            if not sim.alive[i] or sim.where(i) != sim.town_of[tid]:
                return [Beat("talk.gone", {"who": who(game.view(), to)})]
        data: dict = {"quest": qid}
        if to.startswith("person:") and world.store.get(of, "heals") == "fever" and qid:
            sick = [sim.ids[j] for j in range(len(sim.ids)) if sim.alive[j] and sim.at[j] == sim.town_of[tid]
                    and sim.fever[j] > 0]
            data.update(cure=True, sick=sick[:D.HELPINGS * 2], count=1)
        elif of == "food":
            data["count"] = 99
        else:
            data["count"] = 1
        item = "food" if of == "food" else of
        if str(of).startswith("meat:") and world.store.get(to, "want") == "meat":
            item, data["take"] = "meat", of
        do(game, "gave", data, item=item, to=to, town=tid)
        if to.startswith("person:") and not str(of).startswith("relic:"):
            game.known.learn(to, "gift", True, Source("seen", world.hour))
        if str(of).startswith("relic:"):
            game.known.learn(of, "where", tid, Source("seen", world.hour))
        sync_pack(game)
        if str(of).startswith("relic:"):
            return [Beat("gave.relic", {"relic": relic_words(game.view(), qid), "whom": name_of(game.view(), to), "key": qid})]
        return [Beat("gave", {"what": "food" if of == "food" else name_of(game.view(), of),
                              "to": "granary" if to.startswith("place:") else "house" if to.startswith("house:")
                              else "sick" if data.get("cure") else "person",
                              "whom": name_of(game.view(), to) if to.startswith("person:") else ""})]


@action
class Persuade:
    name = "persuade"

    def offer(self, view: View) -> list[Choice]:
        k = view.known
        out = []
        for pid in faces(view):
            for qid in known_quests(view):
                for sid in known_steps(view, qid):
                    r = k.get(sid, "roles") or {}
                    if k.get(sid, "verb") != "persuade" or r.get("person") != pid or _refused(view, sid) \
                            or not known_ready(view, sid):
                        continue
                    label = cap(words(view, sid))
                    bonus = D.GIFT if k.get(pid, "gift") else 0
                    out.append(_rolled(("persuade", sid), label, k.get(sid, "stat"), k.get(sid, "dc"), view, 1.0, "★", bonus))
        return out

    def perform(self, game, choice: Choice) -> list[Beat]:
        world, known = game.world, game.known
        sid = choice.key[1]
        qid = known.get(sid, "quest")
        q = world.quests[qid]
        s = q.steps[sid]
        pid = s.roles["person"]
        teller = name_of(game.view(), pid)
        game.apply_hours(1.0)
        if not ready(world, known, q, s, q.closed):
            return [Beat("persuade.early", {"who": teller})]
        bonus = D.GIFT if any(e.verb == "gave" and e.roles.get("to") == pid for e in world.deeds) else 0
        r = roll(game.rng("persuade"), s.stat, game.stats[s.stat], bonus, s.dc)
        beats = [Beat("roll", {"stat": s.stat, "degree": r.word})]
        if r.done:
            do(game, "persuaded", {"quest": qid, "meals": s.roles.get("meals", 0)},
               **{k: v for k, v in s.roles.items() if k in ("person", "what", "to", "from", "a", "b", "deed", "relic")})
            if s.roles["what"] == "return":
                hand_over(game, s.roles["relic"], s.roles["from"])
            return beats + [Beat("persuaded", {"who": teller, "what": s.roles["what"],
                                               "relic": relic_words(game.view(), qid), "place": deed_place(game.view(), qid)})]
        if r.degree == 0:
            do(game, "closed", quest=qid, step=sid)
            return beats + [Beat("persuade.closed", {"who": teller})]
        known.learn(sid, "refused", int(world.hour // 24), Source("seen", world.hour))
        return beats + [Beat("persuade.refused", {"who": teller})]


@action
class Show:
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
            look, house, named = k.get(qid, "look"), k.get(qid, "house"), k.get(qid, "named")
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


def pid_here(view: View, pid: str) -> bool:
    return pid in faces(view)


def hand_over(game, relic: str, at: str) -> str:
    """The relic into your pack, from the hall that kept it."""
    st = game.world.store
    item = got(game, relic, 1, 0.0, False, str(st.get(relic, "name")))
    game.known.learn(relic, "where", "you", Source("seen", game.world.hour))
    game.known.learn(item, "found_at", at, Source("seen", game.world.hour))
    return item


@action
class Take:
    """Take a relic back from the hall that keeps it, unseen."""
    name = "take"

    def offer(self, view: View) -> list[Choice]:
        k = view.known
        tid = town_here(view)
        out = []
        for qid in known_quests(view):
            for sid in known_steps(view, qid):
                r = k.get(sid, "roles") or {}
                if k.get(sid, "verb") == "take" and r.get("from") == tid and not _refused(view, sid) \
                        and known_ready(view, sid):
                    out.append(_rolled(("take", sid), cap(words(view, sid)), k.get(sid, "stat"), k.get(sid, "dc"), view,
                                       k.get(sid, "hours"), "✋"))
        return out

    def perform(self, game, choice: Choice) -> list[Beat]:
        world, known = game.world, game.known
        sid = choice.key[1]
        qid = known.get(sid, "quest")
        q = world.quests[qid]
        s = q.steps[sid]
        game.apply_hours(s.hours)
        if relic_place_of(world, s.roles["relic"]) != s.roles["from"]:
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


@action
class Carve:
    """Cut a stone of mourning where the wrong was done, telling it as both sides tell it."""
    name = "carve"

    def offer(self, view: View) -> list[Choice]:
        k = view.known
        out = []
        for qid in known_quests(view):
            for sid in known_steps(view, qid):
                r = k.get(sid, "roles") or {}
                at = r.get("at")
                if k.get(sid, "verb") != "carve" or not at or (k.get(at, "x"), k.get(at, "y")) != view.here \
                        or _refused(view, sid) or not known_ready(view, sid):
                    continue
                out.append(_rolled(("carve", sid), cap(words(view, sid)), k.get(sid, "stat"), k.get(sid, "dc"), view,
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


# ------------------------------------------------------------------------------------------ after every choice
def update(game) -> list[Beat]:
    """What you can see of your quests now: steps done (and what they open), troubles mended or lost."""
    world, known = game.world, game.known
    beats: list[Beat] = []
    view = game.view()
    here = town_here(view)
    seen = Source("seen", world.hour)
    for qid, q in world.quests.items():
        if q.status != "open":
            continue
        refresh(game, qid)
        opened = reveal(game, qid, knowable(game, q), seen)
        while True:
            fresh = _check(game, q, here, beats) + reveal(game, qid, knowable(game, q), seen)
            if not fresh:
                break
            opened += fresh
        if opened:
            said = [words(view, o) for o in opened if not known.get(o, "done")]
            if said:
                beats.append(Beat("step.opened", {"what": _or(said[:3]), "key": qid}))
        for sid in q.closed:
            if known.get(sid, "verb") and not known.get(sid, "closed"):
                known.learn(sid, "closed", True, seen)
        if here != q.town and q.kind not in ("theft",):
            continue
        status = ""
        if mended(world, q):
            status = "mended" if any(e.data.get("quest") == qid for e in world.deeds if e.verb != "quest given") else "passed"
        else:
            why = why_lost(world, q, q.closed)
            if why:
                status = "lost"
        if status:
            do(game, "quest ended", quest=qid, how=status)
            known.learn(qid, "status", status, seen)
            beats.append(Beat("quest.ended", {"how": status, "kind": q.kind, "town": name_of(view, q.town), "key": qid}))
    return beats


def _and(parts: list[str]) -> str:
    return parts[0] if len(parts) == 1 else ", ".join(parts[:-1]) + " and " + parts[-1]


def cap(text: str) -> str:
    return text[:1].upper() + text[1:]


def _or(parts: list[str]) -> str:
    return parts[0] if len(parts) == 1 else ", ".join(parts[:-1]) + " or " + parts[-1]


def favours(q) -> set[str]:
    """The steps of a favour someone will ask of you: you learn of them when they ask."""
    out, todo = set(), [s.id for s in q.steps.values() if s.verb == "give" and s.roles.get("favour")]
    while todo:
        sid = todo.pop()
        if sid not in out:
            out.add(sid)
            todo += [n for alt in q.steps[sid].needs for n in alt]
    return out


def knowable(game, q) -> list[str]:
    """Steps you can work out for yourself: what a step you know of waits on, when it is about folk you
    know by name (hear both sides, find the elder). Who knows a cure, or where food is to spare, you
    learn only by asking; a favour, only when it is asked of you."""
    known = game.known
    hidden = favours(q)
    out: list[str] = []
    todo = list(known.get(q.id, "steps", ()))
    seen = set(todo)
    while todo:
        sid = todo.pop()
        for alt in q.steps[sid].needs:
            for n in alt:
                if n in seen or n in hidden:
                    continue
                s = q.steps[n]
                persons = [v for k, v in s.roles.items() if k in ("person", "a", "b") and isinstance(v, str)]
                if s.verb in ("meet", "ask", "persuade") and persons and all(known.get(p, "name") for p in persons):
                    seen.add(n)
                    out.append(n)
                    todo.append(n)
    return out


def _check(game, q, here: str, beats: list[Beat]) -> list[str]:
    """Steps done since you last looked; the steps they open, learnt of."""
    world, known = game.world, game.known
    qid = q.id
    seen = Source("seen", world.hour)
    opened: list[str] = []
    for sid in known.get(qid, "steps", ()):
        s = q.steps[sid]
        if known.get(sid, "done"):
            continue
        if s.verb == "await" and here != q.town:
            continue
        if step_done(world, known, q, s):
            known.learn(sid, "done", world.hour, seen)
            beats.append(Beat("step.done", {"verb": s.verb, "key": sid}))
            nxt = [o.id for o in q.steps.values() if any(sid in alt for alt in o.needs) and o.id not in favours(q)]
            opened += reveal(game, qid, nxt, Source("seen", world.hour))
    return opened


def blocked(view: View, qid: str) -> list[tuple[str, list[str]]]:
    """For each known open step, the known steps it still waits on (journal: what blocks me)."""
    k = view.known
    out = []
    for sid in known_steps(view, qid):
        needs = k.get(sid, "needs") or ((),)
        if any(all(k.get(n, "done") for n in alt) for alt in needs):
            out.append((sid, []))
            continue
        best = min(needs, key=lambda alt: (any(not k.get(n, "verb") for n in alt), sum(not k.get(n, "done") for n in alt)))
        out.append((sid, [n for n in best if not k.get(n, "done")]))
    return out


__all__ = ["alive_steps", "blocked", "update"]
