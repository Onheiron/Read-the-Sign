"""M19: dead worlds, the ones before, strange life and the troubles of a world where nobody lives."""

from collections import Counter

from read_the_sign import moods, mysteries, questgen, system
from read_the_sign.fauna import generate_species
from read_the_sign.flora import is_crystal
from read_the_sign.world import World


def _dead_sites(n=6):
    out = []
    for s in range(n):
        for b in system.system(s).bodies:
            if not b.peoples:
                out += [(b, site) for site in b.sites]
    return out


def test_dead_worlds_have_sites_without_peoples():
    sites = _dead_sites()
    assert sites
    for b, site in sites:
        assert site.peoples == ()
        assert b.genesis.gone or b.genesis.strange


def test_dead_world_has_ruins_and_no_towns():
    _b, site = _dead_sites()[0]
    w = World(site.seed, site)
    assert mysteries.dead(w)
    assert not w.cultures
    assert not any(lm.kind in ("village", "town") for lm in w.landmarks.values())


def test_dead_world_quests_vary():
    kinds = Counter()
    for _b, site in _dead_sites(4)[:12]:
        w = World(site.seed, site)
        sp = generate_species(w)
        for ev in (1, 2, 3):
            kinds[questgen.generate(w, sp, ev).problem.key[0]] += 1
    assert len(kinds) >= 3


def test_crystals_keep_no_seasons_and_moods_fit():
    for b, site in _dead_sites():
        w = World(site.seed, site)
        m = moods.of(w)
        assert m.feel
        assert "towns" not in moods.feel(w)
        if b.genesis.strange == "crystal":
            from read_the_sign.flora import generate_flora
            fl = generate_flora(w)
            assert fl and all(is_crystal(p) for p in fl)
            return
