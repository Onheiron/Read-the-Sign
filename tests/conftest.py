import pytest

from read_the_sign import features


@pytest.fixture(autouse=True)
def no_landing_scene(monkeypatch):
    """Most tests start on the ground: the landing SOLVE has its own test."""
    monkeypatch.setitem(features.DEFAULTS, "landing", False)
    # M36, M37, M38 have their own tests (test_plan.py); the older tests play the old way
    monkeypatch.setitem(features.DEFAULTS, "plan", False)
    monkeypatch.setitem(features.DEFAULTS, "prep", False)
    monkeypatch.setitem(features.DEFAULTS, "spoils", False)
    monkeypatch.setitem(features.DEFAULTS, "signs", False)
    monkeypatch.setitem(features.DEFAULTS, "forward", False)
    monkeypatch.setitem(features.DEFAULTS, "sim", False)
    monkeypatch.setitem(features.DEFAULTS, "matter", False)  # M43: test_matter.py  # M42: test_sim.py
