"""M23 the turns a quest can take (twists.py): a deadline, someone in your care, a target that moves, a front."""

import random

from read_the_sign import causes, changes, cycle, deeds, questgen, system, titles, twists
from read_the_sign.fauna import generate_species
from read_the_sign.state import RunState
from read_the_sign.world import World


def test_every_twist_is_known_everywhere():
    for kind, (tag, *_rest) in twists.STORIES.items():
        assert kind in questgen.STORIES and kind in cycle.NODE_KIND and kind in causes.FAMILY
        assert tag in titles.TAGS
    assert set(twists.ESCALATE) <= set(deeds.ESCALATE) and set(twists.GROWS) <= set(changes.GROWS)
    for kind, lines in twists.GROWS.items():
        for line in lines:
            line.format(place="X", P="Y", thing="it")
    for _nxt, text in twists.ESCALATE.values():
        text.format(town="X")


def _problems(sd):
    out = []
    for b in system.system(sd).bodies:
        for site in (b.sites if b.peoples else [])[:1]:
            w = World(site.seed, site)
            sp = generate_species(w)
            e = questgen.Engine(w, sp, 5)
            out.append((w, sp, questgen.problems(e.f, random.Random(1), e.lair)))
    return out


def test_twists_come_from_the_land():
    kinds, shapes = set(), set()
    for sd in range(7300, 7303):
        for _w, _sp, probs in _problems(sd):
            for pr in probs:
                if pr.twist:
                    kinds.add(pr.key[0])
                    shapes |= set(pr.twist) & {"days", "charge", "roam", "front"}
    assert shapes == {"days", "charge", "roam", "front"}
    assert len(kinds & set(twists.STORIES)) >= 6


class _Scene:
    def __init__(self, world, play, st):
        self.world, self.saga, self.state, self.pos = world, play, st, tuple(world.start)
        self.said = []

    def write(self, text):
        self.said.append(text)

    def place_label(self, pos):
        return f"{pos[0]},{pos[1]}"

    def knows_tile(self, pos):
        return ""


def _play_with(kind):
    from read_the_sign import saga

    for sd in range(7300, 7310):
        for b in system.system(sd).bodies:
            for site in b.sites[:1]:
                w = World(site.seed, site)
                sp = generate_species(w)
                for ev in range(1, 30):
                    q = questgen.generate(w, sp, ev)
                    if kind in (q.problem.twist or {}):
                        st = RunState(build_seed=site.seed, event_seed=ev)
                        return w, saga.SagaPlay(w, sp, st), st
    raise AssertionError(f"no quest with a {kind}")


def test_a_charge_is_taken_and_can_be_lost():
    w, play, st = _play_with("charge")
    node = next(n for n in play.saga.nodes.values() if n.key[0] == "charge")
    goal = play.saga.nodes[play.saga.goal]
    assert any(node.id in way.needs for way in goal.ways)
    scene = _Scene(w, play, st)
    st.saga_cleared.append(node.id)
    assert twists.take(play, node, scene) and twists.charge_ok(play)
    lines = twists.hurt_charge(scene, 99, "A fall.")
    assert not twists.charge_ok(play) and node.id not in st.saga_cleared and any("lost" in x for x in lines)
    assert play.closed(node)


def test_the_clock_runs_out():
    _w, play, st = _play_with("days")
    left = twists.days_left(play)
    assert left and not play.lost()
    st.turn += left * 24
    assert twists.overdue(play) and play.lost()


def test_a_target_moves_and_is_known_only_where_you_saw_it():
    _w, play, st = _play_with("roam")
    goal = play.saga.nodes[play.saga.goal]
    play.open_next()
    first = goal.pos
    assert twists.located(play, first) is False
    st.twist["seen"] = twists._stop_id(play)
    assert twists.located(play, first) is True
    st.turn += twists.of(play)["roam"]["hours"]
    play.open_next()
    assert goal.pos != first and twists.located(play, goal.pos) is False


def test_a_front_spreads_toward_its_target():
    _w, play, st = _play_with("front")
    fr = twists.front(play)
    target = fr.target
    assert not fr.covers(target, 0)
    days = twists.days_left(play)
    assert fr.covers(target, days)
    if fr.kind != "sickness":
        play.open_next()
        early = play.saga.nodes[play.saga.goal].pos
        st.turn += 48
        play.open_next()
        assert play.saga.nodes[play.saga.goal].pos != early or fr.covers(early, 2)
