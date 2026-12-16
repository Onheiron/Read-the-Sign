import pytest

from read_the_sign import features


@pytest.fixture(autouse=True)
def no_landing_scene(monkeypatch):
    """Most tests start on the ground: the landing SOLVE has its own test."""
    monkeypatch.setitem(features.DEFAULTS, "landing", False)
