import pytest

from read_the_sign import features


def test_parse():
    assert features.parse("world") == {"world": True}
    assert features.parse(" -world ,") == {"world": False}
    with pytest.raises(ValueError):
        features.parse("nope")


def test_configure_overrides(monkeypatch):
    monkeypatch.delenv("READ_THE_SIGN_FEATURES", raising=False)
    features.configure("world")
    assert features.enabled("world")
    features.configure("-world")
    assert not features.enabled("world")
    features.configure(None)
    assert features.enabled("world") == features.DEFAULTS["world"]
