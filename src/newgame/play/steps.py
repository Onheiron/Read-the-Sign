"""Your quests as you know them: the steps, their words, and what you learn of them as you go.

Everything here reads Known, or copies into Known what the world shows you of a quest: which
steps there are, what they ask, where. What is particular to a kind of trouble (its title, how
its steps are said, what the one who asks tells you first, what you can give) is declared in
its own module in play/kinds, in the tables below; nothing here names a kind.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass, field

from ..core.actions import Beat, Choice, View
from ..core.known import Source
from ..story.progress import mended, step_done, why_lost
from ..story.registry import KINDS, RULES
from .deeds import do
from .folk import town_here, who

NEAR_HOURS = 3.0         # a herd seen this recently, this near, can be gone after


# ------------------------------------------------------------------------------------------ what kinds add to play
@dataclass
class Play:
    """What a kind of trouble adds to play: its words and hooks (play/kinds/<kind>.py)."""
    kind: str
    title: str = "Trouble in {town}"
    topics: dict[str, str] = field(default_factory=dict)       # a fact asked about, said its own way for this kind
    story: Callable | None = None       # (game, pid, trouble) -> beats told before the quest is given
    fields: Callable | None = None      # (view, qid) -> more fields for what is said of the quest
    gifts: Callable | None = None       # (view, qid, town, mine) -> what you could give for it here


PLAY: dict[str, Play] = {}
WORDS: dict[str, Callable] = {}         # rule -> (Said) -> a step in a few words
TOPICS: dict[str, Callable] = {}        # fact -> (view, qid) -> what you ask about, after "Ask X ..."
TOLD: dict[str, Callable] = {}          # fact -> (game, qid, pid, value, teller) -> beats, when they tell it


def playing(p: Play) -> Play:
    if p.kind in PLAY:
        raise ValueError(f"two plays of {p.kind!r}")
    PLAY[p.kind] = p
    return p


def says(*rules: str):
    def register(fn):
        for r in rules:
            WORDS[r] = fn
        return fn
    return register


def fields_of(view: View, qid: str) -> dict:
    p = PLAY[view.known.get(qid, "trouble")]
    return p.fields(view, qid) if p.fields else {}


# ------------------------------------------------------------------------------------------ helpers
def known_quests(view: View, status: str = "open") -> list[str]:
    k = view.known
    return [q for q in k.of_kind("quest") if k.get(q, "status") == status]


def known_steps(view: View, qid: str) -> list[str]:
    k = view.known
    return [s for s in k.get(qid, "steps", ()) if not k.get(s, "done") and not k.get(s, "closed")]


def title(view: View, qid: str) -> str:
    k = view.known
    return PLAY[k.get(qid, "trouble")].title.format(town=name_of(view, k.get(qid, "town")))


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


def pid_here(view: View, pid: str) -> bool:
    return pid in faces(view)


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


def mine(view: View) -> dict[str, str]:
    """What you carry, by what it is."""
    k = view.known
    return {k.get(i, "of"): i for i in k.of_kind("item") if k.get(i, "holder") == "you" and k.get(i, "count")}


def visible(world, known, s) -> dict:
    """The roles of a step as you can know them: what you were told, and what you have found out."""
    rule = RULES[s.rule]
    out = {}
    for role, value in s.roles.items():
        if role in rule.says:
            out[role] = value
            continue
        if not isinstance(value, str) or ":" not in value:
            continue
        shown = rule.shown(world, known, s, role, value)
        if shown is None:
            shown = bool(known.get(value, "name"))
        if shown:
            out[role] = value
    return out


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
        for attr, value in (("kind", "step"), ("quest", qid), ("verb", s.verb), ("rule", s.rule), ("roles", roles),
                            ("at", at), ("needs", shown_needs(known, q, s)), ("way", s.way), ("stat", s.stat),
                            ("dc", s.dc), ("hours", s.hours)):
            known.learn(sid, attr, value, src)
        for eid in roles.values():
            if isinstance(eid, str) and eid.split(":")[0] in ("person", "place", "species", "herd"):
                learn_name(world, known, eid, src)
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
    learn_name(world, known, plant, src)
    known.learn(f"spot:{plant}", "kind", "spot", src)
    for attr, value in (("type", "plant"), ("of", plant), ("x", s.roles["spot"][0]), ("y", s.roles["spot"][1])):
        known.learn(f"spot:{plant}", attr, value, src)


@dataclass
class Said:
    """A step as you know it, for its words: its roles named as you know them."""
    view: View
    sid: str
    qid: str
    r: dict

    def n(self, role: str, other: str) -> str:
        k = self.view.known
        eid = self.r.get(role)
        if not eid:
            return other
        if str(eid).startswith("herd:"):
            return f"the {k.get(k.get(eid, 'species'), 'name')}"
        if str(eid).startswith("house:"):
            return f"the {k.get(eid, 'name')} house" if k.get(eid, "name") else "the robbed house"
        return name_of(self.view, eid)


def words(view: View, sid: str) -> str:
    """A step as you know it, in a few words: 'ask Ufiwu to hear Chaev and Faenouv'."""
    k = view.known
    rule = k.get(sid, "rule") or k.get(sid, "verb")
    return WORDS[rule](Said(view, sid, k.get(sid, "quest"), k.get(sid, "roles") or {}))


def speak(game, pid: str) -> None:
    """You speak with someone face to face: from now on you know them by name and trade."""
    world, known = game.world, game.known
    src = Source("seen", world.hour)
    learn_name(world, known, pid, src)
    for attr in ("house", "trade"):
        if not known.get(pid, attr):
            known.learn(pid, attr, world.store.get(pid, attr), src)
    known.learn(pid, "met", True, src)


def learn_name(world, known, eid: str, src: Source) -> None:
    from ..story.kinds.common import BEAST_LOOKS
    st = world.store
    kind = eid.split(":")[0]
    if kind == "herd":
        sid = st.get(eid, "species")
        known.learn(eid, "species", sid, src)
        learn_name(world, known, sid, src)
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
        for attr in BEAST_LOOKS + ("diet",):
            known.learn(eid, attr, st.get(eid, attr), src)
    if kind == "plant":
        for attr in ("name", "noun", "form"):
            if not known.get(eid, attr):
                known.learn(eid, attr, st.get(eid, attr), src)


def step_for(view: View, verb: str, **roles: object) -> str:
    """A known open step of this kind, with these roles."""
    k = view.known
    for qid in known_quests(view):
        for sid in known_steps(view, qid):
            r = k.get(sid, "roles") or {}
            if k.get(sid, "verb") == verb and all(r.get(a) == v for a, v in roles.items()):
                return sid
    return ""


def open_steps(view: View, verb: str):
    """(quest, step, its roles) for every known open step of this verb you could try now."""
    k = view.known
    for qid in known_quests(view):
        for sid in known_steps(view, qid):
            if k.get(sid, "verb") == verb and not refused(view, sid) and known_ready(view, sid):
                yield qid, sid, k.get(sid, "roles") or {}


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


def refused(view: View, sid: str) -> bool:
    """Not again yet: refused today, or told to come back at a later hour."""
    k = view.known
    day = k.get(sid, "refused")
    return (day is not None and int(view.hour // 24) == day) or view.hour < (k.get(sid, "until") or -1.0)


def rolled(key, label: str, stat: str, dc: int, view: View, hours: float, glyph: str, bonus: int = 0) -> Choice:
    from ..core.rolls import odds
    value = int(view.known.get("you", stat) or 3)
    p = odds(value, bonus, dc)
    return Choice(key, f"{label} [{stat}, {round(p * 100)}%] ({hours:g}h)", "quest", hours, rank=1, glyph=glyph,
                  stat=stat, odds=p)


def hurt(game, harm: int, what: str) -> list[Beat]:
    from ..data.quests import HEALTH
    do(game, "hurt", {"harm": harm, "by": what})
    hp = game.world.store.get("you", "health", HEALTH)
    game.known.learn("you", "health", hp, Source("seen", game.world.hour))
    return [Beat("hurt", {"harm": str(harm), "left": "low" if hp <= 3 else "some", "by": what})]


def cap(text: str) -> str:
    return text[:1].upper() + text[1:]


def and_words(parts: list[str]) -> str:
    return parts[0] if len(parts) == 1 else ", ".join(parts[:-1]) + " and " + parts[-1]


def or_words(parts: list[str]) -> str:
    return parts[0] if len(parts) == 1 else ", ".join(parts[:-1]) + " or " + parts[-1]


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
                beats.append(Beat("step.opened", {"what": or_words(said[:3]), "key": qid}))
        for sid in q.closed:
            if known.get(sid, "verb") and not known.get(sid, "closed"):
                known.learn(sid, "closed", True, seen)
        if here != q.town and not KINDS[q.kind].anywhere:
            continue
        status = ""
        if mended(world, q):
            status = "mended" if any(e.data.get("quest") == qid for e in world.deeds if e.verb != "quest given") else "passed"
        elif why_lost(world, q, q.closed):
            status = "lost"
        if status:
            do(game, "quest ended", quest=qid, how=status)
            known.learn(qid, "status", status, seen)
            beats.append(Beat("quest.ended", {"how": status, "kind": q.kind, "town": name_of(view, q.town), "key": qid}))
    return beats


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
    opened: list[str] = []
    for sid in known.get(qid, "steps", ()):
        s = q.steps[sid]
        if known.get(sid, "done"):
            continue
        if s.verb == "await" and here != q.town:
            continue
        if step_done(world, known, q, s):
            known.learn(sid, "done", world.hour, Source("seen", world.hour))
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
