"""M24 choices and what you find out before you make them (Carlo, 2026-12-21, "Parti con M24", from docs/quest-proposal.md):
the pieces 5 and 6 of the proposal: suspects and two truths, sides and dilemmas.

One piece of the quest engine does all four: a **choice** (`Problem.twist["choice"]`). It is a step of the quest made of
options, each a way with no roll: you decide. The goal's ways need what you decided, so a choice closes ways and opens others;
what you chose stays with the planet. Before you choose you can find things out: **clues** (steps `("clue", i)`, always open
until you choose, each tried by asking someone who would know or looking where it happened) tell you which option is true.

- Suspects (`kind` "suspect"): who did it is one of three or four real persons of the town and the next (folk.py). One step,
  `("culprit",)`, has an "Accuse X" way for each. Clues clear the innocent (where they were that night, and who saw them)
  and point at the one (what they left behind, that only they would want). The right name and the goal's ways open; a wrong
  one and the innocent pays, their people think worse of you, and the one who did it is gone: the step is lost.
- Two truths ("truth"): a thing with a plain cause and a strange one. A step for each (`("chose", key)`): believe it is
  this. The goal's ways act on what you believe. The world has a truth of its own (`real`); most clues point to it, one does
  not. Win on the wrong belief and it is not over: the planet keeps it ("it was not what you thought").
- Sides ("side"): two parties, each offering what it has (their trust, their help). Choosing one wins that and loses the other:
  standing up and down (deeds.shift), the other's way closed, kept on the planet.
- A dilemma ("dilemma"): only one of two can be saved. What you did not save is lost, and grows into a trouble of its own
  on the planet (`deeds.settle_site` from `state.settled["chose"]`).

`town(f, t, add, lair)` gives the troubles that come as a choice (murder, haunting, vanished, succession, border, dam); `shape`
gives the stolen relic its suspects. `STORIES`, `NODE_KIND`, `ESCALATE`, `GROWS`, `FAMILY` are merged like those of perils.py.
The run keeps the clues found and the choice made in `RunState.twist` (`clues`, `chose`, `after`).
"""

from __future__ import annotations

import math

from . import folk, marks, rng

# kind -> (title tag, stake, win, lose)
STORIES = {
    "murder": ("unmasker", "{thing} of {place} was found dead by the well; the {P} look at each other and say nothing.",
               "The one who killed {thing} answers for it before the elders of {place}. The {P} can look each other in the eye again.",
               "Nobody answers for {thing}. {place} locks its doors at night now, and every neighbour is a stranger."),
    "haunting": ("seeker", "Something walks the halls of {thing} near {place} at night; the {P} will not go there after dark.",
                 "The halls of {thing} are quiet. The {P} of {place} go there by day, and some by night.",
                 "The halls of {thing} keep what walks there. {place} moves its herds away from them."),
    "vanished": ("seeker", "A party of the {P} of {place} went out to {thing} and never came back; nobody agrees on what took them.",
                 "Those who vanished come home to {place}, or their kin know at last where they are.",
                 "Those who went to {thing} stay gone. {place} adds their names to the songs of the lost."),
    "succession": ("peacemaker", "The elder of {place} is dead, and two heirs claim the seat; the {P} are splitting into two towns in one.",
                   "{place} has one elder again, and one town; those who lost the seat swallow it.",
                   "{place} has two elders and two councils, and the street between them is a border now."),
    "border": ("peacemaker", "The {P} and the {Q} both claim the {thing} between their towns; there has been a death there already.",
               "The {thing} has its bounds, marked in stone. Not everyone likes where they run, but they hold.",
               "The {thing} stays a place where people of both peoples die."),
    "dam": ("warden", "The {thing} is rising behind its old bank above {place}; when it breaks, the water will take one side of the valley or the other.",
            "The water goes where you sent it. {place} stands, and the valley remembers what it cost.",
            "The bank breaks where nobody chose, and the water takes both sides of the valley."),
}
NODE_KIND = {"murder": "people", "haunting": "lore", "vanished": "lore", "succession": "people", "border": "people", "dam": "river",
             "culprit": "people", "chose": "people", "clue": "lore"}
ESCALATE = {"murder": ("exile", "Nobody answered for the killing in {town}: the family they blamed was driven out."),
            "succession": ("exile", "The heir who lost the seat of {town} was driven out with their people."),
            "dam": ("famine", "The water of the broken bank took the fields round {town}.")}
GROWS = {  # changes.grows: {place}, {P}
    "murder": ["The {P} of {place} have stopped talking to their neighbours.", "Someone's house in {place} was burned: they say it was the killer's."],
    "haunting": ["A herder who went near the halls by night has not come back.", "The {P} of {place} hang charms on every door."],
    "vanished": ["A second party went looking, and came back with less than they took.", "The {P} of {place} have begun to mourn."],
    "succession": ["The two councils of {place} met on the same night, and came to blows.", "Half of {place} no longer pays the other half."],
    "border": ["Another man died at the bounds.", "Both peoples have sent armed men to the bounds."],
    "dam": ["The water is a hand from the top of the bank.", "The bank weeps through its stones now."],
}
FAMILY = {"murder": "ways", "haunting": "old", "vanished": "old", "succession": "ways", "border": "ways", "dam": "water-land"}

WHERE = {  # where an innocent was that night, by their trade
    "elder": "in the hall of the elders, with the council", "healer": "sitting up with a sick child",
    "hunter": "out on the hills after game", "herder": "out with the herds", "ferryman": "at the crossing, with travellers",
    "trader": "on the road, with a caravan", "keeper": "in the hall of songs", "smith": "at the forge, with the fire going",
}
ACCUSE_STAT = {"proud": "Presence", "stubborn": "Presence", "greedy": "Intellect"}


def _q():
    from . import questgen

    return questgen


# --- the troubles that come as a choice ------------------------------------------------------------------------------

def _clue_fixes(q, ask, look: str, stat: str, pos, first=()) -> list:
    """How a clue is found: asking someone who would know, or looking for yourself."""
    out = []
    if ask is not None:
        how = "Presence" if ask.temper in ("proud", "stubborn", "greedy") else "Empathy"
        out.append(q.Fix(f"Ask {ask.label()}", how, q.Act("talk", str(ask.name), ask.pos, ask.id), list(first)))
    out.append(q.Fix(look, stat, q.Act("search", "the signs", pos), list(first)))
    return out


def _suspects(f, t, r, n: int = 4) -> list:
    """Three or four persons of the town and the next who could have done it (not the elder, who asks you)."""
    w = f.world
    near = sorted((x for x in f.towns if x is not t), key=lambda x: (math.dist(x.pos, t.pos), str(x.name)))[:1]
    pool = [p for x in [t] + near for p in folk.town_folk(w, x) if p.role != "elder"]
    r.shuffle(pool)
    return pool[:n] if len(pool) >= 3 else []


def suspect_choice(f, t, r, what: str, scene_pos, verb: str = "did it") -> dict | None:
    """The suspects of a deed, the one who did it, and the clues that tell them apart."""
    q = _q()
    sus = _suspects(f, t, r)
    if not sus:
        return None
    culprit = r.randrange(len(sus))
    c = sus[culprit]
    others = [s for i, s in enumerate(sus) if i != culprit]
    w = f.world
    town_folk = [p for x in f.towns for p in folk.town_folk(w, x) if math.dist(x.pos, t.pos) <= 14]
    witnesses = [p for p in town_folk if all(p.id != s.id for s in sus)]
    clues = []
    for s in others:  # where the innocent were
        wit = next((p for p in witnesses if p.town == s.town and p.id != s.id), witnesses[0] if witnesses else None)
        where = WHERE.get(s.role, "at home, with their kin")
        seen = f"; {wit.name} was with them" if wit is not None else ""
        clues.append({"q": f"Where was {s.name} that night?", "a": f"{s.name} was {where}{seen}. It was not {s.name}.",
                      "clears": f"s{sus.index(s)}",
                      "fixes": _clue_fixes(q, wit, f"Look into {s.name}'s story", "Perception", s.pos)})
    if all(s.want != c.want for s in others):
        trace = f"something {c.want}, the kind of thing {c.name} is known to want"
    elif all((s.job or s.role) != (c.job or c.role) for s in others):
        trace = f"the mark of a {c.job or c.role}'s tools, and {c.name} is the only {c.job or c.role} among them"
    else:
        trace = f"the trace of someone who {folk.TEMPERS[c.temper]}, as {c.name} does"
    sharp = next((p for p in witnesses if p.role in ("hunter", "healer", "keeper")), None)
    clues.append({"q": f"What did the one who {verb} leave behind?", "a": f"Whoever {verb} left {trace}.", "points": f"s{culprit}",
                  "fixes": _clue_fixes(q, sharp, "Search where it happened", "Smell" if r.random() < 0.5 else "Perception", scene_pos)})
    r.shuffle(clues)
    options = [{"key": f"s{i}", "label": f"Accuse {s.name}, the {s.job or s.role} of {s.town}", "name": str(s.name),
                "people": s.people, "person": s.id} for i, s in enumerate(sus)]
    return {"kind": "suspect", "text": f"Find who {verb}", "why": f"One of them {verb}: {', '.join(str(s.name) for s in sus)}.",
            "at": t.pos, "options": options, "real": f"s{culprit}", "clues": clues, "what": what}


def _truth(r, at, plain: dict, strange: dict, clues_plain: list, clues_strange: list, text: str, why: str) -> dict:
    """Two truths: what the world really is decides which clues you will find more of."""
    real = "plain" if r.random() < 0.5 else "strange"
    plain["key"], strange["key"] = "plain", "strange"
    pick = (clues_plain[:2] + clues_strange[:1]) if real == "plain" else (clues_plain[:1] + clues_strange[:2])
    r.shuffle(pick)
    return {"kind": "truth", "text": text, "why": why, "at": at, "options": [plain, strange], "real": real, "clues": pick}


def town(f, t, add, lair) -> None:
    """The troubles of one town that come as a choice (questgen.problems, after twists.town)."""
    q = _q()
    Fix, Act, Need, Problem, have = q.Fix, q.Act, q.Need, q.Problem, q.have
    w = f.world
    p = f.people_of(t)
    P = f.name(p)
    n = len(f.peoples)
    o = (p + 1) % n if n else p
    Q = f.name(o)
    c = f.peoples[p] if p < len(f.peoples) else None
    lang = getattr(c, "language", None)
    r = rng.stream(w.seed, "inquiry", str(t.name))

    def person() -> str:
        return marks.cap(lang.name(r, 2, 3)) if lang is not None else "Ama"

    victim = person()  # a killing: the suspects are real folk of the town and the next
    ch = suspect_choice(f, t, r, "the killer", t.pos, f"killed {victim}")
    if ch is not None:
        add(Problem(("murder", t.name), f"Find who killed {victim} of {t.name}", f"{victim} of {t.name} was found dead, and the {P} suspect each other.", 1.0, [
            Fix("Bring the killer before the elders", "Presence", Act("talk", "the elders", t.pos), [Need("First you must know who it was.", ("culprit",)), Need(f"The {P} must trust you.", ("trust", p))]),
            Fix("Take the killer yourself", "Vigor", Act("fight", "the killer", t.pos), [Need("First you must know who it was.", ("culprit",)), Need("Bonds to hold them.", have(("fibrous", 5), ("elastic", 3)))]),
        ], twist={"choice": ch}), "murder", p, place=t.name, P=P, thing=victim)
    hall = f.nearest(f.fallen + f.ancient, t.pos)
    if hall is not None and 4 <= math.dist(hall.pos, t.pos) <= 12:  # a haunting: a beast in the halls, or the dead
        beasts = sorted((s for s in f.hunters if w.biome_at(*hall.pos) in s.biomes), key=lambda s: s.id) or sorted(f.hunters, key=lambda s: s.id)
        dead_people = getattr(hall, "culture", None)
        dead_people = dead_people if isinstance(dead_people, int) and dead_people < n else p
        hunter = next((x for x in folk.town_folk(w, t) if x.role in ("hunter", "herder")), None)
        keeper = next((x for x in folk.town_folk(w, t) if x.role in ("keeper", "healer", "elder")), None)
        if beasts:
            sp = beasts[0]
            plain = {"label": f"Believe it is a {sp.short()} denned in the halls", "text": f"Believe a {sp.short()} walks the halls",
                     "about": f"A {sp.short()} could den in those halls, and come out to hunt by night.", "act": f"Take it for a {sp.short()}",
                     "believe": f"a {sp.short()} denned in the halls", "news": f"The halls of {hall.name} were cleared of a {sp.short()}."}
            strange = {"label": f"Believe it is the dead of {hall.name}", "text": f"Believe the dead of {hall.name} walk",
                       "about": "The keepers say the dead of that place were never sung to rest.", "act": "Take it for the restless dead",
                       "believe": f"the dead of {hall.name}", "news": f"The dead of {hall.name} were sung to rest."}
            cp = [{"q": f"What leaves marks in the dust of {hall.name}?", "a": f"Clawed tracks in the dust of the halls, and bones gnawed clean: a {sp.short()} dens there.",
                   "for": "plain", "fixes": _clue_fixes(q, None, f"Look for tracks in {hall.name}", "Perception", hall.pos)},
                  {"q": "Has anything been taken near the halls?", "a": f"The herds near {hall.name} lose a beast every few nights, dragged off toward the halls.",
                   "for": "plain", "fixes": _clue_fixes(q, hunter, "Watch the halls from outside through a night", "Calm", hall.pos)}]
            cs = [{"q": f"What do the old songs say of {hall.name}?", "a": f"The songs say the dead of {hall.name} were never sung to rest, and that they walk when the moon is dark.",
                   "for": "strange", "fixes": _clue_fixes(q, keeper, f"Read the old marks on the walls of {hall.name}", "Memory", hall.pos)},
                  {"q": "What does it feel like inside the halls at night?", "a": "There is cold in the halls that moves along the old walls, and no tracks at all where it has been.",
                   "for": "strange", "fixes": _clue_fixes(q, None, "Spend an hour in the halls after dark", "Instinct", hall.pos)}]
            ch = _truth(r, t.pos, plain, strange, cp, cs, f"Decide what walks in {hall.name}", "The hunters and the keepers do not agree on what it is.")
            add(Problem(("haunting", str(hall.name)), f"End the haunting of {hall.name}", f"Something walks the halls of {hall.name} by night.", 0.9, [
                Fix("Smoke the beast out of the halls", "Courage", Act("burn", "the den", hall.pos), [Need("You must believe it is a beast.", ("chose", "plain")), Need("Smoke that drives it out.", have(("flammable", 5), ("scented", 3)))]),
                Fix(f"Sing the dead of {hall.name} to rest", "Tongues", Act("talk", "the dead", hall.pos), [Need("You must believe it is the dead.", ("chose", "strange")), Need("Their own tongue.", ("know", f"tongue:{dead_people}"))]),
            ], twist={"choice": ch}), "haunting", p, place=t.name, P=P, thing=str(hall.name))
    door = f.nearest(f.ancient, t.pos)
    big = sorted((s for s in f.hunters if s.size in ("medium", "large")), key=lambda s: s.id)
    if door is not None and big and 5 <= math.dist(door.pos, t.pos) <= 14:  # a party gone: a beast took them, or the door did
        sp = big[0]
        hunter = next((x for x in folk.town_folk(w, t) if x.role in ("hunter", "herder")), None)
        keeper = next((x for x in folk.town_folk(w, t) if x.role in ("keeper", "elder", "healer")), None)
        plain = {"label": f"Believe a {sp.short()} took them", "text": f"Believe a {sp.short()} took them",
                 "about": f"A {sp.short()} hunts the land round {door.name}.", "act": "Take it for a beast's work",
                 "believe": f"a {sp.short()} took them", "news": f"The {sp.short()} that took the lost party of {t.name} was found."}
        strange = {"label": f"Believe they went through the door of {door.name}", "text": f"Believe they went through the door of {door.name}",
                   "about": "The Ancients' door there is said to open, now and then, for those who stand before it.", "act": "Take it for the door's work",
                   "believe": f"the door of {door.name}", "news": f"Those lost at {door.name} came back through the Ancients' door."}
        cp = [{"q": "Where did their tracks end?", "a": f"Their tracks end in trampled ground and blood, and the prints of a {sp.short()} go off from there.",
               "for": "plain", "fixes": _clue_fixes(q, hunter, "Follow their tracks out of town", "Instinct", door.pos)},
              {"q": f"Is there a {sp.short()} about?", "a": f"A {sp.short()} has been seen near {door.name} this season, bolder than its kind.",
               "for": "plain", "fixes": _clue_fixes(q, None, f"Look for signs of a {sp.short()} near {door.name}", "Perception", door.pos)}]
        cs = [{"q": f"What is there before the door of {door.name}?", "a": f"Their packs lie neatly before the door of {door.name}, and their footprints go up to it and stop.",
               "for": "strange", "fixes": _clue_fixes(q, None, f"Search before the door of {door.name}", "Perception", door.pos)},
              {"q": "Has the door ever opened before?", "a": f"In the old songs the door of {door.name} opens once a generation, and gives back what it takes.",
               "for": "strange", "fixes": _clue_fixes(q, keeper, "Read what the stones say of the door", "Memory", door.pos)}]
        ch = _truth(r, t.pos, plain, strange, cp, cs, f"Decide what took the lost of {t.name}", "Some say a beast, some say the Ancients' door.")
        add(Problem(("vanished", t.name), f"Find the party lost near {door.name}", f"A party of {t.name} went out toward {door.name} and never came back.", 0.9, [
            Fix(f"Hunt the {sp.short()} to its lair and bring back who is left", "Courage", Act("fight", f"the {sp.short()}", door.pos),
                [Need("You must believe it was a beast.", ("chose", "plain")), Need("You must find its lair.", ("lair", sp.id))]),
            Fix(f"Open the door of {door.name} and call them back", "Memory", Act("read", "the door", door.pos),
                [Need("You must believe it was the door.", ("chose", "strange")), Need("Only the Ancients' word opens it.", ("know", "the Ancient word"))]),
        ], twist={"choice": ch}), "vanished", p, place=t.name, P=P, thing=str(door.name))
    if t.kind == "town" and n >= 2:  # two heirs: the old ways, or the match with the other people
        old, young = person(), person()
        ch = {"kind": "side", "text": f"Choose who takes the seat of {t.name}", "why": f"{old} keeps the old ways; {young} would marry into the {Q}.",
              "at": t.pos, "options": [
                  {"key": "a", "label": f"Stand for {old}", "text": f"Stand for {old}, heir of the old ways", "about": f"{old} has the elders behind them.",
                   "act": f"Give {old} your word", "shift": {str(p): 1, str(o): -1}, "trust": p,
                   "news": f"{old} took the seat of {t.name}, with your word behind them."},
                  {"key": "b", "label": f"Stand for {young}", "text": f"Stand for {young}, who would bind {t.name} to the {Q}",
                   "about": f"{young} has the young of the town behind them, and the {Q}.", "act": f"Give {young} your word",
                   "shift": {str(o): 1, str(p): -1}, "trust": o, "news": f"{young} took the seat of {t.name}, and married into the {Q}."}],
              "clues": []}
        add(Problem(("succession", t.name), f"Settle who leads {t.name}", f"The elder of {t.name} is dead, and {old} and {young} both claim the seat.", 0.8, [
            Fix(f"Seat {old} by the old rite", "Memory", Act("talk", "the council", t.pos), [Need(f"You must stand for {old}.", ("chose", "a")), Need(f"The rite is in the {P} tongue.", ("know", f"tongue:{p}"))]),
            Fix(f"Seat {young} with the blessing of the {Q}", "Presence", Act("talk", "the council", t.pos), [Need(f"You must stand for {young}.", ("chose", "b")), Need(f"The {Q} must trust you.", ("trust", o))]),
        ], twist={"choice": ch}), "succession", p, place=t.name, P=P, Q=Q)
    rival = next((x for x in sorted(f.towns, key=lambda x: (math.dist(x.pos, t.pos), str(x.name)))
                  if x is not t and f.people_of(x) != p and math.dist(x.pos, t.pos) <= 16), None)
    if rival is not None and str(t.name) < str(rival.name):  # land between two peoples (once a pair)
        rp = f.people_of(rival)
        mid = ((t.pos[0] + rival.pos[0]) // 2, (t.pos[1] + rival.pos[1]) // 2)
        spot = min((x for x in f.reach if math.dist(x, mid) <= 4), key=lambda x: (math.dist(x, mid), x), default=None)
        if spot is not None:
            land = "spring" if any(math.dist(spot, x) <= 2 for x in w.river_at) else "valley"
            R = f.name(rp)
            ch = {"kind": "side", "text": f"Choose whose the {land} is", "why": f"Both the {P} of {t.name} and the {R} of {rival.name} say it was theirs first.",
                  "at": spot, "options": [
                      {"key": "a", "label": f"Side with the {P}", "text": f"Side with the {P} of {t.name}", "about": f"The {P} offer you their trust, and a place at their fires.",
                       "act": f"Tell the {P} the {land} is theirs", "shift": {str(p): 1, str(rp): -1}, "trust": p,
                       "news": f"The {land} between {t.name} and {rival.name} was given to the {P}."},
                      {"key": "b", "label": f"Side with the {R}", "text": f"Side with the {R} of {rival.name}", "about": f"The {R} offer you their trust, and the old road through their land.",
                       "act": f"Tell the {R} the {land} is theirs", "shift": {str(rp): 1, str(p): -1}, "trust": rp,
                       "news": f"The {land} between {t.name} and {rival.name} was given to the {R}."}], "clues": []}
            add(Problem(("border", t.name, str(rival.name)), f"Settle the {land} between {t.name} and {rival.name}",
                        f"The {P} and the {R} both claim the {land} between their towns.", 0.8, [
                Fix(f"Mark the bounds for the {P}", "Craft", Act("build", "the bound-stones", spot), [Need(f"You must side with the {P}.", ("chose", "a")), Need("Stones that last.", have(("hard", 6), ("dense", 4)))]),
                Fix(f"Witness the {R}'s claim before both elders", "Presence", Act("talk", "both elders", spot), [Need(f"You must side with the {R}.", ("chose", "b")), Need(f"In the {P} tongue too.", ("know", f"tongue:{p}"))]),
            ], twist={"choice": ch}), "border", p, place=t.name, P=P, Q=R, thing=land)
    rivers = sorted({w.river_at[x].name for x in f.near_tiles(t.pos, 3) if x in w.river_at})
    other = next((x for x in sorted(f.towns, key=lambda x: (math.dist(x.pos, t.pos), str(x.name))) if x is not t and math.dist(x.pos, t.pos) <= 14
                  and any(x2 in w.river_at and w.river_at[x2].name in rivers for x2 in f.near_tiles(x.pos, 3))), None)
    if other is not None and str(t.name) < str(other.name):  # a bank about to break: one side of the valley or the other
        rv = next(w.river_at[x2].name for x2 in f.near_tiles(other.pos, 3) if x2 in w.river_at and w.river_at[x2].name in rivers)
        bank = next((x for x in sorted(f.near_tiles(t.pos, 4)) if x in w.river_at and w.river_at[x].name == rv and x in f.reach), t.pos)
        op = f.people_of(other)
        ch = {"kind": "dilemma", "text": f"Choose which side of the {rv} the water takes", "why": "There is no way to save both: the bank must break toward one side.",
              "at": bank, "options": [
                  {"key": "a", "label": f"Save {t.name}", "text": f"Save {t.name}: the water takes the fields of {other.name}",
                   "about": f"{t.name} stands; {other.name} loses its fields and its harvest.", "act": f"Choose {t.name}",
                   "shift": {str(p): 1, str(op): -1}, "push": f"famine|{other.name!s}", "news": f"You turned the {rv} onto the fields of {other.name} to save {t.name}."},
                  {"key": "b", "label": f"Save {other.name}", "text": f"Save {other.name}: the water takes the fields of {t.name}",
                   "about": f"{other.name} stands; {t.name} loses its fields and its harvest.", "act": f"Choose {other.name}",
                   "shift": {str(op): 1, str(p): -1}, "push": f"famine|{t.name!s}", "news": f"You turned the {rv} onto the fields of {t.name} to save {other.name}."}],
              "clues": []}
        add(Problem(("dam", t.name), f"Turn the {rv} before its bank breaks", f"The {rv} is rising behind its old bank between {t.name} and {other.name}.", 0.8, [
            Fix(f"Cut the channel toward {other.name}'s fields", "Endurance", Act("dig", "the channel", bank), [Need(f"You must choose to save {t.name}.", ("chose", "a")), Need("A hard, sharp tool.", have(("hard", 6), ("sharp", 4)))]),
            Fix(f"Break the bank toward {t.name}'s fields", "Craft", Act("dig", "the bank", bank), [Need(f"You must choose to save {other.name}.", ("chose", "b")), Need("Something that bursts the stones.", have(("flammable", 6), ("dense", 3)))]),
        ], twist={"choice": ch, "days": 8, "until": "before the bank breaks by itself"}), "dam", p, place=t.name, P=P, thing=str(rv))


def shape(f, pr) -> None:
    """The stolen relic has its suspects: to name the thief you must know who it was (questgen.problems)."""
    if pr.key[0] != "theft" or (getattr(pr, "twist", None) or {}).get("choice"):
        return
    q = _q()
    t = next((x for x in f.towns if str(x.name) == str(pr.place)), None)
    if t is None:
        return
    r = rng.stream(f.world.seed, "inquiry-theft", str(t.name))
    ch = suspect_choice(f, t, r, "the thief", t.pos, "took it")
    if ch is None:
        return
    for fx in pr.fixes:
        if fx.text.startswith("Name the thief"):
            fx.needs = [q.Need("First you must know who it was.", ("culprit",))]
    pr.twist = {**(pr.twist or {}), "choice": ch}


# --- playing it (saga.SagaPlay calls these) -----------------------------------------------------------------------------

def of(play) -> dict:
    return (getattr(play.saga.problem, "twist", None) or {}).get("choice") or {}


def is_choice(node) -> bool:
    return node.key[0] in ("culprit", "chose", "terms", "say")


def option(play, node, i: int) -> dict:
    ch = of(play)
    if node.key[0] == "say":  # M28: an answer to what is not human (strange.py)
        return ch["lines"][node.key[1]]["options"][i]
    if node.key[0] in ("culprit", "terms"):
        return ch["options"][i]
    return next(o for o in ch["options"] if o["key"] == node.key[1])


def decided(play) -> bool:
    if of(play).get("kind") == "talk":  # M28: the talk is over when all is said, or it fell silent
        return bool(play.state.twist.get("accused")) or len(play.state.twist.get("said", [])) >= len(of(play)["lines"])
    return bool(play.state.twist.get("chose") or play.state.twist.get("accused")) or any(n.key[0] in ("culprit", "terms") and n.id in play.state.saga_cleared for n in play.saga.nodes.values())


def choose(play, node, i: int, scene) -> list[str]:
    """You made up your mind: what it opens, closes, wins and costs."""
    from . import deeds

    ch, st = of(play), play.state
    if node.key[0] == "say":  # M28: an answer to what is not human
        from . import strange

        return strange.say(play, node, i, scene)
    if node.key[0] == "terms":  # M27: terms, a way to meet them (people.py)
        from . import people

        return people.choose_terms(play, node, i, scene)
    opt = option(play, node, i)
    st.twist.setdefault("after", [])
    lines: list[str] = []
    if node.key[0] == "culprit":
        st.twist["accused"] = opt["key"]
        if opt["key"] == ch["real"]:
            st.saga_cleared.append(node.id)
            st.twist["chose"] = opt["key"]
            lines.append(f"You name {opt['name']}. They try to laugh it off, and cannot: it was them. Now {ch['what']} has a name.")
            deeds.did(st, "convinced", opt.get("people"), opt["name"])
            return lines + play._opened(node, scene)
        for k in range(len(node.ways)):  # the wrong one: the one who did it is warned, and gone
            if f"{node.id}:{k}" not in st.saga_closed_ways:
                st.saga_closed_ways.append(f"{node.id}:{k}")
        deeds.shift(st, opt.get("people"), -1)
        real = next(o for o in ch["options"] if o["key"] == ch["real"])
        st.twist["after"].append({"news": f"{opt['name']} was wrongly accused; {real['name']} was never named.", "always": True})
        st.journal.append(f"Wrongly accused {opt['name']}.")
        return [f"You name {opt['name']}. By the time they have shown where they were that night, the one who did it has had all the warning they needed.",
                f"{opt['name']}'s people will not forget it. Nobody will name {ch['what']} now."]
    st.saga_cleared.append(node.id)
    st.twist["chose"] = opt["key"]
    for n in play.saga.nodes.values():  # the other options are closed to you now
        if n.key[0] == "chose" and n.id != node.id:
            for k in range(len(n.ways)):
                if f"{n.id}:{k}" not in st.saga_closed_ways:
                    st.saga_closed_ways.append(f"{n.id}:{k}")
    for p_, n_ in (opt.get("shift") or {}).items():
        deeds.shift(st, int(p_), n_)
    if opt.get("trust") is not None:  # what they offer: their trust
        tn = next((n for n in play.saga.nodes.values() if n.key == ("trust", opt["trust"])), None)
        if tn is not None and tn.id not in st.saga_cleared:
            st.saga_cleared.append(tn.id)
            lines.append(f"Done: {marks.uncap(tn.text)}. They take your word as a bond.")
    after = {"news": opt.get("news", "")}
    if opt.get("push"):
        after["push"] = opt["push"]
    st.twist["after"].append(after)
    if ch["kind"] == "truth":
        lines.insert(0, f"You make up your mind: it is {opt['believe']}.")
    elif ch["kind"] == "dilemma":
        lines.insert(0, f"You choose. {opt['about']}")
    else:
        lines.insert(0, f"You give your word. {opt['about']}")
        for p_, n_ in (opt.get("shift") or {}).items():
            if n_ < 0:
                lines.append(f"The {scene.world.cultures[int(p_)].name if scene.world.cultures else 'others'} will remember that you did not stand with them.")
    return lines + play._opened(node, scene)


def learnt(play, node, scene) -> list[str]:
    """A clue found out."""
    st = play.state
    i = node.key[1]
    st.twist.setdefault("clues", [])
    if i not in st.twist["clues"]:
        st.twist["clues"].append(i)
    st.quest_notes.append(f"Found out: {node.learn}")
    return [f"Now you know: {node.learn}"]


def after_win(play) -> list[str]:
    """A win on a wrong belief: it was not what you thought."""
    ch, st = of(play), play.state
    if ch.get("kind") != "truth" or ch.get("defend") or not st.twist.get("chose") or st.twist["chose"] == ch["real"]:
        return []
    real = next(o for o in ch["options"] if o["key"] == ch["real"])
    st.twist.setdefault("after", []).append({"news": f"But it was {real['believe']} all along, and it is still there."})
    return [f"But it was not what you believed. It was {real['believe']} all along, and that is still there."]


def lost_line(play) -> str:
    """Why the quest is lost, when a choice lost it."""
    ch, st = of(play), play.state
    if ch.get("kind") == "suspect" and st.twist.get("accused") and st.twist["accused"] != ch["real"]:
        return f"You named the wrong one, and {ch['what']} is gone where nobody will find them."
    if ch.get("kind") == "talk" and st.twist.get("accused"):
        return "You answered it wrongly, and it will not speak again."
    if ch.get("god") and st.twist.get("accused") and st.twist["accused"] != ch["real"]:
        return f"{marks.cap(ch['god'])} saw through your trick, and nobody will let you try again."
    if ch.get("kind") == "terms" and st.twist.get("accused") and st.twist["accused"] != ch["real"]:
        return "What you put to them was not what they needed, and they will not hear you again."
    return ""


def board(play, scene=None) -> list[str]:
    """What you know before you choose: who is cleared, what points where."""
    ch, st = of(play), play.state
    if not ch:
        return []
    found = set(st.twist.get("clues", []))
    if ch["kind"] == "talk":  # M28
        from . import strange

        return strange.board(play, scene)
    if ch["kind"] == "terms":  # M27
        if st.twist.get("accused"):
            o = next(o for o in ch["options"] if o["key"] == st.twist["accused"])
            return [f"You chose: {marks.uncap(o['label'])}" + ("." if o["key"] == ch["real"] else ", and it was wrong.")]
        cleared = {ch["clues"][i].get("clears") for i in found} - {None}
        pointed = {ch["clues"][i].get("points") for i in found} - {None}
        if not cleared and not pointed:
            return ["What to put to them: nothing you found yet says which."]
        return ["What to put to them: " + "; ".join(
            f"{marks.uncap(o['label'])}: {'ruled out' if o['key'] in cleared else 'the clues point to it' if o['key'] in pointed else 'not ruled out'}"
            for o in ch["options"]) + "."]
    if ch["kind"] == "suspect":
        if st.twist.get("accused"):
            o = next(o for o in ch["options"] if o["key"] == st.twist["accused"])
            return [f"It was {o['name']}: you named them." if o["key"] == ch["real"] else f"You accused {o['name']}, wrongly."]
        cleared = {ch["clues"][i].get("clears") for i in found} - {None}
        pointed = {ch["clues"][i].get("points") for i in found} - {None}
        out = []
        for o in ch["options"]:
            mark = "cleared" if o["key"] in cleared else "the trace points to them" if o["key"] in pointed else "not cleared"
            out.append(f"{o['name']}: {mark}")
        return ["Suspects: " + "; ".join(out) + "."]
    if ch["kind"] == "truth":
        if st.twist.get("chose"):
            o = next(o for o in ch["options"] if o["key"] == st.twist["chose"])
            return [f"You believe it is {o['believe']}."]
        votes = [ch["clues"][i].get("for") for i in found]
        if not votes:
            return ["Two stories are told about it; nothing you found yet says which is true."]
        a, b = votes.count("plain"), votes.count("strange")
        lean = "neither, yet" if a == b else ch["options"][0]["believe"] if a > b else ch["options"][1]["believe"]
        return [f"What you found points to {lean} ({a} against {b})."]
    if st.twist.get("chose"):
        o = next(o for o in ch["options"] if o["key"] == st.twist["chose"])
        return [f"You chose to {marks.uncap(o['text'])}."]
    return [f"Still to choose: {' or '.join(marks.uncap(o['text']) for o in ch['options'])}."]


def stake(play, node, i: int) -> str:
    """What a choice costs, in words."""
    ch = of(play)
    if node.key[0] == "culprit":
        return "a choice: name the wrong one and the one who did it is gone for good"
    if node.key[0] == "say":
        return "a choice: a wrong answer and it falls silent for good"
    if node.key[0] == "terms" and ch.get("god"):
        return "a choice: the wrong trick, and it sees through you"
    if node.key[0] == "terms":
        return "a choice: the wrong one closes this way, and they remember"
    opt = option(play, node, i)
    if ch.get("kind") == "dilemma":
        return f"a choice: {opt['about']}"
    if ch.get("kind") == "truth":
        return "a choice: the ways that act on the other story close"
    return "a choice: the other side's way closes, and they will remember"
