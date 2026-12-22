"""M28 the strange (Carlo, 2026-12-22): what is not one of us, and what we do with it.

**Talking with what is not human** (`speak`: choice kind `talk`, steps `("say", k)`, `questgen.Engine.rule_say`): a
machine, a crystal, a thinking cloud (dead worlds: `mysteries.of_world(w).strange`) or an engine that thinks itself a god
(towns of signal level) speaks by its own logic (`LOGIC`): each line it says has one right answer, the others are wrong
by its rules. The fragments of its tongue are clues (`("clue", i)`), one for each line: found, the board says which answer
fits. Answering is a choice, never a roll (`say`, from `inquiry.choose`): a wrong one ends the talk.

**Fooling a god** (`pact`, terms kind in people.py): the greatest beast of the land, called god, has a weakness read from its
life (what it eats, when it breeds, that it keeps its word): the clues find it; the trick that fits it works, the others make
it angry, and its anger stays on the planet (`after`, push `god|town`).

**Living with what was brought back** (`reborn`) and **the changed who have a voice** (`changed`): after a landing that
revived a kin (`keep` → `changes` "revived") or left a town to change (`changes` "changed"), the next landings find it
there: keep it or let it go wild; stand with the changed or with the town (side choices, inquiry.py). A town where the change
could come (a leak under a ruin, a poison near the fields) has the changed too.

**A masterwork** (`masterwork`, a project of works.py): a thing of your own hands, in parts; finished, it is yours, with its
own name (`after_win` puts it in your pack: item `masterwork`).

**Teaching** (`teach`): an apprentice learns from you, a lesson a day (each lesson is a way that ripens: timing.py), by a
day; and some troubles can be mended by teaching the folk to mend it themselves (`shape`: well, famine, cold, fever).
"""

from __future__ import annotations

import math

from . import folk, marks, rng

STORIES = {
    "speak": ("speaker", "{thing} near {place} speaks, and nobody has ever answered it in its own way.",
              "{thing} near {place} has been answered in its own tongue, and what it said is told on your ship.",
              "{thing} near {place} falls silent for good."),
    "pact": ("trickster", "{thing}, which the {P} of {place} call god, takes what it wants from them.",
             "{thing} is fooled, and leaves the {P} of {place} be.", "{thing} sees through it, and its anger is on {place}."),
    "reborn": ("keeper", "{thing}, brought back from its bones, has come down to the fields of {place}.",
               "{thing} has a place now, and {place} has made its peace with it.", "{thing} is still loose round {place}, and hungry."),
    "changed": ("keeper", "The changed of {place} have a voice, and someone has to hear it before the town decides for them.",
                "The changed of {place} have a place among their own.", "The changed of {place} are driven out."),
    "masterwork": ("master", "{place} wants {thing}, and only a master's work will do.",
                   "{thing} is done, and it is yours: they will speak of it in {place}.", "{thing} is never finished."),
    "teach": ("teacher", "{thing} of {place} must learn what you know before the day comes.",
              "{thing} of {place} knows it now, and teaches it in turn.", "{thing} of {place} did not learn it in time."),
}
NODE_KIND = {kind: "lore" for kind in STORIES} | {"say": "lore", "lesson": "people", "pact": "beast", "reborn": "beast",
                                                  "changed": "people", "teach": "people", "masterwork": "build"}
ESCALATE = {"pact": ("god", "The god of {town} was angered, and took more than ever."),
            "changed": ("exile", "The changed of {town} were driven out.")}
GROWS = {
    "speak": ["It has fallen quieter.", "Its lights come on less often."],
    "pact": ["It took a herder of {place} at dusk.", "The {P} of {place} leave it more every night."],
    "reborn": ["It took a beast from the herds of {place}.", "The {P} of {place} talk of killing it."],
    "changed": ["Stones were thrown at the changed of {place}.", "The elders of {place} have set a day to decide."],
    "masterwork": ["{place} asks after the work.", "Another master is said to be at it too."],
    "teach": ["The day draws near.", "{place} wonders whether it was worth it."],
}
FAMILY = {"speak": "old", "pact": "old", "reborn": "beast", "changed": "sick", "masterwork": "ways", "teach": "ways"}
TAGS = {  # titles.TAGS
    "speaker": ("Speaker", ("Intellect", "Hearing", "Instinct"), {"lore", "people"}, "making yourself understood by what is not like you"),
    "trickster": ("Trickster", ("Intellect", "Stealth", "Tongues"), {"beast", "people"}, "fooling what is stronger than you"),
    "keeper": ("Keeper", ("Empathy", "Calm", "Courage"), {"beast", "people"}, "living with what others fear"),
    "master": ("Master", ("Craft", "Intellect", "Endurance"), {"build"}, "making things that last"),
    "teacher": ("Teacher", ("Memory", "Empathy", "Presence"), {"people", "lore"}, "passing on what you know"),
}

# what it says, what the fragment of its tongue tells you, the right answer, two wrong ones
LOGIC = {
    "machine": [("It flashes its lights three times, and waits.", "It speaks in counts: a count is answered with the next one.",
                 "Flash your lamp four times", "Flash your lamp three times", "Stand still and wait"),
                ("A red light comes on over the door.", "Red is its word for 'not yet': you must stand still until it changes.",
                 "Stand still until the light changes", "Step through the door", "Shout to it"),
                ("It hums a long note, then a short one.", "It wants its own signal given back as it gave it.",
                 "Hum a long note, then a short one", "Hum a short note, then a long one", "Stay silent"),
                ("A panel slides open on an empty socket.", "It asks for what it lacks: something that carries its current.",
                 "Lay a wire in the socket", "Put your hand in the socket", "Close the panel")],
    "crystal": [("The crystal rings high and bright.", "It answers a high note with a low one, never with the same.",
                 "Hum a low note back", "Sing the same high note", "Clap your hands"),
                ("Its light dims slowly to nothing.", "When it dims it is listening: silence is the only answer.",
                 "Keep perfectly silent", "Speak to it gently", "Shine a light on it"),
                ("Colours run through it, red to blue.", "It counts in colours: the next after blue is violet.",
                 "Show it something violet", "Show it something red", "Show it something blue"),
                ("A crack in it sings when the wind blows.", "Its cracks are its words of pain: soothe them with something soft.",
                 "Lay something soft against the crack", "Strike it to stop the sound", "Walk away from it")],
    "cloud": [("Rain begins to fall on you alone.", "It tests you with rain: whoever stands still in it is a friend.",
               "Stand still in the rain", "Run for cover", "Light a fire against the wet"),
              ("The air grows cold and thick around you.", "Fire is its enemy: a flame is a word of war.",
               "Let the cold be, and make no fire", "Light a fire", "Wave it away"),
              ("It draws itself into a column above you.", "It wants to be shown water given freely.",
               "Pour your water out on the ground", "Drink your water", "Hide your water"),
              ("Lightning walks across it, far off.", "It speaks in thunder: count between flash and sound, and beat as many times.",
               "Count, and beat as many times", "Beat once, loudly", "Cover your ears")],
}
LOGIC["plasma"] = LOGIC["cloud"]
WHAT = {"machine": "the machine", "crystal": "the singing crystal", "cloud": "the thinking cloud", "plasma": "the lights"}
STUDY = {"machine": ("Read the marks on its casing", "Intellect", "Watch it work through a night", "Perception"),
         "crystal": ("Listen to it through a night", "Hearing", "Watch its colours change", "Perception"),
         "cloud": ("Watch its weather through a day", "Instinct", "Sit still under it", "Calm"),
         "plasma": ("Watch the lights through a night", "Perception", "Measure their hum", "Hearing")}


def _q():
    from . import questgen

    return questgen


def talk_choice(r, kind: str, at, what: str) -> dict:
    """Three lines of its talk, each with its right answer, and a fragment of its tongue for each."""
    from .inquiry import _clue_fixes

    q = _q()
    lines_ = list(LOGIC[kind])
    r.shuffle(lines_)
    look, ls, watch, ws = STUDY[kind]
    lines, clues = [], []
    for k, (said, rule, right, *wrong) in enumerate(lines_[:3]):
        opts = [{"key": "right", "label": right}, {"key": "w0", "label": wrong[0]}, {"key": "w1", "label": wrong[1]}]
        r.shuffle(opts)
        lines.append({"text": f"Answer it when {marks.uncap(said).rstrip('.')}", "about": said, "options": opts, "real": "right", "said": said})
        clues.append({"q": f"What does it mean when {marks.uncap(said).rstrip('.')}?", "a": f"{rule} ({right.lower()}).",
                      "points": f"{k}:right", "fixes": _clue_fixes(q, None, look if k % 2 == 0 else watch, ls if k % 2 == 0 else ws, at)})
    return {"kind": "talk", "text": f"Talk with {what}", "why": f"{marks.cap(what)} speaks in its own way.", "at": at,
            "options": [], "real": "", "lines": lines, "clues": clues}


def _speak_problem(f, add, kind: str, at, place: str, people=None, P=""):
    q = _q()
    Fix, Act, Need, Problem = q.Fix, q.Act, q.Need, q.Problem
    r = rng.stream(f.world.seed, "speak", place)
    what = WHAT[kind]
    ch = talk_choice(r, kind, at, what)
    add(Problem(("speak", place), f"Talk with {what} near {place}", f"{marks.cap(what)} near {place} speaks, and waits for an answer.", 0.9, [
        Fix(f"Hear what {what} has to say", "Hearing", Act("talk", what, at), [Need("First you must answer it rightly, all the way.", ("say", 2))]),
        Fix(f"Ask {what} what it wants", "Intellect", Act("talk", what, at),
            [Need("First you must answer it rightly, all the way.", ("say", 2)), Need("Only the old words reach it.", ("know", "the Ancient word"))]),
    ], twist={"choice": ch}), "speak", people, place=place, P=P, thing=what)


def dead(f) -> list:
    """On a world where nobody lives, what moves there speaks (questgen.problems, with mysteries.problems)."""
    from . import mysteries

    out = []
    w = f.world
    g = mysteries.of_world(w)
    kind = getattr(g, "strange", "") if g is not None else ""
    marks_ = sorted(f.ancient + f.stones, key=lambda lm: (f.cost.get(lm.pos, 0), lm.pos))
    if kind in LOGIC and marks_:
        lm = marks_[len(marks_) // 2]
        _speak_problem(f, lambda pr, k, p=None, **ctx: out.append((pr, k, ctx)), kind, lm.pos, str(lm.name))
    return out


def keep(pr) -> dict | None:
    """What a landing leaves that the strange grows from (scenes._settle → changes.record)."""
    if pr is None:
        return None
    if pr.key[0] == "revive":
        name = marks.plain(str(pr.text)).removeprefix("Bring ").removesuffix(" back to life")
        return {"kind": "revived", "name": name}
    if pr.key[0] == "mutation":
        return {"kind": "changed"}
    return None


def town(f, t, add, lair) -> None:
    """The strange of one town (questgen.problems, after people.town)."""
    from . import inquiry, tech, works

    q = _q()
    Fix, Act, Need, Problem, have = q.Fix, q.Act, q.Need, q.Problem, q.have
    w = f.world
    p = f.people_of(t)
    P = f.name(p)
    c = f.peoples[p] if p < len(f.peoples) else None
    lv = tech.level(c) if c is not None else 1
    r = rng.stream(w.seed, "strange", str(t.name))
    if lv >= 4 and t.kind == "town":  # an engine that thinks itself a god, and talks
        _speak_problem(f, add, "machine", t.pos, str(t.name), p, P)
    big = sorted((s for s in f.hunters if s.size == "large"), key=lambda s: s.id)
    eco = getattr(f, "eco", None)
    if big and eco is not None:  # a god of flesh, to be fooled
        sp = big[sum(map(ord, str(t.name))) % len(big)]
        name = f"the great {sp.short()}"
        ways = eco.ways.get(sp.id) if hasattr(eco, "ways") else None
        by = {s_.id: s_ for s_ in f.species}
        prey = next((by[x].short() for k_, x in getattr(ways, "eats", []) if k_ == "animal" and x in by), None) if ways else None
        prey = prey or "grazer"
        season = getattr(ways, "breeds", "") if ways else ""
        tricks = [("bait", f"Bait it with a {prey} tied out at dusk", f"It cannot pass a {prey} on the ground: it forgets everything else."),
                  ("season", f"Lure it away {('in ' + season) if season else 'when it calls for a mate'}, with a call like its own",
                   "When it breeds it follows any call like its own."),
                  ("word", "Promise it a tribute it will never get", "It keeps every bargain made to it, and believes every one.")]
        real = r.choice(tricks)[0]
        hunter = next((x for x in folk.town_folk(w, t) if x.role in ("hunter", "herder")), None)
        keeper = next((x for x in folk.town_folk(w, t) if x.role in ("keeper", "healer", "elder")), None)
        opts = [{"key": k, "label": label, "name": "", "slight": None} for k, label, _why in tricks]
        r.shuffle(opts)
        why = {k: y for k, _l, y in tricks}
        others = [k for k, _l, _y in tricks if k != real]
        lair_at = lair(sp) or t.pos
        clues = [{"q": f"What does {name} want above all?", "a": why[real], "points": real,
                  "fixes": inquiry._clue_fixes(q, hunter, f"Watch {name} from cover", "Stealth", lair_at)},
                 {"q": f"What has failed against {name} before?", "a": f"The {P} tried that before: {marks.uncap({k: l for k, l, _y in tricks}[others[0]])}. It did not work.",
                  "clears": others[0], "fixes": inquiry._clue_fixes(q, keeper, "Read the old songs of it", "Memory", t.pos)},
                 {"q": f"What does {name} never fall for?", "a": f"Nobody has ever fooled it that way: {marks.uncap({k: l for k, l, _y in tricks}[others[1]])}.",
                  "clears": others[1], "fixes": inquiry._clue_fixes(q, None, "Read the ground round its lair", "Perception", lair_at)}]
        from .people import _terms

        ch = _terms(lair_at, f"Find how to fool {name}", f"The {P} say {name} is a god; a god can be fooled, if you know how.", opts, real, clues)
        ch["god"] = name
        add(Problem(("pact", t.name), f"Fool {name}, god of {t.name}", f"The {P} of {t.name} give {name} what it wants.", 0.8, [
            Fix(f"Spring the trick on {name}", "Courage", Act("trick", name, lair_at), [Need("First you must know how to fool it.", ("terms",)),
                                                                                         Need("A smell it will follow.", have(("scented", 5)))]),
            Fix("Keep your nerve and see the trick through", "Calm", Act("trick", name, lair_at), [Need("First you must know how to fool it.", ("terms",)),
                                                                                                    Need(f"The {P} must trust you with their god.", ("trust", p))]),
        ], twist={"choice": ch}), "pact", p, place=t.name, P=P, thing=name)
    near = [ch_ for ch_ in getattr(w, "changes", []) if math.dist(ch_["pos"], t.pos) <= 2]
    revived = next((x for x in near if x["kind"] == "revived"), None)
    if revived is not None:  # what was brought back, come down to the fields
        nm = revived.get("name", "the old one")
        ch = {"kind": "side", "text": f"Choose what becomes of {nm}", "why": f"Some of {t.name} want {nm} kept; some want it gone.", "at": t.pos,
              "options": [{"key": "a", "label": f"Keep {nm} near {t.name}", "text": f"Keep {nm}", "about": f"{nm} stays, penned and fed.",
                           "act": f"Say {nm} stays", "shift": {str(p): 0}, "news": f"{nm} lives in a pen by {t.name}, fed from its herds."},
                          {"key": "b", "label": f"Let {nm} go wild", "text": f"Let {nm} go wild", "about": f"{nm} goes back to the wild, far from the fields.",
                           "act": f"Say {nm} goes", "shift": {str(p): 0}, "news": f"{nm} walks the wild land again, far from {t.name}."}], "clues": []}
        add(Problem(("reborn", t.name), f"Settle what becomes of {nm}", f"{nm} has come down to the fields of {t.name}.", 1.2, [
            Fix(f"Build {nm} a pen beyond the fields", "Craft", Act("build", "a pen", t.pos), [Need(f"You must choose to keep {nm}.", ("chose", "a")),
                                                                                                 Need("Posts that hold it.", have(("hard", 6), ("dense", 4)))]),
            Fix(f"Lead {nm} up into the wild", "Instinct", Act("lead", nm, t.pos), [Need(f"You must choose to let {nm} go.", ("chose", "b")),
                                                                                    Need("Something it will follow.", have(("scented", 5)))]),
        ], twist={"choice": ch}), "reborn", p, place=t.name, P=P, thing=nm)
    ruin = f.nearest(f.ancient, t.pos)
    toxic = [pl for pl in f.plants_near(t.pos, 3) if not pl.edible]
    if any(x["kind"] == "changed" for x in near) or (t.kind == "town" and (toxic or (ruin is not None and math.dist(ruin.pos, t.pos) <= 6))):
        one = next((x for x in folk.town_folk(w, t) if x.role not in ("elder",)), None)
        if one is not None:  # the changed have a voice
            nm = str(one.name)
            ch = {"kind": "side", "text": f"Choose whom you stand with in {t.name}", "why": f"{nm} is one of the changed, and speaks for them.", "at": t.pos,
                  "options": [{"key": "a", "label": f"Stand with {nm} and the changed", "text": "Stand with the changed", "about": f"{nm} asks only to stay as they are, among their own.",
                               "act": f"Give {nm} your word", "shift": {}, "news": f"The changed of {t.name} were let stay as they are, with you speaking for them."},
                              {"key": "b", "label": "Stand with the town against the change", "text": "Stand with the town", "about": f"The town wants the change undone, in {nm} too.",
                               "act": "Give the elders your word", "shift": {}, "trust": p, "news": f"The changed of {t.name} were cured, whether they wanted it or not."}],
                  "clues": []}
            add(Problem(("changed", t.name), f"Hear the changed of {t.name}", f"The changed of {t.name}, {nm} among them, have a voice.", 0.8, [
                Fix(f"Speak for {nm} and the changed before the elders", "Presence", Act("talk", "the elders", t.pos),
                    [Need("You must stand with the changed.", ("chose", "a")), Need(f"In the {P} tongue.", ("know", f"tongue:{p}"))]),
                Fix("Hide the changed where nobody will look", "Stealth", Act("tend", "the changed", t.pos),
                    [Need("You must stand with the changed.", ("chose", "a")), Need("Something to hide them under.", have(("soft", 5)))]),
                Fix(f"Brew what undoes the change, {nm} first", "Intellect", Act("bring", "the cure", t.pos),
                    [Need("You must stand with the town.", ("chose", "b")), Need("It must heal deep.", have(("healing", 7)))]),
            ], twist={"choice": ch}), "changed", p, place=t.name, P=P, thing=nm)
    if t.kind == "town":  # a masterwork for the town
        thing, mats = r.choice([
            (f"the great bell of {t.name}", [("the bronze", "Bronze that rings true.", have(("resonant", 7), ("dense", 4)), "Craft"),
                                              ("the yoke", "A yoke that holds its weight.", have(("hard", 6)), "Vigor")]),
            (f"the lens of {t.name}", [("the glass", "Glass without a flaw.", have(("glowing", 5), ("hard", 5)), "Craft"),
                                        ("the frame", "A frame that does not bend.", have(("dense", 5), ("hard", 6)), "Intellect")]),
            (f"the tapestry of {t.name}", [("the thread", "Thread that does not break.", have(("fibrous", 7)), "Craft"),
                                            ("the dyes", "Colours that do not fade.", have(("pigmented", 7)), "Perception")]),
        ])
        plist = works.parts(f, t, thing, t.pos, mats, hands=True, sum_worth=0, labour=True)
        add(Problem(("masterwork", t.name), f"Make {thing}", f"{t.name} wants {thing}, a master's work.", 0.7,
                    [works.finish(thing, "Craft", t.pos, plist)], twist=works.project(thing, t.pos, plist, "", masterwork=thing)),
            "masterwork", p, place=t.name, P=P, thing=thing)
    learner = next((x for x in folk.town_folk(w, t) if x.role in ("healer", "smith", "keeper", "trader")), None)
    if learner is not None and t.kind == "town":  # an apprentice, a lesson a day
        nm = str(learner.name)
        topics = [("the signs of the land", "Instinct"), ("the old words", "Memory"), ("the ways of the market", "Presence")]
        r.shuffle(topics)
        lessons = []
        for k, (topic, stat) in enumerate(topics):
            prev = [Need(f"{nm} must learn the lesson before.", ("lesson", k - 1))] if k else []
            lessons.append({"text": f"Teach {nm} {topic}", "about": f"{marks.cap(learner.label())} must learn {topic}.",
                            "fixes": [Fix(f"Teach {nm} {topic}, a day of it", stat, Act("teach", topic, t.pos, learner.id), prev, ripen=1),
                                      Fix(f"Show {nm} {topic} by doing it", "Empathy", Act("teach", topic, t.pos, learner.id), prev, ripen=1)]})
        add(Problem(("teach", t.name), f"Teach {learner.label()} what you know", f"{nm} of {t.name} must learn it in time.", 0.7, [
            Fix(f"Let {nm} show the town what they learnt", "Presence", Act("talk", "the town", t.pos), [Need(f"{nm} must learn it all first.", ("lesson", 2))]),
        ], twist={"lessons": lessons, "days": 10, "until": "before the day they must show it"}), "teach", p, place=t.name, P=P, thing=nm)


TEACH = {"well": ("Teach the folk of {t} to filter their own water", "Empathy"),
         "famine": ("Teach the folk of {t} to store their grain against the bad years", "Memory"),
         "cold": ("Teach the folk of {t} to build for the cold", "Craft"),
         "fever": ("Teach the healers of {t} what you know of the fever", "Intellect")}


def shape(f, pr) -> None:
    """Old troubles that can be mended by teaching the folk to mend them themselves (a slow way)."""
    q = _q()
    if pr.key[0] not in TEACH:
        return
    at = next((fx.act.pos for fx in pr.fixes if fx.act.pos), None)
    if at is None:
        return
    text, stat = TEACH[pr.key[0]]
    t = next((x for x in f.towns if x.pos == at), None)
    p = f.people_of(t) if t is not None else None
    needs = [q.Need("They must trust you to learn from you.", ("trust", p))] if p is not None else []
    pr.fixes.append(q.Fix(text.format(t=marks.plain(str(pr.place or "the town"))), stat, q.Act("teach", "the folk", at), needs, ripen=3))


# --- play ----------------------------------------------------------------------------------------------------------------

def of(play) -> dict:
    ch = (getattr(play.saga.problem, "twist", None) or {}).get("choice") or {}
    return ch if ch.get("kind") == "talk" else {}


def line(play, node) -> dict:
    return of(play)["lines"][node.key[1]]


def say(play, node, i: int, scene) -> list[str]:
    """An answer given: right, it goes on; wrong, it falls silent."""
    st = play.state
    ln = line(play, node)
    opt = ln["options"][i]
    if opt["key"] == ln["real"]:
        st.saga_cleared.append(node.id)
        st.twist.setdefault("said", []).append(node.key[1])
        return [f"You {marks.uncap(opt['label'])}. It answers: it has understood you."] + play._opened(node, scene)
    for k in range(len(node.ways)):
        if f"{node.id}:{k}" not in st.saga_closed_ways:
            st.saga_closed_ways.append(f"{node.id}:{k}")
    st.twist["accused"] = "wrong"
    st.twist.setdefault("after", []).append({"news": "What spoke there fell silent when it was answered wrongly.", "always": True})
    return [f"You {marks.uncap(opt['label'])}. It goes dark, and does not speak again."]


def board(play, scene=None) -> list[str]:
    """Which answers the fragments you found point to."""
    ch, st = of(play), play.state
    if not ch:
        return []
    found = [ch["clues"][i] for i in st.twist.get("clues", [])]
    known = {int(c["points"].split(":")[0]) for c in found}
    said = set(st.twist.get("said", []))
    parts = []
    for k, ln in enumerate(ch["lines"]):
        if k in said:
            continue
        right = next(o for o in ln["options"] if o["key"] == ln["real"])
        if k in known:
            parts.append(f"{marks.uncap(right['label'])}: the clues point to it")
    left = len(ch["lines"]) - len(said)
    if not parts:
        return [f"What to put to them: {left} answer{'s' * (left != 1)} to give; nothing you found yet says which."]
    return ["What to put to them: " + "; ".join(parts) + "."]


def bonus(play, node) -> tuple[int, str]:
    return 0, ""


def after_win(play, scene) -> list[str]:
    """A masterwork finished is yours."""
    tw = getattr(play.saga.problem, "twist", None) or {}
    name = tw.get("masterwork")
    if not name:
        return []
    hasty = any(v == 2 for v in play.state.twist.get("parts", {}).values())
    well = sum(1 for v in play.state.twist.get("parts", {}).values() if v == 4)
    rarity = ["uncommon", "rare", "epic", "legendary"][min(3, (0 if hasty else 1) + well)]
    scene.state.inventory.append({"id": "masterwork", "rarity": rarity, "uses": 0, "name": marks.plain(str(name))})
    return [f"{marks.cap(name)} is yours, a work of your own hands ({rarity})."]


def status(play, scene=None) -> list[str]:
    """Lessons learnt."""
    ls = (getattr(play.saga.problem, "twist", None) or {}).get("lessons")
    if not ls:
        return []
    done = sum(1 for n in play.saga.nodes.values() if n.key[0] == "lesson" and play.done(n))
    return [f"Lessons learnt: {done} of {len(ls)}."]


def fool(play, node, opt, scene) -> list[str]:
    """The trick chosen against a god: the one that fits its life works; the others it sees through."""
    from .inquiry import of

    ch, st = of(play), play.state
    if opt["key"] == ch["real"]:
        st.saga_cleared.append(node.id)
        st.twist["chose"] = opt["key"]
        return [f"That is it: {marks.uncap(opt['label'])}. Everything you found says {ch['god']} will fall for it."] + play._opened(node, scene)
    for k in range(len(node.ways)):
        if f"{node.id}:{k}" not in st.saga_closed_ways:
            st.saga_closed_ways.append(f"{node.id}:{k}")
    pr = play.saga.problem
    st.twist.setdefault("after", []).append({"news": f"Someone tried to fool {marks.plain(str(ch['god']))}, and it saw through it: it is angrier than ever.",
                                             "push": "|".join(("god", marks.plain(str(pr.key[-1])))), "always": True})
    return [f"You {marks.uncap(opt['label'])}. {marks.cap(ch['god'])} sees through it, and turns on the town in its anger.",
            "Nobody will let you try again."]
