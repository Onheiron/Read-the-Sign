"""M24 troubles that come as a choice (inquiry.py): suspects, two truths, sides, a dilemma."""

import random

from read_the_sign import causes, changes, character, cycle, deeds, inquiry, questgen, saga, system, titles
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


def test_every_kind_is_known_everywhere():
    for kind, (tag, *_rest) in inquiry.STORIES.items():
        assert kind in questgen.STORIES and kind in cycle.NODE_KIND and kind in causes.FAMILY
        assert tag in titles.TAGS
    assert set(inquiry.ESCALATE) <= set(deeds.ESCALATE) and set(inquiry.GROWS) <= set(changes.GROWS)
    for lines in inquiry.GROWS.values():
        for line in lines:
            line.format(place="X", P="Y", thing="it")


def _play(kind):
    for sd in range(7300, 7310):
        for b in system.system(sd).bodies:
            for site in (b.sites if b.peoples else [])[:1]:
                w = World(site.seed, site)
                sp = generate_species(w)
                for ev in range(1, 40):
                    q = questgen.generate(w, sp, ev)
                    if q.problem.key[0] == kind and (q.problem.twist or {}).get("choice"):
                        st = RunState(build_seed=site.seed, event_seed=ev)
                        play = saga.SagaPlay(w, sp, st)
                        return w, play, st, _Scene(w, play, st)
    raise AssertionError(f"no {kind}")


def test_choices_come_from_the_land():
    kinds = set()
    for sd in range(7300, 7303):
        for b in system.system(sd).bodies:
            for site in (b.sites if b.peoples else [])[:1]:
                w = World(site.seed, site)
                e = questgen.Engine(w, generate_species(w), 5)
                for pr in questgen.problems(e.f, random.Random(1), e.lair):
                    if (pr.twist or {}).get("choice"):
                        kinds.add(pr.key[0])
                        assert pr.twist["choice"]["kind"] in ("suspect", "truth", "side", "dilemma", "terms")
    assert len(kinds) >= 5


def test_the_right_suspect_opens_the_goal_and_the_wrong_one_loses_it():
    _w, play, _st, sc = _play("murder")
    node = next(n for n in play.saga.nodes.values() if n.key[0] == "culprit")
    assert all(x.stat == "" for x in node.ways) and len(node.ways) >= 3
    assert not any(x.anyway for x in play.saga.nodes[play.saga.goal].ways)  # no trying anyway without a name
    assert play.saga.clues and all(play.places(play.saga.nodes[c]) for c in play.saga.clues)
    ch = inquiry.of(play)
    real = int(ch["real"][1:])
    wrong = (real + 1) % len(node.ways)
    play.choose(node, wrong, sc)
    assert play.lost() and inquiry.lost_line(play) and inquiry.decided(play)
    assert not any(n.clue for n in play.open_next())
    _w, play, _st, sc = _play("murder")
    node = next(n for n in play.saga.nodes.values() if n.key[0] == "culprit")
    play.choose(node, int(inquiry.of(play)["real"][1:]), sc)
    assert play.done(node) and not play.lost()


def test_a_clue_clears_or_points():
    _w, play, st, sc = _play("murder")
    c = play.saga.clues[0]
    play.resolve(c, 0, 3, sc)
    assert play.done(play.saga.nodes[c]) and st.twist["clues"] == [0]
    assert "cleared" in inquiry.board(play)[0] or "points" in inquiry.board(play)[0]


def test_a_side_closes_the_other_and_is_kept_on_the_planet():
    _w, play, st, sc = _play("succession")
    a, b = (n for n in play.saga.nodes.values() if n.key[0] == "chose")
    play.choose(a, 0, sc)
    assert play.closed(b) and not play.lost()
    assert any(v > 0 for v in st.standing.values()) and any(v < 0 for v in st.standing.values())
    st.ending = "mended"
    st.settled = {"key": "succession|X", "people": None, "chose": list(st.twist["after"])}
    rec = PlanetRecord(1, "X")
    news = deeds.settle_site(rec, st)
    assert st.twist["after"][0]["news"] in news


def test_simulate_takes_choices():
    for kind in ("murder", "dam", "haunting"):
        w, play, st, _sc = _play(kind)
        q = questgen.generate(w, list(play.species.values()), st.event_seed)
        questgen.simulate(q, {s: 3 for s in character.STATS}, 1)
