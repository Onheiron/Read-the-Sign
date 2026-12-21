"""M26 the hour, the season, the way (timing.py)."""

import itertools
import random

from read_the_sign import causes, changes, clock, cycle, deeds, questgen, saga, system, timing, titles
from read_the_sign.fauna import generate_species
from read_the_sign.state import RunState
from read_the_sign.world import World


class _Scene:
    def __init__(self, world, play, st):
        self.world, self.saga, self.state, self.pos = world, play, st, tuple(world.start)
        self.said = []

    def write(self, text):
        self.said.append(text)

    def place_label(self, pos):
        return f"{pos[0]},{pos[1]}"

    def knows_people(self, p):
        return False

    def find_source(self):
        return "wild"

    def queue_find(self, *a, **k):
        pass


def test_every_kind_is_known_everywhere():
    for kind, (tag, *_rest) in timing.STORIES.items():
        assert kind in questgen.STORIES and kind in cycle.NODE_KIND and kind in causes.FAMILY and tag in titles.TAGS
    assert set(timing.ESCALATE) <= set(deeds.ESCALATE) and set(timing.GROWS) <= set(changes.GROWS)


def _play(want):
    for sd in range(7300, 7306):
        for b in system.system(sd).bodies:
            for site in (b.sites if b.peoples else [])[:2]:
                w = World(site.seed, site)
                sp = generate_species(w)
                for ev in range(1, 40):
                    q = questgen.generate(w, sp, ev)
                    if q.problem.key[0] == want:
                        clock.use_planet(w.planet, clock.year_offset(ev))
                        st = RunState(build_seed=site.seed, event_seed=ev)
                        play = saga.SagaPlay(w, sp, st)
                        return w, play, st, _Scene(w, play, st)
    raise AssertionError(f"no {want}")


def test_the_troubles_come_from_the_sky_and_the_land():
    kinds = set()
    for sd in range(7300, 7302):
        for b in system.system(sd).bodies:
            for site in (b.sites if b.peoples else [])[:2]:
                w = World(site.seed, site)
                e = questgen.Engine(w, generate_species(w), 5)
                for pr in questgen.problems(e.f, random.Random(1), e.lair):
                    if pr.key[0] in timing.STORIES or any(fx.when or fx.ripen for fx in pr.fixes):
                        kinds.add(pr.key[0])
    assert {"vigil", "bloom", "eclipse", "swarm"} <= kinds


def test_a_way_waits_for_its_hour():
    _w, play, st, sc = _play("vigil")
    goal = play.saga.nodes[play.saga.goal]
    way = next(x for x in goal.ways if x.when)
    h = timing.until(sc, way.when)
    assert h is not None
    for c in way.needs:
        st.saga_cleared.append(c)
    if h:
        assert not play.ready(goal, way, sc)[0] and "only" in play.ready(goal, way, sc)[2]
    timing.wait(sc, h)
    assert timing.now(sc, way.when) and play.ready(goal, way, sc)[0]


def test_the_stops_of_the_songs_go_in_order():
    _w, play, _st, _sc = _play("pilgrimage")
    stops = sorted((n for n in play.saga.nodes.values() if n.key[0] == "stop"), key=lambda n: n.key[1])
    assert len(stops) >= 2
    for a, b in itertools.pairwise(stops):
        assert any(a.id in w.needs for w in b.ways)


def test_a_slow_way_takes_in_days():
    _w, play, st, sc = _play("swarm")
    goal = play.saga.nodes[play.saga.goal]
    i = next(k for k, x in enumerate(goal.ways) if x.ripen)
    lines = play.resolve(goal.id, i, 3, sc)
    assert "days" in lines[0] and not play.won()
    assert timing.pending(play, goal) is not None and timing.status(play)
    assert timing.leftover(play)
    st.turn += 24 * 10 * clock.day_length() // 24 + 50
    assert timing.tick(play, sc) and play.won()
