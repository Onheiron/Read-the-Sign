"""M47 the people you know: what you saw and were told of folk and towns, families that feel what is done to their own,
houses at odds as a quest, and fame that travels between the sites of a planet."""

from types import SimpleNamespace

from test_sim import make

from read_the_sign import questgen
from read_the_sign.fauna import generate_species
from read_the_sign.sim import fame, history, known, years
from read_the_sign.sim.engine import YOU
from read_the_sign.state import RunState


def _scene(sim, pos=None):
    st = RunState(build_seed=sim.world.seed, site=[0, 0, 0], event_seed=sim.seed, avatar_id="a1")
    return SimpleNamespace(state=st, pos=pos or (0, 0))


def _big_town(sim):
    return max(sim.towns.values(), key=lambda t: len(sim._townsfolk(t)))


def test_what_you_see_of_a_town_and_its_folk_is_kept_dated():
    sim, _ = make(ev=41)
    t = _big_town(sim)
    sc = _scene(sim, t.pos)
    p = next(x for x in sim._townsfolk(t) if x.kin and x.age > 20)
    known.town(sc, sim, t)
    known.person(sc, sim, p, "talked")
    rec = sc.state.folk_known["towns"][t.key]
    assert rec["name"] == str(t.name) and rec["how"] == "seen" and rec["folk"] > 0
    lines = known.lines(sc.state)
    assert any(str(t.name) in line for line in lines) and any(p.name in line and "family" in line for line in lines)
    p.alive, p.cause = False, "fever"  # the next time you walk in, you hear they died
    sc.state.turn = 50
    known.town(sc, sim, t)
    assert not sc.state.folk_known["people"][p.id]["alive"]
    assert known.rows(SimpleNamespace(state=sc.state), 70)


def test_a_wrong_to_one_of_a_house_is_felt_by_the_house():
    sim, _ = make(ev=42)
    t = _big_town(sim)
    p = next(x for x in sim._townsfolk(t) if len(x.kin) >= 2 and x.age > 20)
    far = [sim.people[k] for k in p.kin]
    for k in far:
        k.pos = (k.pos[0] + 30, k.pos[1])  # not there to see it
    sim.event("stranger robbed", p.pos, [p.id], {"town": t.key}, 3)
    assert all(k.opinion.get(YOU, 0) < -30 for k in far if k.alive)


def test_a_friend_takes_you_to_their_house():
    sim, _ = make(ev=43)
    t = _big_town(sim)
    p = next(x for x in sim._townsfolk(t) if x.kin)
    kin = [sim.people[k] for k in p.kin]
    before = [k.opinion.get(YOU, 0) for k in kin]
    sim.act("introduce", {"id": p.id})
    assert all(k.opinion.get(YOU, 0) > b for k, b in zip(kin, before) if k.alive)


def test_two_houses_at_odds_are_a_quest_and_peace_holds():
    sim, _ = make(ev=44)
    t = _big_town(sim)
    a, b = [x for x in sim._townsfolk(t) if x.age > 20][:2]
    a.opinion[b.id], b.opinion[a.id] = -80, -70
    found = history.read(sim)
    d = next(d for k, d in found[str(t.name)] if k == "houses")
    w = sim.world
    e = questgen.Engine(w, generate_species(w), 77)
    pr = history.apply(questgen, w, questgen.problems(e.f, e.r, e.lair), str(t.name), "houses", d)
    assert pr.key == ("houses", str(t.name)) and a.name in pr.text and pr.stake
    sim.act("reconcile", {"a": a.id, "b": b.id})
    assert not any(k == "feud" for k, _d in sim.troubles(t))


def test_word_of_a_body_reaches_the_other_sites_of_the_planet(tmp_path):
    sim, _ = make(ev=45)
    w = sim.world
    st = RunState(build_seed=w.seed, site=[0, 0, 0], event_seed=45, avatar_id="a1")
    for p in sim.people.values():
        if p.people == 0 and p.age > 14:
            p.opinion["you:a1"] = -60
    sim.event("stranger stole", _big_town(sim).pos, [], {"town": _big_town(sim).key}, 2)
    fame.record(tmp_path, st, w, sim, 10.0)
    other, _ = make(ev=46)
    st2 = RunState(build_seed=w.seed + 1, site=[0, 0, 1], event_seed=46, avatar_id="a1")
    news = fame.spread(tmp_path, st2, other.world, other, -1.0)
    assert news and "stole from their granary" in news[0]
    years.arrive_as(other, "a1")
    folk = [p for p in other.people.values() if p.people == 0 and p.age > 14]
    assert sum(other.regard(p) for p in folk) / len(folk) < -5
    assert not fame.spread(tmp_path, st2, other.world, other, 99.0)  # nothing newer than the site's own last landing
