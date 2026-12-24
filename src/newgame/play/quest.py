"""Taking on a trouble, and the deeds every kind of trouble shares.

Every choice here is offered from Known: the folk you see, the quests you were told of and
the steps of them you know, what you carry, what you saw growing or grazing. What happens is
decided by the world: whether the one you ask truly knows, whether a herd is where you saw it,
whether the plant grows underfoot. Steps are done in the world's own terms (story.progress);
``steps.update`` tells you what you can see of that after every choice. The deeds of one kind
alone (taking a relic back, naming a thief...) are in play/kinds.
"""

from __future__ import annotations

import math

from ..core.actions import Beat, Choice, View, action
from ..core.known import Source
from ..core.rolls import roll
from ..data import quests as D
from ..sim.engine import MEAT
from ..story import lore
from ..story.progress import ready, step_done
from ..story.quest import build, reach_from
from ..story.registry import FACTS, KINDS
from ..story.troubles import find
from ..story.validate import problems
from . import kinds as _kinds  # noqa: F401  (the kinds' own deeds and words)
from .deeds import do, got, sync_pack
from .folk import tell_want, town_here, who
from .steps import (
    PLAY,
    TOLD,
    TOPICS,
    cap,
    faces,
    favours,
    fields_of,
    hurt,
    knowable,
    known_quests,
    known_ready,
    known_steps,
    learn_name,
    mine,
    name_of,
    near_herds,
    refused,
    reveal,
    rolled,
    speak,
    step_for,
    words,
)

HOPELESS_HOURS = 24 * 6     # someone who told you nothing can be done is not asked again this soon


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
                learn_name(world, known, tr.giver, said)
                known.learn(tr.giver, "troubled", tr.kind, said)
                return [Beat("trouble.elsewhere", {"teller": name_of(game.view(), pid), "kind": tr.kind,
                                                   "giver": name_of(game.view(), tr.giver), "key": tr.key})]
        return [Beat("trouble.none", {"teller": name_of(game.view(), pid)})]

    def _give(self, game, pid: str, tr) -> list[Beat]:
        world, known = game.world, game.known
        qid = f"quest:{len(world.quests)}"
        play = PLAY[tr.kind]
        story = play.story(game, pid, tr) if play.story else []
        q = build(world, known, tr, qid)
        if q is None or problems(world, known, q, reach_from(world)):
            known.learn(pid, "hopeless", world.hour, Source("told", world.hour, by=pid, sure=False))
            return story + [Beat("trouble.hopeless", {"teller": name_of(game.view(), pid), "kind": tr.kind})]
        do(game, "quest given", {"quest": q}, quest=qid)
        said = Source("told", world.hour, by=pid)
        for attr, value in (("kind", "quest"), ("trouble", tr.kind), ("town", tr.town), ("giver", pid), ("status", "open"),
                            ("ways", tuple(q.ways)), ("given", world.hour)):
            known.learn(qid, attr, value, said)
        kind = KINDS[tr.kind]
        for role in kind.told:
            if role in tr.roles:
                known.learn(qid, role, tr.roles[role], said)
                learn_name(world, known, tr.roles[role], said)
        kind.tell(world, known, q, said)
        reveal(game, qid, list(q.ways.values()), said)
        reveal(game, qid, knowable(game, q), said)
        named = {r: name_of(game.view(), e) for r, e in tr.roles.items()
                 if r in kind.told and str(e).startswith(("person:", "herd:"))}
        return story + [Beat("quest.given", {"teller": name_of(game.view(), pid), "kind": tr.kind, "key": qid,
                                             **fields_of(game.view(), qid), **named})]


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
            if refused(view, f"seek:{p}"):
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
            learn_name(world, known, to, said)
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
            own = PLAY[k.get(qid, "trouble")].topics
            for pid in faces(view):
                for fact in topics:
                    if k.get(qid, f"asked:{pid}:{fact}") or not FACTS[fact].worth(k, qid, pid):
                        continue
                    sid = step_for(view, "ask", person=pid, fact=fact)
                    if sid and (refused(view, sid) or not known_ready(view, sid)):
                        continue
                    label = own.get(fact) or TOPICS[fact](view, qid)
                    out.append(Choice(("ask", pid, qid, fact), f"Ask {name_of(view, pid)} {label} (1h)", "quest", 1.0,
                                      rank=0 if sid else 5, glyph="★" if sid else "?"))
        return out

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
        if fact in TOLD:
            return TOLD[fact](game, qid, pid, value, teller)
        return [Beat("ask.told", {"teller": teller, "fact": fact, "what": name_of(game.view(), value), "key": f"{qid}:{fact}"})]

    def _who_knows(self, game, q, fact: str, pid: str) -> str:
        """Someone who does know, of those the quest was cast with: they point you to them."""
        for s in q.steps.values():
            if s.verb == "ask" and s.roles["fact"] == fact and s.roles["person"] != pid:
                learn_name(game.world, game.known, s.roles["person"], Source("told", game.world.hour, by=pid))
                learn_name(game.world, game.known, game.world.store.get(s.roles["person"], "town"),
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
            if not (k.get(pid, "heals") or k.get(pid, "food") == "good" or pid in wanted or step_for(view, "gather", plant=pid)):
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
            out.append(rolled(("hunt", h), f"Hunt the {k.get(sid, 'name')}", "Agility", dc, view, 3.0, "⚔"))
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


# ------------------------------------------------------------------------------------------ giving and asking a deed
@action
class Give:
    """Give what someone values; and what each trouble of this town could use (its kind says what)."""
    name = "give"

    def offer(self, view: View) -> list[Choice]:
        k = view.known
        tid = town_here(view)
        if not tid:
            return []
        out = []
        have = mine(view)
        for pid in faces(view):
            want = k.get(pid, "want")
            if want and not k.get(pid, "gift") and (want in have or (want == "meat" and any(str(o).startswith("meat:") for o in have))):
                of = want if want in have else next(o for o in have if str(o).startswith("meat:"))
                out.append(Choice(("give", of, pid), f"Give {name_of(view, pid)} the {k.get(have[of], 'name')} (1h)", "quest",
                                  1.0, rank=0, glyph="♦"))
        for qid in known_quests(view):
            play = PLAY[k.get(qid, "trouble")]
            if k.get(qid, "town") == tid and play.gifts:
                out += play.gifts(view, qid, tid, have)
        return out

    def perform(self, game, choice: Choice) -> list[Beat]:
        from .deeds import GIVING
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
        data: dict = {"quest": qid, "count": 99 if of == "food" else 1}
        how = GIVING.get(world.quests[qid].kind) if qid else None
        if how is not None and how.data:
            data.update(how.data(world, of, to, tid))
        item = "food" if of == "food" else of
        if str(of).startswith("meat:") and world.store.get(to, "want") == "meat":
            item, data["take"] = "meat", of
        do(game, "gave", data, item=item, to=to, town=tid)
        gift = how.gift if how is not None else True
        if to.startswith("person:") and gift:
            game.known.learn(to, "gift", True, Source("seen", world.hour))
        sync_pack(game)
        said = how.said(game, of, to, tid, qid, data) if how is not None and how.said else None
        if said is not None:
            return said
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
                    if k.get(sid, "verb") != "persuade" or r.get("person") != pid or refused(view, sid) \
                            or not known_ready(view, sid):
                        continue
                    bonus = D.GIFT if k.get(pid, "gift") else 0
                    out.append(rolled(("persuade", sid), cap(words(view, sid)), k.get(sid, "stat"), k.get(sid, "dc"), view,
                                      1.0, "★", bonus))
        return out

    def perform(self, game, choice: Choice) -> list[Beat]:
        from .deeds import AGREED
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
               **{k: v for k, v in s.roles.items() if k != "meals"})
            then = AGREED.get(s.roles["what"])
            if then is not None and then.after is not None:
                then.after(game, s)
            return beats + [Beat("persuaded", {"who": teller, "what": s.roles["what"], **fields_of(game.view(), qid)})]
        if r.degree == 0:
            do(game, "closed", quest=qid, step=sid)
            return beats + [Beat("persuade.closed", {"who": teller})]
        known.learn(sid, "refused", int(world.hour // 24), Source("seen", world.hour))
        return beats + [Beat("persuade.refused", {"who": teller})]
