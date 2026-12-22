"""M27 the people (people.py)."""

import itertools
import random

from read_the_sign import causes, changes, cycle, deeds, economy, inquiry, people, questgen, saga, system, titles
from read_the_sign.fauna import generate_species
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
    for kind, (tag, *_rest) in people.STORIES.items():
        assert kind in questgen.STORIES and kind in cycle.NODE_KIND and kind in causes.FAMILY and tag in titles.TAGS
    assert set(people.ESCALATE) <= set(deeds.ESCALATE) and set(people.GROWS) <= set(changes.GROWS)
    for lines in people.GROWS.values():
        for line in lines:
            line.format(place="X", P="Y", thing="it")


AT = {"defend": (7300, 0, 0, 90), "seal": (7300, 0, 1, 9), "truce": (7300, 0, 2, 25), "masked": (7300, 0, 1, 146)}  # where each is drawn


def _play(want):
    """The site where this kind was last drawn, and the first event seed there that draws it (new kinds of quest move
    the draws, so the seed is looked for, not pinned)."""
    sd, bi, si, first = AT[want]
    site = [s for s in system.system(sd).bodies[bi].sites][si]
    w = World(site.seed, site)
    sp = generate_species(w)
    ev = next((e for e in [first, *range(1, 400)] if questgen.generate(w, sp, e).problem.key[0] == want), None)
    assert ev is not None, want
    st = RunState(build_seed=site.seed, event_seed=ev)
    play = saga.SagaPlay(w, sp, st)
    return w, play, st, _Scene(w, play, st)


def test_the_troubles_come_from_the_peoples():
    kinds = set()
    for sd in range(7300, 7303):
        for b in system.system(sd).bodies:
            for site in (b.sites if b.peoples else [])[:2]:
                w = World(site.seed, site)
                e = questgen.Engine(w, generate_species(w), 5)
                kinds |= {pr.key[0] for pr in questgen.problems(e.f, random.Random(1), e.lair) if pr.key[0] in people.STORIES}
    assert {"seal", "homecoming", "defend", "spy", "masked"} <= kinds


def test_favours_go_link_by_link():
    _w, play, _st, _sc = _play("seal")
    links = sorted((n for n in play.saga.nodes.values() if n.key[0] == "favour"), key=lambda n: n.key[1])
    assert len(links) >= 3
    for a, b in itertools.pairwise(links):
        assert all(a.id in w.needs for w in b.ways)
    whos = [n.text for n in links]
    assert len(set(whos)) == len(whos)


def test_terms_right_and_wrong():
    _w, play, st, sc = _play("truce")
    node = next(n for n in play.saga.nodes.values() if n.key[0] == "terms")
    ch = inquiry.of(play)
    wrong = next(i for i, o in enumerate(ch["options"]) if o["key"] != ch["real"])
    before = dict(st.standing)
    inquiry.choose(play, node, wrong, sc)
    assert play.closed(node) and st.standing != before
    _w, play, st, sc = _play("truce")
    node = next(n for n in play.saga.nodes.values() if n.key[0] == "terms")
    right = next(i for i, o in enumerate(inquiry.of(play)["options"]) if o["key"] == inquiry.of(play)["real"])
    inquiry.choose(play, node, right, sc)
    assert play.done(node)


def test_at_a_trial_what_you_found_speaks():
    _w, play, st, _sc = _play("defend")
    goal = play.saga.nodes[play.saga.goal]
    ch = inquiry.of(play)
    st.twist["chose"] = ch["real"]
    st.twist["clues"] = [i for i, c in enumerate(ch["clues"]) if c["for"] == ch["real"]]
    b, why = people.bonus(play, goal)
    assert b > 0 and "for them" in why


def test_garb_is_sold_and_worn():
    w, _p, st, _sc = _play("masked")
    c = w.cultures[0]
    g = people.garb(c)
    assert people.wearing(st, c.index) is None
    st.inventory.append(g)
    assert people.wearing(st, c.index) is g
    town = next(lm for lm in w.landmarks.values() if lm.kind in ("village", "town"))
    kinds = {i.get("id") for day in range(6) for _k, i in economy.stock(type("S", (), {"state": RunState(build_seed=1, event_seed=1, turn=day * 24), "world": w, "species": _p.species})(), town, c)}
    assert "garb" in kinds
