"""M47 fame travels (Carlo, 2026-12-23, "Parti con M47"): what a body did on one site of a planet goes, by word of mouth and
changed on the way, to the other sites where the same people live.

At a run's end (`sim/store.keep_site`) `record` writes, beside the profile in `planet-<system>-<planet>.fame.json`, what the
folk of the site thought of the body, by people (their name, not their index: the same peoples live at every site of a
planet), and what it did there (`DEEDS`, from the sim's stranger events of that landing). At the next landing on another site
of that planet (`store.advance`, also on a site never landed on), `spread` gives each person of those peoples a share of it
(`SHARE`, less for who is not talkative: `fame:<avatar>` in their opinions, read by years.arrive_as) and returns the news
("Word of you has come here from X: ..."). Only what is newer than this site's own last landing.
"""

from __future__ import annotations

import json
from pathlib import Path

SHARE = 0.35  # how much of what they thought over there reaches here, by word of mouth
DEEDS = {"stranger stole": "stole from them", "stranger robbed": "robbed one of theirs on the road",
         "stranger healed": "tended their sick", "stranger fed": "fed a hungry town", "stranger gave": "brought them food",
         "stranger made amends": "made amends for a wrong", "made peace": "made peace between two houses"}
ACTS = {"steal": "stranger stole", "rob": "stranger robbed", "heal": "stranger healed", "give": "stranger fed",
        "amends": "stranger made amends", "reconcile": "made peace"}
GOOD = {"stranger healed", "stranger fed", "stranger gave", "stranger made amends", "made peace"}


def path_for(folder: Path | None, site: list) -> Path | None:
    if folder is None or not site or len(site) < 2:
        return None
    return folder / f"planet-{site[0]}-{site[1]}.fame.json"


def _load(path: Path | None) -> dict:
    if path is None or not path.is_file():
        return {}
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return {}


def record(folder, state, world, sim, epoch: float) -> None:
    """What this landing left behind it, for the other sites of the planet (after years.depart)."""
    path = path_for(folder, list(state.site or []))
    if path is None or not state.avatar_id or not world.cultures:
        return
    aid = state.avatar_id
    by: dict[str, list] = {}
    for p in sim.people.values():
        v = p.opinion.get(f"you:{aid}")
        if v and p.alive and p.age > 12 and p.people < len(world.cultures):
            by.setdefault(str(world.cultures[p.people].name), []).append(v)
    deeds: dict[str, int] = {}
    for _t, kind, _d in sim.acts:  # what the body did on this landing (the world's own events are forgotten after a while)
        k = ACTS.get(kind)
        if k:
            deeds[k] = deeds.get(k, 0) + 1
    data = _load(path)
    sites = data.setdefault("sites", {})
    mine = sites.setdefault(str(state.build_seed), {"name": str(world.name), "bodies": {}})
    mine["name"] = str(world.name)
    mine["bodies"][aid] = {"epoch": epoch, "regard": {k: round(sum(v) / len(v), 1) for k, v in by.items()},
                           "deeds": deeds}
    try:
        path.write_text(json.dumps(data))
    except OSError:
        pass


def spread(folder, state, world, sim, since: float) -> list[str]:
    """Word from the planet's other sites reaches this one: newer than `since` (the epoch of this site's own last landing)."""
    data = _load(path_for(folder, list(state.site or [])))
    aid = state.avatar_id
    if not data or not aid or not world.cultures:
        return []
    names = {str(c.name): i for i, c in enumerate(world.cultures)}
    out = []
    for seed, site in sorted(data.get("sites", {}).items()):
        if seed == str(state.build_seed):
            continue
        body = site.get("bodies", {}).get(aid)
        if not body or body.get("epoch", 0) <= since:
            continue
        here = {names[k]: v for k, v in body.get("regard", {}).items() if k in names}
        if not here:
            continue
        for p in sim.people.values():
            v = here.get(p.people)
            if v and p.alive and p.age > 10:
                key = f"fame:{aid}"
                p.opinion[key] = round(p.opinion.get(key, 0) * 0.5 + v * SHARE * (0.5 + p.talk), 1)
        deeds = body.get("deeds", {})
        told = [DEEDS[k] for k, _n in sorted(deeds.items(), key=lambda kv: (-kv[1], kv[0]))][:2]
        people = max((k for k in body.get("regard", {}) if k in names), key=lambda k: abs(body["regard"][k]))
        if not told:
            mood = sum(here.values()) / len(here)
            if abs(mood) < 8:
                continue
            told = ["was well liked there" if mood > 0 else "was not liked there"]
        out.append(f"Word of you has come here from {site.get('name', 'another land')}: the {people} there say you "
                   + " and ".join(told) + ".")
    return out


def of_person(sim, p) -> float:
    return p.opinion.get(f"fame:{sim.body}", 0) if sim.body else 0
