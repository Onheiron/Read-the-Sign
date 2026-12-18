"""The run inspector: everything the game generated, served to a browser.

A debugging and design tool, not part of the game. A small local web server
(standard library only) rebuilds the planet from the save's seeds and answers
a page with: the map (biomes, altitude, climate, rivers, roads, places, plants,
the player and what they see), the player (stats, body, pack, cards,
encyclopedia, journal, quest), every plant and animal with its name in every
language, the languages with a glossary and a translator, the peoples and their
history, and the star system at any hour of the year. Everything is computed
by the game's own code; the page only draws it.

Usage: python -m read_the_sign.inspector [SAVE] [--port 8765] [--profile PROFILE] [--seed N --event-seed N]
The save is read again on every request, so the page follows a run in progress.
"""

from __future__ import annotations

import argparse
import copy
import json
import math
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from . import clock, features, marks, moods, rng, survival, tech
from .cards import describe_card
from .civ import ROAD_COST
from .fauna import MACHINE, SIZES, generate_species
from .flora import COUNTS, dominant, generate_flora, growing
from .items import FOOD_BAG, capacity, describe
from .perception import visible_tiles
from .profile import load_profile
from .save import default_save_dir, load_run
from .state import RunState
from .system import world_for
from .world import World

TEMPLATE = Path(__file__).with_name("inspector.html")

# English words always shown in each glossary (the translator takes any word).
GLOSSARY = [
    "i", "you", "we", "they", "friend", "enemy", "stranger", "mother", "father", "child", "elder", "people", "name",
    "sun", "moon", "star", "sky", "day", "night", "dawn", "dusk", "year", "season", "spring", "summer", "autumn", "winter",
    "water", "river", "lake", "sea", "rain", "snow", "fire", "wind", "stone", "earth", "sand", "mountain", "hill", "forest",
    "tree", "grass", "flower", "seed", "root", "leaf", "beast", "bird", "fish", "meat", "bread", "food", "drink", "poison",
    "village", "town", "ruin", "road", "house", "door", "wall", "gate", "inn", "market", "signpost", "temple", "tomb",
    "north", "northeast", "east", "southeast", "south", "southwest", "west", "northwest", "here", "there", "far", "near",
    "go", "come", "walk", "run", "eat", "sleep", "see", "hear", "speak", "know", "remember", "forget", "die", "live",
    "fight", "hunt", "trade", "give", "take", "build", "burn", "sing", "dance", "write", "read",
    "good", "bad", "old", "new", "big", "small", "hot", "cold", "dark", "light", "danger", "safe", "sacred", "lost",
    "ancient", "ancients", "spirit", "god", "death", "life", "blood", "bone", "gold", "copper", "glass", "key", "ship",
    "one", "two", "three", "many", "yes", "no", "hello", "farewell", "peace", "war", "home",
]


def _plant_dict(p) -> dict:
    return {"id": p.id, "layer": p.layer, "form": p.form, "kind": p.kind, "texture": p.texture, "colour": p.colour,
            "trait": p.trait, "biomes": list(p.biomes), "edible": p.edible, "food": p.food, "harm": p.harm,
            "look": p.look()}


def _species_dict(s) -> dict:
    stats = SIZES[s.size]
    return {"id": s.id, "name": s.name, "size": s.size, "temperament": s.temperament, "body": s.body, "coat": s.coat,
            "noun": s.noun, "biomes": list(s.biomes), "active": s.active, "look": s.look(), "hp": stats["hp"],
            "damage": list(stats["damage"]), "reward": stats["reward"]}


def _own_words(language, keys: list[str]) -> dict[str, str]:
    """What a people calls things, as Codex.word would name them for an avatar of that people."""
    names: dict[str, str] = {}
    for key in keys:
        taken = set(names.values())
        w = ""
        for i in range(12):
            w = language.word(rng.stream(language.seed, "codex", key, str(i)), 1, 2)
            if w not in taken and len(w) > 2:
                break
        names[key] = w
    return names


def _language_dict(language) -> dict:
    return {"seed": str(language.seed), "consonants": list(language.consonants), "vowels": list(language.vowels),
            "patterns": list(language.patterns), "finals": list(language.finals)}


def _landmark_dict(world: World, lm) -> dict:
    d = {"kind": lm.kind, "name": lm.name, "pos": list(lm.pos), "culture": lm.culture, "ancient": lm.ancient,
         "story": lm.story, "peoples": list(lm.peoples), "inscription": list(lm.inscription),
         "points_to": list(lm.points_to) if lm.points_to else None}
    if lm.inscription:
        d["written"] = world.language_of(lm).translate(lm.inscription)
    if lm.kind == "stone":
        d["written"] = world.language_of(lm).translate(["stone", lm.name.lower(), "remember"])
    return d


def _routes(scene) -> list[dict]:
    """The ways CHOOSE offers from where you stand (cycle only)."""
    if not getattr(scene, "cycle", False) or scene.state.over:
        return []
    scene._go_moves()
    return getattr(scene, "routes", [])


def snapshot(state: RunState, profile=None) -> dict:
    """Everything about a run, as plain data for the page."""
    world = world_for(state)
    planet = world.planet
    offset = clock.year_offset(state.event_seed)
    clock.use_planet(planet, offset)
    flora = generate_flora(world)
    species = generate_species(world)
    W, H = world.width, world.height
    biomes = sorted({b for row in world.biome for b in row})

    # --- the map, tile by tile ---------------------------------------------
    plant_index = {p.id: p.index for p in flora}
    tiles_plants, tiles_cover = [], []
    for y in range(H):
        for x in range(W):
            tiles_plants.append([plant_index[p.id] for p in growing(world, flora, (x, y))])
            cover = {}
            for layer in COUNTS:
                p = dominant(world, flora, (x, y), layer)
                if p is not None:
                    cover[layer] = p.index
            tiles_cover.append(cover)
    river_at = {f"{x},{y}": world.rivers.index(r) for (x, y), r in world.river_at.items()}
    mapdata = {
        "w": W, "h": H, "biomes": biomes,
        "biome": [biomes.index(world.biome[y][x]) for y in range(H) for x in range(W)],
        "alt": [round(world.alt[y][x], 3) for y in range(H) for x in range(W)],
        "temp": [round(world.temp[y][x], 3) for y in range(H) for x in range(W)],
        "moist": [round(world.moist[y][x], 3) for y in range(H) for x in range(W)],
        "plants": tiles_plants, "cover": tiles_cover,
        "rivers": [{"name": r.name, "path": [list(p) for p in r.path]} for r in world.rivers],
        "river_at": river_at,
        "lakes": [list(p) for p in sorted(world.lakes)],
        "roads": [list(p) for p in sorted(world.roads)],
        "landmarks": [_landmark_dict(world, lm) for lm in world.landmarks.values()],
        "start": list(world.start),
        "village": list(world.village.pos) if getattr(world, "village", None) else None,
        "levels": {"sea": 0.42, "hill": world._hill_level, "mountain": world._mountain_level, "peak": world._peak_level},
        "road_cost": ROAD_COST,
    }

    # --- peoples and languages -------------------------------------------------
    cultures = world.cultures
    languages = [c.language for c in cultures] if cultures else [world.language]
    lang_names = [c.name for c in cultures] if cultures else [world.name]
    plant_keys = [p.id for p in flora]
    animal_keys = [f"animal:{s.id}" for s in species]
    race = (state.character or {}).get("race")
    own_index = next((i for i, c in enumerate(cultures) if c.name == race), None)
    real_words = state.codex.get("_names", {}).get("words", {})
    lang_list = []
    for i, L in enumerate(languages):
        own = _own_words(L, plant_keys + animal_keys)
        if i == own_index:
            own.update(real_words)  # the names this avatar really learned, in the order it met things
        told = {p.id: L.word(rng.stream(L.seed, "codex", p.id), 1, 2) for p in flora}
        concepts = list(dict.fromkeys(GLOSSARY + [lm.name.lower() for lm in world.landmarks.values()]))
        lang_list.append({
            "people": lang_names[i], "params": _language_dict(L), "own": own, "told": told,
            "glossary": {c: L.word_for(c) for c in concepts},
            "places": [lm.name for lm in world.landmarks.values() if lm.culture == i and lm.kind != "signpost"],
            "avatar": i == own_index,
        })
    peoples = []
    for c in cultures:
        peoples.append({
            "index": c.index, "name": c.name, "body": c.race.body, "traits": c.race.traits, "weakness": c.race.weakness,
            "modifiers": c.race.modifiers, "sight_bonus": c.race.sight_bonus, "description": c.race.description(),
            "homes": c.homes, "dress": c.dress, "customs": list(c.customs), "craft": c.craft, "look": c.look(),
            "age": tech.age(c), "works": tech.works(c),  # M18
        })

    # --- the sky -----------------------------------------------------------------
    sky = None
    if planet is not None:
        sky = {
            "stars": [{"name": s.name, "colour": s.colour, "light": s.light, "brightness": s.brightness, "kind": s.kind,
                       "swing": s.swing, "orbit_days": s.orbit_days, "phase": s.phase} for s in planet.stars],
            "moons": [{"name": m.name, "colour": m.colour, "month_days": m.month_days, "phase": m.phase} for m in planet.moons],
            "day_hours": planet.day_hours, "year_days": planet.year_days, "tilt": planet.tilt, "gravity": planet.gravity,
            "air": planet.air, "sky": planet.sky, "smell": planet.smell, "sound": planet.sound, "sand": planet.sand,
            "rock": planet.rock, "sea": planet.sea, "weather": planet.weather, "start": planet.start, "offset": offset,
            "summary": planet.summary(),
        }

    # --- the player ------------------------------------------------------------
    player = None
    now = clock.moment(state.turn)
    if state.character is not None and state.pos is not None:
        from .scenes import WorldScene

        scene = WorldScene(copy.deepcopy(state), lambda _t: None, world)  # a copy: building a scene may roll a view
        clock.use_planet(planet, offset)
        c = survival.current(state)
        pos = (state.pos[0], state.pos[1])
        radius = scene._radius()
        player = {
            "character": state.character, "effective": c.stats, "hp": state.hp if state.hp >= 0 else c.hp_max,
            "hp_max": c.hp_max, "attention": state.attention, "attention_max": c.attention_max,
            "food": state.food, "energy": state.energy, "body": survival.words(state),
            "penalties": survival.penalties(state),
            "pos": list(pos), "radius": radius, "visible": [list(t) for t in sorted(visible_tiles(world, pos, radius))],
            "inventory": [{**i, "text": describe(i), "food": i["id"] in ("food", "rations")} for i in state.inventory],
            "capacity": capacity(state.inventory), "food_bag": FOOD_BAG,
            "cards": [{**cd, "text": describe_card(cd["id"], cd["rarity"])} for cd in state.character.get("cards", [])],
            "weather": clock.weather(world, pos, state.event_seed, state.turn),
            "last_path": state.last_path,
            "unsure": state.unsure,  # mind.py: how many tiles the explorer may be off
            "legs": state.legs,
            "routes": _routes(scene),
        }
    story = None
    if features.enabled("story") and features.enabled("questgen"):
        from . import questplay

        play = questplay.Play(world, species, state)
        q = play.q
        ready = set(play.ready())

        def how_status(hid: int) -> str:
            return "closed" if hid in play.closed else "dead" if play.how_dead(hid) else "ready" if hid in ready else "waiting"

        story = {
            "engine": "questgen", "root": q.root, "tension": q.tension, "cost": q.cost(), "depth": q.depth(),
            "won": play.won(), "lost": play.lost(),
            "whats": {str(w.id): {"id": w.id, "text": w.text, "why": w.why, "depth": w.depth, "hows": w.hows, "key": [str(k) for k in w.key],
                                  "status": "solved" if w.id in play.solved else "lost" if play.what_lost(w.id) else "open"}
                      for w in q.whats.values()},
            "hows": {str(h.id): {"id": h.id, "text": h.text, "stat": h.stat, "dc": h.dc, "act": h.act.text(),
                                 "pos": list(h.act.pos) if h.act.pos else None, "status": how_status(h.id),
                                 "buts": [{"text": b.text, "what": b.what, "circular": b.circular, "stat": b.stat, "dc": b.dc} for b in h.buts]}
                     for h in q.hows.values()},
        }
    elif features.enabled("story"):
        from . import quest

        st = quest.generate(world, species, state.event_seed, state.planet_history)
        done = set(state.quest_done)
        story = {
            "arc": st.arc, "stage": st.stage, "intro": st.intro, "finale": st.finale, "spire": list(st.spire),
            "ruins": [list(p) for p in st.ruins], "spawns": st.spawns,
            "choices": [{"key": ch.key, "label": ch.label, "text": ch.text, "needs": ch.needs} for ch in st.choices],
            "steps": [{"id": s.id, "tier": s.tier, "objective": s.objective, "done_text": s.done_text, "trigger": s.trigger,
                       "target": s.target, "requires": s.requires, "any_of": s.any_of, "count": s.count, "reward": s.reward,
                       "main": s.main,
                       "status": "done" if s.id in done else "open" if quest.unlocked(st, done, s) else "locked"}
                      for s in st.steps],
        }

    from . import cycle

    period = now.period
    by_id = {sp.id: sp for sp in species}
    herds = [{"id": h.id, "species": h.species, "home": list(h.home), "count": h.count,
              "pos": list(cycle.herd_pos(world, h, state.turn, clock.season(state.turn, state.event_seed))), "awake": cycle.awake(by_id[h.species], period),
              "killed": f"killed:{h.id}" in state.claimed}
             for h in cycle.place_fauna(world, species)]
    run = state.to_dict()
    run.pop("character", None)
    return {
        "world": {"name": world.name, "build_seed": str(state.build_seed), "event_seed": str(state.event_seed),
                  "land": round(world.land_fraction(), 3), "chronicle": world.chronicle},
        "time": {"turn": state.turn, "label": now.label(), "period": now.period, "day": now.day, "hour": now.hour,
                 "length": now.length, "season": clock.season(state.turn, state.event_seed)},
        "features": {name: features.enabled(name) for name in features.DEFAULTS},
        "map": mapdata, "plants": [_plant_dict(p) for p in flora],
        "species": [_species_dict(s) for s in species] + [_species_dict(MACHINE)],
        "languages": lang_list, "peoples": peoples, "mood": moods.of(world).__dict__, "sky": sky, "player": player, "story": story, "run": run, "herds": herds,
        "profile": profile.to_dict() if profile is not None else None,
    }


def translate(state: RunState, people: int, text: str) -> list[dict]:
    """English to a people's language, word by word, with the game's own lexicon."""
    world = world_for(state)
    language = world.cultures[people].language if world.cultures else world.language
    words = [w for w in "".join(ch.lower() if ch.isalnum() or ch in "-' " else " " for ch in text).split() if w]
    return [{"en": w, "word": language.word_for(w)} for w in words]


def _angle(share: float) -> float:
    return round(2 * math.pi * share, 4)


def sky(state: RunState, turn: int) -> dict | None:
    """Where the suns, the planet and its moons are at a turn, and what the sky looks like from the ground."""
    world = world_for(state)
    planet = world.planet
    if planet is None:
        return None
    offset = clock.year_offset(state.event_seed)
    clock.use_planet(planet, offset)
    days = planet.days(turn + 0.5)
    year = planet.year(turn + 0.5, offset)
    m = clock.moment(turn)
    up = {s.name for s in planet.suns_up(turn, offset)}
    moons_up = {mo.name for mo in planet.moons_up(turn)}
    # Seen from above: the planet circles the main sun once a year; the ground under you faces the main sun at noon.
    orbit = -_angle(year)
    to_sun = orbit + math.pi
    spin = to_sun + _angle(days % 1.0 - 0.5)
    stars = []
    for s in planet.stars:
        shift = s.noon_shift(days, year)
        stars.append({"name": s.name, "kind": s.kind, "colour": s.colour, "up": s.name in up, "shift": round(shift, 4),
                      "direction": round(to_sun + _angle(shift), 4)})
    moons = []
    for mo in planet.moons:
        shift = (days / mo.month_days + mo.phase) % 1.0
        moons.append({"name": mo.name, "colour": mo.colour, "up": mo.name in moons_up, "shift": round(shift, 4),
                      "direction": round(to_sun + _angle(shift), 4),
                      "lit": round((1 - math.cos(_angle(shift))) / 2, 3)})  # 0 new, 1 full
    hours = []
    first = turn - m.hour
    for h in range(m.length):
        t = first + h
        hours.append({"turn": t, "hour": h, "period": planet.period(t, offset),
                      "suns": [s.name for s in planet.suns_up(t, offset)], "moons": [mo.name for mo in planet.moons_up(t)]})
    year_curve = []
    for d in range(planet.year_days):
        t = round(d * planet.day_hours - planet.start)
        year_curve.append({"day": d + 1, "light_hours": round(2 * planet.half_day(t, offset) * planet.day_hours, 1),
                           "season": planet.season(t, offset)})
    return {
        "turn": turn, "label": m.label(), "period": m.period, "season": planet.season(turn, offset),
        "year_share": round(year, 4), "day_share": round(days % 1.0, 4), "orbit": round(orbit, 4), "spin": round(spin, 4),
        "light_hours": round(2 * planet.half_day(turn, offset) * planet.day_hours, 1),
        "sentence": planet.sky_sentence(m.period, "clear", turn, rng.stream(0, "inspector"), offset),
        "changes": planet.changes(turn, offset), "second_light": bool(planet.second_light(turn, offset)),
        "stars": stars, "moons": moons, "hours": hours, "year": year_curve,
        "year_turns": planet.year_days * planet.day_hours,
    }


class Inspector:
    """Where the run comes from: a save read afresh on every request, or bare seeds."""

    def __init__(self, save: Path | None, profile: Path | None, seeds: tuple[int, int] | None = None) -> None:
        self.save, self.profile, self.seeds = save, profile, seeds

    def state(self) -> RunState:
        if self.seeds is not None:
            return RunState(build_seed=self.seeds[0], event_seed=self.seeds[1])
        assert self.save is not None
        return load_run(self.save)

    def answer(self, path: str, query: dict[str, list[str]]):
        state = self.state()
        arg = lambda k, d="": query.get(k, [d])[0]
        if path == "/api/snapshot":
            prof = load_profile(self.profile) if self.profile and self.profile.exists() else None
            return snapshot(state, prof)
        if path == "/api/translate":
            return translate(state, int(arg("people", "0")), arg("text"))
        if path == "/api/sky":
            return sky(state, int(arg("turn", str(state.turn))))
        raise KeyError(path)


def handler(inspector: Inspector):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            url = urllib.parse.urlparse(self.path)
            try:
                if url.path in ("/", "/index.html"):
                    body, kind = TEMPLATE.read_bytes(), "text/html; charset=utf-8"
                else:
                    data = inspector.answer(url.path, urllib.parse.parse_qs(url.query))
                    # the page shows the text as it reads: the marks of the game's prose (marks.py) are taken out
                    body, kind = marks.plain(json.dumps(data, ensure_ascii=False)).encode(), "application/json; charset=utf-8"
                code = 200
            except KeyError:
                body, kind, code = b"not found", "text/plain", 404
            except Exception as e:  # noqa: BLE001 - show the error in the page instead of killing the server
                body, kind, code = json.dumps({"error": f"{type(e).__name__}: {e}"}).encode(), "application/json", 500
            self.send_response(code)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args) -> None:
            pass

    return Handler


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="read-the-sign-inspect", description="Serve a page with everything about a run.")
    p.add_argument("save", nargs="?", type=Path, help="the run's save (default: the ship's current run)")
    p.add_argument("--port", type=int, default=8765)
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--profile", type=Path, help="the profile with avatars and planets (default: next to the save)")
    p.add_argument("--seed", type=int, help="inspect a planet from its build seed instead of a save")
    p.add_argument("--event-seed", type=int, default=0)
    p.add_argument("--features", help="feature flags, as for the game")
    args = p.parse_args(argv)
    features.configure(args.features)
    if args.seed is not None:
        inspector = Inspector(None, args.profile, (args.seed, args.event_seed))
    else:
        save = args.save or default_save_dir() / "current.json"
        if not save.exists():
            p.error(f"no save at {save}")
        inspector = Inspector(save, args.profile or save.with_name("profile.json"))
    server = ThreadingHTTPServer((args.host, args.port), handler(inspector))
    print(f"Inspector on http://{args.host}:{args.port}  (Ctrl+C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
