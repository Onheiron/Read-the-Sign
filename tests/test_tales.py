"""M34: the history told by those who lived it (tales.py)."""

from read_the_sign import marks, tales
from read_the_sign.world import World


class Codex:
    def __init__(self, st):
        self.state = st

    def add(self, key, title, line):
        e = self.state.codex.setdefault(key, {"title": title, "notes": []})
        if line not in e["notes"]:
            e["notes"].append(line)

    def note(self, key, line):
        self.state.codex[key]["notes"].append(line)


class State:
    def __init__(self):
        self.knowledge, self.codex, self.journal, self.turn = [], {}, [], 0


class Scene:
    def __init__(self, world):
        self.world, self.state = world, State()
        self.codex = Codex(self.state)
        self.said = []

    def write(self, t):
        self.said.append(t)

    def _note(self, t):
        self.state.journal.append(t)


def _sided(seed_from=4000):
    for seed in range(seed_from, seed_from + 40):
        w = World(seed)
        sided = [e for e in w.history if e["kind"] in tales.SIDED]
        if sided:
            return w, sided[0]
    raise AssertionError("no world with a war")


def test_every_event_of_the_chronicle_is_kept_as_data():
    w = World(4004)
    assert w.history and all(0 <= e["i"] < len(w.chronicle) for e in w.history)
    assert len(w.history) == len(w.chronicle) - 1  # all but "the present day"


def test_each_side_tells_a_war_its_own_way():
    w, e = _sided()
    a, b, x = (marks.plain(tales.telling(w, e["i"], t)) for t in (e["a"], e["b"], None))
    assert len({a, b, x}) == 3
    assert "we" in a.lower() and "us" in b.lower() and "Each side" in x
    assert "Year" not in a  # time as folk reckon it, not the chronicle's years


def test_hearing_both_sides_is_kept_and_they_do_not_agree():
    w, e = _sided()
    sc = Scene(w)
    tales.learn(sc, e["i"], e["a"])
    assert not tales.disagree(sc.state, e)
    tales.learn(sc, e["i"], e["b"])
    assert tales.disagree(sc.state, e)
    notes = sc.state.codex[f"tale:{e['i']}"]["notes"]
    assert len(notes) == 3 and notes[-1] == "The tellings do not agree."


def test_a_people_tells_what_they_have_not_told_and_then_runs_out():
    w = World(4004)
    sc = Scene(w)
    n = 0
    while tales.tell(sc, 0):
        n += 1
        assert n <= len(w.history)
    assert n == len(w.history) and not tales.tell(sc, 0)


def test_a_feud_is_about_its_burning_and_both_sides_help():
    for seed in range(4000, 4060):
        w = World(seed)
        burned = [e for e in w.history if e["kind"] == "burned"]
        if burned:
            break
    e = burned[0]

    class P:
        key = ("feud", min(e["a"], e["b"]), max(e["a"], e["b"]))

    found = tales.of_problem(w, P())
    assert found is not None and found["kind"] == "burned"
    sc = Scene(w)
    assert not tales.both_sides(sc, P())
    tales.learn(sc, found["i"], found["a"])
    tales.learn(sc, found["i"], found["b"])
    assert tales.both_sides(sc, P())


def test_a_carving_is_read_whole_by_who_knows_them_and_guessed_by_others():
    for seed in range(4000, 4060):
        w = World(seed)
        stones = [lm for lm in w.landmarks.values() if lm.kind in ("ruin", "stone") and tales.carving(w, lm)]
        if stones:
            break
    lm = stones[0]
    sc = Scene(w)
    tales.read_carving(sc, lm, 2)
    assert "gist" in sc.said[-1] and not any(k.startswith("tale:") for k in sc.state.knowledge)
    tales.read_carving(sc, lm)
    assert "You can read it" in sc.said[-1] and any(k.endswith(":c") for k in sc.state.knowledge)
