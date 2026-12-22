"""M31 what a body needs to live (Carlo, 2026-12-22): every avatar was grown for the world of its people, and keeps
what that world made it: the gas it breathes and how much of it, the weight of air and of its own body, the warmth it
can bear, the chemistry its food must have, the colours its eyes see, a sky that shields it. Worn on another world, it
lives there only as long as its gear holds out; with no gear for a need it is hurt hour by hour, and some needs kill in
hours. Gear runs down (`charge`, in hours) and the lander charges it again; a spare cell charges one piece anywhere.

Gear is bought with the ship's credits at the galactic exchange (`ship.ShopScene`, `Profile.gear`), goes down with the body
that needs it (`equip`) and comes back with it if it lives (`stow`).
"""

from __future__ import annotations

from . import marks

# gear id -> (name, the needs it covers, hours of charge, price in credits, what it does)
GEAR = {
    "rebreather": ("rebreather", ("air",), 36, 8, "a mask and tanks that make air your body can breathe"),
    "psuit": ("pressure suit", ("thin", "caustic"), 48, 14, "a sealed, pressed suit for air too thin to hold your blood in"),
    "shell": ("pressure shell", ("crush", "caustic"), 36, 22, "a rigid hull you wear against air heavy enough to crush you"),
    "sealed": ("sealed suit", ("caustic",), 60, 8, "a skin of film over yours, against air that burns"),
    "thermal": ("thermal suit", ("cold",), 72, 6, "a heated suit for a cold your body was not made for"),
    "cooling": ("cooling suit", ("heat",), 48, 8, "a suit of cold veins for a heat your body was not made for"),
    "exo": ("exo-frame", ("heavy",), 72, 12, "struts along your limbs that carry the weight of a heavy world"),
    "radcloak": ("radiation cloak", ("radiation",), 120, 6, "a lead-threaded cloak for a world whose sky does not shield it"),
    "visor": ("spectral visor", ("eyes",), 120, 5, "lenses that show you the colours of another star"),
    "digester": ("digester", ("food",), 120, 10, "a gut-pump that makes the food of another chemistry something you can live on"),
}
CELL_PRICE = 3
LOCKER = 4  # meals the lander keeps (twice as many with the ship's ration locker)
# need -> (what it is, hours for each health lost without gear (0: it only weakens you), how it kills)
NEEDS = {
    "air": ("there is no air here your body can breathe", 0.25, "Suffocated"),
    "thin": ("the air is too thin to hold your blood in", 0.5, "Died in the thin air"),
    "crush": ("the air is heavy enough to crush you", 0.34, "Crushed by the air"),
    "caustic": ("the air burns your skin and eyes", 4, "Burned away by the air"),
    "cold": ("it is colder than your body can bear", 3, "Froze to death"),
    "heat": ("it is hotter than your body can bear", 3, "Died of the heat"),
    "heavy": ("you weigh far more than your body was made to carry", 0, ""),
    "radiation": ("the sky lets the star's fire through", 12, "Died of the radiation"),
    "eyes": ("what wants to be seen here wears colours your eyes do not see", 0, ""),
    "food": ("the life here is of another chemistry: its food will not feed you", 0, ""),
}
HEAVY = {"Vigor": -2, "Agility": -2, "Endurance": -1}
# M32 (Carlo, 2026-12-22): no body adapts to a world by living on it. The cradle grows it anew at every landing, and can
# grow it a little otherwise: rebirth modifiers, set when you choose who goes down, kept as presets for every body, for
# one avatar or for one planet. id -> (name, what it changes, what it costs the body)
MODS = {
    "lungs": ("deep lungs", "breathes air half as rich, and bears air half as thin", {"Vigor": -1}),
    "bones": ("dense bones", "carries half a world's weight more", {"Agility": -1}),
    "hide": ("thick hide", "bears 15° more cold, and 15° less heat", {"Stealth": -1}),
    "veins": ("cool veins", "bears 15° more heat, and 15° less cold", {"Endurance": -1}),
    "skin": ("hard skin", "bears air three times as caustic", {"Smell": -1}),
    "gut": ("broad gut", "gets more than half a meal from the food of another chemistry", {"Smell": -1, "Calm": -1}),
    "eyes": ("wide eyes", "sees the colours of other stars, heat and the light beyond violet", {"Calm": -1}),
    "marrow": ("shielded marrow", "bears a sky that lets the star's fire through", {"Endurance": -1}),
}
MAX_MODS = 2
TEARS = ("psuit", "shell", "sealed", "thermal", "cooling")  # suits a heavy wound can tear: they leak, and run down fast
STANDARD = {"breathes": "O2", "o2": 0.21, "pressure": 1.0, "temp": 15.0, "gravity": 1.0, "liquid": "water",
            "eyes": ["visible"], "shield": True, "world": "a garden world"}


# -- a body's home --
def home_of(body, heat: float = 0.5) -> dict:
    """What a body grown for this planet (system.Body) needs: the world it was made for."""
    from . import biology

    g = getattr(body.planet, "genesis", None) if body is not None else None
    if g is None:
        return dict(STANDARD)
    o2 = g.share("O2")
    gas = "O2" if o2 >= 0.05 else (g.gases[0][0] if g.gases else "N2")
    return {"breathes": gas, "o2": round(o2 if gas == "O2" else g.share(gas), 3), "pressure": round(max(0.05, g.pressure), 3),
            "temp": round(g.temp - 273 + (heat - 0.5) * 30, 1), "gravity": round(body.planet.gravity, 2), "liquid": g.liquid or "water",
            "eyes": list(biology.of_genesis(g, str(body.planet.sky)).eyes()), "shield": bool(g.shield), "world": str(body.name),
            "gases": {k: round(v * g.pressure, 4) for k, v in g.gases}}


def home_for(avatar) -> dict:
    """An avatar's home, from the planet it was grown on (Avatar.home: "system:planet:heat"), or the ship's standard body."""
    from . import system

    ref = getattr(avatar, "home", "") or ""
    if not ref:
        return dict(STANDARD)
    parts = ref.split(":")
    try:
        body = system.system(int(parts[0])).bodies[int(parts[1])]
    except (ValueError, IndexError):
        return dict(STANDARD)
    return home_of(body, float(parts[2]) if len(parts) > 2 else 0.5)


def reborn(home: dict, mods: list[str]) -> dict:
    """The home of a body grown with these modifiers (MODS): what it needs changes, not what it was grown for."""
    h = dict(home, eyes=list(home.get("eyes", ["visible"])), mods=list(mods))
    for m in mods:
        if m == "lungs":
            h["o2"] = h.get("o2", 0.21) * 0.5
            h["pressure"] = h.get("pressure", 1.0) * 0.5
        elif m == "bones":
            h["gravity"] = h.get("gravity", 1.0) + 0.5
        elif m == "hide":
            h["temp"] = h.get("temp", 15.0) - 15
        elif m == "veins":
            h["temp"] = h.get("temp", 15.0) + 15
        elif m == "eyes":
            h["eyes"] = sorted(set(h["eyes"]) | {"visible", "infrared", "ultraviolet"})
        elif m == "marrow":
            h["shield"] = False
    return h


def mod_costs(state) -> dict[str, int]:
    """What the rebirth modifiers of this body take from its stats."""
    out: dict[str, int] = {}
    for m in getattr(state, "home", {}).get("mods", []):
        for s, v in MODS[m][2].items():
            out[s] = out.get(s, 0) + v
    return out


def answers(home: dict, env: dict | None, mod: str) -> list[str]:
    """The needs a modifier would take away from this body on this world."""
    if mod in home.get("mods", []):
        return []
    return [n for n in check(home, env) if n not in check(reborn(home, [*home.get("mods", []), mod]), env)]


def preset(profile, avatar_id: str, planet: str) -> list[str]:
    """The modifiers to grow a body with: the planet's preset, else the avatar's, else the one for every body."""
    p = getattr(profile, "presets", {}) or {}
    for k in (f"planet:{planet}", f"avatar:{avatar_id}", "all"):
        if k in p:
            return [m for m in p[k] if m in MODS][:MAX_MODS]
    return []


# -- what a world asks of it --
def env_of(world) -> dict | None:
    """The world below as a body feels it: its air, its weight, its warmth (the site's), its chemistry, its sky."""
    from . import biology

    p = getattr(world, "planet", None)
    g = getattr(p, "genesis", None) if p is not None else None
    if g is None:
        return None
    site = getattr(world, "site", None)
    heat = site.heat if site is not None else 0.5
    li = biology.of(world)
    return {"pressure": g.pressure, "gases": dict(g.gases), "temp": g.temp - 273 + (heat - 0.5) * 30, "gravity": p.gravity,
            "liquid": g.liquid or "", "life": g.life, "shield": bool(g.shield), "band": li.band if li else "visible"}


def check(home: dict, env: dict | None) -> list[str]:
    """The needs this body has on this world, worst first."""
    if env is None:
        return []
    out = []
    pr, gases = env["pressure"], env["gases"]
    gas = home.get("breathes", "O2")
    want = home.get("o2", 0.21) * home.get("pressure", 1.0)  # what it breathes, as weight in the air
    have = gases.get(gas, 0.0) * pr
    if have < want * 0.4 or gas == "O2" and gases.get("CO2", 0) * pr > 0.05:
        out.append("air")
    hp = home.get("pressure", 1.0)
    if pr < hp * 0.3 and pr < 0.6 or pr < 0.06 <= hp * 0.5:
        out.append("thin")
    elif pr > max(4.0, hp * 4):
        out.append("crush")
    used = home.get("gases", {})  # what its own air had: a body is made to bear that
    burns = [g for g in ("SO2", "NH3", "CH4", "C2H6") if g != gas]
    hard = 3 if "skin" in home.get("mods", []) else 1
    if any(gases.get(g, 0) * pr > max(0.02, 3 * used.get(g, 0.0)) * hard for g in burns) and "thin" not in out and "crush" not in out:
        out.append("caustic")
    t, ht = env["temp"], home.get("temp", 15.0)
    if t < ht - 25:
        out.append("cold")
    elif t > ht + 22:
        out.append("heat")
    if env["gravity"] > home.get("gravity", 1.0) + 0.4:
        out.append("heavy")
    if not env["shield"] and pr < 0.5 and home.get("shield", True):
        out.append("radiation")
    if env["band"] not in ("visible", "glow") and env["band"] not in home.get("eyes", ["visible"]):
        out.append("eyes")
    if env["life"] >= 2 and env["liquid"] and env["liquid"] != home.get("liquid", "water"):
        out.append("food")
    return out


def gear_for(need: str) -> list[str]:
    return [gid for gid, g in GEAR.items() if need in g[1]]


def deadly(needs: list[str]) -> int:
    """Hours a body would last with nothing for its needs (its health 15), or 0 if none kills."""
    rates = [NEEDS[n][1] for n in needs if NEEDS[n][1]]
    if not rates:
        return 0
    per_hour = sum(1 / r for r in rates)
    return max(1, round(15 / per_hour))


def plan(home: dict, env: dict | None, owned: dict[str, int]) -> list[tuple[str, str, bool]]:
    """For the avatar screen: (need, the gear that answers it, whether the ship has it)."""
    out = []
    for n in check(home, env):
        options = gear_for(n)
        have = next((g for g in options if owned.get(g, 0) > 0), "")
        out.append((n, have or options[0], bool(have)))
    return out


# -- a landing --
def equip(state, home: dict, world, profile, mods=()) -> list[str]:
    """Before the landing: the body's needs on this world (grown with its rebirth modifiers), and the gear the ship has
    for them goes down with it; the lander keeps a locker of rations (M32)."""
    mods = [m for m in mods if m in MODS][:MAX_MODS]
    home = reborn(home, mods) if mods else dict(home)
    state.home = home
    state.needs = check(home, env_of(world))
    state.lander = list(world.start)
    state.locker = LOCKER + (LOCKER if "rations" in getattr(state, "unlocks", []) else 0)
    lines = []
    if mods:
        cost = mod_costs(state)
        lines.append("The cradle grows the body with " + _and([MODS[m][0] for m in mods]) + " ("
                     + ", ".join(f"{v} {s}" for s, v in sorted(cost.items())) + ").")
    taken: set[str] = set()
    for n in state.needs:
        if any(g in taken for g in gear_for(n)):
            continue
        gid = next((g for g in gear_for(n) if profile is not None and profile.gear.get(g, 0) > 0), "")
        if gid:
            profile.gear[gid] -= 1
            taken.add(gid)
            state.inventory.append(make(gid))
    for _ in range(min(3, profile.gear.get("cell", 0) if profile is not None else 0)):
        profile.gear["cell"] -= 1
        state.inventory.append({"id": "cell", "rarity": "uncommon", "uses": 1})
    if state.needs:
        lines.append("Your body was grown for " + home.get("world", "another world") + ". Down there, " +
                     "; ".join(NEEDS[n][0] for n in state.needs) + ".")
        missing = [n for n in state.needs if not covered(state, n)]
        if taken:
            lines.append("The ship sends down your " + _and([GEAR[g][0] for g in sorted(taken)]) + ", charged: the lander will charge them again.")
        hours = deadly(missing)
        if hours:
            lines.append(marks.block("alert", f"Nothing you carry answers {len(missing)} of those: down there you will last about {hours}h."))
    return lines


def stow(state, profile) -> None:
    """Back aboard: the gear that came back goes into the ship's stores."""
    if profile is None:
        return
    for it in state.inventory:
        if it.get("gear"):
            profile.gear[it["id"]] = profile.gear.get(it["id"], 0) + 1
        elif it["id"] == "cell":
            profile.gear["cell"] = profile.gear.get("cell", 0) + 1


def make(gid: str) -> dict:
    return {"id": gid, "rarity": "uncommon", "uses": 0, "gear": True, "charge": GEAR[gid][2]}


def covered(state, need: str) -> bool:
    return any(it.get("gear") and need in GEAR[it["id"]][1] and it.get("charge", 0) > 0 for it in state.inventory)


# -- hour by hour --
def tick(state, hours: float) -> list[str]:
    """Hours pass: gear runs down (or charges at the lander), and a need with nothing to answer it hurts."""
    if not getattr(state, "needs", None) or hours <= 0 or state.over:
        return []
    out: list[str] = []
    at_lander = state.lander and list(state.pos) == list(state.lander)
    used: set[int] = set()
    for n in state.needs:
        gear = [it for it in state.inventory if it.get("gear") and n in GEAR[it["id"]][1]]
        if at_lander:
            for it in gear:
                it["charge"] = GEAR[it["id"]][2]
            if NEEDS[n][1]:
                continue  # the lander's air and hull keep you
        live = next((it for it in gear if it.get("charge", 0) > 0), None)
        if live is not None:
            if id(live) not in used:
                used.add(id(live))
                before = live["charge"]
                live["charge"] = max(0.0, round(before - hours * (3 if live.get("torn") else 1), 2))  # a torn suit leaks
                full = GEAR[live["id"]][2]
                if before > full * 0.25 >= live["charge"] > 0:
                    out.append(f"Your {GEAR[live['id']][0]} is running down: about {round(live['charge'])}h left.")
                elif live["charge"] <= 0 and before > 0:
                    cell = next((it for it in state.inventory if it["id"] == "cell"), None)
                    if cell is not None:
                        state.inventory.remove(cell)
                        live["charge"] = full
                        out.append(f"Your {GEAR[live['id']][0]} runs dry; you change its cell.")
                    else:
                        out.append(f"Your {GEAR[live['id']][0]} is dead: {NEEDS[n][0]}.")
            continue
        every = NEEDS[n][1]
        if not every:
            continue
        clock = state.exposure.get(n, 0.0) + hours
        lost = int(clock // every)
        state.exposure[n] = clock - lost * every
        if lost:
            state.hp -= lost
            if not state.told_exposure.count(n):
                state.told_exposure.append(n)
                out.append(f"{marks.cap(NEEDS[n][0])}, and nothing you carry answers it.")
            if state.hp <= 0:
                state.hp, state.over = 0, True
                state.journal.append(f"{NEEDS[n][2]} on a world the body was not made for.")
                out.append(f"{marks.cap(NEEDS[n][0])}. Your body gives out.")
                break
    return out


def tear(state, r) -> str:
    """A heavy wound may tear the suit you wear: it leaks, and runs down three times as fast until it is mended."""
    worn = [it for it in state.inventory if it.get("gear") and it["id"] in TEARS and not it.get("torn")
            and set(GEAR[it["id"]][1]) & set(getattr(state, "needs", []) or [])]
    if not worn or r.random() >= 0.5:
        return ""
    it = r.choice(worn)
    it["torn"] = True
    return f"Your {GEAR[it['id']][0]} is torn: it leaks, and will run down three times as fast until it is mended."


def mend(it: dict) -> None:
    it.pop("torn", None)


def torn(state) -> list[dict]:
    return [it for it in state.inventory if it.get("gear") and it.get("torn")]


def flat(state) -> list[dict]:
    """Gear that is not full: what a town of lightning can charge for you."""
    return [it for it in state.inventory if it.get("gear") and it.get("charge", 0) < GEAR[it["id"]][2] - 0.5]


def charge_all(state) -> None:
    for it in state.inventory:
        if it.get("gear"):
            it["charge"] = GEAR[it["id"]][2]


def lasts(state) -> float:
    """M32: hours until a piece of gear that keeps you alive dies with no cell left to change (each cell goes to the piece
    that runs dry first), or a large number if nothing would."""
    import heapq

    gear = [it for it in state.inventory if it.get("gear") and any(NEEDS[n][1] for n in set(GEAR[it["id"]][1]) & set(state.needs))]
    if not gear:
        return 9999.0
    cells = sum(1 for it in state.inventory if it["id"] == "cell")
    heap = [(it.get("charge", 0) / (3 if it.get("torn") else 1), GEAR[it["id"]][2] / (3 if it.get("torn") else 1)) for it in gear]
    heapq.heapify(heap)
    while True:
        t, full = heapq.heappop(heap)
        if not cells:
            return t
        cells -= 1
        heapq.heappush(heap, (t + full, full))


def wants_lander(state) -> bool:
    """Your gear (with the cells you carry) will not last much longer than the way back to the lander (as the crow
    flies, at a slow pace)."""
    import math

    if not getattr(state, "needs", None) or not state.lander or list(state.pos) == list(state.lander):
        return False
    way = math.dist(state.pos, state.lander) * 3.5 + 16 + (12 if getattr(state, "energy", 10) <= 4 else 0)  # and a sleep on the way
    return lasts(state) <= way


def weakened(state) -> dict[str, int]:
    """What a need with nothing for it takes from your stats: the weight of a heavy world."""
    if "heavy" in (getattr(state, "needs", None) or []) and not covered(state, "heavy"):
        return dict(HEAVY)
    return {}


def digest(state, local: bool = True) -> float:
    """How much of a meal of this world your body can use: all of it, or a little with no digester."""
    if not local or "food" not in (getattr(state, "needs", None) or []) or covered(state, "food"):
        return 1.0
    return 0.6 if "gut" in state.home.get("mods", []) else 0.25


def least(state) -> tuple[str, float] | None:
    """The gear that will run out first, for the HUD: (name, hours), or ("", 0) for a need with nothing, or None."""
    if not getattr(state, "needs", None):
        return None
    worst = None
    for n in state.needs:
        if not NEEDS[n][1]:
            continue
        gear = [it for it in state.inventory if it.get("gear") and n in GEAR[it["id"]][1]]
        if not gear:
            return (NEEDS[n][0], 0.0)
        it = max(gear, key=lambda i: i.get("charge", 0))
        if worst is None or it["charge"] < worst[1]:
            worst = (GEAR[it["id"]][0], it["charge"])
    return worst


def rows(state) -> list[str]:
    """The body's needs here, in words (avatar sheet, journal)."""
    out = []
    for n in getattr(state, "needs", None) or []:
        gear = [it for it in state.inventory if it.get("gear") and n in GEAR[it["id"]][1]]
        it = max(gear, key=lambda i: i.get("charge", 0)) if gear else None
        answer = f"{GEAR[it['id']][0]}, {round(it['charge'])}h left" + (", torn" if it.get("torn") else "") if it else "nothing answers it"
        out.append(f"{marks.cap(NEEDS[n][0])}: {answer}.")
    mods = getattr(state, "home", {}).get("mods", [])
    if mods:
        out.append("Grown with " + _and([MODS[m][0] for m in mods]) + ".")
    return out


def _and(xs: list[str]) -> str:
    return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " and " + xs[-1]

