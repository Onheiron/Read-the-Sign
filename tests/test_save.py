import json

import pytest

from read_the_sign.save import load_run, save_run
from read_the_sign.state import RunState


def test_round_trip(tmp_path):
    state = RunState(build_seed=7, event_seed=9, turn=3, rerolls_used=1, log=["walked"])
    path = tmp_path / "run.json"
    save_run(state, path)
    assert load_run(path) == state
    assert not path.with_suffix(".json.tmp").exists()


def test_rejects_unknown_version(tmp_path):
    path = tmp_path / "run.json"
    path.write_text(json.dumps({"version": 999, "run": {}}))
    with pytest.raises(ValueError):
        load_run(path)
