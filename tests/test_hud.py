"""M10, the HUD: a fixed screen driven by keys (no terminal needed: keys are fed in, frames read back)."""

import pytest

from read_the_sign import game as game_mod
from read_the_sign import marks
from read_the_sign.game import Game
from read_the_sign.hud import Hud
from read_the_sign.hud_panels import Backpack, Journal
from read_the_sign.scenes import start_scene
from read_the_sign.state import RunState
from read_the_sign.ui.frame import Frame, wrap
from read_the_sign.ui.term import parse


@pytest.fixture(autouse=True)
def _plain_text_after():
    yield
    game_mod.UI["hud"] = False


def start(tmp_path, build=4411, event=7203) -> tuple[Hud, Game]:
    hud = Hud(110, 34)
    state = RunState(build_seed=build, event_seed=event)
    g = Game(state, tmp_path / "run.json", scene=start_scene(state, hud.write))
    hud.start(g)
    return hud, g


def to_ground(hud: Hud, g: Game) -> None:
    """Enter through creation, the landing, its loot, until the world scene asks where to go."""
    from read_the_sign.scenes import WorldScene

    for _ in range(40):
        if isinstance(g.scene, WorldScene) and len(hud.pages) == 1:
            return
        hud.key("ENTER")
    raise AssertionError("never reached the ground")


def test_keys_are_parsed():
    assert parse("\x1b[A\x1b[B\r") == ["UP", "DOWN", "ENTER"]
    assert parse("\x1b[6~j") == ["PGDN", "j"]
    assert parse("\x1b") == ["ESC"]


def test_screen_has_a_frame_a_title_and_choices(tmp_path):
    hud, _g = start(tmp_path)
    text = hud.draw().text()
    assert text.startswith("╭") and "▸ " in text and "P pause" in text
    hud.key("DOWN")
    assert hud.sel == 1


def test_the_way_is_told_in_pages_by_phase(tmp_path):
    hud, g = start(tmp_path)
    to_ground(hud, g)
    head = "\n".join(hud.draw().text().splitlines()[:3])  # the header: the phase stands next to the title
    assert "CHOOSE" in head
    assert "Save" not in hud.draw().text()  # saving lives in the pause menu
    hud.key("ENTER")  # where
    hud.key("ENTER")  # how
    phases = [p.phase for p in hud.pages]
    assert phases[0] == "MOVE" and "SOLVE" in phases or phases[-1] in ("SOLVE", "CHOOSE")


def test_pause_journal_backpack_and_explain(tmp_path):
    hud, g = start(tmp_path)
    to_ground(hud, g)
    hud.key("P")
    assert "Save and quit" in hud.draw().text()
    hud.key("ESC")
    hud.key("J")
    assert isinstance(hud.panels[-1], Journal)
    for _ in range(5):
        hud.key("RIGHT")
        assert "Journal" in hud.draw().text()
    hud.key("ESC")
    hud.key("B")
    assert isinstance(hud.panels[-1], Backpack) and "Backpack" in hud.draw().text()
    hud.key("ESC")
    assert not hud.panels
    hud.key("E")
    if hud.explain is not None:
        assert ">" in hud.draw().text()
        hud.key("ENTER")
        assert hud.panels
    else:
        assert hud.panels  # "nothing here you could say more about"


def test_quest_text_moves_to_the_journal(tmp_path):
    hud, g = start(tmp_path)
    to_ground(hud, g)
    assert "What you know" not in hud.draw().text()
    hud.key("J")
    while hud.panels[-1].name != "Quest":
        hud.key("RIGHT")
    assert "GOAL" in hud.draw().text()


def test_enter_sent_as_cr_lf_is_one_key():
    assert parse("\r\n") == ["ENTER"]
    assert parse("\r\r") == ["ENTER", "ENTER"]


def _styles(line):
    """What each word of a drawn line looks like: word -> style."""
    f = Frame(60, 1)
    f.line(0, 0, line)
    out, cur = {}, ""
    for ch, st in zip(f.chars[0], f.styles[0], strict=True):
        if ch == " ":
            if cur:
                out.setdefault(cur[0], cur[1])
            cur = ""
        elif ch.isalnum():
            cur = (cur[0] + ch, st) if cur else (ch, st)
    return out


def test_words_are_coloured_by_what_they_stand_for_not_by_how_they_look():
    sun = marks.Name("A", "sky", "A")  # a sun can be called "A": the article "a" is still just a word
    text = f"You see a stone. {sun} rises to the {marks.direction('north')}, {marks.tag('time', '3h', '3h')} away. "
    (line,) = wrap(text, 80)
    st = _styles(line)
    assert st["a"] == "" and st["A"] == "S" and st["north"] == "D" and st["3h"] == "T"
    assert st["You"] == st["see"] == st["rises"] == ""
    assert _styles(wrap("North of here, a sun and 3h of walking.", 80)[0]) == dict.fromkeys(
        ["North", "of", "here", "a", "sun", "and", "3h", "walking"], "")  # nothing marked, nothing coloured


def test_a_name_cut_over_two_lines_is_one_word():
    text = "more grass to the north, " + marks.tag("plant", "p1", "zeguu trees") + " to the southeast."
    lines = wrap(text, 30)
    pieces = [(i, ln.text[m.start:m.end], m.word) for i, ln in enumerate(lines) for m in ln.marks]
    assert [p[:2] for p in pieces] == [(0, "zeguu"), (1, "trees")] and pieces[0][2] == pieces[1][2]


def test_no_mark_reaches_a_plain_writer_or_a_save(tmp_path):
    from read_the_sign import save

    said: list[str] = []
    state = RunState(build_seed=6917, event_seed=2381)
    g = Game(state, tmp_path / "run.json", scene=start_scene(state, said.append), write=said.append)
    for _ in range(60):
        if g.state.over or not g.running:
            break
        acts = [a for a in g.scene.actions() if "beam" not in a.plain]
        g.choose(acts[len(acts) // 2])  # somewhere along the menu: moves, finds, the place's challenges
    text = "\n".join(said)
    assert text and not any(ch in text for ch in (marks.OPEN, marks.SEP, marks.CLOSE))
    save.save_run(g.state, tmp_path / "run.json")
    data = (tmp_path / "run.json").read_text()
    keys = [*g.state.claimed, *g.state.knowledge, *(e["title"] for e in g.state.codex.values())]
    assert keys and not any(marks.OPEN in k for k in keys)
    assert '"name": "\\ue000' not in data  # item names are data


def test_explain_tells_what_a_marked_word_stands_for(tmp_path):
    hud, g = start(tmp_path)
    to_ground(hud, g)
    hud.key("E")
    assert hud.words, "the place you stand in names something"
    for _ in range(len(hud.words)):
        assert ">" in hud.draw().text()
        hud.key("ENTER")
        view = hud.panels[-1]
        assert view.title.strip() and marks.OPEN not in view.text
        hud.key("ESC")
        hud.key("DOWN")


def test_full_reset_erases_every_save_and_closes(tmp_path, monkeypatch):
    monkeypatch.setenv("READ_THE_SIGN_SAVE_DIR", str(tmp_path / "saves"))
    saves = tmp_path / "saves"
    saves.mkdir()
    for name in ("profile.json", "current.json", "planet-12.json", "notes.txt"):
        (saves / name).write_text("{}")
    hud, g = start(tmp_path)
    hud.key("P")
    erase = next(i for i, (lab, _r) in enumerate(hud.panels[-1].items) if lab.startswith("Erase"))
    hud.panels[-1].sel = erase
    hud.key("ENTER")
    assert hud.panels[-1].items[0][0] == "No, go back"  # asks first, and "no" is where the cursor stands
    hud.key("DOWN")
    hud.key("ENTER")
    assert not g.running and sorted(p.name for p in saves.iterdir()) == ["notes.txt"]


@pytest.mark.parametrize("size", [(110, 34), (60, 20)])
def test_the_avatar_is_a_sheet_with_a_bar_for_every_stat(tmp_path, size):
    from read_the_sign.character import STATS
    from read_the_sign.hud_panels import avatar_rows

    hud, g = start(tmp_path)
    hud.w, hud.h = size
    to_ground(hud, g)
    hud.key("J")
    while hud.panels[-1].name != "Avatar":
        hud.key("RIGHT")
    rows = ["".join(t for t, _s in row) for row in avatar_rows(hud.world(), size[0] - 4)]
    for stat in STATS:
        assert any(f" {stat} " in r and "■" in r for r in rows), stat
    assert any(r.startswith("Health") and "█" in r for r in rows)
    for line in hud.draw().text().splitlines():  # nothing runs over the border
        assert len(line) <= size[0] and (not line.startswith("│") or line.endswith("│"))


@pytest.mark.parametrize("size", [(110, 34), (60, 20)])
def test_the_quest_is_a_sheet_with_the_way_as_a_tree(tmp_path, size):
    from read_the_sign.hud_panels import quest_rows
    from read_the_sign.saga import CYCLES

    hud, g = start(tmp_path)
    hud.w, hud.h = size
    to_ground(hud, g)
    ws, st = hud.world(), g.state
    for _ in range(4):  # take a few steps along the way
        n = ws.saga.open_next()[-1]
        st.saga_at, st.saga_cleared = n.id, st.saga_cleared + [n.id]
    hud.key("J")
    while hud.panels[-1].name != "Quest":
        hud.key("RIGHT")

    def text(row):
        return "".join(t.text if hasattr(t, "text") else t for t, _s in row)

    rows = [text(r) for r in quest_rows(ws, size[0] - 4)]
    assert rows[0].startswith("GOAL") and f"step 5 of {CYCLES * 3}" in rows[0]
    assert any(r.startswith("Steps") and "█" in r and f"4/{CYCLES * 3}" in r for r in rows)
    assert sum(r.startswith("●") for r in rows) == 4  # the steps taken, on the spine
    assert sum(r.startswith(("├─◉", "◉")) for r in rows) == len(ws.saga.open_next())  # the fork you stand at
    assert any("more steps you know nothing of" in r for r in rows) and any(r.startswith("★") for r in rows)
    told = {n.text for n in ws.saga.saga.nodes.values() if n.level <= 4}
    for n in ws.saga.saga.nodes.values():  # nothing is told of the steps beyond the fork
        if n.level > 4 and n.text not in told and n.id != ws.saga.saga.goal:
            assert not any(n.text in r for r in rows), n.text
    for line in hud.draw().text().splitlines():  # nothing runs over the border
        assert len(line) <= size[0] and (not line.startswith("│") or line.endswith("│"))


def test_tab_keys_are_parsed():
    assert parse("\t\x1b[Z") == ["TAB", "BACKTAB"]


@pytest.mark.parametrize("size", [(110, 34), (60, 20)])
def test_the_map_draws_only_what_you_know_and_moves_with_the_arrows(tmp_path, size):
    from read_the_sign.hud_map import cell, quest_spots
    from read_the_sign.hud_panels import Journal, TextView

    hud, g = start(tmp_path)
    hud.w, hud.h = size
    to_ground(hud, g)
    far = max(hud.world().world.landmarks, key=lambda p: abs(p[0] - g.state.pos[0]) + abs(p[1] - g.state.pos[1]))
    g.state.knowledge.append(f"heard:{far[0]},{far[1]}:{g.state.pos[0]},{g.state.pos[1]}")  # a place you were only told of
    hud.key("M")
    j = hud.panels[-1]
    assert isinstance(j, Journal) and j.name == "Map"
    screen = hud.draw().text()
    ws, st = hud.world(), g.state
    assert ("@" in screen) == (st.unsure == 0)
    if size[0] >= 110:
        assert "Legend" not in screen and "Places" in screen and "your lander" in screen
    quest, last = quest_spots(ws), set()
    for y in range(ws.world.height):  # nothing is drawn of land you never saw
        for x in range(ws.world.width):
            if not ws.knows_tile((x, y)) and not ws.located((x, y)):
                assert cell(ws, (x, y), quest, last)[0] == " "
    start_at = j.map.cur
    for k in ("RIGHT", "RIGHT", "DOWN"):
        hud.key(k)
    assert j.map.cur == (min(start_at[0] + 2, ws.world.width - 1), min(start_at[1] + 1, ws.world.height - 1))
    assert j.name == "Map"  # the arrows move on the map; Tab changes tab
    hud.key("C")
    assert j.map.cur == tuple(ws.pos)
    hud.key("ENTER")
    assert isinstance(hud.panels[-1], TextView)
    hud.key("ESC")
    for line in hud.draw().text().splitlines():  # nothing runs over the border
        assert len(line) <= size[0] and (not line.startswith("│") or line.endswith("│"))
    hud.key("TAB")
    assert j.name == "Encyclopedia"


@pytest.mark.parametrize("size", [(110, 34), (60, 20)])
def test_the_encyclopedia_is_split_by_topic_and_entries_open_in_place(tmp_path, size):
    from read_the_sign.hud_codex import TOPICS, entries

    hud, g = start(tmp_path)
    hud.w, hud.h = size
    to_ground(hud, g)
    ws = hud.world()
    plant = next(p for p in ws.flora if p.id in g.state.codex)
    g.state.knowledge.append(f"poison:{plant.id}")
    hud.key("J")
    while hud.panels[-1].name != "Encyclopedia":
        hud.key("TAB")
    j = hud.panels[-1]
    screen = hud.draw().text()
    assert "▾ Plants" in screen and "✗ poison" in screen
    es = entries(ws)
    assert list(es) == TOPICS
    mine = next(e for e in es["Plants"] if e.key == plant.id)
    assert mine.icons[0][0] == "✗"  # poison, told by its symbol
    _rows, ids = j.codex.items(ws, size[0] - 4)
    while ids[j.codex.sel] != plant.id:
        hud.key("DOWN")
    hud.key("ENTER")  # opens in place
    assert plant.id in j.codex.open and "│ " in hud.draw().text()
    hud.key("ENTER")
    assert plant.id not in j.codex.open
    hud.key("HOME")
    hud.key("ENTER")  # a topic closes too
    assert "Plants" in j.codex.shut and "▸ Plants" in hud.draw().text()
    for line in hud.draw().text().splitlines():  # nothing runs over the border
        assert len(line) <= size[0] and (not line.startswith("│") or line.endswith("│"))


@pytest.mark.parametrize("size", [(110, 34), (60, 20)])
def test_the_now_tab_shows_the_world_around_you_and_what_it_does(tmp_path, size):
    hud, g = start(tmp_path)
    hud.w, hud.h = size
    to_ground(hud, g)
    hud.key("J")
    j = hud.panels[-1]
    assert isinstance(j, Journal) and j.name in ("Now", "Quest")
    j.tab = 0
    screen = hud.draw().text()
    assert "Light" in screen and "Warmth" in screen
    for line in screen.splitlines():
        assert len(line) <= size[0]
    from read_the_sign.hud_env import now_rows

    text = "\n".join("".join(marks.plain(str(t)) for t, _ in row) for row in now_rows(hud.world(), size[0] - 4))
    for part in ("Air and weather", "Time and season", "What it does to you", "Wind", "Humidity", "Pressure"):
        assert part in text


@pytest.mark.parametrize("size", [(110, 34), (60, 20)])
def test_the_header_names_the_page_and_the_text_sits_in_the_middle(tmp_path, size):
    hud, g = start(tmp_path)
    hud.w, hud.h = size
    to_ground(hud, g)
    p = hud.page()
    screen = hud.draw().text().splitlines()
    assert p.phase in screen[1] and marks.plain(p.title).upper() in screen[1]
    assert "Light" in screen[3] or "☀" in screen[3]
    body = [line[1:-1] for line in screen[5: 5 + hud._text_rows()]]
    filled = [i for i, line in enumerate(body) if line.strip()]
    if len(filled) < len(body):  # a short page: as much room above it as below, give or take a row
        assert abs(filled[0] - (len(body) - 1 - filled[-1])) <= 1
    left = min(len(line) - len(line.lstrip()) for line in body if line.strip())
    right = min(len(line) - len(line.rstrip()) for line in body if line.strip())
    assert abs(left - right) <= 2


def test_wind_humidity_and_pressure_stay_in_range(tmp_path):
    from read_the_sign import climate

    hud, g = start(tmp_path)
    to_ground(hud, g)
    world = hud.world().world
    for x in range(0, world.width, 9):
        for y in range(0, world.height, 9):
            for weather in ("clear", "rain", "storm", "fog"):
                force, frm = climate.wind(world, (x, y), 30, 7203, weather)
                assert 0 <= force <= 7 and frm
                assert 0 <= climate.humidity(world, (x, y), weather) <= 100
                assert 0.1 < climate.pressure(world, (x, y)) < 4


def test_a_place_you_were_only_told_of_is_in_the_encyclopedia_with_no_more_than_its_way(tmp_path):
    from read_the_sign import mind
    from read_the_sign.hud_codex import entries

    hud, g = start(tmp_path)
    to_ground(hud, g)
    ws, st = hud.world(), g.state
    far = next(p for p, lm in sorted(ws.world.landmarks.items(), key=lambda kv: -abs(kv[0][0] - st.pos[0]) - abs(kv[0][1] - st.pos[1]))
               if lm.kind in ("village", "town") and not ws.located(p))
    assert mind.hear(st, far, st.pos)
    e = next(e for e in entries(ws)["Places"] if e.key == f"place:{far[0]},{far[1]}")
    assert ("?", "a") in e.icons and "somewhere to the" in e.side
    assert str(ws.world.landmarks[far].name) in e.title
    assert "Height" not in e.detail and "From here" not in e.detail and "heard of it" in e.detail
