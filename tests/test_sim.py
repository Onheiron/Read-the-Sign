"""M42 the living world: the simulation runs by itself and the narrator never says a sentence twice."""

from read_the_sign import clock
from read_the_sign.codex import Codex
from read_the_sign.fauna import generate_species
from read_the_sign.flora import generate_flora
from read_the_sign.sim.engine import Sim
from read_the_sign.sim.names import Names
from read_the_sign.sim.tell import Teller
from read_the_sign.state import RunState
from read_the_sign.system import seeds, world_for


def make(site="300082:0:1", ev=5):
    b, s = seeds(site)
    st = RunState(build_seed=b, site=s, event_seed=ev)
    w = world_for(st)
    clock.use_planet(w.planet, clock.year_offset(ev))
    flora = generate_flora(w)
    sim = Sim(w, generate_species(w), flora, ev)
    return sim, Teller(sim, Names(sim, Codex(st, w, flora)))


def test_the_world_moves_without_you():
    sim, _ = make()
    assert sim.towns and len(sim.people) > 40
    before = {p.id: (tuple(p.pos), p.doing) for p in sim.people.values()}
    sim.run(sim.t + 24 * 10)
    moved = sum(before[k] != (tuple(p.pos), p.doing) for k, p in sim.people.items() if k in before)
    assert moved > len(before) // 2
    assert {"caravan", "trade"} <= {e.kind for e in sim.events}
    assert any(p.beliefs for p in sim.people.values())


def test_same_seed_same_world():
    a, _ = make(ev=9)
    b, _ = make(ev=9)
    a.run(a.t + 72)
    b.run(b.t + 72)
    assert [(p.id, tuple(p.pos), p.doing) for p in a.people.values()] == [(p.id, tuple(p.pos), p.doing) for p in b.people.values()]


def test_the_narrator_does_not_repeat_itself():
    sim, teller = make(ev=11)
    town = max(sim.towns.values(), key=lambda t: len(sim._townsfolk(t)))
    said = []
    for _ in range(40):
        sim.run(sim.t + 6)
        said += teller.here(town.pos, [(town.pos[0] + 1, town.pos[1])])
    assert said
    assert len(said) == len(set(said))


def test_the_game_view_and_talk_read_the_living_world(monkeypatch):
    from read_the_sign import features, marks
    from read_the_sign.scenes import WorldScene, start_scene
    from read_the_sign.sim import play

    monkeypatch.setenv("READ_THE_SIGN_FEATURES", "cycle,saga,sim")
    features.configure(None)
    try:
        state = RunState(build_seed=17, event_seed=4)
        scene = start_scene(state, lambda _t: None)
        scene = scene.actions()[0].run() or scene
        ws = scene.actions()[0].run()
        assert isinstance(ws, WorldScene)
        town = next(lm for lm in ws.world.landmarks.values() if lm.kind in ("village", "town"))
        ws.state.pos = list(town.pos)
        ws.state.turn += 30
        lines = marks.plain(play.view(ws))
        assert lines and ws.state.sim["told"]
        again = marks.plain(play.view(ws))
        assert not (set(again.split(". ")) & set(lines.split(". ")) - {""})
        assert isinstance(play.square(ws), list)
    finally:
        monkeypatch.delenv("READ_THE_SIGN_FEATURES")
        features.configure(None)
        clock.use_planet(None)


def test_quests_grow_from_what_is_wrong_in_the_towns(monkeypatch):
    """M43: what the living world has wrong at landing tells the planet's problems, and may be the quest."""
    import random

    from read_the_sign import features, questgen
    from read_the_sign.sim import quests

    for f in ("cycle", "sim"):
        monkeypatch.setitem(features.DEFAULTS, f, True)
    b, s = seeds("458451:6:0")
    st = RunState(build_seed=b, site=s, event_seed=11)
    w = world_for(st)
    sp = generate_species(w)
    found = quests.troubles(w, sp, 11)
    assert found
    probs = questgen.problems(questgen.Facts(w, sp), random.Random(1))
    first = quests.apply(w, probs, found)
    assert all(getattr(p, "sim", False) for p in first)
    told = [p for p in probs if getattr(p, "sim", False)]
    assert told and any("granary" in p.why or "fever" in p.why or "struck" in p.why for p in told)


def test_what_you_do_stays_done_when_the_world_is_rebuilt():
    """M43: an act (food given, the sick tended, a hunt) is kept and done again at its hour when the sim is rebuilt."""
    b, s = seeds("458451:6:0")
    st = RunState(build_seed=b, site=s, event_seed=5)
    w = world_for(st)
    clock.use_planet(w.planet, clock.year_offset(5))
    sp = [x for x in generate_species(w) if x.id != "machine"]
    fl = generate_flora(w)
    a = Sim(w, sp, fl, 5)
    a.run(80)
    town = next(iter(a.towns.values()))
    before = town.granary
    a.act("give", {"town": town.key, "food": 40})
    assert town.granary == before + 40
    herd = next(h for h in a.herds.values() if h.wild and h.count > 1)
    a.act("hunt", {"species": herd.species, "pos": list(herd.pos)})
    a.run(200)
    b2 = Sim(w, sp, fl, 5)
    b2.acts = [list(x) for x in a.acts]
    b2.run(200)
    assert b2.towns[town.key].granary == a.towns[town.key].granary
    assert b2.herds[herd.id].count == a.herds[herd.id].count
    assert any(e.kind == "stranger gave" for e in b2.events)
    clock.use_planet(None)


def test_they_remember_what_you_did():
    """M44: food given makes friends of who saw it and who hears it; a theft seen makes enemies; a companion is away."""
    from read_the_sign.sim.engine import YOU

    b, s = seeds("458451:6:0")
    st = RunState(build_seed=b, site=s, event_seed=8)
    w = world_for(st)
    clock.use_planet(w.planet, clock.year_offset(8))
    sim = Sim(w, [x for x in generate_species(w) if x.id != "machine"], generate_flora(w), 8)
    sim.run(60)
    towns = list(sim.towns.values())
    good, bad = towns[0], towns[-1]
    sim.act("give", {"town": good.key, "food": 30})
    sim.act("steal", {"town": bad.key, "what": "granary", "n": 6, "seen": True})
    sim.run(24 * 6)
    assert sim.fondness(good) > 0 > sim.fondness(bad)
    p = next(q for q in sim._townsfolk(good) if q.age > 20)
    sim.act("follow", {"id": p.id})
    pos = tuple(p.pos)
    sim.run(24 * 7)
    assert p.away and tuple(p.pos) == pos
    sim.act("leave", {"id": p.id})
    assert not p.away and p.opinion.get(YOU, 0) >= 0
    clock.use_planet(None)


def test_the_living_world_is_kept_beside_the_save(tmp_path):
    """M44: a sim pickled beside the save comes back as it was, and runs on to the same world as one rebuilt from its seed."""
    from read_the_sign.sim import store

    b, s = seeds("458451:6:0")
    st = RunState(build_seed=b, site=s, event_seed=21)
    w = world_for(st)
    clock.use_planet(w.planet, clock.year_offset(21))
    sp = [x for x in generate_species(w) if x.id != "machine"]
    fl = generate_flora(w)
    sim = Sim(w, sp, fl, 21)
    sim.run(100)
    sim.act("give", {"town": next(iter(sim.towns)), "food": 20})
    st.turn = 100
    path = tmp_path / "run.json"
    store.live(st, sim)
    store._KEPT.pop(21, None)
    store.save(st, path)
    st.turn = 160
    back = store.load(st, w, sp, fl, [list(a) for a in sim.acts])
    assert back is not None and back.t == 100
    back.run(160)
    sim.run(160)
    assert {k: t.granary for k, t in back.towns.items()} == {k: t.granary for k, t in sim.towns.items()}
    assert store.load(st, w, sp, fl, []) is None  # what you did must agree
    clock.use_planet(None)
