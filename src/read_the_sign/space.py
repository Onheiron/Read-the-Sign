"""M33 the space between planets (Carlo, 2026-12-22: "events on the way, moons and derelicts to land on, other ships
and traders in orbit, the planets changing while you are away").

A crossing (`VoyageScene`) takes days of the scout epoch and fuel; on the way the ship may meet a flare, debris, a
breakdown, a call for help, a trader, pirates, the rival scout, or a derelict. Each is a roll of the ship's own systems
(`SYSTEMS`: engines, shields, sensors; better with the workshop's fittings), never of a body. A derelict, or a moon of
the planet you orbit, is an expedition (`ExpeditionScene`): one avatar goes across in the ship's vacuum gear, stop by
stop, against the hours of its air; what it finds are credits, cells, gear, fuel (moon ice) and relics (stories of the
system's peoples and of the ones before, sold to traders or kept in the ship's archive). A wound on an expedition can
kill the avatar, for good. The fuel (`Profile.fuel`) and the hull (`Profile.hull`) are filled and mended at the
galactic exchange or by a trader; with no fuel the ship drifts (three times as long), with a broken hull it limps.

While the ship is away a site goes on without it (`age`): every `AGE_DAYS` of the epoch a trouble left to grow grows
again (deeds.ESCALATE), and what a people thought of your ship fades a step toward nothing; the scan tells it.
"""

from __future__ import annotations

import math

from . import rng
from .game import Action, Scene
from .profile import save_profile

FUEL_FULL = 100
HULL_FULL = 10
AGE_DAYS = 60
DC = 16
# ship system -> (name, the workshop fitting that raises it)
SYSTEMS = {"engines": ("engines", "engines"), "shields": ("shields", "shields"), "sensors": ("sensors", "sensors")}
FITTINGS = [  # merged into ship.UNLOCKS
    ("engines", "Tuned engines", 10, "crossings take a quarter less time and fuel; the ship flies better"),
    ("shields", "Hull shields", 9, "flares and debris do half the harm; the ship stands up to them better"),
    ("sensors", "Long sensors", 7, "the ship sees what waits on the way sooner, and reads derelicts better"),
]
DEGREES = ("epic failure", "failure", "neutral", "success", "epic success")


# -- in the HUD: the ship's gauges on top, a card beside the text --------------------------------------------------
def _bar(v: float, top: float, n: int, st: str) -> list:
    k = round(n * max(0.0, min(v, top)) / max(1e-9, top))
    return [("█" * k, st), ("░" * (n - k), "d")]


def ship_top(profile, line: list) -> tuple[list, list]:
    low = [("◈ Fuel ", "t")] + _bar(profile.fuel, FUEL_FULL, 10, "g" if profile.fuel >= 30 else "Mk") + [(f" {profile.fuel}  ", "b")]
    low += [("▣ Hull ", "t")] + _bar(profile.hull, HULL_FULL, 10, "g" if profile.hull > 3 else "Mk") + [(f" {profile.hull}/{HULL_FULL}  ", "b")]
    low += [("¤ ", "a"), (f"{profile.credits} credits  ", "b"), ("✶ epoch day ", "d"), (str(int(profile.days) + 1), "b")]
    return line, low


def ship_card(profile, width: int, extra: list | None = None) -> list:
    from .hud_side import heading

    rows = [heading("The ship", width, "v")]
    rows.append([("Fuel  ", "d")] + _bar(profile.fuel, FUEL_FULL, max(6, width - 12), "g" if profile.fuel >= 30 else "Mk") + [(f" {profile.fuel}", "b")])
    rows.append([("Hull  ", "d")] + _bar(profile.hull, HULL_FULL, max(6, width - 12), "g" if profile.hull > 3 else "Mk") + [(f" {profile.hull}", "b")])
    fitted = [n for k, n, _c, _w in FITTINGS if k in profile.unlocks]
    rows.append([("Fitted ", "d"), (", ".join(fitted) or "nothing yet", "")])
    for k in SYSTEMS:
        lv = level(profile, k)
        rows.append([(f"{k.capitalize():<8}", "d"), ("●" * lv + "○" * (5 - lv), "t")])
    if profile.relics:
        rows.append([("Relics ", "d"), (str(len(profile.relics)), "a")])
    if profile.rival.get("met"):
        mood = profile.rival.get("mood", 0)
        rows.append([("Rival  ", "d"), (rival_name(profile), "U"), (f" ({'friendly' if mood >= 2 else 'hostile' if mood <= -2 else 'wary'})", "d")])
    return rows + [[]] + (extra or [])


# -- the ship's own rolls --------------------------------------------------------------------------------------------
def level(profile, system: str) -> int:
    return 3 + (2 if system in getattr(profile, "unlocks", []) else 0)


def odds(profile, system: str, bonus: int = 0) -> str:
    need = DC - 1 - 2 * level(profile, system) - bonus  # M35: getting through (degree 2+), as on the ground
    c = min(1.0, max(0.0, (21 - need) / 20))
    return "sure" if c >= 0.9 else "good odds" if c >= 0.6 else "even odds" if c >= 0.35 else "poor odds"


def roll(r, n: int, bonus: int = 0) -> tuple[int, int]:
    """d20 + 2*n + bonus against DC: (the die, the degree 0-4)."""
    d = r.randint(1, 20)
    m = d + 2 * n + bonus - DC
    return d, 0 if d == 1 or m <= -10 else 1 if m < 0 else 2 if m < 3 else 3 if m < 10 or d != 20 else 4


# -- a crossing -----------------------------------------------------------------------------------------------------
def crossing(profile, days: int) -> tuple[int, int, str]:
    """Days and fuel a crossing of `days` takes as the ship is now, and how it goes ("", "drift", "limp")."""
    if "engines" in profile.unlocks:
        days = max(2, round(days * 0.75))
    fuel = max(1, round(days * 1.2))
    if profile.fuel < fuel:
        return days * 3, 0, "drift"
    if profile.hull <= 2:
        return round(days * 1.6), fuel, "limp"
    return days, fuel, ""


def events_for(profile, days: int, r) -> list[str]:
    """What waits on a crossing of so many days: one in about every 12 days, at most three."""
    n = min(3, sum(1 for _ in range(max(1, days // 12)) if r.random() < 0.7))
    kinds = ["flare", "debris", "breakdown", "distress", "trader", "trader", "pirates", "rival", "derelict", "derelict"]
    out: list[str] = []
    for _ in range(n):
        k = r.choice(kinds)
        if k not in out:
            out.append(k)
    return out


class VoyageScene(Scene):
    """The ship on its way to a planet: the events of the crossing one after the other, then the orbit."""

    in_run = False

    def __init__(self, ship, body, days: int) -> None:
        super().__init__(None, ship.write)  # type: ignore[arg-type]
        self.ship, self.body = ship, body
        p = ship.profile
        self.days, fuel, self.how = crossing(p, days)
        self.r = rng.stream(p.system_seed, "voyage", str(round(p.days, 2)), str(body.index))
        p.fuel = max(0, p.fuel - fuel)
        self.events = events_for(p, self.days, self.r)
        self.at = 0  # the event we are at
        self.said: list[str] = []

    def header(self) -> str:
        return f"== VOYAGE ==\n[On the way to {self.body.name}]"

    def describe(self) -> str:
        p = self.ship.profile
        how = {"drift": " With empty tanks the ship drifts on what it has: three times as long.",
               "limp": " With its hull broken the ship limps."}.get(self.how, "")
        if self.at >= len(self.events):
            return f"The crossing takes {self.days} days.{how} Fuel {p.fuel}/{FUEL_FULL}, hull {p.hull}/{HULL_FULL}."
        return f"The crossing will take {self.days} days.{how} " + EVENT_TEXT[self.events[self.at]](self)

    def hud_top(self) -> tuple[list, list]:
        return ship_top(self.ship.profile, [("✶ ", "S"), (f"{self.days} days to {self.body.name}", "b"), ("  ·  ", "d"),
                                            (f"event {min(self.at + 1, len(self.events))} of {len(self.events)}" if self.events else "a quiet crossing", "d")])

    def hud_side(self, width: int) -> list:
        from .hud_side import heading

        left = self.events[self.at:]
        road = [heading("The crossing", width, "v"), [("To ", "d"), (str(self.body.name), "b"), (f"  {self.days} days", "")]]
        road += [[("● " if i == 0 else "○ ", "a" if i == 0 else "d"), (e, "" if i == 0 else "d")] for i, e in enumerate(left)] or [[("✓ nothing more on the way", "g")]]
        return ship_card(self.ship.profile, width, road)

    def actions(self) -> list[Action]:
        if self.at >= len(self.events):
            return [Action(f"Come into orbit above {self.body.name}", self._arrive)]
        return EVENT_ACTIONS[self.events[self.at]](self)

    def _arrive(self) -> Scene:
        from .ship import PlanetScene

        p = self.ship.profile
        p.days += self.days
        p.at = self.body.index
        save_profile(p, self.ship.profile_path)
        self.write(f"The ship crosses to {self.body.name}: {self.days} days go by in the system, and the planets move on.")
        return PlanetScene(self.ship, self.body)

    def next(self) -> Scene:
        self.at += 1
        save_profile(self.ship.profile, self.ship.profile_path)
        return self

    def check(self, system: str, label: str, then, bonus: int = 0) -> Action:
        """An option that rolls one of the ship's systems."""
        p = self.ship.profile

        def run() -> Scene:
            d, deg = roll(self.r, level(p, system), bonus)
            self.write(f"({SYSTEMS[system][0].capitalize()} roll {d}: {DEGREES[deg]})")
            out = then(deg)
            return out if out is not None else self.next()

        return Action(f"{label} [{SYSTEMS[system][0].capitalize()}, {odds(p, system, bonus)}]", run)

    def plain(self, label: str, then) -> Action:
        def run() -> Scene:
            out = then()
            return out if out is not None else self.next()

        return Action(label, run)

    # what happens -------------------------------------------------------------------------------------------------
    def hurt(self, n: int) -> None:
        p = self.ship.profile
        if "shields" in p.unlocks:
            n = (n + 1) // 2
        p.hull = max(0, p.hull - n)
        self.write(f"The hull takes it: {p.hull}/{HULL_FULL}." + (" It will not take much more." if p.hull <= 2 else ""))

    def lose_days(self, n: int) -> None:
        self.days += n
        self.write(f"It costs you {n} days.")

    def credits(self, n: int) -> None:
        self.ship.profile.credits += n
        self.write(f"+{n} credits.")


def _flare(v: VoyageScene) -> str:
    return "The star throws off a flare: a wall of fire and particles rolls out toward you, hours away."


def _flare_acts(v: VoyageScene) -> list[Action]:
    def shelter(deg: int):
        v.write(("The flare catches you broadside; the ship screams.", "You turn too late and the flare scours the hull.",
                 "You take the edge of it.", "You put the planet's shadow between you and it.",
                 "You ride the shadow so well the ship hardly feels it.")[deg])
        if deg <= 2:
            v.hurt((4, 2, 1)[deg])

    def run(deg: int):
        v.write("You burn hard to outrun it." if deg >= 2 else "The engines cannot outrun light.")
        if deg <= 1:
            v.hurt(3 - deg)
        v.ship.profile.fuel = max(0, v.ship.profile.fuel - 6)

    return [v.check("shields", "Turn the hull to it and shelter behind the shields", shelter),
            v.check("engines", "Burn hard to outrun it (6 fuel)", run),
            v.check("sensors", "Find the shadow of a moon and hide in it", shelter, -2)]


def _debris(v: VoyageScene) -> str:
    return "Ahead, a field of debris turns slowly: rock, ice and the twisted metal of something that broke up here long ago."


def _debris_acts(v: VoyageScene) -> list[Action]:
    def thread(deg: int):
        v.write(("Something big hits you.", "Gravel rattles on the hull like rain.", "You pass with a few scrapes.",
                 "You thread the field cleanly.", "You thread it, and pull a drifting cargo pod in as you go.")[deg])
        if deg <= 1:
            v.hurt(3 - 2 * deg)
        if deg == 4:
            v.credits(3)

    def round_(deg: int):
        v.lose_days(2 if deg >= 2 else 4)

    return [v.check("engines", "Thread the field", thread), v.check("sensors", "Read a way round it", round_)]


def _breakdown(v: VoyageScene) -> str:
    return "A drive coil overheats and the engines cut out. The ship coasts on, silent."


def _breakdown_acts(v: VoyageScene) -> list[Action]:
    def fix(deg: int):
        v.write(("You make it worse: the coil burns through.", "The fix holds, badly.", "You get the engines back.",
                 "You get them back, and better tuned.", "You rebuild the coil better than the yard made it.")[deg])
        v.lose_days((6, 3, 1, 0, 0)[deg])
        if deg == 0:
            v.hurt(2)
        if deg == 4:
            v.ship.profile.fuel = min(FUEL_FULL, v.ship.profile.fuel + 8)

    return [v.check("engines", "Work on the coil", fix), v.check("sensors", "Find the fault first, then fix it", fix, -1)]


def _distress(v: VoyageScene) -> str:
    return "A call for help on the old band: a small ship, its air running out, asks anyone who hears."


def _distress_acts(v: VoyageScene) -> list[Action]:
    def read(deg: int):
        trap = v.r.random() < 0.35
        if trap and deg >= 2:
            v.write("Your sensors read the ship: its air is fine and its guns are warm. A trap. You fly on.")
            return
        if trap:
            v.write("You come alongside and the 'wreck' opens fire before it runs.")
            v.hurt(2)
            return
        v.write("They are real, and nearly dead. You take them aboard and set them down at the next trader; they pay what they have.")
        v.credits(2 + deg)
        v.lose_days(1)

    return [v.check("sensors", "Read the ship before you go to it", read),
            v.plain("Fly on: you cannot help everyone", lambda: v.write("The call fades behind you."))]


def _trader(v: VoyageScene) -> str:
    return "A trader's barge, all tanks and holds, hails you: fuel, repairs, cells, and an eye for relics."


def _trader_acts(v: VoyageScene) -> list[Action]:
    return [Action("Trade with them", lambda: TraderScene(v, v.ship.profile, v)),
            v.plain("Wave and fly on", lambda: None)]


def _pirates(v: VoyageScene) -> str:
    return "Two lean ships come up out of the dark and match your speed. They want a toll, or your holds."


def _pirates_acts(v: VoyageScene) -> list[Action]:
    p = v.ship.profile
    toll = max(2, p.credits // 4)

    def run(deg: int):
        v.write(("They were waiting for that: they rake you as you turn.", "They chase you a long way, firing.",
                 "You get away, burning fuel.", "You lose them in the dark.", "You lose them, and they lose each other.")[deg])
        if deg <= 1:
            v.hurt(3 - deg)
        p.fuel = max(0, p.fuel - 8)

    def bluff(deg: int):
        if deg >= 3:
            v.write("Your sensors paint them so loud and so long they believe you have friends nearby. They peel away.")
            return
        v.write("They do not believe you." + (" They fire a warning that is not quite a warning." if deg <= 1 else ""))
        if deg <= 1:
            v.hurt(2)
        pay()

    def pay() -> None:
        n = min(p.credits, toll)
        p.credits -= n
        v.write(f"You pay {n} credits. They let you go.")

    out = [v.check("engines", "Run for it (8 fuel)", run), v.check("sensors", "Bluff: show them friends that are not there", bluff, -1)]
    if p.credits >= 1:
        out.append(v.plain(f"Pay the toll ({toll} credits)", pay))
    return out


def rival_name(profile) -> str:
    from .lang import Language

    lang = Language.generate(rng.derive_seed(profile.system_seed, "rival"))
    return "the " + lang.name(rng.stream(profile.system_seed, "rival", "ship"))


def _rival(v: VoyageScene) -> str:
    p = v.ship.profile
    r = p.rival
    name = rival_name(p)
    if not r.get("met"):
        return f"Another scout ship crosses your path: {name}, out of some other cradle, on its own errands. It hails you."
    mood = r.get("mood", 0)
    feel = "as an old friend" if mood >= 2 else "warily" if mood <= -2 else "as someone it has met before"
    return f"{name.capitalize()} again, the other scout ship. It hails you {feel}."


def _rival_acts(v: VoyageScene) -> list[Action]:
    p = v.ship.profile
    r = p.rival

    def met(d: int) -> None:
        r["met"] = r.get("met", 0) + 1
        r["mood"] = max(-3, min(3, r.get("mood", 0) + d))

    def share(deg: int):
        met(1 if deg >= 2 else 0)
        if deg >= 2:
            v.write("You swap charts and news. They tell you where they found a derelict worth boarding, and pay for your scan.")
            v.credits(1 + (r["mood"] >= 2))
        else:
            v.write("The talk goes nowhere; they are cagey, and so are you.")

    def race(deg: int):
        met(-1)
        if deg >= 3:
            v.write("You race them to the next drifting wreck they were heading for, and strip it first.")
            v.credits(3 + deg)
        else:
            v.write("They get there first and laugh about it on the open band.")

    out = [v.check("sensors", "Hail them back and share what you know", share),
           v.check("engines", "Race them to what they are after", race)]
    if r.get("mood", 0) >= 2:
        def ask() -> None:
            met(0)
            _gift(v)

        out.insert(0, v.plain("Ask them for a hand: fuel between friends", ask))
    out.append(v.plain("Ignore them", lambda: met(0)))
    return out


def _gift(v: VoyageScene) -> None:
    p = v.ship.profile
    p.fuel = min(FUEL_FULL, p.fuel + 20)
    v.write("They pass you twenty units of fuel down a hose and wish you luck.")


def _derelict(v: VoyageScene) -> str:
    return f"Your sensors find a derelict: {derelict_of(v.ship.profile, v.body, v.r)[0]}, tumbling slowly, dark."


def _derelict_acts(v: VoyageScene) -> list[Action]:
    what, people = derelict_of(v.ship.profile, v.body, v.r)
    out = []
    for a in [a for a in v.ship.profile.avatars if not a.lost][:4]:
        out.append(Action(f"Send {a.name} across to board it", _board(v, a, what, people)))
    out.append(v.plain("Leave it to the dark", lambda: v.write("You leave it tumbling.")))
    return out


def _board(v: VoyageScene, a, what: str, people: str):
    def run() -> Scene:
        seed = rng.derive_seed(v.ship.profile.system_seed, "derelict", str(round(v.ship.profile.days, 2)), str(v.at))
        return ExpeditionScene(v.ship, a, "derelict", what, people, seed, v)

    return run


EVENT_TEXT = {"flare": _flare, "debris": _debris, "breakdown": _breakdown, "distress": _distress, "trader": _trader,
              "pirates": _pirates, "rival": _rival, "derelict": _derelict}
EVENT_ACTIONS = {"flare": _flare_acts, "debris": _debris_acts, "breakdown": _breakdown_acts, "distress": _distress_acts,
                 "trader": _trader_acts, "pirates": _pirates_acts, "rival": _rival_acts, "derelict": _derelict_acts}


def derelict_of(profile, body, r) -> tuple[str, str]:
    """What the derelict was, from the system's own past: a ship of one of its peoples who reached the stars, a hulk of
    the ones before of a dead world, or a scout ship like yours."""
    from .system import planet_cultures, system

    sysm = system(profile.system_seed)
    far = [(b, c) for b in sysm.bodies for c in planet_cultures(b) if getattr(c, "peak", 0) >= 4 or getattr(c, "tech", 0) >= 4]
    gone = [b for b in sysm.bodies if getattr(b.genesis, "gone", None)]
    pick = r.random()
    if far and pick < 0.45:
        b, c = far[r.randrange(len(far))]
        return f"a ship of the {c.name} of {b.name}, its drive cold", str(c.name)
    if gone and pick < 0.8:
        b = gone[r.randrange(len(gone))]
        return f"a hulk of the ones who lived on {b.name} before it died", "the ones before"
    return "a scout ship like yours, from some other cradle, its lights out", "another cradle"


# -- traders ---------------------------------------------------------------------------------------------------------
class TraderScene(Scene):
    """A trader in orbit (or the exchange's yard): fuel, repairs, cells, and relics bought."""

    in_run = False

    def __init__(self, back, profile, voyage=None) -> None:
        super().__init__(None, back.write)  # type: ignore[arg-type]
        self.back, self.p, self.voyage = back, profile, voyage

    def header(self) -> str:
        return "== VOYAGE ==\n[A trader's barge]"

    def hud_top(self) -> tuple[list, list]:
        return ship_top(self.p, [("¤ ", "a"), ("Fuel, repairs, cells; relics bought", "d")])

    def hud_side(self, width: int) -> list:
        from .hud_side import heading

        hold = [heading("In the hold", width, "v")] + [[("✦ ", "a"), (r["name"], ""), (f"  {r['worth']} cr", "d")] for r in self.p.relics[:6]]
        return ship_card(self.p, width, hold if self.p.relics else [])

    def describe(self) -> str:
        p = self.p
        return (f"Fuel {p.fuel}/{FUEL_FULL} (1 credit for 10), hull {p.hull}/{HULL_FULL} (2 credits a point). "
                f"You have {p.credits} credits" + (f" and {len(p.relics)} relic{'s' * (len(p.relics) != 1)} in the hold." if p.relics else "."))

    def actions(self) -> list[Action]:
        p = self.p
        out = []
        if p.fuel < FUEL_FULL and p.credits >= 1:
            n = min(FUEL_FULL - p.fuel, 10 * p.credits)
            out.append(Action(f"Fill the tanks ({n} fuel for {math.ceil(n / 10)} credits)", self._fuel(n)))
        if p.hull < HULL_FULL and p.credits >= 2:
            n = min(HULL_FULL - p.hull, p.credits // 2)
            out.append(Action(f"Mend the hull ({n} point{'s' * (n != 1)} for {2 * n} credits)", self._hull(n)))
        if p.credits >= 2:
            out.append(Action("Buy a spare cell (2 credits: cheaper than the exchange)", self._cell))
        for i, relic in enumerate(p.relics[:4]):
            out.append(Action(f"Sell the relic: {relic['name']} ({relic['worth']} credits)", self._sell(i)))
        out.append(Action("Done trading", self._done))
        return out

    def _fuel(self, n: int):
        def run():
            self.p.credits -= math.ceil(n / 10)
            self.p.fuel += n
            self.write("The hose thumps as the tanks fill.")
            return self

        return run

    def _hull(self, n: int):
        def run():
            self.p.credits -= 2 * n
            self.p.hull += n
            self.write("Their welders crawl over your hull like beetles.")
            return self

        return run

    def _cell(self):
        self.p.credits -= 2
        self.p.gear["cell"] = self.p.gear.get("cell", 0) + 1
        self.write("A cell goes into the stores.")
        return self

    def _sell(self, i: int):
        def run():
            relic = self.p.relics.pop(i)
            self.p.credits += relic["worth"]
            self.write(f"They turn the {relic['name']} over and over, and pay.")
            return self

        return run

    def _done(self):
        if self.voyage is not None:
            return self.voyage.next()
        return self.back


# -- expeditions: derelicts and moons --------------------------------------------------------------------------------
STOPS = {  # kind -> (what it is, the stat, hours, what it can give)
    "hatch": ("a sealed hatch, its lock dead", "Craft", 2, "cache"),
    "dark": ("a corridor with no light at all", "Perception", 2, "cache"),
    "wreck": ("a hold where loose wreckage drifts and turns", "Agility", 3, "cache"),
    "machine": ("a machine still running on some old charge", "Intellect", 3, "cells"),
    "cold": ("a cold store, its frost a hand thick", "Calm", 2, "gear"),
    "log": ("the ship's log, still talking to itself", "Memory", 2, "relic"),
    "crater": ("the rim of a crater, sharp as broken glass", "Agility", 3, "cache"),
    "ice": ("ice in a crater the sun never reaches", "Endurance", 4, "fuel"),
    "landing": ("an old landing: legs, a ladder, a flag of no colour", "Memory", 2, "relic"),
    "vent": ("a vent where the rock breathes out gas", "Calm", 3, "cells"),
}
DERELICT = ("hatch", "dark", "wreck", "machine", "cold", "log")
MOON = ("crater", "ice", "landing", "vent", "crater", "ice")


def marks_plain(text) -> str:
    from . import marks

    return marks.plain(str(text))


def vacuum_hours(profile) -> int:
    """Hours a body can spend out there in the ship's own vacuum gear (it needs a rebreather and a pressure suit or shell)."""
    g = profile.gear
    if g.get("rebreather", 0) <= 0 or g.get("psuit", 0) + g.get("shell", 0) <= 0:
        return 0
    return 12


class ExpeditionScene(Scene):
    """One avatar across to a derelict or down on a moon, stop by stop, against the hours of its air."""

    in_run = False

    def __init__(self, ship, avatar, kind: str, what: str, people: str, seed: int, back) -> None:
        super().__init__(None, ship.write)  # type: ignore[arg-type]
        self.ship, self.avatar, self.kind, self.what, self.people, self.back = ship, avatar, kind, what, people, back
        self.r = rng.stream(seed, "expedition")
        kinds = DERELICT if kind == "derelict" else MOON
        self.stops = [self.r.choice(kinds) for _ in range(self.r.randint(3, 5))]
        if kind == "derelict" and "log" not in self.stops:
            self.stops[-1] = "log"
        self.at = 0
        self.hours = vacuum_hours(ship.profile)
        self.cells = 0  # cells spent from the stores for more air
        c = avatar.character()
        self.stats = c.stats
        self.hp = self.hp_max = c.hp_max
        self.over = False

    def header(self) -> str:
        where = "Aboard the derelict" if self.kind == "derelict" else f"On {self.what}"
        return f"== EXPEDITION ==\n[{where}: {self.avatar.name}]"

    def hud_top(self) -> tuple[list, list]:
        low = [("◌ Air ", "t")] + _bar(self.hours, max(12, self.hours), 10, "g" if self.hours > 4 else "Mk") + [(f" {self.hours}h  ", "b")]
        low += [("♥ Health ", "Mk")] + _bar(self.hp, self.hp_max, 8, "g" if self.hp * 2 > self.hp_max else "Mk") + [(f" {self.hp}/{self.hp_max}  ", "b")]
        low += [("◈ cells aboard ", "d"), (str(self.ship.profile.gear.get("cell", 0)), "b")]
        return [("⌂ ", "L"), (marks_plain(self.what), "b"), ("  ·  ", "d"), (f"stop {min(self.at + 1, len(self.stops))} of {len(self.stops)}", "d")], low

    def hud_side(self, width: int) -> list:
        from .hud_side import heading

        rows = [heading("The way in", width, "x")]
        for i, k in enumerate(self.stops):
            mark, st = ("✓ ", "g") if i < self.at else ("● ", "a") if i == self.at else ("○ ", "d")
            rows.append([(mark, st), (STOPS[k][0] if i <= self.at else "?", "" if i == self.at else "d")])
        rows += [[], heading(str(self.avatar.name), width, "x")]
        rows.append([("Goes in on ", "d"), (f"{self.hours}h of air", "b")])
        rows.append([("A wound to 0 health loses the body for good.", "Mk")])
        return rows

    def describe(self) -> str:
        if not self.hours and not self.over:
            return f"The ship has no gear for the vacuum: a rebreather and a pressure suit or shell. {self.avatar.name} cannot go across."
        if self.over:
            return "It is over."
        if self.at >= len(self.stops):
            return f"There is nothing more to see. {self.hours}h of air left; health {self.hp}/{self.hp_max}."
        stop = STOPS[self.stops[self.at]]
        return (f"{self.avatar.name} is out there, {self.what if self.at == 0 else 'further in'}: {stop[0]}. "
                f"{self.hours}h of air left; health {self.hp}/{self.hp_max}.")

    def actions(self) -> list[Action]:
        if self.over or not self.hours:
            return [Action("Back to the ship", self._back)]
        out = []
        if self.at < len(self.stops):
            kind = self.stops[self.at]
            what, stat, hours, _gives = STOPS[kind]
            if self.hours >= hours:
                n = self.stats.get(stat, 3)
                need = DC + 3 - 2 * n
                c = min(1.0, max(0.0, (21 - need) / 20))
                od = "sure" if c >= 0.9 else "good odds" if c >= 0.6 else "even odds" if c >= 0.35 else "poor odds"
                out.append(Action(f"Go on: {what} ({hours}h) [{stat}, {od}]", self._stop(kind)))
        if self.ship.profile.gear.get("cell", 0) > 0:
            out.append(Action("Change a cell in the suit (+8h of air, 1 cell from the stores)", self._cell))
        out.append(Action("Come back to the ship", self._back))
        return out

    def _cell(self):
        self.ship.profile.gear["cell"] -= 1
        self.hours += 8
        self.write("A fresh cell clicks into the suit's back.")
        return self

    def _stop(self, kind: str):
        def run():
            _what, stat, hours, gives = STOPS[kind]
            d, deg = roll(self.r, self.stats.get(stat, 3))
            self.write(f"({stat} roll {d}: {DEGREES[deg]})")
            self.hours -= hours
            self.at += 1
            if deg <= 1:
                harm = (self.hp_max // 2 + self.r.randint(0, 3)) if deg == 0 else self.r.randint(1, 3)
                self.hp -= harm
                self.write(("Something gives way and the suit is struck hard." if deg == 0 else "A bad moment: a cut, a knock, a gasp of thin air.")
                           + f" (-{harm} health)")
                if self.hp <= 0:
                    self.over = True
                    self.ship.profile.lose(self.avatar)
                    self.write(f"{self.avatar.name} does not answer any more. The suit's light goes on blinking out there. The body is lost for good.")
                    save_profile(self.ship.profile, self.ship.profile_path)
                    return self
            if deg >= 2:
                self._find(gives, deg)
            return self

        return run

    def _find(self, gives: str, deg: int) -> None:
        p = self.ship.profile
        if gives == "fuel":
            n = 10 * (deg - 1)
            p.fuel = min(FUEL_FULL, p.fuel + n)
            self.write(f"The ice cracks off in blocks; the ship melts it into fuel. +{n} fuel.")
        elif gives == "cells":
            p.gear["cell"] = p.gear.get("cell", 0) + 1 + (deg == 4)
            self.write("Its old charge still holds: you take what cells it has.")
        elif gives == "gear":
            from .needs import GEAR

            gid = self.r.choice(sorted(GEAR))
            p.gear[gid] = p.gear.get(gid, 0) + 1
            self.write(f"Under the frost, packed and sealed: a {GEAR[gid][0]}, good as new.")
        elif gives == "relic":
            relic = make_relic(self.r, self.kind, self.what, self.people, deg)
            p.relics.append(relic)
            self.write(f"{relic['story']} You take the {relic['name']}.")
        else:
            n = 1 + deg
            p.credits += n
            self.write(f"Behind it, a cache of things worth selling. +{n} credits.")

    def _back(self):
        save_profile(self.ship.profile, self.ship.profile_path)
        if not self.over and self.hours:
            self.write(f"{self.avatar.name} comes back aboard" + (" hurt; the cradle mends the body." if self.hp < self.hp_max else "."))
        if isinstance(self.back, VoyageScene):
            return self.back.next()
        return self.back


RELICS = {
    "derelict": [("log-crystal", "The log speaks in a voice that has been dead a long time: {people}, a crew of eleven, and what went wrong."),
                 ("crew badge", "A badge of the {people}, on a strap, in a cabin nobody came back to."),
                 ("star chart", "A chart of this system as {people} saw it, with routes marked that nobody flies now.")],
    "moon": [("flag of no colour", "Someone stood here once and left this: {people}, by the shape of the boots."),
             ("core sample", "A rod of the moon's rock, pulled up long ago and left in its rack."),
             ("beacon", "A beacon of {people}, still trying to call someone home.")],
}


def make_relic(r, kind: str, what: str, people: str, deg: int) -> dict:
    name, story = r.choice(RELICS["derelict" if kind == "derelict" else "moon"])
    return {"name": name, "story": story.format(people=people or "someone"), "from": what, "worth": 2 + deg}


def moons_of(body) -> list:
    """The moons of a planet you can go down on: every moon (they are airless and light)."""
    return list(getattr(body.planet, "moons", []) or [])


def moon_trip(ship, body, moon, avatar, back) -> Scene:
    n = ship.profile.moons.get(f"{body.ref}:{moon.name!s}", 0)
    ship.profile.moons[f"{body.ref}:{moon.name!s}"] = n + 1
    from .system import planet_cultures

    cultures = [c for c in planet_cultures(body) if getattr(c, "tech", 0) >= 4 or getattr(c, "peak", 0) >= 4]
    people = f"the {cultures[0].name}" if cultures else ("the ones before" if getattr(body.genesis, "gone", None) else "")
    seed = rng.derive_seed(ship.profile.system_seed, "moon", str(body.index), str(moon.name), str(n))
    return ExpeditionScene(ship, avatar, "moon", f"the moon {moon.name}", people, seed, back)


# -- sites going on without you -----------------------------------------------------------------------------------
def age(profile, record) -> list[str]:
    """M33: a site the ship has left goes on. Every AGE_DAYS of the epoch, a trouble left to grow grows again, and what a
    people thought of your ship fades a step. Returns the news, also kept in the record."""
    from .deeds import ESCALATE

    if record.left < 0:
        return []
    since = max(record.left, record.aged)
    steps = int((profile.days - since) // AGE_DAYS)
    news: list[str] = []
    for _ in range(min(3, steps)):
        grown = False
        for i, push in enumerate(list(record.push)):
            kind, _, town = push.partition("|")
            if kind in ESCALATE and town and f"{ESCALATE[kind][0]}|{town}" not in record.push:
                nxt, text = ESCALATE[kind]
                record.push[i] = f"{nxt}|{town}"
                news.append("While your ship was away: " + text.format(town=town)[0].lower() + text.format(town=town)[1:])
                grown = True
                break
        for k, v in list(record.standing.items()):
            if v:
                record.standing[k] = v - (1 if v > 0 else -1)
        if not grown and record.standing:
            news.append("Time has passed down there: they remember your ship less, for good and ill.")
    if steps:
        record.aged = profile.days
        record.news += [n for n in news if n not in record.news]
    return news
