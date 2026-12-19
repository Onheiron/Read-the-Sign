"""M18: how far peoples have come (tech.py), the troubles of their age, and the mood of a site (moods.py)."""

import random

import pytest

from read_the_sign import causes, clock, cycle, features, folk, genesis, items, moods, questgen, system, tech
from read_the_sign.fauna import generate_species
from read_the_sign.scenes import WorldScene, start_scene
from read_the_sign.state import RunState
from read_the_sign.world import World

SEEDS = range(20, 34)


@pytest.fixture(autouse=True)
def flags(monkeypatch):
    monkeypatch.setenv("READ_THE_SIGN_FEATURES", "-landing")
    features.configure(None)
    yield
    monkeypatch.delenv("READ_THE_SIGN_FEATURES")
    features.configure(None)
    clock.use_planet(None)


def peopled():
    return [b for sd in SEEDS for b in system.system(sd).bodies if b.peoples]


def sites(test=lambda w: True):
    for b in peopled():
        for s in b.sites:
            w = World(s.seed, s)
            if test(w):
                yield s, w


def land(site) -> WorldScene:
    state = RunState(build_seed=site.seed, event_seed=5, site=site.ref)
    scene = start_scene(state, lambda _t: None)
    scene = scene.actions()[0].run() or scene
    ws = scene.actions()[0].run()
    assert isinstance(ws, WorldScene)
    return ws


def test_the_climb_follows_the_planet():
    r = random.Random(1)
    for _ in range(200):
        now, peak, path, fall, eras = tech.civilise(r, 0.002, 0.0, "rock", True, 1.0, False)
        assert path == "growth"  # no oxygen, no fire: they breed their tools
        now, peak, path, fall, eras = tech.civilise(r, 0.002, 0.2, "ice", False, 1.0, False)
        assert path == "fire" and peak <= 1  # no ore within reach
        now, peak, path, fall, eras = tech.civilise(r, 0.002, 0.2, "rock", True, 0.05, False)
        assert peak <= 1  # no buried forests: nothing to fire an engine
        now, peak, path, fall, eras = tech.civilise(r, 0.002, 0.2, "rock", True, 1.0, False)
        assert now <= peak and (fall != "") == (now < peak)
        assert len([e for e in eras if e[-1] == "civ"]) == peak
        assert [e[0] for e in eras if e[-1] == "civ"] == sorted((e[0] for e in eras if e[-1] == "civ"), reverse=True)


def test_peoples_stand_where_their_planet_left_them():
    seen = set()
    for b in peopled():
        g = b.genesis
        assert g.path in ("fire", "growth")
        assert any(e.kind == "civ" and e.seen == "folk" for e in g.eras) or g.peak == 0
        cs = system.planet_cultures(b)
        assert max(c.peak for c in cs) == g.peak and cs[0].tech == g.tech
        for c in cs:
            assert c.path == g.path and c.tech <= c.peak
            assert c.homes in tech.HOME_VALUES and c.craft in questgen.CRAFT_GIVES
            if c.peak > c.tech:
                assert any(c.homes == h for h, _v in tech.FALLEN_HOMES[c.path][c.peak]) or c.homes in dict(tech.HOMES[c.path][c.tech])
            seen.add((c.tech, c.peak > c.tech))
        assert len({c.homes for c in cs}) == len(cs)  # no two peoples of a planet live alike
    assert {lv for lv, _f in seen} >= {0, 1, 2, 3}
    assert any(f for _lv, f in seen)  # some peoples have fallen
    s = peopled()[0].sites[0]
    assert [(c.tech, c.peak, c.path) for c in World(s.seed, s).cultures] == \
        [(system.planet_cultures(s.body)[p].tech, system.planet_cultures(s.body)[p].peak, s.body.genesis.path) for p in s.peoples]


def test_folk_trades_are_named_by_their_age():
    _s, w = next(sites(lambda w: any(c.tech >= 2 and c.path == "fire" for c in w.cultures)))
    smiths = [p for p in folk.everyone(w) if p.role == "smith" and w.cultures[p.people].tech >= 2]
    assert smiths and all(p.job in ("engineer", "technician", "artificer") for p in smiths)
    assert all(p.job in p.label() for p in smiths)
    old = World(17)  # a lone island stays as it was
    assert all(p.job == p.role or p.role == "smith" for p in folk.everyone(old) if p.role != "trader") and \
        all(p.job == "trader" for p in folk.everyone(old) if p.role == "trader")


def test_the_troubles_of_an_age_and_their_causes():
    kinds = set()
    for s, w in sites(lambda w: max(c.tech for c in w.cultures) >= 2 or max(c.peak for c in w.cultures) >= 3):
        f = questgen.Facts(w, generate_species(w))
        probs = questgen.problems(f, random.Random(2))
        for pr in probs:
            if pr.key[0] in ("smog", "reactor", "rogue", "warmachine"):
                kinds.add(pr.key[0])
                c = w.cultures[pr.people]
                assert c.tech >= 2 or c.peak >= 3
                assert pr.stake and pr.win and pr.lose and pr.tag == ("healer" if pr.key[0] == "smog" else "machinist")
                chain = causes.Chains(f, probs, random.Random(1), lambda sp: None).chain(pr)
                assert chain or pr.key[0] == "warmachine", pr.key
        if kinds >= {"smog", "reactor", "rogue"}:
            break
    assert kinds >= {"smog", "reactor", "rogue"}
    for s, w in sites(lambda w: max(c.tech for c in w.cultures) <= 1):
        f = questgen.Facts(w, generate_species(w))
        assert not [pr for pr in questgen.problems(f, random.Random(2)) if pr.key[0] in ("smog", "reactor", "rogue")]
        break


def test_a_quest_of_engines_can_be_won_or_grow():
    s, w = next(sites(lambda w: max(c.tech for c in w.cultures) >= 3))
    got = set()
    for v in range(12):
        q = questgen.generate(w, generate_species(w), s.event_seed(v))
        got.add(q.problem.key[0])
    assert got & {"smog", "reactor", "rogue", "warmachine"}
    from read_the_sign import changes, deeds

    assert deeds.ESCALATE["smog"][0] == "fever" and "reactor" in changes.GROWS


def test_the_market_sells_what_their_age_makes():
    s, _w = next(sites(lambda w: any(c.tech >= 2 for c in w.cultures)))
    ws = land(s)
    lm = next(lm for lm in ws.world.landmarks.values() if lm.kind in ("village", "town") and ws.world.cultures[lm.peoples[0]].tech >= 2)
    c = ws.world.cultures[lm.peoples[0]]
    from read_the_sign import economy

    ws.write = lambda _t: None
    ws.state.money[str(c.index)] = 999  # M22: a market of prices (economy.py)
    m = economy.MarketScene(ws.state, ws.write, ws, lm, c)
    names = [n for _i, n in tech.tools(c)]
    buy = next(a for a in m.actions() if a.plain.startswith("Buy ") and any(n in a.plain for n in names))
    buy.run()
    tool = ws.state.inventory[-1]
    assert tool.get("name") in names and tool["name"] in items.name(tool)


def test_mood_comes_from_the_world():
    names = {}
    for s, w in sites():
        m = moods.of(w)
        names.setdefault(m.name, (s, w, m))
        assert m.name in moods.MOODS and (m.name == "wonder" or m.why)
        top = max(c.tech for c in w.cultures)
        if m.name == "steampunk":
            assert top == 2
        if m.name == "scifi":
            assert top >= 2
    assert len(names) >= 4
    assert moods.of(World(17)).name == "wonder"  # a lone island has no mood of its own
    for name, (s, w, m) in names.items():
        if name == "wonder":
            continue
        ws = land(s)
        lines = [moods.line(ws, random.Random(i), "day") for i in range(40)]
        assert any(lines) and all(not x or "{" not in x for x in lines)
        assert moods.FEEL[name]


def test_mood_events_and_hurts():
    s, _w, m = next((s, w, moods.of(w)) for s, w in sites() if moods.of(w).name in ("horror", "gore", "dark"))
    ws = land(s)
    said = []
    ws.write = said.append
    ev = cycle.Events(ws)
    kind = {"horror": "watcher", "gore": "carcass", "dark": "press"}[m.name]
    assert moods.chance(ws, kind, False, True) > 0
    enc = getattr(ev, kind)()
    assert enc.options and enc.title
    ws.state.hp = ws.character.hp_max
    cycle.wound(ws, ws.character.hp_max // 2, "test")
    assert any(x in moods.HURT[m.name] for x in said)
    cycle.wound(ws, 999, "test")
    assert moods.DEATH[m.name] in said


def test_the_scan_tells_ages_and_feel():
    from read_the_sign import ship

    b = peopled()[0]
    sc = ship.scan(b.sites[0], 0, ())
    assert sc.ages and " in the age of " in sc.ages and sc.feel in moods.FEEL.values()


def test_the_age_is_in_the_deep_past_and_the_peoples_entry():
    from read_the_sign import hud_panels

    s, w = next(sites(lambda w: w.planet.genesis.peak >= 2))
    g = w.planet.genesis
    civ = [e for e in g.eras if e.kind in ("civ", "fall")]
    assert civ and all(e.seen == "folk" for e in civ)
    assert all("years ago" in genesis.when(e.ago) for e in civ)
    ws = land(s)
    _t, text = hud_panels.explain(ws, "people", "0")
    assert tech.age(w.cultures[0]) in text


def test_deterministic():
    b = peopled()[0]
    a = [(c.tech, c.peak, c.homes, c.craft) for c in system.planet_cultures(b)]
    system._cultures.cache_clear()
    assert a == [(c.tech, c.peak, c.homes, c.craft) for c in system.planet_cultures(b)]
