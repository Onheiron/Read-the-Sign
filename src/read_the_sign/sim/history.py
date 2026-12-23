"""M46 the stories grow from the years (Carlo, 2026-12-23, "Parti con M46"): on a site the ship has come back to, the quest
can come from what its kept world (years.py) lived through and from what you did there, with the real folk in it.

- **Who leads** (`heir`): an elder died while the ship was away and someone took up the seat (years.heirs); another of the
  town says it was theirs. The quest is inquiry.py's succession with those two (`_succession`): stand for the one who holds
  it, or for the one who claims it; seat the claimant and the world seats them (`Sim.act("seat")`, `after_win`).
- **The outlaw** (`outlaw`): someone the elder cast out for stealing robs the roads now; twists.py's outlaw gets their name
  and their story.
- **A grudge** (`grudge`): someone who knows your face and what you did to them (robbed, stolen from) has turned their town
  against you. Its own kind: make amends, face them before the elder, or win their people's trust; done, they think well of
  you again (`Sim.act("amends")`).
- **A friend** (`vouch`): someone who knows your face and thinks well of you speaks for you: their people's trust step is
  done before you start.

`read(sim)` finds them in the kept world at landing (sim/quests.troubles adds them); `apply` (from sim/quests.apply) makes
or retells the problems.
"""

from __future__ import annotations

from .. import marks

GRUDGE = -45  # what someone must think of you to hold a grudge
FRIEND = 40  # ... or to speak for you

# kind -> (title tag, stake, win, lose): merged into questgen.STORIES
STORIES = {
    "houses": ("peacemaker", "Two houses of {place} no longer speak, and the {P} take sides: {thing}.",
               "{thing} share a meal in the square of {place}, their children between them. The {P} breathe again.",
               "The houses of {thing} split {place} in two. Neither side will buy from the other."),
    "grudge": ("peacemaker", "{thing} of {place} has not forgotten what you did, and the {P} listen to them.",
               "{thing} takes your hand before the whole of {place}. What was done is done; the {P} will speak of it no more.",
               "{thing} will not hear you. The {P} of {place} remember you as the stranger who wronged one of their own."),
}
NODE_KIND = {"grudge": "people", "houses": "people"}
ESCALATE = {"grudge": ("exile", "{town} closed its doors to strangers from the sky."),
            "houses": ("exile", "One of the houses of {town} was driven out.")}
GROWS = {"grudge": ["{thing} tells everyone in {place} what you did.", "Children of {place} throw stones at strangers now."],
         "houses": ["The houses of {thing} came to blows again in {place}.", "Half of {place} will not sell to the other half."]}
FAMILY = {"grudge": "ways", "houses": "ways"}


def read(sim) -> dict[str, list]:
    """Town name -> [(kind, data)]: what the years and your deeds left (only on a world kept from an earlier landing)."""
    from . import years

    out: dict[str, list] = {}

    def add(town, kind, d):
        if town is not None:
            out.setdefault(str(town.name), []).append((kind, d))

    for t in sorted(sim.towns.values(), key=lambda t: t.key):  # M47: two houses at odds, on any landing
        for k, d in sim.troubles(t):
            if k == "feud":
                a, b = (sim.people[x] for x in d["pair"])
                fights = [e for e in sim.events if e.kind == "quarrel" and set(e.who[:2]) == {a.id, b.id}]
                over = fights[-1].data.get("over", "an old slight") if fights else "an old slight"
                add(t, "houses", {"a": a.id, "b": b.id, "names": [a.name, b.name], "jobs": [a.job, b.job], "over": over,
                                  "fought": any(e.data.get("fight") for e in fights),
                                  "kin": [len([x for x in a.kin if sim.people.get(x) and sim.people[x].alive]),
                                          len([x for x in b.kin if sim.people.get(x) and sim.people[x].alive])]})
    if not sim.faces and not sim.base:
        return out

    for e in sim.events:  # a seat taken up while the ship was away, and someone who says it was theirs
        if e.kind != "took up" or e.data.get("job") != "elder" or len(e.who) < 2:
            continue
        heir, was = sim.people.get(e.who[0]), sim.people.get(e.who[1])
        town = sim.towns.get(e.data.get("town", ""))
        if heir is None or not heir.alive or town is None or heir.job != "elder":
            continue
        folk = [p for p in sim._townsfolk(town) if p.id != heir.id and 22 <= p.age <= 66 and not p.outlaw]
        if not folk:
            continue
        rival = max(folk, key=lambda p: (was is not None and was.kin.get(p.id) == "child", p.skill + p.talk + p.brave, p.id))
        add(town, "heir", {"heir": heir.id, "rival": rival.id, "was": e.who[1], "names": [heir.name, rival.name,
                                                                                         was.name if was else ""]})
    for p in sorted((p for p in sim.people.values() if p.alive and p.outlaw), key=lambda p: p.id):
        cast = next((e for e in sim.events if e.kind == "cast out" and e.who[:1] == [p.id]), None)
        home = sim.towns.get(cast.data.get("town", "")) if cast else sim.towns.get(p.town)
        add(home, "outlaw", {"id": p.id, "name": p.name, "cast": cast is not None})
    grudges = sorted((p for p in sim.people.values() if p.alive and not p.outlaw and years.knows_face(sim, p)
                      and sim.regard(p) <= GRUDGE and p.age >= 16), key=lambda p: (sim.regard(p), p.id))
    for p in grudges[:1]:
        add(sim.towns.get(p.town), "grudge", {"id": p.id, "name": p.name, "regard": round(sim.regard(p)), "why": _why(sim, p)})
    return out


def _why(sim, p) -> str:
    """What they hold against you, from what they believe of you."""
    if any(k.startswith("stranger robbed") for k in p.beliefs):
        return "you robbed them on the road"
    if any(k.startswith("stranger stole") for k in p.beliefs):
        return "you stole from their town"
    return "of what you did there"


def apply(questgen, world, probs: list, town: str, kind: str, d: dict):
    """The problem a story of the years makes, or None (sim/quests.apply)."""
    by_key = {pr.key: pr for pr in probs}
    base = next((p for p in probs if p.key[-1] == town and p.people is not None), None)
    lm = next((x for x in world.landmarks.values() if str(x.name) == town), None)
    if lm is None or base is None or not world.cultures:
        return None
    p = base.people
    n = len(world.cultures)
    P = str(world.cultures[p].name)
    if kind == "heir":
        return _succession(questgen, world, lm, p, (p + 1) % n if n > 1 else p, d)
    if kind == "outlaw":
        pr = by_key.get(("outlaw", town))
        if pr is None:
            return None
        name = d["name"]
        pr.text = f"Bring the outlaw {name} to justice"
        pr.why = (f"{name} was cast out of {town} for stealing, and robs the roads round it now, never camping twice in one place."
                  if d.get("cast") else f"{name} of {town} took to the roads, and robs them, never camping twice in one place.")
        roam = (pr.twist or {}).get("roam")
        if roam:
            roam["what"] = f"the outlaw {name}"
        pr.years = {"kind": "outlaw", "id": d["id"]}
        return questgen._tell(pr, "outlaw", p, place=town, P=P, thing=name)
    if kind == "houses":
        return _houses(questgen, world, lm, p, P, d)
    if kind == "grudge":
        Fix, Act, Need, have = questgen.Fix, questgen.Act, questgen.Need, questgen.have
        name, why = d["name"], d["why"]
        pr = questgen.Problem(("grudge", town), f"Make peace with {name} of {town}",
                              f"{name} of {town} knows your face: {why}, and they have turned the town against you.", 0.9, [
            Fix(f"Make amends to {name}", "Empathy", Act("talk", name, lm.pos),
                [Need("You cannot come with empty hands: something worth more than what was taken.", have(("nutritious", 6)))]),
            Fix(f"Face {name} before the elder of {town}", "Presence", Act("talk", "the elder", lm.pos),
                [Need(f"The {P} must trust you enough to hear you out.", ("trust", p))]),
        ])
        pr.years = {"kind": "grudge", "id": d["id"]}
        return questgen._tell(pr, "grudge", p, place=town, P=P, thing=name)
    return None


def _houses(questgen, world, lm, p: int, P: str, d: dict):
    """M47: two houses of a town at odds (the sim's feud): bring them to one table, or have the elder judge it."""
    Fix, Act, Need, have = questgen.Fix, questgen.Act, questgen.Need, questgen.have
    town = str(lm.name)
    a, b = d["names"]
    over = d.get("over", "an old slight")
    over = over if over in ("food", "a debt", "a fence", "the herd", "an old slight") else "what was said of the other"
    blood = " It has come to blows." if d.get("fought") else ""
    pr = questgen.Problem(("houses", town), f"Make peace between the houses of {a} and {b}",
                          f"{a} the {d['jobs'][0]} and {b} the {d['jobs'][1]} of {town} fell out over {over}, and their houses "
                          f"with them; the town is taking sides.{blood}", 0.9, [
        Fix(f"Bring {a} and {b} to one table", "Empathy", Act("talk", "both houses", lm.pos),
            [Need("Both must trust you enough to sit down with you.", ("trust", p)),
             Need("You cannot sit down to an empty table: bring something filling.", have(("nutritious", 6)))]),
        Fix("Have the elder judge it, with you to speak for both", "Presence", Act("talk", "the elder", lm.pos),
            [Need(f"You must speak the {P} tongue well enough to be heard.", ("know", f"tongue:{p}"))]),
    ])
    pr.years = {"kind": "houses", "a": d["a"], "b": d["b"]}
    return questgen._tell(pr, "houses", p, place=town, P=P, thing=f"{a} and {b}")


def _succession(questgen, world, lm, p: int, o: int, d: dict):
    Fix, Act, Need, Problem = questgen.Fix, questgen.Act, questgen.Need, questgen.Problem
    town = str(lm.name)
    heir, rival, was = d["names"]
    P, Q = str(world.cultures[p].name), str(world.cultures[o].name)
    ch = {"kind": "side", "text": f"Choose who leads {town}",
          "why": f"{heir} took up the seat when {was or 'the old elder'} died; {rival} says it was promised to them.",
          "at": lm.pos, "options": [
              {"key": "a", "label": f"Stand for {heir}", "text": f"Stand for {heir}, who holds the seat",
               "about": f"{heir} has kept {town} going since the elder died.", "act": f"Give {heir} your word",
               "shift": {str(p): 1}, "trust": p, "news": f"{heir} kept the seat of {town}, with your word behind them."},
              {"key": "b", "label": f"Stand for {rival}", "text": f"Stand for {rival}, who claims the seat",
               "about": f"{rival} has the young of {town} behind them" + (f", and the {Q}" if o != p else "") + ".",
               "act": f"Give {rival} your word", "shift": {str(o): 1, str(p): -1} if o != p else {str(p): 1}, "trust": o,
               "news": f"{rival} took the seat of {town} from {heir}, with your word behind them."}],
          "clues": []}
    pr = Problem(("succession", town), f"Settle who leads {town}",
                 f"{was or 'The elder'} of {town} died while your ship was away; {heir} took up the seat, and {rival} claims it.", 0.9, [
        Fix(f"Keep {heir} in the seat by the old rite", "Memory", Act("talk", "the council", lm.pos),
            [Need(f"You must stand for {heir}.", ("chose", "a")), Need(f"The rite is in the {P} tongue.", ("know", f"tongue:{p}"))]),
        Fix(f"Seat {rival} before the whole town", "Presence", Act("talk", "the council", lm.pos),
            [Need(f"You must stand for {rival}.", ("chose", "b")), Need(f"The {Q} must trust you.", ("trust", o))]),
    ], twist={"choice": ch})
    pr.years = {"kind": "heir", "heir": d["heir"], "rival": d["rival"]}
    return questgen._tell(pr, "succession", p, place=town, P=P, Q=Q)


# ---------------------------------------------------------------------------------------------------- in play
def vouch(scene) -> list[str]:
    """A friend who knows your face speaks for you: their people's trust step is done (once a landing)."""
    from . import play, years

    st = scene.state
    sp = getattr(scene, "saga", None)
    if sp is None or not play.on() or "vouched" in st.claimed or scene.world.planet is None:
        return []
    st.claimed.append("vouched")
    sim = play.of(scene)
    if not sim.body:
        return []
    out = []
    for node in sp.saga.nodes.values():
        if node.key[:1] != ("trust",) or node.id in st.saga_cleared or not isinstance(node.key[1], int):
            continue
        friends = sorted((p for p in sim.people.values() if p.alive and p.people == node.key[1] and years.knows_face(sim, p)
                          and sim.regard(p) >= FRIEND and p.age >= 16), key=lambda p: (-sim.regard(p), p.id))
        if not friends:
            continue
        f = friends[0]
        st.saga_cleared.append(node.id)
        town = sim.towns.get(f.town)
        people = scene.world.cultures[node.key[1]].name if scene.world.cultures else "folk"
        out.append(f"{f.name} of {town.name if town else 'their town'} knows your face and speaks for you: the {people} "
                   "trust you already.")
    return out


def after_win(play_, scene) -> list[str]:
    """The world does what the quest settled."""
    from . import play

    pr = play_.saga.problem
    yrs = getattr(pr, "years", None)
    if not yrs or not play.on():
        return []
    if yrs["kind"] == "grudge":
        play.act(scene, "amends", id=yrs["id"])
        return []
    if yrs["kind"] == "houses":
        play.act(scene, "reconcile", a=yrs["a"], b=yrs["b"])
        return []
    if yrs["kind"] == "heir":
        chose_b = any(n.key == ("chose", "b") and n.id in scene.state.saga_cleared for n in play_.saga.nodes.values())
        if chose_b:
            play.act(scene, "seat", id=yrs["rival"], was=yrs["heir"])
            sim = play.of(scene)
            return [f"{marks.cap(sim.people[yrs['rival']].name)} sits where {sim.people[yrs['heir']].name} sat."]
    return []
