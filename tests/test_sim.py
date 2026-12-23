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
