"""Playing the new game: the same choices make the same game, saves replay, nothing on screen is unknown."""

import ast
from pathlib import Path

from newgame.front.bot import play
from newgame.game import Game

PACKAGE = Path(__file__).resolve().parents[2] / "src" / "newgame"


def test_same_seed_and_choices_same_game():
    assert play(808, 15, 1) == play(808, 15, 1)


def test_a_save_plays_back_to_the_same_place(tmp_path):
    import random

    from newgame.front.bot import pick

    g = Game(1234)
    rng = random.Random(3)
    for _ in range(12):
        g.choose(pick(g, rng, set()).key)
    path = tmp_path / "save.json"
    g.save(path)
    h = Game.load(path)
    assert h.text == g.text and h.world.you() == g.world.you() and h.world.hour == g.world.hour
    assert [c.label for c in h.choices()] == [c.label for c in g.choices()]


def test_choices_name_only_what_you_know():
    g = Game(77)
    for _ in range(3):
        for c in g.choices():
            if c.key[:2] == ("walk", "to"):
                assert g.known.knows(c.key[2])
        g.choose(g.choices()[0].key)


def test_the_bot_plays_without_breaking():
    for seed in (11, 2024, 55555):
        lines = play(seed, 30, seed)
        assert len(lines) > 30


# What may import what: the screen is drawn from Known, so what draws never reaches the world.
ALLOWED = {
    "core": {"core"},
    "gen": {"core", "gen", "data"},
    "sense": {"core", "gen", "sense"},
    "sim": {"core", "gen", "data", "sim"},
    "story": {"core", "gen", "data", "sim", "story"},
    "play": {"core", "gen", "sense", "play", "data", "sim", "story"},
    "data": {"narrate", "data"},
    "narrate": {"core", "data", "narrate", "gen.biomes"},
    "front": {"core", "front", "game", "play.walk", "play.steps", "narrate"},
}


def _imports(path: Path) -> list[str]:
    tree = ast.parse(path.read_text())
    out = []
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.level:
            parts = path.relative_to(PACKAGE).parts[:-1]
            base = list(parts[: len(parts) - (node.level - 1)])
            mod = ".".join(base + ([node.module] if node.module else [])).lstrip(".")
            out += [f"{mod}.{a.name}" for a in node.names]   # "from ..play import quest" is play.quest
        elif isinstance(node, ast.Import):
            out += [a.name for a in node.names if a.name.startswith("newgame")]
    return out


def test_layers_import_one_way():
    bad = []
    for layer, allowed in ALLOWED.items():
        for path in (PACKAGE / layer).rglob("*.py"):
            for mod in _imports(path):
                if not mod:
                    continue
                if not any(mod == a or mod.startswith(a + ".") for a in allowed):
                    bad.append(f"{path.relative_to(PACKAGE)} imports {mod}")
    assert bad == []


def test_no_kind_is_named_outside_its_own_module():
    """The generic machinery asks the kinds (story/kinds, play/kinds); it never branches on one by name."""
    from newgame.story.registry import FACTS, KINDS, RULES

    names = set(KINDS) | set(FACTS) | {r for r in RULES if " " in r}
    bad = []
    for layer in ("story", "play", "front", "narrate", "sim"):
        for path in (PACKAGE / layer).rglob("*.py"):
            if "kinds" in path.parts:
                continue
            for node in ast.walk(ast.parse(path.read_text())):
                if not isinstance(node, ast.Compare):
                    continue
                for side in (node.left, *node.comparators):
                    consts = side.elts if isinstance(side, (ast.Tuple, ast.List, ast.Set)) else [side]
                    for c in consts:
                        if isinstance(c, ast.Constant) and c.value in names:
                            bad.append(f"{path.relative_to(PACKAGE)}:{node.lineno} compares with {c.value!r}")
    assert bad == []
