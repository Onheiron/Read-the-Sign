"""M45 the planet remembers: a site's living world is kept between landings and goes on while the ship is away."""

from test_sim import make

from read_the_sign.fauna import generate_species
from read_the_sign.flora import generate_flora
from read_the_sign.sim import store, years
from read_the_sign.sim.engine import YOU
from read_the_sign.state import RunState


def _keep(tmp_path, sim, aid="a1", turn=24 * 5, epoch=10.0):
    store.folder = tmp_path
    st = RunState(build_seed=sim.world.seed, site=[0], event_seed=sim.seed, avatar_id=aid)
    st.turn = turn
    store.live(st, sim)
    store.keep_site(st, sim.world, epoch)
    return st


def _land(tmp_path, sim, aid, gone, ev=77):
    w = sim.world
    st = RunState(build_seed=w.seed, site=[0], event_seed=ev, avatar_id=aid)
    news = store.advance(st, w, generate_species(w), generate_flora(w), 10.0 + gone, tmp_path / "current.json")
    return st, news, store.start(w, generate_species(w), generate_flora(w), ev)


def test_the_same_folk_live_on_and_grow_older(tmp_path):
    sim, _ = make(ev=21)
    ages = {p.id: p.age for p in sim.people.values() if p.alive}
    _keep(tmp_path, sim)
    _, news, after = _land(tmp_path, sim, "a1", gone=200)
    assert after.base == after.t and after.t > sim.t  # the landing's turn 0 falls after the days that went by
    older = [after.people[i].age > a for i, a in ages.items() if after.people[i].alive]
    assert older and all(older)
    assert set(ages) <= set(after.people)  # nobody new by magic: the same ids, and the dead stay dead
    assert isinstance(news, list)
    assert store.start(sim.world, generate_species(sim.world), generate_flora(sim.world), 9999).base == 0  # another landing


def test_they_know_the_face_of_a_body_they_saw(tmp_path):
    sim, _ = make(ev=22)
    town = max(sim.towns.values(), key=lambda t: len(sim._townsfolk(t)))
    friend = sim._townsfolk(town)[0]
    friend.opinion[YOU] = 50
    sim.met.add(friend.id)
    _keep(tmp_path, sim, aid="a1")
    _, _, same = _land(tmp_path, sim, "a1", gone=5, ev=78)
    assert same.regard(same.people[friend.id]) == 50 and years.knows_face(same, same.people[friend.id])
    _, _, other = _land(tmp_path, sim, "a2", gone=5, ev=79)
    p = other.people[friend.id]
    assert not years.knows_face(other, p) and 0 < other.regard(p) < 50  # only stories of strangers from the sky


def test_a_dead_elder_is_followed_by_someone_of_their_town(tmp_path):
    from read_the_sign.sim import play

    sim, _ = make(ev=23)
    elder = next(p for p in sim.people.values() if p.named and p.job == "elder")
    sim._die(elder, "age")
    _keep(tmp_path, sim)
    st, news, after = _land(tmp_path, sim, "a1", gone=3)
    heir = next(p for p in after.people.values() if p.alive and p.folk_id == elder.folk_id)
    assert heir.id != elder.id and heir.job == "elder"
    assert st.folk_names[elder.folk_id] == heir.name
    assert any(elder.name in n and heir.name in n for n in news)
    play.rename_folk(sim.world, st.folk_names)
    from read_the_sign import folk

    assert str(folk.by_id(sim.world, elder.folk_id).name) == heir.name


def test_a_town_the_land_lost_sends_its_folk_to_another(tmp_path):
    sim, _ = make(ev=24)
    _keep(tmp_path, sim)
    town = min(sim.towns.values(), key=lambda t: t.key)
    folk = [p.id for p in sim._townsfolk(town)]
    lm = sim.world.landmarks[tuple(town.pos)]
    kind, lm.kind = lm.kind, "ruin"
    try:
        _, news, after = _land(tmp_path, sim, "a1", gone=2)
    finally:
        lm.kind = kind
    assert town.key not in after.towns
    assert all(after.people[i].town != town.key for i in folk)
    assert any(str(town.name) in n for n in news)
