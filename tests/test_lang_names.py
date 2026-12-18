import random

from read_the_sign.lang import Language, well_formed


def test_generated_names_read_like_words():
    assert not any(well_formed(w) for w in ("Eiei", "Oqoq", "Ifif", "Fuqouou", "Saehaeaev", "Yyin", "Qeeey", "Aaron"))
    assert all(well_formed(w) for w in ("Veth", "Boosu", "Akhonox", "Theela", "Doywa"))
    bad = 0
    for seed in range(60):
        lang, r = Language.generate(seed * 104729), random.Random(seed)
        names = [lang.name(r) for _ in range(20)]
        bad += sum(not well_formed(n) or len(n) < 4 for n in names)
    assert bad <= 3  # a language with very few sounds may still have to fall back now and then
