"""M46 the stories grow from the years: quests from what a kept world lived through and from what you did there."""

from test_sim import make
from test_years import _keep, _land

from read_the_sign import questgen
from read_the_sign.fauna import generate_species
from read_the_sign.sim import history
from read_the_sign.sim.engine import YOU


def test_a_seat_taken_while_away_is_claimed_by_another(tmp_path, monkeypatch):
    from read_the_sign import features

    for f in ("cycle", "sim"):
        monkeypatch.setitem(features.DEFAULTS, f, True)
    sim, _ = make(ev=31)
    elder = next(p for p in sim.people.values() if p.named and p.job == "elder")
    sim._die(elder, "age")
    _keep(tmp_path, sim)
    _, _, after = _land(tmp_path, sim, "a1", gone=3)
    found = history.read(after)
    heir = next(d for trs in found.values() for k, d in trs if k == "heir")
    assert after.people[heir["heir"]].job == "elder" and heir["rival"] != heir["heir"]
    from read_the_sign.sim import quests

    w = sim.world
    sp = generate_species(w)
    found = quests.troubles(w, sp, 77)  # what questgen reads at landing
    assert any(k == "heir" for trs in found.values() for k, _d in trs)
    e = questgen.Engine(w, sp, 77)
    probs = questgen.problems(e.f, e.r, e.lair)
    quests.apply(w, probs, found)
    seat = next(pr for pr in probs if pr.key[0] == "succession" and getattr(pr, "years", None))
    again = questgen.problems(e.f, e.r, e.lair)
    quests.apply(w, again, found, done=frozenset({"|".join(seat.key)}))
    assert not any(getattr(pr, "years", None) for pr in again)  # settled once, it stays settled
    assert after.people[heir["rival"]].name in seat.why and seat.twist["choice"]["kind"] == "side"
    assert sum(pr.key == seat.key for pr in probs) == 1  # it takes the place of the town's made-up heirs


def test_who_you_wronged_holds_a_grudge_and_amends_mend_it(tmp_path):
    sim, _ = make(ev=32)
    town = max(sim.towns.values(), key=lambda t: len(sim._townsfolk(t)))
    p = next(x for x in sim._townsfolk(town) if x.age >= 20)
    p.opinion[YOU] = -80
    p.beliefs["stranger robbed:x"] = {"data": {}}
    sim.met.add(p.id)
    _keep(tmp_path, sim)
    _, _, after = _land(tmp_path, sim, "a1", gone=2)
    g = next(d for k, d in history.read(after).get(str(town.name), []) if k == "grudge")
    assert g["id"] == p.id and g["why"] == "you robbed them on the road"
    w = sim.world
    q = questgen.Engine(w, generate_species(w), 77)
    made = history.apply(questgen, w, questgen.problems(q.f, q.r, q.lair), str(town.name), "grudge", g)
    assert made.key == ("grudge", str(town.name)) and p.name in made.text and made.stake
    after.act("amends", {"id": p.id})
    assert after.regard(after.people[p.id]) >= 30
    _, _, other = _land(tmp_path, sim, "a2", gone=2, ev=80)
    assert not any(k == "grudge" for trs in history.read(other).values() for k, _d in trs)  # another body: a stranger


def test_the_outlaw_cast_out_has_a_name_and_a_story():
    sim, _ = make(ev=33)
    town = max(sim.towns.values(), key=lambda t: len(sim._townsfolk(t)))
    folk = sim._townsfolk(town)
    thief = next(x for x in folk if x.age >= 20 and not x.named)
    elder = next((x for x in folk if x.job == "elder"), folk[0])
    sim._cast_out(thief, town, elder)
    sim.base = 1  # a kept world
    o = next(d for k, d in history.read(sim)[str(town.name)] if k == "outlaw")
    assert o["id"] == thief.id and o["cast"]
