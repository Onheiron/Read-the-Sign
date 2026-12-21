"""M25 great works and prices that move (Carlo, 2026-12-21, from `docs/quest-proposal.md`, pieces 21, 22, 23, 25, 35).

A **project** (`Problem.twist["project"]`): a work made of parts, each a step of the quest (questgen WHAT `("part", k)`):
- a material set in place (rolled: how well it is done is kept, `state.twist["parts"]`);
- hands: a real person of a town (folk.py) talked into it, or paid (a way with no roll and a cost: `saga.Way.cost`);
- a sum paid for what cannot be found or made;
- your own work on it, a day of it.
The goal's "Finish ..." way needs every part; a part done well helps it, one done badly hinders it, and a work finished on
bad parts will not last (news and the trouble back on the planet). A finished work stays on the land (`changes` "built").

**Prices that move** (`factor`, read by `economy._local`): every market's prices wander from day to day, food is dear in
winter and cheap after the harvest, a town that is building pays more for what it builds with, a hoarder makes bread dear,
a forger makes his people's coin worth less; each price says whether it is up or down since yesterday.

New troubles: works (a mill, a sea wall, a granary, a watchtower, of their age), debt (a sum by a day), convoy (goods
taken where they are wanted before the price turns), coin (who strikes the false coin: suspects, inquiry.py), hoard (who
holds the grain back), siege (walls, traps, stores and allies before the day they come), drive (the lander's drive, mended
part by part from the scrap of the dead: dead worlds). Old ones given their parts or their price: bridge, rebuild, ransom.
"""

from __future__ import annotations

import math

from . import economy, folk, marks, rng, tech

# kind -> (title tag, stake, win, lose)
STORIES = {
    "works": ("builder", "{place} needs a new {thing}; the {P} have the will, but not the stone, the hands or the money for it.",
              "The new {thing} of {place} stands. The {P} cut your sign into its first stone.",
              "The {thing} of {place} is never finished; its half-built walls are where the children play."),
    "debt": ("merchant", "The {P} of {place} owe the {Q} for a bad year's grain, and the {Q} want it paid, or the land it was paid with.",
             "The debt of {place} is paid. The {P} keep their fields, and the {Q} shake hands at the market again.",
             "The debt of {place} is not paid. The {Q} take the fields by the river, and the {P} do not forget who held the scales."),
    "convoy": ("merchant", "{place} has {thing} to spare, and {Q} has none; whoever gets it there first, before the price turns, does well by both.",
               "The {thing} of {place} reaches {Q} while it is still wanted, and both towns call you a friend of the market.",
               "The {thing} never reaches {Q} in time. The price turns, and the traders of {place} count their loss."),
    "coin": ("unmasker", "False {thing} goes from hand to hand in {place}; every day the {P}'s money buys less.",
             "The forger of {place} is named and the false {thing} is melted down. The {P}'s money holds its worth again.",
             "The false {thing} is never stopped. The {P} weigh every coin now, and trust none of them."),
    "hoard": ("provider", "There is grain in {place}, but someone holds it back, and the price of bread climbs every day.",
              "The stores of {place} are opened, and the price of bread falls by evening.",
              "The grain of {place} stays locked up until the price is all anyone talks of; the poor go hungry beside full stores."),
    "siege": ("defender", "Raiders out of the {thing} will come against {place} before many days; its walls are low and its stores thin.",
              "The raiders break on the walls of {place} and go back to the {thing}. The {P} light fires on the walls for a week.",
              "The raiders take {place}. They burn what they cannot carry."),
    "drive": ("prospector", "The lander's drive burned out coming down; it can be mended, part by part, from what the {P} left.",
              "The lander's drive hums again, mended with the work of the {P}. It will take you home.",
              "The drive stays dead. The lander limps up on its last cell, and will not come down here again."),
}
NODE_KIND = {"works": "build", "debt": "people", "convoy": "people", "coin": "people", "hoard": "food", "siege": "people",
             "drive": "build", "part": "build"}
ESCALATE = {"debt": ("exile", "The family of {town} who could not pay the debt were sold up and driven out."),
            "hoard": ("famine", "The hoarded grain of {town} rotted in the stores, and the town went hungry."),
            "siege": ("rebuild", "The raiders burned {town}.")}
GROWS = {  # changes.grows: {place}, {P}
    "works": ["The {P} of {place} have stopped waiting for the work to begin.", "Another season's stone lies uncut by {place}."],
    "debt": ["The lenders have sent a second letter to {place}.", "The lenders say the fields by the river are theirs already."],
    "convoy": ["The price of it is falling where it is wanted.", "Another trader is said to be on the way with the same goods."],
    "coin": ["The stalls of {place} have begun to bite every coin.", "A whole purse of false money turned up at the market of {place}."],
    "hoard": ["The price of bread in {place} doubled again.", "There was a fight at the bakers of {place} this morning."],
    "siege": ["The raiders' fires can be seen from the walls of {place}.", "Riders were seen watching {place} from the hills."],
    "drive": ["The lander's cells are running down.", "The cold has got into the lander's drive."],
}
FAMILY = {"works": "works", "debt": "ways", "convoy": "road", "coin": "ways", "hoard": "sick", "siege": "road", "drive": "works"}
TAGS = {  # titles.TAGS: word, stats, kinds of SOLVE, what it helps with
    "merchant": ("Merchant", ("Presence", "Intellect", "Luck"), {"people"}, "buying, selling and paying your way"),
    "defender": ("Defender", ("Courage", "Vigor", "Calm"), {"people", "build"}, "holding a place against what comes"),
}
QUALITY = {2: "done in haste", 3: "done", 4: "done well"}


def _q():
    from . import questgen

    return questgen


def coins(c, worth: float) -> int:
    """A worth, in a people's units."""
    return max(1, round(worth / economy.rate(c))) if c is not None else max(1, round(worth))


# --- the parts of a work -------------------------------------------------------------------------------------------------

def _hands(f, t, at, name: str, roles=("smith", "trader", "hunter", "herder", "ferryman", "healer")):
    """Someone who could lend a hand: of the town, or the nearest town with such a person."""
    for x in sorted(f.towns, key=lambda x: (math.dist(x.pos, t.pos), str(x.name)))[:3]:
        folk_ = [p for p in folk.town_folk(f.world, x) if p.role != "elder"]
        for role in roles:
            p = next((p for p in folk_ if p.role == role), None)
            if p is not None:
                return p
    return None


def parts(f, t, name: str, at, mats: list, hands: bool = True, sum_worth: float = 0, labour: bool = True,
          what_for: str = "") -> list[dict]:
    """The parts of a work: materials set in place, hands, a sum, your own day's labour."""
    q = _q()
    Fix, Act, Need = q.Fix, q.Act, q.Need
    p = f.people_of(t) if t is not None else None
    c = f.peoples[p] if p is not None and p < len(f.peoples) else None
    P = f.name(p) if p is not None else "the ones before"
    out = []
    for i, (thing, reason, key, stat) in enumerate(mats):
        out.append({"key": f"m{i}", "text": f"Set {thing} of {name} in place", "about": reason, "thing": thing,
                    "fixes": [Fix(f"Set {thing} in place", stat, Act("build", thing, at), [Need(reason, key)])]})
    if hands and t is not None:
        who = _hands(f, t, at, name)
        if who is not None:
            n = coins(c, 8)
            ways = [Fix(f"Talk {who.label()} into lending a hand", "Presence" if who.temper in ("proud", "stubborn", "greedy") else "Empathy",
                        Act("talk", str(who.name), who.pos, who.id)),
                    Fix(f"Pay {who.name} for the work", "", Act("pay", str(n), who.pos, str(who.people)))]
            out.append({"key": "h", "text": f"Find hands for {name}", "about": f"{marks.cap(who.label())} knows the work, and would come for a word or a wage.",
                        "thing": f"{who.name}'s hands", "fixes": ways})
    if sum_worth and p is not None:
        n = coins(c, sum_worth)
        out.append({"key": "s", "text": f"Pay for what {name} needs{what_for}", "about": f"What cannot be found or made must be bought: {economy.money(c, n)}.",
                    "thing": "what was bought", "fixes": [
                        Fix(f"Pay for it: {economy.money(c, n)}", "", Act("pay", str(n), at, str(p))),
                        Fix(f"Talk the traders of the {P} into giving it on trust", "Presence", Act("talk", "the traders", at),
                            [Need(f"The {P} must trust you.", ("trust", p))])]})
    if labour:
        out.append({"key": "l", "text": f"Put in the work on {name}", "about": "A day's labour, from dawn to dark.", "thing": "the labour",
                    "fixes": [Fix(f"Work on {name} yourself, from dawn to dark", "Endurance", Act("build", name, at)),
                              Fix("Keep the workers at it through the day", "Calm", Act("talk", "the workers", at))]})
    return out


def finish(name: str, stat: str, at, plist: list[dict]):
    q = _q()
    return q.Fix(f"Finish {name}", stat, q.Act("finish", name, at), [q.Need(pt["about"], ("part", pt["key"])) for pt in plist])


def project(name: str, at, plist: list[dict], built: str, **more) -> dict:
    return {"project": {"name": name, "at": at, "parts": plist, "built": built}, **more}


# --- the troubles --------------------------------------------------------------------------------------------------------

WORKS = {  # what a town needs, by its land and its age: name by level (stone, metal, steam, lightning, signal, beyond), parts
    "river": (("mill", "mill", "pumping house", "water-turbine", "water-turbine", "water-turbine"),
              [("the millstones", "Millstones must be hard and heavy.", (("dense", 4), ("hard", 6)), "Vigor"),
               ("the wheel", "The wheel must take the water and not rot.", (("hard", 4), ("waterproof", 5)), "Craft")]),
    "coast": (("sea wall", "sea wall", "sea wall", "breakwater", "breakwater", "breakwater"),
              [("the footings", "Footings that the sea cannot shift.", (("dense", 6),), "Endurance"),
               ("the facing", "A facing that sheds the waves.", (("hard", 5), ("waterproof", 5)), "Craft")]),
    "cold": (("granary", "granary", "granary", "cold-store", "cold-store", "cold-store"),
             [("the walls", "Walls that keep out the frost.", (("insulating", 5),), "Craft"),
              ("the roof", "A roof that sheds the snow.", (("fibrous", 4), ("waterproof", 6)), "Agility")]),
    "else": (("watchtower", "watchtower", "watchtower", "signal mast", "signal mast", "signal mast"),
             [("the frame", "A frame tall and strong.", (("elastic", 3), ("hard", 6)), "Agility"),
              ("the beacon", "A beacon that will be seen far off.", (("flammable", 5),), "Craft")]),
}


def town(f, t, add, lair) -> None:
    """The troubles of one town that come as a work or a price (questgen.problems, after inquiry.town)."""
    from . import inquiry, twists

    q = _q()
    Fix, Act, Need, Problem, have = q.Fix, q.Act, q.Need, q.Problem, q.have
    w = f.world
    p = f.people_of(t)
    P = f.name(p)
    n = len(f.peoples)
    c = f.peoples[p] if p < len(f.peoples) else None
    lv = min(5, tech.level(c)) if c is not None else 0
    r = rng.stream(w.seed, "works", str(t.name))
    near = list(f.near_tiles(t.pos, 3))
    land = ("river" if any(x in w.river_at for x in near) else "coast" if any(w.biome_at(*x) in ("ocean", "sea", "beach") for x in near)
            else "cold" if w.biome_at(*t.pos) in ("tundra", "taiga", "glacier", "snow") else "else")
    names, mats = WORKS[land]
    thing = names[lv]
    name = f"the {thing} of {t.name}"
    plist = parts(f, t, name, t.pos, [(a, b, have(*k), s) for a, b, k, s in mats], sum_worth=10)
    add(Problem(("works", t.name), f"Build {name}", f"{t.name} needs a new {thing}.", 0.9,
                [finish(name, "Craft", t.pos, plist)], twist=project(name, t.pos, plist, f"a {thing}")),
        "works", p, place=t.name, P=P, thing=thing)
    others = sorted((x for x in f.towns if x is not t and f.people_of(x) != p and math.dist(x.pos, t.pos) <= 24),
                    key=lambda x: (math.dist(x.pos, t.pos), str(x.name)))
    if others:  # a debt to the other people, by a day
        lender = others[0]
        o = f.people_of(lender)
        oc = f.peoples[o] if o < len(f.peoples) else None
        due = coins(oc, 30)
        add(Problem(("debt", t.name), f"Pay the debt of {t.name} to the {f.name(o)} of {lender.name}",
                    f"The {P} of {t.name} owe the {f.name(o)} for a bad year's grain.", 0.8, [
            Fix(f"Pay the debt: {economy.money(oc, due)}", "", Act("pay", str(due), lender.pos, str(o))),
            Fix(f"Talk the {f.name(o)} into waiting another year", "Presence", Act("talk", "the lenders", lender.pos),
                [Need(f"The {f.name(o)} must trust you.", ("trust", o)), Need(f"In the {f.name(o)} tongue.", ("know", f"tongue:{o}"))]),
        ], twist={"days": twists._days(f, 12, t.pos, lender.pos), "until": "before the lenders take the fields"}),
            "debt", p, place=t.name, P=P, Q=f.name(o))
        far = next((x for x in others if 8 <= math.dist(x.pos, t.pos)), None)
        goods = getattr(c, "craft", "") or "salt"
        if far is not None:  # goods taken where they are wanted, before the price turns
            fq = f.people_of(far)
            take = [Fix(f"Buy the {goods} in the market of {t.name}", "", Act("pay", str(coins(c, 8)), t.pos, str(p))),
                    Fix(f"Get the traders of {t.name} to trust you with the {goods}", "Presence", Act("talk", "the traders", t.pos),
                        [Need(f"The {P} must trust you.", ("trust", p))])]
            carry = Need(f"The {goods} must be there with you.", ("charge",))
            add(Problem(("convoy", t.name), f"Take the {goods} of {t.name} to {far.name} while they are wanted",
                        f"{far.name} wants {goods}, and {t.name} has them to spare.", 0.8, [
                Fix(f"Sell the {goods} in {far.name} at the top of the market", "Presence", Act("talk", "the market", far.pos), [carry]),
                Fix(f"Hand the {goods} to the stores of {far.name}, at their price", "Calm", Act("bring", "the goods", far.pos), [carry]),
            ], twist={"charge": {"name": f"the {goods}", "kind": "cargo", "at": t.pos, "text": f"Load the {goods} of {t.name}",
                                 "why": "The traders want to be paid, or to trust whoever takes them.", "take": take},
                      "days": twists._days(f, 8, t.pos, far.pos), "until": "before the price turns", "pays": [fq, 30]}),
                "convoy", p, place=t.name, P=P, Q=str(far.name), thing=goods)
    form = economy.form(c) if c is not None else "coins"
    if lv >= 1 and n:  # the false coin
        ch = inquiry.suspect_choice(f, t, r, "the forger", t.pos, "struck the false coin")
        if ch is not None:
            add(Problem(("coin", t.name), f"Stop the false {form} of {t.name}", f"Someone in {t.name} strikes false {form}.", 0.8, [
                Fix("Bring the forger before the elders", "Presence", Act("talk", "the elders", t.pos),
                    [Need("First you must know who it is.", ("culprit",)), Need(f"The {P} must trust you.", ("trust", p))]),
                Fix("Break the forger's dies and mark the true coin", "Craft", Act("build", "the true dies", t.pos),
                    [Need("First you must know who it is.", ("culprit",)), Need("A mark that cannot be copied.", have(("hard", 6), ("pigmented", 4)))]),
            ], twist={"choice": ch, "prices": {"people": p, "f": 1.4, "why": "their coin is worth less every day"}}),
                "coin", p, place=t.name, P=P, thing=form)
    if t.kind == "town":  # the grain held back
        ch = inquiry.suspect_choice(f, t, r, "the hoarder", t.pos, "held the grain back")
        if ch is not None:
            add(Problem(("hoard", t.name), f"Bring down the price of bread in {t.name}", f"Someone holds the grain of {t.name} back.", 0.8, [
                Fix("Open the stores before the town", "Presence", Act("talk", "the town", t.pos), [Need("First you must know who holds them.", ("culprit",))]),
                Fix("Bring in grain enough to break the price", "Endurance", Act("bring", "grain", t.pos), [Need("Grain, or anything that feeds as well.", have(("nutritious", 6)))]),
            ], twist={"choice": ch, "prices": {"town": str(t.name), "food": 2.5, "why": "the stores are shut"}}),
                "hoard", p, place=t.name, P=P)
        wild = next((b for b in ("badlands", "hills", "desert", "steppe", "mountain", "savanna", "taiga", "forest")
                     if any(w.biome_at(*x) == b for x in f.near_tiles(t.pos, 10))), None)
        if wild is not None:  # a siege: walls, traps, stores and allies before the day they come
            o = (p + 1) % n if n > 1 else None
            plist = parts(f, t, str(t.name), t.pos,
                          [("the walls", "Walls that will not fall to rams.", have(("dense", 4), ("hard", 6)), "Vigor"),
                           ("the traps", "Stakes and pits that cut.", have(("sharp", 6)), "Craft")],
                          hands=False, sum_worth=12, labour=False, what_for=": stores to last a siege")
            if o is not None:
                O = f.name(o)
                plist.append({"key": "a", "text": f"Bring the {O} to stand with {t.name}", "about": f"The {O} could send fighters, if they trust you.",
                              "thing": f"the {O}", "fixes": [Fix(f"Ask the {O} to stand with {t.name}", "Presence", Act("talk", f"the {O}", f.town_pos(o) or t.pos),
                                                                  [Need(f"The {O} must trust you.", ("trust", o))])]})
            add(Problem(("siege", t.name), f"Hold {t.name} against the raiders", f"Raiders out of the {wild} will come against {t.name}.", 0.8, [
                q.Fix("Hold the walls when they come", "Courage", Act("finish", f"the walls of {t.name}", t.pos),
                      [Need(pt["about"], ("part", pt["key"])) for pt in plist]),
            ], twist=project(f"the defence of {t.name}", t.pos, plist, "", days=twists._days(f, 10, t.pos), until="before the raiders come")),
                "siege", p, place=t.name, P=P, thing=wild)


def dead(f) -> list:
    """The works of a world where nobody lives: the lander's drive (questgen.problems, with mysteries.problems)."""
    q = _q()
    Problem, have = q.Problem, q.have
    w = f.world
    gone = getattr(w, "gone", None)
    P = str(gone.name) if gone is not None else "ones before"
    if not f.ancient or gone is None:
        return []
    at = tuple(w.start)
    plist = parts(f, None, "the drive", at, [
        ("the coil", "A coil that carries a current.", have(("conductive", 6)), "Intellect"),
        ("the casing", "A casing that holds the heat.", have(("dense", 5), ("hard", 6)), "Craft"),
        ("the lens", "A lens that takes the light.", have(("glowing", 4),), "Perception")], hands=False, labour=True)
    pr = Problem(("drive", str(w.name)), "Mend the lander's drive", "The lander's drive burned out on the way down.", 0.9,
                 [finish("the drive", "Intellect", at, plist)], twist=project("the drive", at, plist, ""))
    return [(pr, "drive", {"P": P})]


def shape(f, pr) -> None:
    """The old troubles that are a work or a price get their parts (questgen.problems, for every problem)."""
    q = _q()
    have = q.have
    kind = pr.key[0]
    tw = getattr(pr, "twist", None) or {}
    if "project" in tw:
        return
    t = next((x for x in f.towns if str(x.name) == str(pr.place)), None)
    if kind == "ransom" and t is not None:
        p = f.people_of(t)
        c = f.peoples[p] if p < len(f.peoples) else None
        for i, fx in enumerate(pr.fixes):
            if fx.text == "Pay the ransom":
                n = coins(c, 26)
                pr.fixes[i] = q.Fix(f"Pay the ransom: {economy.money(c, n)}", "", q.Act("pay", str(n), fx.act.pos, str(p)))
    elif kind == "bridge":
        fx = next((x for x in pr.fixes if x.text.startswith("Rebuild it")), None)
        if fx is None or fx.act.pos is None:
            return
        b = fx.act.pos
        town_ = t or f.nearest(f.towns, b)
        name = "the bridge"
        plist = parts(f, town_, name, b, [("the beams", "Beams must be hard.", have(("hard", 5),), "Craft"),
                                           ("the lashings", "Lashings must hold.", have(("fibrous", 5),), "Agility")])
        pr.fixes[pr.fixes.index(fx)] = finish(name, "Craft", b, plist)
        pr.twist = {**tw, **project(name, b, plist, "a new bridge")}
    elif kind == "rebuild":
        fx = next((x for x in pr.fixes if x.text == "Raise new walls"), None)
        s = next((x for x in f.fallen if str(x.name) == str(pr.place)), None)
        if fx is None or s is None:
            return
        home = next(iter(f.towns_of(s.culture)), None)
        name = f"the new {s.name}"
        plist = parts(f, home, name, s.pos, [("the walls", "Walls need hard stone and a mortar that sticks.", have(("hard", 6), ("sticky", 5)), "Vigor"),
                                              ("the roof", "A roof must shed the rain.", have(("fibrous", 4), ("waterproof", 6)), "Craft")], sum_worth=10)
        pr.fixes[pr.fixes.index(fx)] = finish(name, "Craft", s.pos, plist)
        pr.twist = {**tw, **project(name, s.pos, plist, "")}


# --- playing it ------------------------------------------------------------------------------------------------------------

def of(play) -> dict:
    return (getattr(play.saga.problem, "twist", None) or {}).get("project") or {}


def part_of(play, node) -> dict | None:
    if node.key[0] != "part":
        return None
    return next((pt for pt in of(play).get("parts", []) if pt["key"] == node.key[1]), None)


def done_part(play, node, d: int) -> list[str]:
    """A part done: how well is kept, and said."""
    pt = part_of(play, node)
    if pt is None:
        return []
    play.state.twist.setdefault("parts", {})[pt["key"]] = d
    pj = of(play)
    left = sum(1 for x in pj["parts"] if x["key"] not in play.state.twist["parts"])
    out = [f"{marks.cap(pt['thing'])}: {QUALITY.get(min(4, d), 'done')}." + (" It will not hold for long." if d == 2 else "")]
    out.append(f"{marks.cap(pj['name'])}: {len(pj['parts']) - left} of {len(pj['parts'])} parts done." if left else
               f"Every part of {pj['name']} is ready: now it can be finished.")
    return out


def bonus(play, node) -> tuple[int, str]:
    """What the parts give the goal: +1 for each done well, -2 for each done in haste or missing."""
    if node.id != play.saga.goal or not of(play):
        return 0, ""
    got = play.state.twist.get("parts", {})
    b = 0
    for pt in of(play)["parts"]:
        d = got.get(pt["key"])
        b += 1 if d == 4 else -2 if d in (None, 2) else 0
    good = sum(1 for v in got.values() if v == 4)
    return b, (f"{good} part{'s' * (good != 1)} done well" if good and b >= 0 else "parts done in haste" if b < 0 else "")


def status(play, scene=None) -> list[str]:
    """The work as it stands: each part done (and how well) or still to do."""
    pj = of(play)
    if not pj or play.won():
        return []
    got = play.state.twist.get("parts", {})
    bits = [f"{pt['thing']} {'✓ ' + QUALITY[min(4, got[pt['key']])] if pt['key'] in got else '○'}" for pt in pj["parts"]]
    return [f"{marks.cap(pj['name'])}: {sum(1 for pt in pj['parts'] if pt['key'] in got)} of {len(pj['parts'])} parts ({'; '.join(bits)})."]


def after_win(play, scene) -> list[str]:
    """A work finished on parts done in haste will not last; goods sold where they were wanted pay well."""
    st = play.state
    tw = getattr(play.saga.problem, "twist", None) or {}
    out = []
    hasty = [pt["thing"] for pt in of(play).get("parts", []) if st.twist.get("parts", {}).get(pt["key"]) == 2]
    if hasty:
        pr = play.saga.problem
        out.append(f"But {' and '.join(hasty)} {'was' if len(hasty) == 1 else 'were'} done in haste: it will not last.")
        st.twist.setdefault("after", []).append({"news": f"{marks.cap(of(play)['name'])} was finished in haste, and is already giving way.",
                                                 "push": "|".join(map(str, (pr.key[0], marks.plain(str(pr.key[-1])))))})
    if tw.get("pays") and hasattr(scene, "nearest_people"):
        people, worth = tw["pays"]
        line = economy.earn(scene, people, worth, "The goods sell for")
        if line:
            out.append(line)
    return out


def built(play) -> dict | None:
    """What stays on the land once it is done (changes.record)."""
    pj = of(play)
    if not pj or not pj.get("built"):
        return None
    hasty = any(v == 2 for v in play.state.twist.get("parts", {}).values())
    return None if hasty else {"what": pj["built"], "pos": list(pj["at"])}


def payable(play, scene, way) -> tuple[bool, str]:
    """A way with a price: can you pay it, and what it is."""
    people, n = way.cost
    c = economy._culture(scene.world, people)
    if c is None:
        return False, f"{n} coins"
    return economy.can_pay(scene.world, scene.state, c, n), economy.money(c, n)


def pay(play, node, i: int, scene) -> list[str]:
    """Pay what a way costs, and the way is done (no roll)."""
    from . import deeds

    way = node.ways[i]
    people, n = way.cost
    c = economy._culture(scene.world, people)
    lines = economy.spend(scene.world, scene.state, c, n) if c is not None else []
    lines.insert(0, f"You count out {economy.money(c, n)}." if c is not None else "You pay.")
    deeds.did(scene.state, "helped", people)
    return lines + play.resolve(node.id, i, 3, scene)


# --- prices that move ------------------------------------------------------------------------------------------------------

def _cat(item: dict) -> str:
    if item["id"] == "food":
        return "food"
    if item["id"] == "material":
        props = item.get("props", {})
        return max(sorted(props), key=lambda k: props[k]) if props else "material"
    return "tool"


def _wobble(seed: int, town: str, cat: str, day: int) -> float:
    a = rng.stream(seed, "market", town, cat, str(day)).random()
    b = rng.stream(seed, "market", town, cat, str(day - 1)).random()
    return 1 + 0.3 * ((a + b) / 2 - 0.5)


def _season(scene, cat: str) -> tuple[float, str]:
    if cat != "food" or not hasattr(scene, "season"):
        return 1.0, ""
    s = scene.season()
    if s == "winter":
        return 1.3, "food is dear in winter"
    if s == "autumn":
        return 0.8, "the harvest is in"
    return 1.0, ""


def factor(scene, lm, c, item: dict) -> tuple[float, str]:
    """How the day moves a price in this market: the day's wobble, the season, the run's work and trouble."""
    st = scene.state
    day = st.turn // 24
    cat = _cat(item)
    f = _wobble(scene.world.seed, str(lm.name), cat, day)
    why = []
    s, sw = _season(scene, cat)
    f *= s
    if sw:
        why.append(sw)
    play = getattr(scene, "saga", None)
    if play is not None and not play.won():
        tw = getattr(play.saga.problem, "twist", None) or {}
        pj = tw.get("project") or {}
        if pj and math.dist(pj["at"], lm.pos) <= 4 and item["id"] == "material":
            for n in play.open_next():
                if n.material and any(item.get("props", {}).get(p_, 0) >= 3 for p_, _v in n.key[1:]):
                    f *= 1.5
                    why.append("they are building")
                    break
        pz = tw.get("prices") or {}
        if pz.get("town") == str(lm.name) and cat == "food":
            f *= pz.get("food", 1.0)
            why.append(pz.get("why", ""))
        if pz.get("people") is not None and c is not None and pz["people"] == c.index:
            f *= pz.get("f", 1.0)
            why.append(pz.get("why", ""))
    return f, ", ".join(x for x in why if x)


def trend(scene, lm, item: dict) -> str:
    """Up or down since yesterday."""
    day = scene.state.turn // 24
    cat = _cat(item)
    now, before = _wobble(scene.world.seed, str(lm.name), cat, day), _wobble(scene.world.seed, str(lm.name), cat, day - 1)
    return "dearer than yesterday" if now > before * 1.04 else "cheaper than yesterday" if now < before * 0.96 else ""
