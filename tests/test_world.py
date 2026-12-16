import itertools
import math

from read_the_sign.lang import Language
from read_the_sign.races import generate_races
from read_the_sign.world import WATER, World


def test_same_seed_same_planet():
    a, b = World(11), World(11)
    assert a.name == b.name
    assert a.biome == b.biome
    assert a.start == b.start
    assert a.landmarks.keys() == b.landmarks.keys()


def test_planets_are_islands_with_relief():
    for seed in range(5):
        w = World(seed)
        assert 0.3 < w.land_fraction() < 0.7
        biomes = {b for row in w.biome for b in row}
        assert {"ocean", "hills", "mountain", "peak"} <= biomes
        assert all(w.biome_at(x, 0) in WATER for x in range(w.width))
        assert w.walkable(*w.start)


def test_rivers_flow_downhill_to_water_or_lake():
    w = World(1)
    assert w.rivers
    for river in w.rivers:
        alts = [w.alt[y][x] for x, y in river.path]
        assert all(b <= a for a, b in itertools.pairwise(alts))


def test_signposts_point_at_ruins():
    w = World(2)
    signs = [lm for lm in w.landmarks.values() if lm.kind == "signpost"]
    assert signs
    for s in signs:
        assert w.landmarks[s.points_to].kind in ("ruin", "village", "town")
    for a in w.landmarks:
        for b in w.landmarks:
            if a != b:
                assert math.dist(a, b) >= 5


def test_language_is_consistent():
    lang = Language.generate(5)
    assert lang.word_for("ruin") == Language.generate(5).word_for("ruin")
    assert lang.translate(["ruin", "north"]).count(" ") == 1


def test_races():
    lang = Language.generate(5)
    races = generate_races(9, lang)
    assert len(races) == 3
    assert len({r.name for r in races}) == 3
    for r in races:
        assert sum(r.modifiers.values()) == 2  # leanings: +2, +1, +1 up, -1, -1 down
        assert r.description().startswith(f"The {r.name} are")


def test_avatars_are_balanced_and_told_by_their_stats():
    from read_the_sign import rng
    from read_the_sign.character import STATS, TOTAL, Character

    race = generate_races(9, Language.generate(5))[0]
    seen = set()
    for i in range(200):
        c = Character.create("A", race, rng.stream(i, "body"))
        assert sum(c.stats.values()) == TOTAL and all(1 <= v <= 5 for v in c.stats.values())
        assert len(c.stats) == len(STATS) == 18
        seen.add(tuple(c.stats.values()))
        assert c.looks()
    assert len(seen) == 200  # no two bodies alike
    top = max(race.modifiers, key=race.modifiers.get)
    mean = sum(Character.create("A", race, rng.stream(i, "body")).stats[top] for i in range(200)) / 200
    assert mean > 3.4  # the race leans the odds


def test_peoples_do_not_share_traits():
    lang = Language.generate(1)
    for seed in range(20):
        traits = [t for race in generate_races(seed, lang) for t in race.traits]
        assert len(traits) == len(set(traits))


def test_generated_words_are_clean():
    import random

    from read_the_sign.lang import Language, acceptable

    assert not acceptable("Pedo") and not acceptable("Ipedoa") and acceptable("Pedira")
    for seed in range(40):
        lang, r = Language.generate(seed), random.Random(seed)
        assert all(acceptable(lang.name(r)) for _ in range(200))
