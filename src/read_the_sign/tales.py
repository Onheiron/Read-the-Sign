"""M34 the history told (Carlo, 2026-12-22): the chronicle is not read, it is heard.

`civ.simulate` keeps every event of the 300 years as data (`World.history`: kind, year, the peoples on each side, the
place, the town they came from; `i` = its line in `World.chronicle`). Here an event becomes what someone says of it:

- a people tells its own deeds proudly and its losses as wrongs (`telling`): the burners give a reason, the burned say
  nobody had wronged them, a third people says each side tells it its own way; time is told as they reckon it
  ("in our grandparents' days", "five generations ago");
- now and then they sing it, in their tongue, and tell you what it means (`song`);
- carvings on standing stones and over the gates of ruins keep what their makers wanted kept (`carving`): readable
  only once you have been among that people, else you make out the gist with Tongues;
- every telling heard goes in the encyclopedia's Old days (`learn`: codex `tale:<i>`), with who told it; when the two
  sides of a burning or a taking were both heard, "the tellings do not agree";
- a feud, a wedding between two peoples or a rebuilding is about one such event (`of_problem`): having heard both
  sides of it is +1 on the goal's ways ("you heard both sides", `saga.SagaPlay.ready`).
"""

from __future__ import annotations

from . import marks, rng

YEARS_A_GENERATION = 25
SIDED = ("burned", "took")  # events with two sides that tell them differently
REASONS = ["they had raided our herds", "they had fouled the water we drank", "their elders broke an oath sworn at the stones",
           "they meant to burn us first", "they had taken our young to work their fields", "they had stolen the fire of our rites"]
PRIORITY = {"burned": 0, "took": 0, "rebuilt": 1, "founded": 1, "families": 2, "first": 3}
SUNG = {"first": ["home", "water", "sun"], "founded": ["road", "home", "friend"], "burned": ["fire", "home", "death"],
        "took": ["stone", "road", "home"], "families": ["friend", "road", "home"], "rebuilt": ["stone", "home", "sun"]}


def events(world) -> list[dict]:
    return getattr(world, "history", []) or []


def event(world, i: int) -> dict | None:
    return next((e for e in events(world) if e["i"] == i), None)


def ago(world, year: int, own: bool = True) -> str:
    """How long ago, as folk reckon it."""
    if year == 0:
        return "in the first days"
    years = max(0, world_years(world) - year)
    gens = years // YEARS_A_GENERATION
    if gens == 0:
        return "in our own days" if own else "not long ago"
    if gens == 1:
        return "in our grandparents' days" if own else "in their grandparents' days"
    return f"{_number(gens)} generations ago"


def world_years(world) -> int:
    from .civ import YEARS

    return YEARS


def _number(n: int) -> str:
    words = ["no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve"]
    return words[n] if n < len(words) else str(n)


def title(world, e: dict) -> str:
    """The event's name in the encyclopedia (plain: data)."""
    p = marks.plain(str(e["place"]))
    return {"first": f"The first home of the {_P(world, e['a'])}", "founded": f"The founding of {p}",
            "families": f"The {_P(world, e['b'])} come to {p}", "took": f"The taking of {p}", "burned": f"The burning of {p}",
            "rebuilt": f"The rebuilding of {p}"}.get(e["kind"], p)


def _P(world, c) -> str:
    return marks.plain(str(world.cultures[c].name)) if c is not None and 0 <= c < len(world.cultures) else "Ancients"


def _name(world, c) -> str:
    return world.cultures[c].name if c is not None and 0 <= c < len(world.cultures) else "Ancients"


def side(e: dict, teller) -> str:
    """Whose side the teller is on: "a" (the doers), "b" (those it was done to) or "" (neither)."""
    if teller == e.get("a"):
        return "a"
    if teller == e.get("b"):
        return "b"
    return ""


def telling(world, i: int, teller, carved: bool = False) -> str:
    """What `teller` (a people's index, or None for a traveller) says of event i; `carved`: cut in stone when it was new,
    dated by their own count of years."""
    e = event(world, i)
    if e is None:
        return world.chronicle[i] if 0 <= i < len(world.chronicle) else ""
    r = rng.stream(world.seed, "tales", str(i), str(teller))
    s = side(e, teller)
    own = s != ""
    when = (f"in the year {e['year']} of our count" if e["year"] else "in the first days") if carved else ago(world, e["year"], own)
    A, B, place, home = _name(world, e.get("a")), _name(world, e.get("b")), e["place"], e.get("home", "")
    k = e["kind"]
    if k == "first":
        return (f"{marks.cap(when)} our people raised {place}; there was nothing there before us." if s == "a" else
                f"The {A} say {place} was their first home, {when}.")
    if k == "founded":
        if s == "a":
            founder = world.cultures[e["a"]].language.name(rng.stream(world.seed, "founder", str(i)), 2, 3)
            return f"{marks.cap(when)} {founder} of {home} led the first families out, and they built {place}."
        return f"{marks.cap(when)} the {A} went out from {home} and built {place}."
    if k == "families":
        if s == "a":
            return f"{marks.cap(when)} families of the {B} came to us at {place}, and we gave them room."
        if s == "b":
            return f"{marks.cap(when)} our families went to {place} for land, and stayed."
        return f"{marks.cap(when)} families of the {B} went to live in {place}, among the {A}."
    if k == "took":
        if s == "a":
            return f"{marks.cap(when)} the {B} of {place} could not keep it, and we came to keep it for them. We live there still."
        if s == "b":
            return f"{marks.cap(when)} the {A} of {home} took {place} from us. They sleep in our houses to this day."
        return f"{marks.cap(when)} the {A} took {place} from the {B}. Each side tells it its own way."
    if k == "burned":
        if s == "a":
            reason = REASONS[r.randrange(len(REASONS))]
            return f"{marks.cap(when)} we of {home} put {place} to the torch, for {reason}. We do not grieve it."
        if s == "b":
            return (f"{marks.cap(when)} the {A} came by night and burned {place}. Nobody had wronged them; "
                    f"our grandmothers ran with nothing but their children.")
        return f"{marks.cap(when)} the {A} burned {place}, a town of the {B}. Each side tells it its own way."
    if k == "rebuilt":
        return (f"When all seemed lost, the last of us went back to {place} and raised it again." if s == "a" else
                f"The {A} came back to {place} when everyone thought them gone.")
    return world.chronicle[i]


def _word(lang, concept: str) -> str:
    w = lang.word_for(concept)
    return w if len(w) >= 3 else lang.word(rng.stream(lang.seed, "lexicon-song", concept), 1, 2, shortest=3)


def song(world, i: int, teller) -> str:
    """A line of the song they sing of it, in their own tongue."""
    e = event(world, i)
    if e is None or teller is None or not (0 <= teller < len(world.cultures)):
        return ""
    lang = world.cultures[teller].language
    words = [_word(lang, c) for c in SUNG.get(e["kind"], ["home"])]
    return f"«{marks.cap(words[0])} {words[1]}, {words[2]} {marks.plain(str(e['place'])).lower()}»"


def told_by(world, teller) -> str:
    return f"the {_name(world, teller)}" if teller is not None and 0 <= teller < len(world.cultures) else "travellers"


def learn(scene, i: int, teller, how: str = "") -> str:
    """Hear event i from `teller`: the telling, kept in the encyclopedia (Old days) and in the journal. Returns it."""
    world, st = scene.world, scene.state
    text = telling(world, i, teller, how == "carved")
    who = ("carved by " if how == "carved" else "as ") + told_by(world, teller) + ("" if how == "carved" else " tell it")
    key = f"tale:{i}:{'c' if how == 'carved' else teller if teller is not None else 'x'}"
    if key not in st.knowledge:
        st.knowledge.append(key)
    e = event(world, i)
    codex = getattr(scene, "codex", None)
    if codex is not None and e is not None:
        codex.add(f"tale:{i}", title(world, e), f"{marks.cap(who)}: {text}")
        if disagree(st, e) and "The tellings do not agree." not in st.codex[f"tale:{i}"]["notes"]:
            codex.note(f"tale:{i}", "The tellings do not agree.")
    scene._note(f"History ({told_by(world, teller)}): {text}")
    return text


def heard(st, i: int) -> set[str]:
    """Who you heard event i from (people indexes as strings, "x" travellers, "c" a carving)."""
    pre = f"tale:{i}:"
    return {k[len(pre):] for k in st.knowledge if k.startswith(pre)}


def disagree(st, e: dict) -> bool:
    """Both sides of a burning or a taking were heard."""
    if e["kind"] not in SIDED:
        return False
    h = heard(st, e["i"])
    return str(e["a"]) in h and str(e["b"]) in h


def next_for(scene, teller, place: str = "") -> int | None:
    """The event this teller would tell you next: theirs first, then those of this place, then any; one they have not told."""
    world, st = scene.world, scene.state
    tag = str(teller) if teller is not None else "x"
    left = [e for e in events(world) if tag not in heard(st, e["i"])]
    if not left:
        return None
    def rank(e):  # this place first, then their own, wars before foundings, foundings before first homes
        here = bool(place) and marks.plain(str(e["place"])) == marks.plain(place)
        own = teller is not None and teller in (e.get("a"), e.get("b"))
        return (not here, not own, PRIORITY.get(e["kind"], 3), -e["year"])

    return min(left, key=rank)["i"]


def tell(scene, teller, place: str = "", lead: str = "They tell an old story") -> bool:
    """A people (or travellers) tell you something of the old days: written, learnt. False if they have nothing new."""
    i = next_for(scene, teller, place)
    if i is None:
        return False
    text = learn(scene, i, teller)
    sung = song(scene.world, i, teller) if rng.stream(scene.world.seed, "sung", str(i), str(teller)).random() < 0.4 else ""
    if sung:
        scene.write(f"They sing it in their own tongue, {sung}, and tell you what it means: {text}")
    else:
        scene.write(f"{lead}: {text}")
    return True


# -- carvings ----------------------------------------------------------------------------------------------------
def carving(world, lm) -> tuple[int, int] | None:
    """What is carved at a ruin or a standing stone: (event index, the people who carved it), or None."""
    evs = events(world)
    if not evs:
        return None
    name = marks.plain(str(lm.name))
    if lm.kind == "ruin":
        mine = [e for e in evs if marks.plain(str(e["place"])) == name and e["kind"] in ("first", "founded")]
        if mine:
            e = mine[0]
            return e["i"], e["a"]
        return None
    if lm.kind == "stone" and world.cultures:
        towns = [m for m in world.landmarks.values() if m.kind in ("village", "town") and (m.peoples or m.culture is not None)]
        if not towns:
            return None
        import math

        near = min(towns, key=lambda t: math.dist(t.pos, lm.pos))
        people = near.peoples[0] if near.peoples else near.culture
        theirs = [e for e in evs if e.get("a") == people]
        if not theirs:
            return None
        e = theirs[rng.stream(world.seed, "carving", name).randrange(len(theirs))]
        return e["i"], people
    return None


def carving_words(world, i: int, people: int) -> str:
    e = event(world, i)
    lang = world.cultures[people].language
    return "«" + " ".join(_word(lang, c) for c in SUNG.get(e["kind"], ["stone"])).capitalize() + \
        f" {marks.plain(str(e['place'])).lower()} {_word(lang, 'stone')}»"


def read_carving(scene, lm, degree: int | None = None) -> None:
    """Read what is carved at lm: whole if you have been among its people (no roll), else by a Tongues roll."""
    world = scene.world
    scene.state.turn += 1
    found = carving(world, lm)
    if found is None:
        scene.write("Whatever was carved here is worn away.")
        return
    i, people = found
    words = carving_words(world, i, people)
    P = _name(world, people)
    burned = lm.kind == "ruin" and any(e["kind"] == "burned" and marks.plain(str(e["place"])) == marks.plain(str(lm.name))
                                       for e in events(world))
    scar = " The stones round it are black with an old fire." if burned else ""
    if degree is None or degree >= 3:
        text = learn(scene, i, people, "carved")
        scene.write(f"Carved in the {P} tongue: {words}. You can read it: {text}{scar}")
    elif degree == 2:
        e = event(world, i)
        scene.write(f"Carved in the {P} tongue: {words}. You make out the gist: something about {title(world, e).lower()}.{scar}")
        scene._note(f"A carving at {lm.name} in the {P} tongue speaks of {title(world, e).lower()}.")
    else:
        scene.write(f"Carved in the {P} tongue: {words}. The words mean nothing to you.{scar}")


# -- the quest's event --------------------------------------------------------------------------------------------
def of_problem(world, problem) -> dict | None:
    """The old event a feud, a wedding or a rebuilding is about."""
    key = getattr(problem, "key", None) or ()
    if not key:
        return None
    burned = [e for e in events(world) if e["kind"] == "burned"]
    if key[0] in ("feud", "wedding") and len(key) >= 3:
        pair = {key[1], key[2]}
        mine = [e for e in burned if {e.get("a"), e.get("b")} == pair]
        return max(mine, key=lambda e: e["year"]) if mine else None
    if key[0] == "rebuild":
        place = marks.plain(str(getattr(problem, "place", "")))
        return next((e for e in reversed(burned) if marks.plain(str(e["place"])) == place), None)
    return None


def both_sides(scene, problem) -> bool:
    e = of_problem(scene.world, problem)
    return e is not None and disagree(scene.state, e)
