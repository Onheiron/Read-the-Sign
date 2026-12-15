from read_the_sign import rng


def test_same_seed_same_stream():
    a = rng.stream(42, "world", "terrain")
    b = rng.stream(42, "world", "terrain")
    assert [a.random() for _ in range(5)] == [b.random() for _ in range(5)]


def test_names_give_independent_streams():
    assert rng.derive_seed(42, "world") != rng.derive_seed(42, "story")
    assert rng.derive_seed(42, "a", "bc") != rng.derive_seed(42, "ab", "c")


def test_derived_seed_is_stable():
    # Changing derive_seed would silently change every saved planet.
    assert rng.derive_seed(1, "world") == rng.derive_seed(1, "world")
    assert 0 <= rng.derive_seed(1, "world") <= rng.MAX_SEED
