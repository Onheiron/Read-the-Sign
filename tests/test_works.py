"""M25 great works and prices that move (works.py)."""

import random

from read_the_sign import causes, changes, cycle, deeds, economy, questgen, saga, system, titles, works
from read_the_sign.fauna import generate_species
from read_the_sign.profile import PlanetRecord
from read_the_sign.state import RunState
from read_the_sign.world import World


class _Scene:
    def __init__(self, world, play, st):
        self.world, self.saga, self.state, self.pos = world, play, st, tuple(world.start)

    def write(self, text):
        pass

    def place_label(self, pos):
        return f"{pos[0]},{pos[1]}"

    def knows_people(self, p):
        return False

    def find_source(self):
        return "wild"

    def queue_find(self, *a, **k):
        pass

    def season(self):
        return "winter"


def test_every_kind_is_known_everywhere():
    for kind, (tag, *_rest) in works.STORIES.items():
        assert kind in questgen.STORIES and kind in cycle.NODE_KIND and kind in causes.FAMILY
        assert tag in titles.TAGS
    assert set(works.ESCALATE) <= set(deeds.ESCALATE) and set(works.GROWS) <= set(changes.GROWS)
    for lines in works.GROWS.values():
        for line in lines:
            line.format(place="X", P="Y", thing="it")


def _play(kind):
    for sd in range(7300, 7310):
        for b in system.system(sd).bodies:
            for site in (b.sites if b.peoples else [])[:1]:
                w = World(site.seed, site)
                sp = generate_species(w)
                for ev in range(1, 60):
                    q = questgen.generate(w, sp, ev)
                    if q.problem.key[0] == kind:
                        st = RunState(build_seed=site.seed, event_seed=ev)
                        play = saga.SagaPlay(w, sp, st)
                        return w, play, st, _Scene(w, play, st)
    raise AssertionError(f"no {kind}")


def test_works_come_from_the_land():
    kinds = set()
    for sd in range(7300, 7302):
        for b in system.system(sd).bodies:
            for site in (b.sites if b.peoples else [])[:1]:
                w = World(site.seed, site)
                e = questgen.Engine(w, generate_species(w), 5)
                for pr in questgen.problems(e.f, random.Random(1), e.lair):
                    if "project" in (pr.twist or {}):
                        kinds.add(pr.key[0])
                        assert any(fx.act.verb == "finish" for fx in pr.fixes)
    assert {"works", "siege"} <= kinds


def test_parts_are_kept_with_how_well_they_were_done():
    _w, play, st, sc = _play("works")
    goal = play.saga.nodes[play.saga.goal]
    assert goal.ways[0].text.startswith("Finish")
    parts = [n for n in play.saga.nodes.values() if n.part]
    assert len(parts) >= 3 and all(play.places(n) for n in parts)
    play.resolve(parts[0].id, 0, 4, sc)
    play.resolve(parts[1].id, 0, 2, sc)
    b, _why = works.bonus(play, goal)
    assert b == 1 - 2 - 2 * (len(parts) - 2)
    assert "2 of" in works.status(play)[0]


def test_a_paid_way_needs_the_money_and_takes_it():
    w, play, st, sc = _play("works")
    node = next(n for n in play.saga.nodes.values() if n.part and any(x.cost for x in n.ways))
    i = next(k for k, x in enumerate(node.ways) if x.cost)
    assert not play.ready(node, node.ways[i], sc)[0]
    people, n = node.ways[i].cost
    st.money[str(people)] = n + 2
    assert play.ready(node, node.ways[i], sc)[0]
    works.pay(play, node, i, sc)
    assert play.done(node) and st.money[str(people)] == 2


def test_a_work_built_stays_on_the_land():
    w, play, st, sc = _play("works")
    for n in play.saga.nodes.values():
        if n.part:
            play.resolve(n.id, 0, 3, sc)
    st.ending = "mended"
    st.settled = {"key": "works|X", "people": None, "built": works.built(play)}
    rec = PlanetRecord(1, "X")
    news = changes.record(rec, st, w)
    assert rec.changes and rec.changes[0]["kind"] == "built" and news


def test_prices_move_from_day_to_day():
    w, play, st, sc = _play("works")
    town = next(lm for lm in w.landmarks.values() if lm.kind in ("village", "town"))
    c = w.cultures[0]
    food = {"id": "food", "food": 6, "name": "bread"}
    seen = set()
    for day in range(12):
        st.turn = day * 24
        f, why = works.factor(sc, town, c, food)
        seen.add(round(f, 2))
        assert "winter" in why
    assert len(seen) > 3
    assert economy.price(sc, town, c, food) >= 1
