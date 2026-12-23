"""M15 situations and consequences (Carlo, 2026-12-18, ideas 5 and 6 of the plan: "more situations and verbs: dreams,
long illnesses, trials, chases, ceremonies, helping a stranger; convince, lie, follow, hide, heal, barter, guide;
titles from precise deeds, the ugly ones too; what you do changes the site for good").

- Deeds: what you did, kept in `state.deeds` ("kind" or "kind:people:Name", `did`). At the end of a run they give titles
  (`earned`, `DEEDS`: at most two, the rarest first), dark ones too (titles.BAD).
- Standing: how each people takes you (`state.standing`, `shift`): helping, honouring their rites and winning a trial
  raise it; robbing, lying found out, offending and being condemned lower it. It adds to your rolls with them
  (`people_bonus`); below zero, a town of theirs puts you on trial when you come (`trial`). It stays with the body for
  the planet (`Avatar.standing`), and the site keeps what your ship did there (`PlanetRecord.standing`).
- Consequences on the site: a problem mended raises the standing of its people with anyone from your ship; a problem
  left undone grows into a worse one at the next landing (`ESCALATE`, `PlanetRecord.push`: the well nobody cleaned
  brings fever, the beast nobody stopped breeds a nest...), and its people trust your ship less.
- Situations: a stranger in need on the way (`stranger`: heal, guide, rob, walk on), a thief in a crowd (`thief`:
  follow, shout, let go), a people's rite in a town (`ceremony`: join, recall their ways, watch), a trial (`trial`:
  convince, lie, barter, slip away), a dream when you sleep out (`dream`), a long fever (`fever`: `state.ill_until`).
"""

from __future__ import annotations

from collections import Counter

from . import fluids, inquiry, items, marks, people, perils, rng, strange, timing, troubles, twists, works
from .sim import history as sim_history

# A problem left undone becomes this one at the next landing, in the same place: (kind, what you are told)
ESCALATE = {
    "well": ("fever", "Nobody cleaned the well of {town}: fever came after it."),
    "marsh": ("fever", "The marsh crept on at {town}, and fever with it."),
    "beast": ("nest", "Nobody stopped the beast at {town}: it bred, and now there is a nest."),
    "swarm": ("famine", "The swarms ate the fields of {town} bare: now they go hungry."),
    "migration": ("famine", "The herds never came back to {town}: now they go hungry."),
    "drought": ("famine", "The drought at {town} lasted: now they go hungry."),
    "herd": ("famine", "The sick herds of {town} died: now they go hungry."),
    "cold": ("famine", "The cold at {town} killed the stores: now they go hungry."),
    "course": ("famine", "The river never came back to {town}: their fields are dust."),
    "slide": ("famine", "The road to {town} stayed shut, and hunger came up it instead."),
    "eclipse": ("exile", "In the long dark at {town} they turned on one of their own."),
    "bell": ("exile", "Without its bell {town} looked for someone to blame."),
    "smog": ("fever", "The air of {town} never cleared: the cough turned into a fever."),
    "warmachine": ("famine", "The war engine kept the fields of {town} empty: now they go hungry."),
    "rogue": ("famine", "The engine of {town} kept the stores shut: now they go hungry."),
}
ESCALATE.update(troubles.ESCALATE)  # Carlo (2026-12-19): the troubles of troubles.py
ESCALATE.update(perils.ESCALATE)
ESCALATE.update(sim_history.ESCALATE)  # M46: the stories of the years
ESCALATE.update(twists.ESCALATE)  # M23
ESCALATE.update(inquiry.ESCALATE)  # M24
ESCALATE.update(works.ESCALATE)  # M25
ESCALATE.update(timing.ESCALATE)  # M26
ESCALATE.update(people.ESCALATE)  # M27
ESCALATE.update(strange.ESCALATE)  # M28
ESCALATE.update(fluids.ESCALATE)  # M29


def did(st, kind: str, people: int | None = None, name: str = "") -> None:
    st.deeds.append(f"{kind}:{people}:{marks.plain(str(name))}" if people is not None else kind)


def count(st) -> Counter:
    return Counter(d.split(":", 1)[0] for d in st.deeds)


def by_people(st, kind: str) -> Counter:
    """How often you did a kind of deed to each people: (index, name) -> times."""
    out: Counter = Counter()
    for d in st.deeds:
        k, *rest = d.split(":", 2)
        if k == kind and len(rest) == 2 and rest[0] not in ("", "None"):
            out[(int(rest[0]), rest[1])] += 1
    return out


def standing(st, people: int | None) -> int:
    return st.standing.get(str(people), 0) if people is not None else 0


def shift(st, people: int | None, n: int) -> None:
    if people is not None and n:
        st.standing[str(people)] = max(-3, min(3, standing(st, people) + n))


def people_bonus(st, people: int | None) -> tuple[int, str]:
    """What a people's opinion of you adds to a roll with them."""
    n = standing(st, people)
    mw = items.bonus(st.inventory, "masterwork") if people is not None else 0  # M28: they know a master's hand
    if not n:
        return (mw, "they know your masterwork") if mw else (0, "")
    return max(-2, min(2, n)) + mw, ("they think well of you" if n > 0 else "they think ill of you")


# --- titles from deeds --------------------------------------------------------------------------------------------
DEEDS = [  # (tag, test: what makes it, who gave it); the rarest and darkest first
    ("outcast", lambda c, st: next(iter(by_people(st, "condemned")), None)),
    ("oathbreaker", lambda c, st: ((st.settled.get("people"), "") if isinstance(st.settled.get("people"), int) else True)
     if st.ending == "failed" else None),
    ("thief", lambda c, st: next(iter(by_people(st, "robbed")), None)),
    ("liar", lambda c, st: next(iter(by_people(st, "lied")), None)),
    ("butcher", lambda c, st: True if c["slew_tame"] >= 3 else None),
    ("slayer", lambda c, st: True if c["slew_large"] else None),
    ("beastfriend", lambda c, st: True if c["tamed"] else None),
    ("rootseeker", lambda c, st: True if st.saga_root else None),
    ("poisoneater", lambda c, st: True if c["ate_poison"] >= 2 and st.hp > 0 else None),
    ("feverborn", lambda c, st: True if c["fever"] and st.hp > 0 else None),
    ("silvertongue", lambda c, st: next(iter(by_people(st, "convinced")), None)),
    ("friend", lambda c, st: next((k for k, n in by_people(st, "helped").items() if n >= 2), None)
     or next(((int(p), "") for p, v in st.standing.items() if v >= 3), None)),
    ("guest", lambda c, st: next(iter(by_people(st, "honoured")), None)),
    ("swift", lambda c, st: True if c["caught_thief"] else None),
    ("unbroken", lambda c, st: True if c["epic_survived"] >= 3 else None),
    ("dreamer", lambda c, st: True if c["dream"] >= 2 else None),
    ("helper", lambda c, st: True if c["helped"] >= 2 else None),
    ("runner", lambda c, st: True if c["fled"] >= 3 else None),
    ("toolwright", lambda c, st: True if c["made_tool"] >= 3 else None),
    ("brewer", lambda c, st: True if c["brewed"] >= 2 else None),
    ("maker", lambda c, st: True if c["made"] >= 3 else None),
    ("hunter", lambda c, st: True if c["hunted"] >= 3 else None),
    ("nightwalker", lambda c, st: True if c["night"] >= 3 else None),
    ("sleeper", lambda c, st: True if c["slept_out"] >= 4 else None),
    ("listener", lambda c, st: True if c["talked"] >= 5 else None),
    ("scholar", lambda c, st: True if sum(k.startswith("story:") for k in st.knowledge) >= 4 else None),
    ("forager", lambda c, st: True if sum(k.startswith("safe:") for k in st.knowledge) >= 6 else None),
    ("mapmaker", lambda c, st: True if sum(k.startswith("place:") for k in st.codex) >= 12 else None),
    ("wanderer", lambda c, st: True if len(st.map_walked) >= 200 else None),
]
EARNED_MAX = 2


def earned(st, place: str, have: list[dict]) -> list[dict]:
    """The titles your deeds earned this run (at most two, the rarest first), as titles.Title dicts; none you have."""
    from . import titles

    c = count(st)
    owned = {(t.get("tag"), t.get("planet"), t.get("people")) for t in have}
    out = []
    for tag, test in DEEDS:
        got = test(c, st)
        if not got:
            continue
        people, where = (got if isinstance(got, tuple) else (None, ""))
        if (tag, st.build_seed, people) in owned:
            continue
        t = titles.make(tag, f"the {where}" if where else place, st.build_seed, people)
        out.append(t.to_dict())
        if len(out) >= EARNED_MAX:
            break
    return out


# --- what the site keeps ---------------------------------------------------------------------------------------------
def settle_site(record, state) -> list[str]:
    """After a run: what the site keeps of it. A problem mended: its people take your ship better. Left undone: it
    grows into a worse one (`ESCALATE`), and they trust your ship less. Returns what the next landing is told."""
    news = []
    s = state.settled or {}
    key = s.get("key", "")
    people = s.get("people")
    peoples = people if isinstance(people, list) else [people] if people is not None else []
    if state.ending == "mended" and key:
        for p in peoples:
            record.standing[str(p)] = record.standing.get(str(p), 0) + 1 + bool(state.saga_root)
    elif state.ending == "failed" and key:
        for p in peoples:
            record.standing[str(p)] = record.standing.get(str(p), 0) - 1
        kind, *rest = key.split("|")
        town = rest[-1] if rest else ""
        if kind in ESCALATE and town:
            nxt, text = ESCALATE[kind]
            push = f"{nxt}|{town}"
            if push not in record.push:
                record.push.append(push)
                news.append(text.format(town=town))
        if kind == "feud":
            news.append("The feud you could not mend has become a war.")
    for after in s.get("chose") or []:  # M24: what your choices left (a side taken, a valley flooded, the wrong one named)
        if state.ending != "mended" and not after.get("always"):
            continue
        if after.get("news"):
            news.append(after["news"])
        if after.get("push") and after["push"] not in record.push:
            record.push.append(after["push"])
    return news


def pushed(pr, push) -> bool:
    """A problem that grew from one left undone (it weighs much more when the quest is drawn)."""
    town = pr.key[-1] if isinstance(pr.key[-1], str) else ""
    return f"{pr.key[0]}|{town!s}" in push


# --- situations ------------------------------------------------------------------------------------------------------
def _cycle():
    from . import cycle

    return cycle


def _culture(scene, people):
    return scene.world.cultures[people] if people is not None and scene.world.cultures else None


def stranger(ev) -> object:
    """Someone hurt by the way: heal them, guide them, rob them, or walk on."""
    cy = _cycle()
    s, st = ev.s, ev.s.state
    people = s.nearest_people(s.pos)
    c = _culture(s, people)
    who = f"{'an' if marks.plain(c.name)[:1] in 'AEIOU' else 'a'} {c.name} traveller in {c.dress}" if c else "a traveller"
    name = c.name if c else ""
    salve = next((i for i in st.inventory if i["id"] == "salve"), None)
    herb = max((i for i in st.inventory if i["id"] == "material" and i["props"].get("healing", 0) >= 4),
               key=lambda i: i["props"]["healing"], default=None)

    def heal(d: int):
        ev.wait(1)
        if d <= 1:
            s.write("Your hands do more harm than good; they push you away." if d else
                    "They cry out, and their friends come running with knives drawn.")
            if not d:
                ev.hurt(cy.epic(s, heavy=False), "Knifed by the friends of someone you tried to help.")
            return
        used = salve or herb
        if used is not None and used in st.inventory:
            st.inventory.remove(used)
        did(st, "helped", people, name)
        shift(st, people, 1)
        s.write("You clean the wound and bind it. They grip your arm and will not let go until you hear their thanks.")
        s.rumour(ev.r("stranger"))
        ev.find("traveller", ev.key("stranger"), "They press what they can spare on you.", d - 2)

    def guide(d: int):
        ev.wait(3)
        if d <= 1:
            s.write("You lose the way with them leaning on you, and leave them where they can be found." if d else
                    "You lead them the wrong way for hours, and they curse you when they see it.")
            if not d:
                shift(st, people, -1)
            return
        did(st, "helped", people, name)
        shift(st, people, 1)
        s.write("You walk them, slowly, to where their own can find them.")
        s.rumour(ev.r("guide"))

    def rob(d: int):
        if d <= 1:
            s.write("They see it in your face and scream. People come over the rise." if d else
                    "They are not as hurt as they looked, and they have a knife.")
            did(st, "robbed", people, name)
            shift(st, people, -2)
            if not d:
                ev.hurt(cy.epic(s, heavy=False), "Knifed by the one you meant to rob.")
            return
        did(st, "robbed", people, name)
        shift(st, people, -1 if d == 4 else -2)  # someone always talks; less if nobody saw a thing
        s.write("You take what they carry and leave them there.")
        ev.find("traveller", ev.key("rob"), "What they carried.", d - 2)

    help_ = 2 if (salve or herb) else 0
    opts = [cy.Option("Heal their wound" + (" with your salve" if salve else " with what you carry" if herb else ""), "Empathy", heal,
                      help_, "something that heals" if help_ else ""),
            cy.Option("Guide them to their own (3h)", "Instinct", guide),
            cy.Option("Take what they carry", "Stealth", rob),
            cy.Option("Walk on", None, lambda d: None, idle=True)]
    return cy.Encounter("Someone by the way", f"By the way sits {who}, holding a wound that will not stop bleeding.", opts,
                        people=people)


def thief(ev) -> object:
    """Someone takes a thing from your pack in a crowd: follow them, shout, or let it go."""
    cy = _cycle()
    s, st = ev.s, ev.s.state
    goods = [i for i in st.inventory if i["id"] != "food" and not i.get("held")]
    if not goods:
        return None
    item = ev.r("thief").choice(goods)
    st.inventory.remove(item)
    people = s.nearest_people(s.pos)

    def follow(d: int):
        ev.wait(1)
        if d <= 1:
            s.write("You lose them among the carts." if d else "You run them into an alley, and their friends are waiting.")
            if not d:
                ev.hurt(cy.epic(s, heavy=False), "Beaten in an alley.")
            return
        st.inventory.append(item)
        did(st, "caught_thief")
        s.write(f"You catch them at the edge of the road and take back your {items.name(item)}.")
        if d == 4:
            s.write("They drop something else as they run.")
            ev.find("road", ev.key("thief"), "What the thief dropped.", 0)

    def shout(d: int):
        if d <= 1:
            s.write("Nobody turns. A stranger shouting is no one's business.")
            return
        st.inventory.append(item)
        shift(st, people, 1 if d == 4 else 0)
        s.write(f"People turn, a hand stops them, and your {items.name(item)} comes back to you.")

    return cy.Encounter("A thief", f"A hand in your pack, a face gone in the crowd: your {items.name(item)} is gone.", [
        cy.Option("Follow them", "Agility", follow),
        cy.Option("Keep your eyes on them and shout", "Presence", shout),
        cy.Option("Let it go", None, lambda d: s.write(f"Your {items.name(item)} is gone."), idle=True)], people=people)


def ceremony(scene, lm) -> object | None:
    """A rite of the people of a town, on the days they keep it: join in, recall their ways, or watch."""
    cy = _cycle()
    st = scene.state
    people = lm.peoples[0] if lm.peoples else lm.culture
    c = _culture(scene, people)
    day = st.turn // 24
    key = f"rite:{lm.name!s}"
    if c is None or key in st.claimed or rng.stream(st.event_seed, "rite", str(lm.name), str(day)).random() > 0.35:
        return None
    custom = c.customs[0] if c.customs else "gather at dusk"
    knew = any(d.startswith(f"talked:{people}:") for d in st.deeds) or standing(st, people) > 0

    def take_part(d: int):
        st.claimed.append(key)
        st.turn += 3
        if d <= 1:
            did(st, "offended", people, c.name)
            shift(st, people, -1)
            s = "You do it wrong, and the songs stop." if d else "You do it wrong at the very worst moment: the elders turn their backs."
            scene.write(s)
            return
        did(st, "honoured", people, c.name)
        shift(st, people, 1 + (d == 4))
        scene.write(f"They make room for you. When it is over, the {c.name} speak to you as to one of their own.")
        scene.queue_find("village", f"rite:{lm.name!s}:{day}", "They share what was set aside for the rite.", d - 2)

    def watch(d: int):
        st.claimed.append(key)
        st.turn += 3
        scene.write("You watch from the edge. Some of them nod to you." if d >= 2 else "Nobody looks at you.")

    return cy.Encounter(f"A rite of the {c.name}", f"Today the {c.name} of {lm.name} {custom}. The whole town is there.", [
        cy.Option("Join in (3h)", "Empathy", take_part),
        cy.Option("Do as you were shown (3h)" if knew else "Copy what they do (3h)", "Memory" if knew else "Agility", take_part, 2 if knew else 0,
                  "you have been among them" if knew else ""),
        cy.Option("Watch from the edge (3h)", "Calm", watch)], kind="people", people=people)


def trial(scene, lm) -> object | None:
    """A town of a people that thinks ill of you puts you on trial: convince them, lie, make amends, or slip away."""
    cy = _cycle()
    st = scene.state
    people = lm.peoples[0] if lm.peoples else lm.culture
    c = _culture(scene, people)
    key = f"trial:{lm.name!s}:{st.turn // 24}"
    if c is None or standing(st, people) >= 0 or key in st.claimed:
        return None
    st.claimed.append(key)
    from . import people as people_mod

    if people_mod.passes(scene, people):  # M27: in their garb they take you for one of their own
        scene.write(f"In the garb of the {c.name}, nobody in {lm.name} looks at you twice.")
        return None
    wrong = next((d.split(":", 1)[0] for d in reversed(st.deeds) if d.split(":")[1:2] == [str(people)]), "")
    charge = {"robbed": "of robbing one of their own on the road", "lied": "of lying to their elders",
              "offended": "of mocking their rites", "condemned": "of coming back where you were cast out"}.get(
        wrong, "of what off-worlders did here before you")
    gift = max((i for i in st.inventory if i["id"] != "food"), key=lambda i: items.RARITIES.index(i.get("rarity", "common")), default=None)

    def judged(d: int, how: str):
        st.turn += 3
        if d <= 1:
            did(st, "condemned", people, c.name)
            shift(st, people, -1)
            st.claimed.append(f"banned:{lm.name!s}")
            if d:
                scene.write(f"They find against you. You are put out of {lm.name}: no one there will feed you or let you sleep.")
            else:
                scene.write(f"They find against you, and beat you out of {lm.name}.")
                cy.wound(scene, cy.epic(scene, heavy=False), f"Beaten to death at {lm.name}.")
            return
        if how == "lie":
            did(st, "lied", people, c.name)
        elif how == "convince":
            did(st, "convinced", people, c.name)
        st.standing[str(people)] = 0
        scene.write({"lie": "Your story holds. They let you go, and nobody looks you in the eye.",
                     "convince": "You speak, and they listen; the elder lifts a hand, and it is over.",
                     "amends": "They take what you give and call it even."}[how])

    def amends(d: int):
        if gift is not None and gift in st.inventory and d >= 2:
            st.inventory.remove(gift)
            scene.write(f"You give them your {items.name(gift)}.")
        judged(d, "amends")

    def slip(d: int):
        if d >= 2:
            scene.write("While they argue you are gone over a wall.")
            st.claimed.append(f"banned:{lm.name!s}")
            return
        judged(d, "slip")

    opts = [cy.Option("Speak for yourself", "Presence", lambda d: judged(d, "convince")),
            cy.Option("Tell them a better story", "Tongues", lambda d: judged(d, "lie"), -1),
            cy.Option("Slip away while they argue", "Stealth", slip)]
    if gift is not None:
        opts.insert(1, cy.Option(f"Make amends with your {items.name(gift)}", "Empathy", amends, 2))
    return cy.Encounter(f"Judged at {lm.name}", f"The {c.name} of {lm.name} take hold of you: you are accused {charge}.", opts,
                        kind="people", people=people)


def dream(scene) -> object | None:
    """Asleep under the sky you dream, and a dream may hold something true: hold on to it, or let it go."""
    cy = _cycle()
    st = scene.state
    key = f"dream:{st.turn // 48}"
    if key in st.claimed:
        return None
    st.claimed.append(key)
    def hold(d: int):
        if d <= 1:
            scene.write("It slips away as you wake, and leaves you tired and afraid." if d else
                        "It holds on to you instead. You wake screaming, with nothing left in you.")
            st.energy = max(0, st.energy - (1 if d else 3))
            return
        did(st, "dream")
        scene.write(dreamt(scene))

    return cy.Encounter("A dream", "In your sleep the land speaks: a voice, a place, a face you do not know.", [
        cy.Option("Hold on to it as you wake", "Memory", hold),
        cy.Option("Follow where it leads", "Instinct", hold),
        cy.Option("Let it go", None, lambda d: scene.write("You let it go, and sleep on."), idle=True)], kind="sleep")


def dreamt(scene) -> str:
    """What a dream tells: which way a place of your quest lies (as if you were told: you know it is there, not
    where), or a face from what you know."""
    from . import mind

    sp, st = getattr(scene, "saga", None), scene.state
    if sp is not None:
        for n in sp.open_next():
            for pos in sp.places(n):
                if not scene.located(pos) and mind.hear(st, pos, scene.pos):
                    d = scene.world.bearing(scene.pos, pos) or "far"
                    return f"You dream of {marks.uncap(n.text)}, and in the dream you walk to the {d}. You wake sure it lies that way."
    import math

    far = sorted((math.dist(scene.pos, m.pos), m.pos) for m in scene.world.landmarks.values()
                 if m.kind in ("village", "town", "ruin") and not scene.located(m.pos))
    for _d, pos in far:
        if mind.hear(st, pos, scene.pos):
            return (f"You dream of the land as a bird sees it, and far to the {scene.world.bearing(scene.pos, pos) or 'far'} "
                    f"there is {scene.kind_of(pos)}. You wake sure it is there.")
    st.attention = min(scene.character.attention_max, st.attention + 1)
    return "You dream of nothing at all, deep and long, and wake with a clear head."


FEVER_HOURS = (48, 96)


def fever(st, r) -> None:
    """A fever that stays: for two to four days it takes from your strength (survival.causes) till it lets go, or a
    salve or a healer cures it."""
    did(st, "fever")
    st.ill_until = max(st.ill_until, st.turn + r.randint(*FEVER_HOURS))


def ill(st) -> bool:
    return st.ill_until > st.turn


def cure(st) -> bool:
    if ill(st):
        st.ill_until = 0
        return True
    return False
