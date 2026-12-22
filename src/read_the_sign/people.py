"""M27 the people (Carlo, 2026-12-21: favours, disguise, first contact, mediation, a trial to defend).

**A chain of favours** (`Problem.twist["favours"]`, steps `("favour", k)`, `questgen.Engine.rule_favour`): who can help you
wants something first, from someone else, two or three links of real folk of the nearest towns; each link is of its own
kind, read from the person: a thing they want (their `want`), word carried to someone of another town, a day's work, a
debt paid; or talking them round (Presence for the proud, stubborn, greedy; Empathy else).

**Terms** (`twist["choice"]` kind `terms`, one step `("terms",)` with a way per option, like suspects in inquiry.py): you
choose, nobody rolls. A deal between two sides (`truce`, `feud` gets it too) is right when it gives each what it really
wants, which the clues tell; a first meeting (`contact`) is right when it is what that people do. A wrong one closes the
step and costs standing with whoever it slighted.

**A trial to defend** (`defend`: kind `truth` with `defend`): you plead innocent or for mercy, the clues say which is true;
each clue for the side you took is +2 at the trial, each against -2 (`bonus`); lying for them is a way too, and if they did it
the town learns (`after_win`).

**Disguise** (`garb`): the garb of a people (an item; their markets sell it, `stock`); worn, a town of theirs that would
judge or bar you lets you pass (`passes`, in `deeds.trial` and wherever a ban is checked), unless they see through it
(`seen_through`, once a day, harder in a body not of their race). The quest `masked`: bring someone back from a town where
your asker's people may not go; the step "Get the garb of the Q" (`("garb", q)`) gives you one.

Also `spy` (suspects: who sells the town's secrets to the Q).
"""

from __future__ import annotations

import math

from . import economy, folk, marks, rng

STORIES = {
    "seal": ("envoy", "{place} needs the word of {thing}, and {thing} will not give it for nothing.",
             "{thing} gives their word, and {place} has what it needed. Everyone along the way remembers you did what you said.",
             "{thing} never gives their word. {place} goes without."),
    "homecoming": ("envoy", "{thing} was driven out of {place} long ago, and wants to come home before they die.",
                   "{thing} comes home to {place}, and those who drove them out sit at the same fire.",
                   "{thing} dies on the road, still out of {place}."),
    "truce": ("gobetween", "The {P} of {place} and the {Q} have been at each other's throats over {thing}; one more death and it is war.",
              "The terms hold. The {P} and the {Q} trade at the bounds again.", "The talks break down, and the {P} and the {Q} arm."),
    "defend": ("advocate", "{thing} of {place} is to be judged by the elders, and nobody will speak for them.",
               "{thing} walks out of the hall a free one.", "{thing} is judged without anyone to speak for them."),
    "spy": ("unmasker", "Someone in {place} sells what the {P} say and do to the {Q}.",
            "The spy of the {Q} is named before the elders of {place}.", "The spy in {place} is never named, and the {Q} know everything."),
    "masked": ("mask", "{thing} of {place} is held in a town of the {Q}, where no {P} may set foot.",
               "{thing} is home in {place}. Nobody in that town of the {Q} knows who walked in and out.",
               "{thing} stays where they are held."),
    "contact": ("envoy", "Nobody from outside has ever sat with the {Q} of {thing}; one wrong move and they will shut their land for good.",
                "You sit at the fire of the {Q} of {thing}, the first from outside who ever has.",
                "The {Q} of {thing} close their land. Nobody will try again for a long time."),
}
NODE_KIND = {kind: "people" for kind in STORIES} | {"favour": "people", "terms": "people", "garb": "people"}
ESCALATE = {"truce": ("feud", "The talks failed, and the {town} went to war."),
            "spy": ("feud", "What the spy of {town} sold was used against them.")}
GROWS = {
    "seal": ["{place} grows tired of waiting.", "Someone else is said to be after the same word."],
    "homecoming": ["{thing} is said to be failing.", "{thing} has stopped asking after {place}."],
    "truce": ["Another herder of {place} was found dead at the bounds.", "Both sides are buying blades."],
    "defend": ["The elders of {place} have set the day.", "The kin of the accused are being shunned."],
    "spy": ["Their enemies knew where the {P} would be, again.", "The {P} of {place} whisper behind closed doors."],
    "masked": ["{thing} was moved to a deeper cell.", "Word is that {thing} will be sold on."],
    "contact": ["Others have been seen going toward {place}.", "Those of {place} have been seen with weapons drawn at their bounds."],
}
FAMILY = {"seal": "ways", "homecoming": "ways", "truce": "ways", "defend": "ways", "spy": "ways", "masked": "ways", "contact": "ways"}
TAGS = {  # titles.TAGS
    "envoy": ("Envoy", ("Presence", "Empathy", "Tongues"), {"people"}, "being let in, heard and trusted"),
    "gobetween": ("Go-between", ("Empathy", "Intellect", "Presence"), {"people"}, "settling what two sides want"),
    "advocate": ("Advocate", ("Presence", "Intellect", "Memory"), {"people"}, "speaking for someone, and being believed"),
    "mask": ("Mask", ("Stealth", "Tongues", "Calm"), {"people"}, "passing for one of them"),
}

GESTURE = {  # a custom of theirs -> how they meet a stranger
    "greet strangers by touching foreheads": "Bow your forehead to the first of them who comes near",
    "never speak while eating": "Sit and share food with them, and say nothing",
    "sing to their dead every evening": "Wait for dusk, and sing with them when they sing",
    "trade only by barter, never by coin": "Lay down a thing of yours, and wait for one of theirs",
    "keep bright, chattering birds in every house": "Whistle back to their birds",
    "wear a token of each ancestor": "Show them a token of those who came before you",
    "settle quarrels with riddles": "Answer the riddle they put to you",
    "leave food out for the Ancients": "Leave food at the edge of their land, and go",
    "count the days by the moons, not the suns": "Come to them when the moon rises",
    "paint the doors of the newly married": "Paint your hands in their colours",
}
SIDE_WANTS = ["the water of the spring", "the summer grazing", "an apology before both towns", "a price for what was taken",
              "their dead given back", "the old road kept open"]
CHARGES = ["of stealing from the town's store", "of setting the fire that burned the granary", "of poisoning a neighbour's herd",
           "of selling a sacred thing", "of breaking a vow"]


def _q():
    from . import questgen

    return questgen


def _near_folk(f, t, n=3, skip=()):
    """Real persons of the nearest towns, a different town each when it can."""
    towns = sorted((x for x in f.towns if x.pos in f.reach), key=lambda x: (math.dist(x.pos, t.pos), str(x.name)))[:5]
    out = []
    for x in towns:
        for p in folk.town_folk(f.world, x):
            if p.role != "elder" and p.id not in skip and all(o.town != p.town for o in out):
                out.append(p)
                break
    return out[:n]


def _talk(q, p, extra: int = 0):
    stat = "Presence" if p.temper in ("proud", "stubborn", "greedy") else "Empathy"
    return q.Fix(f"Talk {p.label()} round", stat, q.Act("talk", str(p.name), p.pos, p.id))


def favours(f, t, r, last, asker: str) -> list[dict]:
    """A chain of favours: `last` gives their word only once the others have had theirs; links are real folk."""
    q = _q()
    Fix, Act, Need = q.Fix, q.Act, q.Need
    chain = _near_folk(f, t, 2 + (r.random() < 0.5), skip={last.id})
    kinds = ["thing", "word", "labour", "debt"]
    r.shuffle(kinds)
    steps = []
    people = [*chain, last]
    for k, p in enumerate(people):
        nxt = people[k + 1] if k + 1 < len(people) else None
        prev = [Need(f"{people[k - 1].name} first wants theirs.", ("favour", k - 1))] if k else []
        c = f.peoples[p.people] if p.people < len(f.peoples) else None
        kind = kinds[k % len(kinds)]
        why = f"{nxt.name} will not move until {p.name} has had what they want" if nxt is not None else f"{p.name} is the one who can help {asker}"
        if kind == "thing":
            ways = [Fix(f"Bring {p.name} something {p.want}", "Empathy", Act("bring", f"something {p.want}", p.pos, p.id),
                        prev + [Need(f"{p.name} wants something {p.want}.", q.have((p.want, 5)))])]
            ask = f"something {p.want}"
        elif kind == "word":
            other = next((o for o in _near_folk(f, t, 5, skip={x.id for x in people}) if o.town != p.town), None)
            if other is None:
                kind = "labour"
            else:
                ways = [Fix(f"Carry {p.name}'s word to {other.label()}", "Memory", Act("talk", str(other.name), other.pos, other.id), prev)]
                ask = f"their word carried to {other.name} of {other.town}"
        if kind == "labour":
            ways = [Fix(f"Work a day for {p.name}", "Endurance", Act("tend", f"{p.name}'s work", p.pos, p.id), prev)]
            ask = "a day's work"
        if kind == "debt":
            n = max(1, round(6 / economy.rate(c))) if c is not None else 6
            ways = [Fix(f"Pay {p.name}'s debt: {economy.money(c, n) if c is not None else n}", "", Act("pay", str(n), p.pos, str(p.people)), prev)]
            ask = "an old debt paid"
        talk = _talk(q, p)
        talk.needs = list(prev)
        steps.append({"text": f"Win over {p.label()}", "about": f"{why}; they want {ask}.", "who": str(p.name), "ask": ask,
                      "fixes": [*ways, talk]})
    return steps


def _terms(at, text, why, options, real, clues) -> dict:
    return {"kind": "terms", "text": text, "why": why, "at": at, "options": options, "real": real, "clues": clues}


def town(f, t, add, lair) -> None:
    """The troubles of one town whose heart is people (questgen.problems, after timing.town)."""
    from . import inquiry

    q = _q()
    Fix, Act, Need, Problem = q.Fix, q.Act, q.Need, q.Problem
    w = f.world
    p = f.people_of(t)
    P = f.name(p)
    n = len(f.peoples)
    r = rng.stream(w.seed, "people", str(t.name))
    elder = next((x for x in folk.town_folk(w, t) if x.role == "elder"), None)
    others = sorted((x for x in f.towns if x is not t and x.pos in f.reach), key=lambda x: (math.dist(x.pos, t.pos), str(x.name)))
    far = next((x for x in others if 6 <= math.dist(x.pos, t.pos) <= 20), None)
    if far is not None and elder is not None:  # the word of a far elder, bought with favours
        last = next((x for x in folk.town_folk(w, far) if x.role == "elder"), None)
        if last is not None:
            steps = favours(f, t, r, last, f"{t.name}")
            add(Problem(("seal", t.name), f"Get {last.label()} to give their word for {t.name}", f"{t.name} needs the word of {last.name}.", 0.8, [
                Fix(f"Bring {last.name}'s word to {elder.label()}", "Presence", Act("talk", str(elder.name), t.pos, elder.id),
                    [Need(f"{last.name} must give it first.", ("favour", len(steps) - 1))]),
            ], twist={"favours": steps}), "seal", p, place=t.name, P=P, thing=str(last.name))
    if far is not None and t.kind == "town":  # an exile who wants to come home: the wronged must agree
        lang = getattr(f.peoples[p], "language", None) if p < len(f.peoples) else None
        exile = marks.cap(lang.name(r, 2, 3)) if lang is not None else "Ama"
        guard = folk.town_folk(w, t)
        last = next((x for x in guard if x.role in ("keeper", "healer", "smith")), None)
        if last is not None:
            steps = favours(f, t, r, last, exile)
            add(Problem(("homecoming", t.name), f"Bring {exile} home to {t.name}", f"{exile} was driven out of {t.name}.", 0.7, [
                Fix(f"Lead {exile} back through the gate of {t.name}", "Presence", Act("talk", "the council", t.pos),
                    [Need(f"{last.name} must agree first.", ("favour", len(steps) - 1))]),
            ], twist={"favours": steps, "days": 14, "until": f"before {exile} dies on the road"}), "homecoming", p, place=t.name, P=P, thing=exile)
    rival = next((x for x in others if f.people_of(x) != p and math.dist(x.pos, t.pos) <= 18), None)
    if rival is not None and str(t.name) < str(rival.name):  # terms between two towns
        rp = f.people_of(rival)
        R = f.name(rp)
        wa, wb = r.sample(SIDE_WANTS, 2)
        wrong = [x for x in SIDE_WANTS if x not in (wa, wb)]
        r.shuffle(wrong)
        opts = [{"key": "fair", "label": f"Propose: the {P} have {wa}, the {R} have {wb}", "name": "", "slight": None},
                {"key": "a", "label": f"Propose: the {P} have {wa}, the {R} have {wrong[0]}", "name": "", "slight": rp},
                {"key": "b", "label": f"Propose: the {P} have {wrong[1]}, the {R} have {wb}", "name": "", "slight": p}]
        r.shuffle(opts)
        ea = elder
        eb = next((x for x in folk.town_folk(w, rival) if x.role == "elder"), None)
        trader = next((x for x in folk.town_folk(w, t) if x.role in ("trader", "ferryman", "herder")), None)
        clues = [{"q": f"What do the {P} of {t.name} really want?", "a": f"Under all the shouting, the {P} want {wa}, and will not sign without it.",
                  "clears": "b", "fixes": inquiry._clue_fixes(q, ea, f"Listen in the market of {t.name}", "Hearing", t.pos)},
                 {"q": f"What do the {R} of {rival.name} really want?", "a": f"What the {R} cannot give up is {wb}.",
                  "clears": "a", "fixes": inquiry._clue_fixes(q, eb, f"Listen at the fires of {rival.name}", "Hearing", rival.pos)}]
        if trader is not None:
            clues.append({"q": "What would both sides sign?", "a": f"{trader.name} says both would sign for {wa} and {wb}, and nothing less.",
                          "points": "fair", "fixes": inquiry._clue_fixes(q, trader, "Read the old treaties", "Memory", t.pos)})
        ch = _terms(t.pos, f"Find the terms the {P} and the {R} would both sign", "Each side wants one thing above all, and will not say which.",
                    opts, "fair", clues)
        thing = r.choice(["the bounds", "a stolen herd", "a killing at the ford", "the spring between them"])
        add(Problem(("truce", t.name, str(rival.name)), f"Make peace between {t.name} and {rival.name}",
                    f"The {P} and the {R} are a death away from war.", 0.8, [
            Fix("Seal the terms before both elders", "Presence", Act("talk", "both elders", t.pos),
                [Need("First you must find the terms.", ("terms",)), Need(f"The {R} must trust you to deal fairly.", ("trust", rp))]),
            Fix("Write the terms down so neither can twist them", "Intellect", Act("talk", "both elders", rival.pos),
                [Need("First you must find the terms.", ("terms",)), Need(f"In the {R} tongue too.", ("know", f"tongue:{rp}"))]),
        ], twist={"choice": ch, "days": 12, "until": "before the war starts"}), "truce", p, place=t.name, P=P, Q=R, thing=thing)
    accused = next((x for x in folk.town_folk(w, t) if x.role not in ("elder",)), None)
    if accused is not None and t.kind == "town":  # a trial: innocent or not, you speak for them
        charge = r.choice(CHARGES)
        nm = str(accused.name)
        wit = next((x for x in folk.town_folk(w, t) if x.id != accused.id and x.role != "elder"), None)
        where = inquiry.WHERE.get(accused.role, "at home, with their kin")
        plain = {"label": f"Plead that {nm} did not do it", "text": f"Believe {nm} is innocent", "about": f"{nm} says they were {where}.",
                 "act": f"Take {nm}'s word", "believe": f"that {nm} did not do it", "news": f"{nm} of {t.name} was cleared, with you speaking for them."}
        strange = {"label": f"Plead for mercy for {nm}", "text": f"Believe {nm} did it, and ask for mercy", "about": f"{nm} would not look you in the eye.",
                   "act": f"Ask mercy for {nm}", "believe": f"that {nm} did it", "news": f"{nm} of {t.name} was shown mercy, with you speaking for them."}
        cp = [{"q": f"Where was {nm} that night?", "a": f"{nm} was {where}; {wit.name if wit else 'a neighbour'} saw them there.", "for": "plain",
               "fixes": inquiry._clue_fixes(q, wit, f"Look into {nm}'s story", "Perception", t.pos)},
              {"q": "Who else had cause?", "a": "Someone else stood to gain by it, and was seen near the place that night.", "for": "plain",
               "fixes": inquiry._clue_fixes(q, None, "Search where it happened", "Smell", t.pos)}]
        cs = [{"q": f"What did {nm} have to gain?", "a": f"{nm} needed it badly: they {folk.TEMPERS[accused.temper]}, and they owed half the town.", "for": "strange",
               "fixes": inquiry._clue_fixes(q, wit, f"Ask after {nm}'s debts", "Intellect", t.pos)},
              {"q": "What was found where it happened?", "a": f"Something of {nm}'s was found where it happened.", "for": "strange",
               "fixes": inquiry._clue_fixes(q, None, "Search where it happened", "Perception", t.pos)}]
        ch = inquiry._truth(r, t.pos, plain, strange, cp, cs, f"Decide how you will speak for {nm}", f"{nm} is accused {charge}.")
        ch["defend"] = {"name": nm, "charge": charge, "people": accused.people}
        add(Problem(("defend", t.name), f"Speak for {accused.label()} before the elders", f"{nm} is accused {charge}.", 0.8, [
            Fix(f"Show the elders {nm} did not do it", "Presence", Act("talk", "the elders", t.pos),
                [Need(f"You must believe in {nm}.", ("chose", "plain")), Need(f"The elders of the {P} must trust you.", ("trust", p))]),
            Fix(f"Swear you saw {nm} elsewhere that night", "Tongues", Act("talk", "the elders", t.pos),
                [Need(f"You must believe in {nm}.", ("chose", "plain")), Need(f"Sworn in the {P} tongue.", ("know", f"tongue:{p}"))]),
            Fix(f"Move the elders to mercy for {nm}", "Empathy", Act("talk", "the elders", t.pos),
                [Need(f"You must plead for {nm}.", ("chose", "strange")), Need(f"The elders of the {P} must trust you.", ("trust", p))]),
        ], twist={"choice": ch, "days": 8, "until": "before the day of the judging"}), "defend", p, place=t.name, P=P, thing=nm)
    if n >= 2:  # a spy of another people
        o = (p + 1) % n
        ch = inquiry.suspect_choice(f, t, r, "the spy", t.pos, f"sold the {P}'s secrets to the {f.name(o)}")
        if ch is not None:
            add(Problem(("spy", t.name), f"Find the spy of the {f.name(o)} in {t.name}", f"Someone in {t.name} sells the {P}'s secrets.", 0.8, [
                Fix("Name the spy before the elders", "Presence", Act("talk", "the elders", t.pos),
                    [Need("First you must know who it is.", ("culprit",)), Need(f"The {P} must trust you.", ("trust", p))]),
                Fix("Feed the spy a false tale, and watch who runs with it", "Intellect", Act("talk", "the town", t.pos),
                    [Need("First you must know who it is.", ("culprit",)), Need(f"A tale told in the {P} tongue.", ("know", f"tongue:{p}"))]),
            ], twist={"choice": ch}), "spy", p, place=t.name, P=P, Q=f.name(o))
    hostile = next((x for x in others if f.people_of(x) != p and math.dist(x.pos, t.pos) <= 20), None)
    if hostile is not None:  # someone held where your asker's people may not go
        hp = f.people_of(hostile)
        lang = getattr(f.peoples[p], "language", None) if p < len(f.peoples) else None
        held = marks.cap(lang.name(r, 2, 3)) if lang is not None else "Ama"
        add(Problem(("masked", t.name), f"Bring {held} back from {hostile.name}", f"{held} of {t.name} is held in {hostile.name}.", 0.7, [
            Fix(f"Walk into {hostile.name} in the garb of the {f.name(hp)} and bring {held} out", "Stealth", Act("free", held, hostile.pos),
                [Need(f"No {P} may set foot there: you must pass for one of the {f.name(hp)}.", ("garb", hp))]),
            Fix(f"Ask the elder of {hostile.name} to let {held} go", "Presence", Act("talk", "the elder", hostile.pos), [Need(f"The {f.name(hp)} must trust you.", ("trust", hp))]),
        ]), "masked", p, place=t.name, P=P, Q=f.name(hp), thing=held)


def world(f, add) -> None:
    """Once a planet: the people nobody has met (questgen.problems)."""
    from . import inquiry

    q = _q()
    Fix, Act, Need, Problem = q.Fix, q.Act, q.Need, q.Problem
    w = f.world
    for c in f.peoples:
        towns = [x for x in f.towns_of(c.index) if x.pos in f.reach]
        if not towns or not c.customs or getattr(c, "tech", 1) > 2:
            continue
        if min(math.dist(x.pos, w.start) for x in towns) < 14:
            continue
        t = max(towns, key=lambda x: (math.dist(x.pos, w.start), str(x.name)))
        r = rng.stream(w.seed, "contact", str(t.name))
        right = GESTURE.get(c.customs[0], "Come to them with open hands")
        wrong = [g for k, g in GESTURE.items() if k not in c.customs]
        r.shuffle(wrong)
        opts = [{"key": "right", "label": right, "name": "", "slight": c.index},
                {"key": "w0", "label": wrong[0], "name": "", "slight": c.index},
                {"key": "w1", "label": wrong[1], "name": "", "slight": c.index}]
        r.shuffle(opts)
        Q = f.name(c.index)
        trader = next((x for o in f.towns if f.people_of(o) != c.index for x in folk.town_folk(w, o) if x.role == "trader"), None)
        clues = [{"q": f"How do the {Q} meet one another?", "a": f"The {Q} {c.customs[0]}: whoever comes to them must do the same.", "points": "right",
                  "fixes": inquiry._clue_fixes(q, trader, f"Watch the {Q} from the edge of {t.name}", "Perception", t.pos)},
                 {"q": f"What do the {Q} take badly?", "a": f"Nobody who would {marks.uncap(wrong[0])} has ever been let in.", "clears": "w0",
                  "fixes": inquiry._clue_fixes(q, None, f"Listen to the {Q} at night", "Hearing", t.pos)},
                 {"q": "What happened to the last who tried?", "a": f"The last who tried would {marks.uncap(wrong[1])}, and were driven off.", "clears": "w1",
                  "fixes": inquiry._clue_fixes(q, None, "Read the marks they leave at their bounds", "Memory", t.pos)}]
        ch = _terms(t.pos, f"Find how to meet the {Q}", f"The {Q} have never let a stranger in; what you do first decides it.", opts, "right", clues)
        add(Problem(("contact", str(t.name)), f"Be the first to sit with the {Q} of {t.name}", f"Nobody has met the {Q}.", 0.8, [
            Fix(f"Sit at the fire of the {Q}", "Empathy", Act("talk", "their elder", t.pos),
                [Need("First you must know how to meet them.", ("terms",)), Need("Food to share at their fire.", q.have(("nutritious", 5)))]),
            Fix("Speak their words for peace", "Tongues", Act("talk", "their elder", t.pos),
                [Need("First you must know how to meet them.", ("terms",)), Need(f"The {Q} tongue.", ("know", f"tongue:{c.index}"))]),
        ], twist={"choice": ch}), "contact", None, place=t.name, Q=Q, thing=str(t.name))
        break


# --- play ----------------------------------------------------------------------------------------------------------------

def choose_terms(play, node, i: int, scene) -> list[str]:
    """Terms chosen: right, the way opens; wrong, it closes and whoever it slighted remembers."""
    from . import deeds, strange
    from .inquiry import of

    ch, st = of(play), play.state
    opt = ch["options"][i]
    st.twist["accused"] = opt["key"]
    if ch.get("god"):  # M28: a god to fool (strange.py)
        return strange.fool(play, node, opt, scene)
    if opt["key"] == ch["real"]:
        st.saga_cleared.append(node.id)
        st.twist["chose"] = opt["key"]
        if ch["text"].startswith("Find how to meet"):
            deeds.shift(st, opt.get("slight"), 2)
            return [f"You {marks.uncap(opt['label'])}. A long silence; then one of them does the same. You are let in."] + play._opened(node, scene)
        return [f"{opt['label'].removeprefix('Propose: ')}: both sides look at each other, and neither says no."] + play._opened(node, scene)
    for k in range(len(node.ways)):
        if f"{node.id}:{k}" not in st.saga_closed_ways:
            st.saga_closed_ways.append(f"{node.id}:{k}")
    deeds.shift(st, opt.get("slight"), -2 if ch["text"].startswith("Find how to meet") else -1)
    st.twist.setdefault("after", []).append({"news": f"The terms you put to them were not what they wanted: {opt['label'].removeprefix('Propose: ')}.", "always": True})
    if ch["text"].startswith("Find how to meet"):
        return [f"You {marks.uncap(opt['label'])}. They draw back as one, and the way into their land is shut to you."]
    return [f"{opt['label'].removeprefix('Propose: ')}. One side gets up and walks out: it was not what they needed."]


def bonus(play, node) -> tuple[int, str]:
    """At a trial, each thing you found for the side you took is an argument; each against, one for the other side."""
    from .inquiry import of

    ch, st = of(play), play.state
    if not ch.get("defend") or node.id != play.saga.goal or not st.twist.get("chose"):
        return 0, ""
    found = [ch["clues"][i] for i in st.twist.get("clues", [])]
    good = sum(1 for c in found if c.get("for") == st.twist["chose"])
    bad = len(found) - good
    if not found:
        return 0, ""
    return 2 * good - 2 * bad, f"{good} thing{'s' * (good != 1)} found for them" + (f", {bad} against" if bad else "")


def after_win(play, way_text: str = "") -> list[str]:
    """Freed on a lie, or cleared when they did it."""
    from .inquiry import of

    ch, st = of(play), play.state
    d = ch.get("defend")
    if not d or st.twist.get("chose") == ch["real"]:
        return []
    st.twist.setdefault("after", []).append({"news": f"{d['name']} walked free, and it was {d['name']} who did it.", "always": True})
    return [f"But {d['name']} did it. You know it, and in time {play.saga.problem.place} will too."]


def garb(c) -> dict:
    """The garb of a people: what they wear, to pass for one of them."""
    return {"id": "garb", "rarity": "uncommon", "uses": 0, "people": c.index, "name": f"garb of the {marks.plain(str(c.name))}"}


def wearing(st, people) -> dict | None:
    return next((i for i in st.inventory if i.get("id") == "garb" and i.get("people") == people), None)


def seen_through(scene, people) -> bool:
    """Once a day in a town of theirs: do they see through it? (Stealth and Tongues; harder in a body not of theirs)."""
    st = scene.state
    key = f"masked:{people}:{st.turn // 24}"
    if key in st.claimed:
        return f"unmasked:{people}:{st.turn // 24}" in st.claimed
    st.claimed.append(key)
    c = scene.world.cultures[people] if people is not None and people < len(scene.world.cultures) else None
    s = scene.character.stats
    kin = c is not None and c.race.name == scene.character.race
    tongue = scene.knows_people(people) if hasattr(scene, "knows_people") else False
    r = rng.stream(st.event_seed, "garb", str(st.turn // 24), str(people))
    roll = r.randint(1, 20) + s.get("Stealth", 3) + s.get("Tongues", 3) + (4 if kin else -2) + (2 if tongue else 0)
    if roll < 10:
        st.claimed.append(f"unmasked:{people}:{st.turn // 24}")
        return True
    return False


def passes(scene, people) -> bool:
    """Worn and not seen through: you are one of them today."""
    return wearing(scene.state, people) is not None and not seen_through(scene, people)


def rule_garb(f, people: int) -> tuple[str, str, list]:
    """The step "Get the garb of the Q": buy it, take it from a drying line, or sew it."""
    q = _q()
    Fix, Act, Need = q.Fix, q.Act, q.Need
    towns = [x for x in f.towns_of(people) if x.pos in f.reach]
    Q = f.name(people)
    c = f.peoples[people] if people < len(f.peoples) else None
    t = min(towns, key=lambda x: (f.cost.get(x.pos, 999), str(x.name))) if towns else None
    fixes = [Fix(f"Sew yourself the garb of the {Q}", "Craft", Act("craft", "the garb"), [Need("Cloth and its colours.", q.have(("fibrous", 5), ("pigmented", 4)))])]
    if t is not None:
        n = max(1, round(5 / economy.rate(c))) if c is not None else 5
        fixes += [Fix(f"Buy the garb of the {Q} in {t.name}", "", Act("pay", str(n), t.pos, str(people))),
                  Fix(f"Take the garb of the {Q} from a drying line in {t.name}", "Stealth", Act("steal", "the garb", t.pos))]
    return f"Get the garb of the {Q}", f"Dressed as one of the {Q}, you might pass among them.", fixes


def got_garb(play, node, scene) -> list[str]:
    """The garb step done: it is in your pack."""
    c = scene.world.cultures[node.key[1]] if node.key[1] < len(scene.world.cultures) else None
    if c is None or wearing(scene.state, c.index) is not None:
        return []
    scene.state.inventory.append(garb(c))
    return [f"You have the garb of the {c.name} now: worn in their towns, you may pass for one of them."]


def status(play, scene=None) -> list[str]:
    """Where the chain of favours stands."""
    steps = (getattr(play.saga.problem, "twist", None) or {}).get("favours")
    if not steps:
        return []
    done = {n.key[1] for n in play.saga.nodes.values() if n.key[0] == "favour" and play.done(n)}
    marks_ = [f"{s['who']} {'✓' if k in done else '○'}" for k, s in enumerate(steps)]
    return [f"Favours: {' → '.join(marks_)}."]
