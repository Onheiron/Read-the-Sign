"""M42 the living world in the game (flag `sim`): the run's world goes on hour by hour (engine.py) and what you see,
hear and are told comes from it (tell.py).

- `of(scene)`: the run's `Sim`, made from the event seed and run up to the hour you are at; nothing of it is saved but
  the narrator's memory (`state.sim`): the same seed and hour give the same world, so a saved run comes back as it was.
- `view(scene)`: what is happening around you now, added to every view, also when the land itself has not changed.
- `news(scene, folk)`: what someone you talk to has heard; `square(scene)`: what is said in the square.
- `arrive(scene)`: a stranger in town is news too, and it travels.
- `protect`: the persons a quest needs (who knows its causes, who asked you) do not die before you reach them.
"""

from __future__ import annotations

import math

from .. import clock, features, marks
from . import known

TOLD = 800  # sentences remembered (the oldest are let go)


def on() -> bool:
    return features.enabled("sim") and features.enabled("cycle")


def of(scene):
    sim = getattr(scene, "_sim", None)
    if sim is None:
        from . import store
        from .names import Names
        from .tell import Teller

        species = list(scene.species.values()) if isinstance(scene.species, dict) else list(scene.species)
        mem = scene.state.sim
        acts = [list(a) for a in mem.get("acts", [])]
        sim = store.load(scene.state, scene.world, species, scene.flora, acts)  # M44: kept beside the save
        if sim is None:
            sim = store.start(scene.world, species, scene.flora, scene.state.event_seed)  # M45: the site's own, or new
            sim.acts = acts  # M43: what you did, done again at its hour
        sim.body = scene.state.avatar_id or sim.body
        sim.protected = protect(scene)
        teller = Teller(sim, Names(sim, scene.codex))
        store.live(scene.state, sim)
        teller.told = set(mem.get("told", []))
        teller.seen = dict(mem.get("seen", {}))
        teller.last = dict(mem.get("last", {}))
        teller.heard_events = set(mem.get("heard", []))
        sim.teller = teller
        scene._sim = sim
    sim.run(scene.state.turn)
    _known(scene, sim)
    return sim


def rename_folk(world, names: dict) -> None:
    """M45: a place the quests know (folk.py) held now by someone else, its old holder having died between landings."""
    from .. import folk

    for f in folk.everyone(world):
        name = names.get(f.id)
        if name and str(f.name) != name:
            f.name = marks.Name(name, "folk", f.id)


def protect(scene) -> set[str]:
    play = getattr(scene, "saga", None)
    out = set()
    if play is not None:
        for lk in play.links():
            if lk.knower is not None:
                out.add(lk.knower.id)
        asker = getattr(play, "asker", None)
        p = asker() if callable(asker) else asker
        if p is not None and hasattr(p, "id"):
            out.add(p.id)
    return out


def _known(scene, sim) -> None:
    talked = {d.rsplit(":", 1)[-1] for d in scene.state.deeds if d.startswith("talked:")}
    for p in sim.people.values():
        if p.folk_id and p.folk_id in talked:
            sim.teller.known.add(p.id)


def _save(scene, sim) -> None:
    t = sim.teller
    told = list(t.told)[-TOLD:]
    scene.state.sim = {"told": told, "seen": t.seen, "last": t.last, "heard": list(t.heard_events)[-TOLD:], "acts": sim.acts}


def sight(scene) -> list[tuple[int, int]]:
    w, (x, y) = scene.world, scene.pos
    reach = 2 if clock.moment(scene.state.turn).period == "night" else 4
    return [(x + dx, y + dy) for dx in range(-reach, reach + 1) for dy in range(-reach, reach + 1)
            if w.inside(x + dx, y + dy) and math.hypot(dx, dy) <= reach + 0.5]


def view(scene) -> str:
    if not on() or scene.world.planet is None:
        return ""
    sim = of(scene)
    lines = sim.teller.here(tuple(scene.pos), sight(scene))
    _save(scene, sim)
    return " ".join(lines)


def arrive(scene) -> None:
    """You walk into a town: they will talk of you."""
    if not on():
        return
    sim = of(scene)
    town = sim._town_at(scene.pos)
    if town is None:
        return
    key = f"stranger:{town.key}:{scene.state.turn // 24}"
    if key in sim.teller.heard_events:
        return
    sim.teller.heard_events.add(key)
    sim.event("stranger", town.pos, [], {"town": town.key}, 2)


def person(scene, folk_person):
    if not on():
        return None
    sim = of(scene)
    return next((p for p in sim.people.values() if p.folk_id == folk_person.id), None)


def alive(scene, folk_person) -> bool:
    p = person(scene, folk_person)
    return p is None or p.alive


def met(scene, folk_person) -> None:
    """M47: someone of folk.py you spoke to: what you saw of them, kept in the People tab."""
    p = person(scene, folk_person)
    if p is not None and p.alive:
        known.person(scene, scene._sim, p, "talked")


INTRODUCE = 35  # M47: what someone must think of you to take you home to their own


def news(scene, folk_person, n: int = 2) -> list[str]:
    p = person(scene, folk_person)
    if p is None or not p.alive:
        return []
    sim = scene._sim
    sim.teller.known.add(p.id)
    said = sim.teller.news(p, sim._town_at(scene.pos), n)
    known.person(scene, sim, p, "talked")  # M47
    told = known.heard(scene, sim, p)
    _save(scene, sim)
    out = [f"{folk_person.name} tells you: \"{marks.cap(line)}\"" for line in said if line]
    if told:
        rec = scene.state.folk_known["towns"].get(next(k for k, t in sim.towns.items() if str(t.name) == told), {})
        bits = [f"food for about {rec['days']:g} days" if rec.get("days", 0) >= 0.5 else "the granary empty"]
        if rec.get("sick"):
            bits.append(f"{rec['sick']} sick")
        if rec.get("leader"):
            bits.append(f"{rec['leader']} leads them")
        out.append(f"{folk_person.name} has had word from {told}: {', '.join(bits)}.")
    kin = [sim.people[k] for k in sorted(p.kin) if k in sim.people and sim.people[k].alive and sim.people[k].age > 6]
    if kin and sim.regard(p) >= INTRODUCE and f"intro:{p.id}" not in scene.state.claimed:  # M47: a friend's house
        scene.state.claimed.append(f"intro:{p.id}")
        sim.act("introduce", {"id": p.id})
        for k in kin:
            known.person(scene, sim, k, "introduced")
        names = ", ".join(f"{k.name} ({p.kin[k.id]})" for k in kin[:4])
        out.append(f"{folk_person.name} takes you home to meet their house: {names}. What {folk_person.name} says of you, "
                   "they will believe.")
        _save(scene, sim)
    return out


def square(scene, n: int = 3) -> list[str]:
    """What is said in the square: the freshest of what those here have heard."""
    if not on():
        return []
    sim = of(scene)
    town = sim._town_at(scene.pos)
    if town is None:
        return []
    folk = [p for p in sim._townsfolk(town) if tuple(p.pos) == tuple(town.pos) and p.age > 12]
    out, keys = [], set()
    for p in sorted(folk, key=lambda q: (-len(q.beliefs), q.id)):
        for b in sorted(p.beliefs.values(), key=lambda b: (-b["data"].get("weight", 1), -b["heard"])):
            if b["key"] in keys or b["key"] in sim.teller.heard_events or b["data"].get("kind") == "stranger":
                continue
            line = sim.teller.gossip(b, p, town)
            if line:
                keys.add(b["key"])
                sim.teller.heard_events.add(b["key"])
                out.append(f"{marks.cap(sim.teller.who(p))} says: \"{line}\"")
                break
        if len(out) >= n:
            break
    troubles = sim.troubles(town)
    if troubles:
        out.append(_trouble_line(sim, town, troubles[0]))
    _save(scene, sim)
    return [x for x in out if x]


def _trouble_line(sim, town, trouble) -> str:
    kind, d = trouble
    name = sim.teller.names.place(town.key)
    if kind == "hunger":
        return f"Everyone you speak to comes back to the same thing: the granary of {name} will not last the season."
    if kind == "fever":
        return f"Half the talk is of the sick: {count(len(d['sick']))} of them have the fever."
    if kind == "beast":
        return f"Nobody goes out after dusk: {sim.teller.names.beast(d['species'], 1)} has struck near {name} {d['times']} times."
    if kind == "game":
        return f"The hunters grumble: the {sim.teller.names.beast(d['species'], 2)} they lived on are nearly all gone."
    if kind == "outlaw":
        return "Travellers are warned: there are outlaws on the roads, folk cast out for thieving."
    if kind == "feud":
        a, b = (sim.people[x] for x in d["pair"])
        return f"Two houses here no longer speak: {sim.teller.who(a)} and {sim.teller.who(b)}, and the town takes sides."
    return ""


def count(n: int) -> str:
    from .tell import count as c

    return c(n)


# --- M43: what you do changes the world -------------------------------------------------------------------------------
def act(scene, kind: str, **data) -> str:
    """Tell the living world what you did (a hunt, food given, the sick tended, food sold or bought)."""
    if not on() or scene.world.planet is None:
        return ""
    sim = of(scene)
    got = sim.act(kind, data)
    _save(scene, sim)
    return got


def town_key(scene) -> str:
    if not on():
        return ""
    t = of(scene)._town_at(scene.pos)
    return t.key if t is not None else ""


def need(scene) -> dict:
    """What the town you stand in is short of, as the living world has it: {"hunger": days, "fever": sick}."""
    if not on() or scene.world.planet is None:
        return {}
    sim = of(scene)
    town = sim._town_at(scene.pos)
    if town is None:
        return {}
    out = {}
    for kind, d in sim.troubles(town):
        if kind == "hunger":
            out["hunger"] = d["days"]
        elif kind == "fever":
            out["fever"] = len(d["sick"])
    return out


def hungry_town_near(scene, reach: int):
    """(key, name) of a town within reach whose granary is short, or None."""
    if not on() or scene.world.planet is None:
        return None
    sim = of(scene)
    for t in sorted(sim.towns.values(), key=lambda t: math.dist(t.pos, scene.pos)):
        if math.dist(t.pos, scene.pos) > reach:
            break
        if any(k == "hunger" for k, _d in sim.troubles(t)):
            return t.key, t.name
    return None


# --- M44: what they think of you, and who walks with you --------------------------------------------------------------
JOB_KINDS = {"hunter": ("wild", "beast", "food"), "gatherer": ("wild", "food"), "herder": ("wild", "beast"),
             "healer": ("food", "people"), "trader": ("people", "craft"), "crafter": ("craft", "build"),
             "farmer": ("food",), "keeper": ("lore", "people"), "elder": ("people",)}
JOB_WORDS = {"hunter": "knows the beasts", "gatherer": "knows what grows", "herder": "knows the herds",
             "healer": "knows the sick", "trader": "knows the roads and the bargains", "crafter": "has clever hands",
             "farmer": "knows the land", "keeper": "knows the old ways", "elder": "is listened to"}
COMES = {"hunter", "gatherer", "herder", "healer", "trader", "crafter", "farmer"}  # who could leave their work to walk with you


def regard_of(scene, folk_person) -> float:
    p = person(scene, folk_person)
    return scene._sim.regard(p) if p is not None else 0.0


def welcome(scene, lm) -> list[str]:
    """Walking into a town that has heard of you: once a day they take you in, or shut their doors."""
    if not on() or scene.world.planet is None:
        return []
    sim = of(scene)
    town = sim._town_at(scene.pos)
    st = scene.state
    if town is None:
        return []
    out = _faces(sim, town, st, scene)
    known.town(scene, sim, town)  # M47: what you see of it, kept in the journal's People tab
    key = f"welcome:{town.key}:{st.turn // 24}"
    if key in st.claimed:
        return out
    like = sim.fondness(town)
    if like >= 18:
        from .. import survival

        st.claimed.append(key)
        st.food = survival.FULL
        return out + [(f"Word of you has come to {lm.name} before you. They take you in like one of their own: a full bowl, "
                 "a place by the fire, children sent to fetch you water.")]
    if like <= -30:
        st.claimed.append(key)
        st.claimed.append(f"shunned:{town.key}:{st.turn // 24}")
        return out + [f"Doors close as you come into {lm.name}. They know what you did; nobody will feed you or sell to you today."]
    return out


def _faces(sim, town, st, scene=None) -> list[str]:
    """M45, once a landing per town: those who knew this body on an earlier landing know it again; to the others you are
    one more stranger from the sky, of the kind they have heard of."""
    from . import years

    key = f"face:{town.key}"
    if key in st.claimed:
        return []
    st.claimed.append(key)
    folk = [p for p in sim._townsfolk(town) if p.age > 6]
    knew = sorted((p for p in folk if years.knows_face(sim, p)), key=lambda p: (-abs(sim.regard(p)), p.id))
    walked = [p for p in knew if years.walked_before(sim, p)]
    if scene is not None:
        for p in knew[:6]:
            known.person(scene, sim, p, "knew your face")
    if walked:
        p = walked[0]
        return [f"{p.name} comes running when they see you: you walked together, the last time you came down."]
    if knew:
        p = knew[0]
        how = ("and smiles" if sim.regard(p) >= 10 else "and looks away" if sim.regard(p) <= -10 else "and stares")
        more = f"; {_count(len(knew) - 1)} more here know you too" if len(knew) > 1 else ""
        return [f"{p.name} knows your face at once {how}: you have been here before, in this same body{more}."]
    heard = [p.opinion.get("ship", 0) for p in folk if p.opinion.get("ship")]
    if heard and abs(sum(heard) / len(folk)) >= 6:
        good = sum(heard) > 0
        return ["Nobody here knows your face, but they have heard of strangers who come down from the sky, "
                + ("and they are glad of one." if good else "and they keep their children close.")]
    return []


def shunned(scene, lm) -> bool:
    return f"shunned:{lm.pos[0]},{lm.pos[1]}:{scene.state.turn // 24}" in scene.state.claimed


def companions(scene) -> list:
    """Folk of this town who think well enough of you to leave their work and walk with you."""
    if not on() or scene.world.planet is None or scene.state.follower:
        return []
    sim = of(scene)
    town = sim._town_at(scene.pos)
    if town is None:
        return []
    from . import years

    return sorted((p for p in sim._townsfolk(town) if 18 <= p.age <= 58 and p.job in COMES and not p.sick and p.health > 60
                   and sim.regard(p) >= (15 if years.walked_before(sim, p) else 30)),
                  key=lambda p: (not years.walked_before(sim, p), -sim.regard(p), p.id))[:2]


def walked_before(scene, p) -> bool:
    """M45: they walked with this body on an earlier landing."""
    from . import years

    return years.walked_before(of(scene), p)


def follow(scene, p) -> str:
    sim = of(scene)
    sim.act("follow", {"id": p.id})
    known.person(scene, sim, p, "walked")
    scene.state.follower = {"id": p.id, "name": str(p.name), "job": p.job, "town": p.town, "hp": round(p.health), "hours": 0}
    _save(scene, sim)
    return (f"{p.name} talks it over with {'his' if p.sex == 'm' else 'her'} house, packs a bag, and falls in beside you. "
            f"{'He' if p.sex == 'm' else 'She'} {JOB_WORDS.get(p.job, 'knows the land')}.")


def let_go(scene) -> str:
    f = scene.state.follower
    if not f:
        return ""
    sim = of(scene)
    sim.act("leave", {"id": f["id"], "pos": list(scene.pos)})
    scene.state.follower = {}
    _save(scene, sim)
    return f"{f['name']} goes home to {sim.teller.names.place(f['town'])}, with your thanks and a story to tell."


def follower_bonus(st, kind: str, stat) -> tuple[int, str]:
    f = st.follower
    if not f or not stat:
        return 0, ""
    if kind in JOB_KINDS.get(f["job"], ()):
        return 2, f"{f['name']} at your side"
    return 0, ""


def share_wound(scene, n: int, cause: str) -> list[str]:
    """A heavy blow to you may fall on who walks with you too; they can die of it."""
    st = scene.state
    f = st.follower
    if not f or n < 3 or not on():
        return []
    from .. import rng

    r = rng.stream(st.event_seed, "follower-hurt", str(st.turn), cause)
    if r.random() > 0.35:
        return []
    hurt = n * 3
    f["hp"] = f["hp"] - hurt
    sim = of(scene)
    sim.act("hurt", {"id": f["id"], "n": hurt})
    _save(scene, sim)
    if f["hp"] <= 0:
        st.follower = {}
        return [(f"{f['name']} is caught in it too, and does not get up. You carry {f['name']} as far as you can; "
                 f"the news will reach {sim.teller.names.place(f['town'])} before you do.")]
    return [f"{f['name']} is hurt in it too, and walks on gritting {'his' if sim.people[f['id']].sex == 'm' else 'her'} teeth."]


def follower_trip(scene, hours: float) -> list[str]:
    """Who walks with you eats from your food: one helping every 8 hours on the way."""
    st = scene.state
    f = st.follower
    if not f:
        return []
    f["hours"] = f.get("hours", 0) + hours
    meals = int(f["hours"] // 8)
    if not meals:
        return []
    f["hours"] -= 8 * meals
    st.food = max(0, st.food - meals)
    return [f"{f['name']} shares your food on the way."]


def travellers(scene) -> list:
    """Traders of the living world on the road beside you."""
    if not on() or scene.world.planet is None:
        return []
    sim = of(scene)
    return [p for p in sim.people.values() if p.alive and not p.away and p.job == "trader" and p.path
            and math.dist(p.pos, scene.pos) <= 1.5]


def rob(scene, p) -> str:
    sim = of(scene)
    got = sim.act("rob", {"id": p.id, "pos": list(scene.pos)})
    _save(scene, sim)
    return got


def _count(n: int) -> str:
    return ["no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten"][n] if n <= 10 else str(n)
