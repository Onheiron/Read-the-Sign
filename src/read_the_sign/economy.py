"""M22 money and markets (Carlo, 2026-12-19: "various currencies to earn during the runs, used with real economies").

Every people has its own money, named in its tongue and shaped by its age: shells and beads in the age of stone,
coins of metal, paper notes in the age of steam, credits on a wire in the age of lightning, chits of light after that;
the growth path pays in seeds and grown pearls. A purse (`state.money`, people index → units) holds what you have of each.

What a thing is worth (`worth`) comes from what it is (a tool's rarity, a material's qualities, food), and its price in a
town (`price`) from that town: what their land grows and their craft makes is cheap there, what their trouble wants is
dear (food in a famine, healing in a fever, warmth in a cold), the Ancients' scrap is dear where engines run, each
thing you sell there sells for less the next time (`state.sold`), and how they take you moves every price (standing).
Their money is worth more or less than another people's (`rate`): a town of steam or more has a money-changer;
elsewhere they take foreign money at a poor rate. You earn by selling, by working for hire, by the quest (those you
help pay you), from purses found on the way; you spend on their goods, food, a mount or a vehicle, and fares.
What you bring back to the ship is counted after the run (`ship.recap`).
"""

from __future__ import annotations

import math

from . import items, marks, rng, tech
from .game import Action, Scene

FORMS = {  # (one, many) by path and level
    "fire": (("shell", "shells"), ("coin", "coins"), ("note", "notes"), ("credit", "credits"), ("chit", "chits"), ("light-token", "light-tokens")),
    "growth": (("bead", "beads"), ("seed", "seeds"), ("pearl", "pearls"), ("glow-pearl", "glow-pearls"), ("spore-mark", "spore-marks"),
               ("thought-seed", "thought-seeds")),
}
TOOL_WORTH = (3, 5, 8, 12, 18, 27)  # by rarity
CHANGER = 2  # a money-changer in towns of steam (or grown engines) and beyond
FEE = 0.85  # what a changer gives of the worth
FOREIGN = 0.7  # what a stall gives for money that is not theirs
NEEDS = {  # a town's trouble makes some qualities dear (questgen problem kinds)
    "famine": ("nutritious",), "drought": ("nutritious",), "swarm": ("nutritious",), "migration": ("nutritious",),
    "fever": ("healing", "numbing"), "well": ("healing",), "smog": ("healing",), "serum": ("healing",), "herd": ("healing",),
    "cold": ("warm", "insulating", "flammable"), "blackout": ("glowing", "flammable"), "dark": ("glowing",),
    "bell": ("resonant", "hard"), "rebuild": ("hard", "fibrous"), "bridge": ("hard", "fibrous"), "wildfire": ("absorbent",),
    "flood": ("buoyant", "waterproof"), "beacon": ("glowing", "flammable"), "machine": ("conductive",), "reactor": ("conductive", "insulating"),
}
FARES = {"caravan": 3, "coach": 4, "train": 4, "cab": 3, "airship": 9, "hauler": 4, "flier": 9, "ferry": 4}


# --- money ---------------------------------------------------------------------------------------------------------

def _culture(world, people):
    if people is None or not world.cultures:
        return None
    people = int(people)
    return world.cultures[people] if 0 <= people < len(world.cultures) else None


def word(c) -> str:
    """Their own word for their money."""
    return marks.plain(c.language.word_for("money")).capitalize()


def form(c, n: int = 2) -> str:
    lv = max(0, min(5, tech.level(c)))
    one, many = FORMS.get(tech.path_of(c), FORMS["fire"])[lv]
    return one if n == 1 else many


def money(c, n: int) -> str:
    """'12 Teru coins of the Ihyab' reads too long; '12 Teru coins' is enough once you know whose they are."""
    return f"{n} {word(c)} {form(c, n)}"


def rate(c) -> float:
    """What one of their units is worth (1 = the worth of a common thing's share)."""
    r = rng.stream(c.language.seed, "money-rate")
    return round((0.6 + r.random()) * (1.0 if tech.level(c) <= 1 else 0.8 + 0.1 * tech.level(c)), 2)


def purse(st) -> dict[str, int]:
    return {k: v for k, v in st.money.items() if v > 0}


def purse_text(world, st) -> str:
    held = purse(st)
    if not held:
        return "an empty purse"
    out = []
    for k, n in sorted(held.items()):
        c = _culture(world, k)
        out.append(money(c, n) if c is not None else f"{n} old coins")
    return ", ".join(out)


def purse_worth(world, st) -> float:
    return sum(n * rate(c) for k, n in purse(st).items() if (c := _culture(world, k)) is not None)


def add(st, people, n: int) -> None:
    if n > 0 and people is not None:
        st.money[str(people)] = st.money.get(str(people), 0) + n


def earn(scene, people, worth: float, why: str = "") -> str:
    """Worth paid to you in a people's money; the line that says so."""
    c = _culture(scene.world, people)
    if c is None or worth <= 0:
        return ""
    n = max(1, round(worth / rate(c)))
    add(scene.state, c.index, n)
    return f"{why or 'You are paid'}: {money(c, n)}."


def can_pay(world, st, c, n: int) -> bool:
    """n of their units, from their money first, then any other at a poor rate."""
    own = st.money.get(str(c.index), 0)
    if own >= n:
        return True
    need = (n - own) * rate(c)
    other = sum(v * rate(o) * FOREIGN for k, v in purse(st).items() if k != str(c.index) and (o := _culture(world, k)) is not None)
    return other >= need - 1e-9


def spend(world, st, c, n: int) -> list[str]:
    """Pay n of their units (check `can_pay` first). What was given, as lines."""
    own = st.money.get(str(c.index), 0)
    take = min(own, n)
    st.money[str(c.index)] = own - take
    lines = []
    left = (n - take) * rate(c)
    for k, v in sorted(purse(st).items()):
        if left <= 1e-9 or k == str(c.index):
            continue
        o = _culture(world, k)
        if o is None:
            continue
        per = rate(o) * FOREIGN
        give = min(v, math.ceil(left / per))
        st.money[k] = v - give
        left -= give * per
        lines.append(f"They take {money(o, give)} at their own rate.")
    return lines


def take_half(st) -> int:
    """Robbers, thieves: half of every purse."""
    gone = 0
    for k, v in list(st.money.items()):
        if v > 0:
            st.money[k] = v - (v + 1) // 2
            gone += (v + 1) // 2
    return gone


# --- worth and prices ------------------------------------------------------------------------------------------------

def worth(item: dict) -> float:
    """What a thing is worth anywhere, before a town has its say."""
    rar = items.RARITIES.index(item.get("rarity", "common")) if item.get("rarity") in items.RARITIES else 0
    if item["id"] == "food":
        return max(1.0, item.get("food", 2) / 2)
    if item["id"] == "material":
        v = 1 + sum(item.get("props", {}).values()) / 4
        return round(v * (1.5 if item.get("made") or str(item.get("mat", "")).startswith("made:") else 1.0) * (1 + 0.2 * rar), 1)
    d = items.BY_ID.get(item["id"])
    base = TOOL_WORTH[rar]
    return float(base if d is None or d.kind == "tool" else max(1, base // 2))


def trouble(scene, lm) -> str:
    """The run's trouble, if it is in this town: its kind."""
    play = getattr(scene, "saga", None)
    pr = getattr(getattr(play, "saga", None), "problem", None)
    if pr is None or str(getattr(pr, "place", "")) != str(lm.name):
        return ""
    return str(pr.key[0])


def _local(scene, lm, c, item: dict) -> tuple[float, str]:
    """How this town weighs a thing today: its own reasons (`_weigh`), then the day's market (M25, works.factor), and
    whether it is up or down since yesterday."""
    from . import works

    f, why = _weigh(scene, lm, c, item)
    g, gwhy = works.factor(scene, lm, c, item)
    tr = works.trend(scene, lm, item)
    return f * g, ", ".join(x for x in (why, gwhy, tr) if x)


def _weigh(scene, lm, c, item: dict) -> tuple[float, str]:
    """How this town weighs a thing: a factor and the reason, if any."""
    from .questgen import CRAFT_GIVES

    props = item.get("props", {})
    if item["id"] == "food" and item.get("plant"):
        props = {"nutritious": 5}
    elif item["id"] == "food":
        props = {"nutritious": 4}
    want = NEEDS.get(trouble(scene, lm), ())
    if want and any(props.get(p, 0) >= 3 for p in want):
        return 2.0, "they need it here"
    if item["id"] == "material" and set(props) & set(CRAFT_GIVES.get(c.craft, [])) and str(item.get("mat", "")).startswith("craft:"):
        return 0.6, "their own craft"
    src = str(item.get("plant") or "")
    if not src and str(item.get("mat", "")).startswith("m:"):
        src = str(item["mat"]).split(":")[1]
    plant = next((p for p in getattr(scene, "flora", []) if p.id == src), None)
    if plant is not None and scene.world.biome[lm.pos[1]][lm.pos[0]] in plant.biomes:
        return 0.6, "it grows all round here"
    if str(item.get("mat", "")).startswith("m:ancient") and tech.level(c) >= 2:
        return 1.6, "their engines want it"
    return 1.0, ""


def price(scene, lm, c, item: dict, selling: bool = False) -> int:
    """In their units. What they pay you is half what they ask, less for what you have sold them before."""
    st = scene.state
    f, _why = _local(scene, lm, c, item)
    s = st.standing.get(str(c.index), 0)
    f *= (1 + 0.08 * s) if selling else (1 - 0.08 * s)
    f *= _hag(st, lm) if selling else 2 - _hag(st, lm)
    if selling:
        f *= 0.5 * 0.8 ** st.sold.get(f"{lm.name!s}|{key(item)}", 0)
        return max(0, int(worth(item) * f / rate(c)))
    return max(1, math.ceil(worth(item) * f / rate(c)))


def _hk(st, lm) -> str:
    return f"{lm.name!s}:{st.turn // 24}"


def _hag(st, lm) -> float:
    return st.haggle.get(_hk(st, lm), 1.0)


def key(item: dict) -> str:
    return str(item.get("mat") or item.get("plant") or item["id"])


def fare(c, pace: str, path) -> int:
    """A fare in their units: longer ways cost more."""
    return max(1, math.ceil((FARES.get(pace, 3) + len(path) / 8) / rate(c)))


# --- the market ------------------------------------------------------------------------------------------------------

def stock(scene, lm, c) -> list[tuple[str, dict]]:
    """What a market sells today: (kind, thing). Kinds: item, vehicle, mount."""
    from .questgen import CRAFT_GIVES

    st, w = scene.state, scene.world
    r = rng.stream(w.seed, "stock", str(lm.name), str(st.turn // 24))
    out: list[tuple[str, dict]] = []
    gives = CRAFT_GIVES.get(c.craft, [])
    out.append(("item", {"id": "material", "mat": f"craft:{c.craft}", "name": c.craft,
                         "props": {p: 5 + r.randrange(2) for p in gives} or {"hard": 4}, "rarity": "uncommon", "uses": 1}))
    out.append(("item", {"id": "food", "name": f"{r.choice(('bread', 'cakes', 'a pot of stew', 'dried meat', 'a bag of nuts'))} "
                                              f"of the {marks.plain(str(c.name))}", "food": 6, "safe": True, "uses": 1}))
    made = tech.tools(c) if c.pid >= 0 else []
    if made:
        tid, tname = made[r.randrange(len(made))]
        it = items.make(tid, items.RARITIES[min(4, max(0, tech.level(c) - 1))])
        it["name"] = tname
        out.append(("item", it))
    for _ in range(2):  # the common things of any market
        it = items.roll_item("village", r)
        if all(o[1].get("id") != it["id"] for o in out):
            out.append(("item", it))
    if c.pid >= 0 and r.random() < 0.6:  # M27: what they wear, to pass for one of them
        from . import people

        out.append(("item", people.garb(c)))
    if c.pid >= 0:
        from . import transport

        for kind, what, _p in transport.for_sale(scene, lm, c):
            if kind == "vehicle":
                out.append(("vehicle", transport.vehicle(tech.path_of(c), what)))
            else:
                out.append(("mount", {"id": what}))
        from . import fluids  # M29: a port sells a boat; hulls and floats where they fit

        boat = fluids.boat_for_sale(scene, lm, c)
        if boat is not None:
            out.append(("boat", boat))
        for iid in ("coracle", "skiff", "glasshull"):
            if fluids.port(w, lm) and fluids.fit(iid, w) and r.random() < 0.5:
                out.append(("item", items.make(iid, "common")))
                break
        if fluids.air_lifts(w) and tech.level(c) >= 2 and r.random() < 0.4:
            out.append(("item", items.make("balloon" if tech.path_of(c) != "growth" else "float", "uncommon")))
        if tech.level(c) >= RESTOCK and getattr(st, "needs", None):  # M32: spare cells; never the gear itself
            out.append(("item", {"id": "cell", "rarity": "uncommon", "uses": 1}))
    return out


RESTOCK = 3  # M32 (Carlo): towns of lightning or more charge your gear, mend it and sell cells; the gear is bought aboard


def service_price(c, what: str, n: int = 1) -> int:
    """What a town of lightning asks to charge your gear (each piece) or mend a torn suit."""
    return max(1, math.ceil({"charge": 2, "mend": 5}[what] * n / rate(c)))


def stall_price(scene, lm, c, kind: str, thing: dict) -> int:
    if kind == "vehicle":
        return math.ceil((12 + 6 * tech.level(c)) * (2 - _hag(scene.state, lm)) / rate(c))
    if kind == "mount":
        return math.ceil(14 * (2 - _hag(scene.state, lm)) / rate(c))
    if kind == "boat":  # M29
        from . import fluids

        return math.ceil(fluids.boat_price(c, thing) * (2 - _hag(scene.state, lm)))
    return price(scene, lm, c, thing)


class MarketScene(Scene):
    """A town's market: buy, sell, change money, haggle once a day; leave when you are done."""

    def __init__(self, state, write, back, lm, c) -> None:
        super().__init__(state, write)
        self.back, self.lm, self.c = back, lm, c
        self.bought: set[int] = set()

    def header(self) -> str:
        return f"== SOLVE ==\n[The market of {self.lm.name}]"

    def describe(self) -> str:
        c, w = self.c, self.back.world
        lines = [f"The {c.name} here pay in {word(c)} {form(c)}." + (f" {trouble_line(self.back, self.lm)}" if trouble_line(self.back, self.lm) else ""),
                 f"Your purse: {purse_text(w, self.state)}."]
        if tech.level(c) >= CHANGER:
            lines.append("A money-changer sits by the gate with scales and a ledger.")
        return " ".join(lines)

    def _goods(self):
        return [(i, kind, t) for i, (kind, t) in enumerate(stock(self.back, self.lm, self.c)) if i not in self.bought]

    def actions(self) -> list[Action]:
        ws, st, c, lm = self.back, self.state, self.c, self.lm
        out = [Action("Leave the market", self._leave)]
        if _hk(st, lm) not in st.haggle:
            out.append(Action("Haggle with the stallholders (1h) [Presence]", self._haggle))
        for i, kind, t in self._goods():
            p = stall_price(ws, lm, c, kind, t)
            if not can_pay(ws.world, st, c, p):
                continue
            if kind == "item":
                _f, why = _local(ws, lm, c, t)
                out.append(Action(f"Buy {items.describe(t)} for {money(c, p)}" + (f" ({why})" if why else ""), self._buy(i, kind, t, p)))
            elif kind == "vehicle" and not st.vehicle:
                out.append(Action(f"Buy the {t['name']} for {money(c, p)}", self._buy(i, kind, t, p)))
            elif kind == "boat" and not st.boat:
                out.append(Action(f"Buy the {t['name']} for {money(c, p)}: it stays moored here until you take it out", self._buy(i, kind, t, p)))
            elif kind == "mount" and not st.mount and t["id"] in ws.species:
                out.append(Action(f"Buy a {ws.creature_word(ws.species[t['id']])} broken to ride for {money(c, p)}", self._buy(i, kind, t, p)))
        if tech.level(c) >= RESTOCK:
            from . import needs

            flat = needs.flat(st)
            p = service_price(c, "charge", len(flat))
            if flat and can_pay(ws.world, st, c, p):
                out.append(Action(f"Have your gear charged at the power-house for {money(c, p)} (1h)", self._charge(p)))
            for g in needs.torn(st):
                p = service_price(c, "mend")
                if can_pay(ws.world, st, c, p):
                    out.append(Action(f"Have your {items.name(g)} mended for {money(c, p)} (2h)", self._mend(g, p)))
        goods = sorted((g for g in st.inventory if not g.get("held") and not g.get("gear")), key=lambda g: -worth(g))
        for g in goods[:8]:
            p = price(ws, lm, c, g, selling=True)
            if p > 0:
                _f, why = _local(ws, lm, c, g)
                out.append(Action(f"Sell your {items.name(g)} for {money(c, p)}" + (f" ({why})" if why else ""), self._sell(g, p)))
        if tech.level(c) >= CHANGER:
            for k, v in sorted(purse(st).items()):
                o = _culture(ws.world, k)
                if o is not None and o.index != c.index:
                    n = int(v * rate(o) * FEE / rate(c))
                    if n > 0:
                        out.append(Action(f"Change your {money(o, v)} for {money(c, n)}", self._change(o, v, n)))
        return out

    def _leave(self):
        self.state.turn += 1
        return self.back.resume()

    def _haggle(self):
        from .cycle import Encounter, EncounterScene, Option

        st, lm = self.state, self.lm
        hk = _hk(st, lm)

        def go(d: int):
            st.turn += 1
            st.haggle[hk] = (0.75, 0.9, 1.0, 1.12, 1.25)[d]
            self.write(("You haggle so badly that the whole market hears of it; every price goes up for you today.",
                        "They do not like being pushed; prices harden.", "Nobody gives an inch.",
                        "You talk them down a little.", "By the end the stallholders are laughing with you, and giving way.")[d])
            return self

        enc = Encounter(f"Haggling in {lm.name}", f"The {self.c.name} haggle as a game. Play it well and every price leans your way today.",
                        [Option("Haggle hard", "Presence", go), Option("Ask for what they need first", "Empathy", go)], kind="people", people=self.c.index)
        return EncounterScene(st, self.write, self.back, enc)

    def _buy(self, i: int, kind: str, t: dict, p: int):
        def run():
            ws, st = self.back, self.state
            for line in spend(ws.world, st, self.c, p):
                self.write(line)
            self.bought.add(i)
            if kind == "item":
                from . import pack

                if pack.add_item(st, self.write, dict(t)):
                    self.write(f"You buy {items.describe(t)} for {money(self.c, p)}.")
            elif kind == "boat":  # M29
                st.boat = dict(t)
                self.write(f"The {t['name']} is yours, for {money(self.c, p)}. It lies moored at {self.lm.name}.")
                ws._note(f"Bought a {t['name']} in {self.lm.name}.")
            elif kind == "vehicle":
                st.vehicle = dict(t)
                self.write(f"The {t['name']} is yours, for {money(self.c, p)}." + (f" It runs on anything {t['fuel_need']}: towns of its age fill it."
                                                                                  if t.get("fuel_need") else "") + " You will learn to drive it on the way.")
                ws._note(f"Bought a {t['name']} in {self.lm.name}.")
            else:
                sp = ws.species[t["id"]]
                st.mount, st.companion = sp.id, sp.id
                self.write(f"The {ws.creature_word(sp)} is yours, broken to the saddle, for {money(self.c, p)}.")
                ws._note(f"Bought a {ws.creature_word(sp)} to ride in {self.lm.name}.")
            return self

        return run

    def _charge(self, p: int):
        def run():
            from . import needs

            for line in spend(self.back.world, self.state, self.c, p):
                self.write(line)
            needs.charge_all(self.state)
            self.state.turn += 1
            self.write("At the power-house they plug your gear into a humming wall; within the hour it is full.")
            return self

        return run

    def _mend(self, g: dict, p: int):
        def run():
            from . import needs

            for line in spend(self.back.world, self.state, self.c, p):
                self.write(line)
            needs.mend(g)
            self.state.turn += 2
            self.write(f"A fitter seals the tear in your {items.name(g)} with a hot iron. It holds.")
            return self

        return run

    def _sell(self, g: dict, p: int):
        def run():
            st = self.state
            if g in st.inventory:
                st.inventory.remove(g)
                add(st, self.c.index, p)
                k = f"{self.lm.name!s}|{key(g)}"
                st.sold[k] = st.sold.get(k, 0) + 1
                self.write(f"You sell your {items.name(g)} for {money(self.c, p)}.")
                if g.get("id") in ("food", "rations"):  # M43: it is in their market now
                    from .sim import play as sim_play

                    sim_play.act(self.back, "market", town=sim_play.town_key(self.back), food=1)
            return self

        return run

    def _change(self, o, v: int, n: int):
        def run():
            st = self.state
            st.money[str(o.index)] = 0
            add(st, self.c.index, n)
            self.write(f"The changer weighs your {money(o, v)}, writes in the ledger, and counts out {money(self.c, n)}.")
            return self

        return run


def trouble_line(scene, lm) -> str:
    k = trouble(scene, lm)
    want = NEEDS.get(k, ())
    return f"With the trouble here, anything {' or '.join(want)} sells dear." if want else ""


def open_market(scene, lm, c):
    """Step 2 of 'Go to the market' (cycle.place_encounter)."""
    return lambda d: MarketScene(scene.state, scene.write, scene, lm, c)


# --- earning on the way ----------------------------------------------------------------------------------------------

def hire(scene, lm, c):
    """Work for hire in a town or village, once a day: the work of their age, paid in their money."""
    from .cycle import ACT_HOURS, Encounter, Option, epic, wound

    st = scene.state
    if f"hire:{lm.name!s}:{st.turn // 24}" in st.claimed:
        return None
    lv, growth = tech.level(c), tech.path_of(c) == "growth"
    labour = ("carry stone for a new wall", "haul ore from the pits", "stoke the boilers of the works", "string wire along the street",
              "load crates at the signal-house", "move what the engines cannot")[lv]
    skilled = ("mend nets and baskets", "work the bellows at the forge", "mend a seized pump", "rewire a burned-out lamp-house",
               "tend the counting engines", "talk to their thinking engines")[lv]
    if growth:
        labour = ("dig the beast-pens", "tend the breeding stock", "feed the grown engines", "prune the glowing groves",
                  "tend the minds' beds", "sing to the grown things")[lv]

    def work(stat_line: str, pay_scale: float):
        def go(d: int):
            st.turn += ACT_HOURS + 3
            st.claimed.append(f"hire:{lm.name!s}:{st.turn // 24}")
            if d == 0:
                scene.write("You hurt yourself at it, and they send you off with nothing.")
                wound(scene, epic(scene, heavy=False), f"Killed at hired work in {lm.name}.")
                return
            if d == 1:
                scene.write("You are slow and clumsy at it; they pay you nothing and tell you not to come back today.")
                return
            line = earn(scene, c.index, (3, 5, 8)[d - 2] * pay_scale, f"By evening you have {stat_line}; they pay you")
            scene.write(line)
            scene._note(f"Worked for hire in {lm.name}.")

        return go

    return Encounter(f"Work in {lm.name}", f"The {c.name} here will pay a stranger who can work, in {word(c)} {form(c)}.",
                     [Option(f"Labour: {labour}", "Endurance" if lv <= 1 else "Vigor", work(f"done your share ({labour})", 1.0)),
                      Option(f"Skilled work: {skilled}", "Craft" if lv <= 2 else "Intellect", work(f"done it ({skilled})", 1.4))],
                     kind="people", people=c.index)


def reward(scene, node, goal: bool, root: bool = False) -> str:
    """Those you helped pay you for a step of the quest, or for the whole of it."""
    pr = getattr(scene.saga.saga, "problem", None) if getattr(scene, "saga", None) else None
    people = getattr(pr, "people", None)
    if people is None and node.pos:
        people = scene.nearest_people(tuple(node.pos))
    if people is None:
        return ""
    if goal:
        return earn(scene, people, 24 + (12 if root else 0), "Those you helped press a purse on you")
    if node.depth <= 1:
        return earn(scene, people, 5, "Someone who heard of it pays you for your trouble")
    return ""


def purse_find(scene, source: str, rarity: str, r) -> dict | None:
    """A find of money: a purse dropped on the road, a traveller's thanks, a village's gift."""
    if not scene.world.cultures:
        return None
    people = scene.nearest_people(scene.pos) if hasattr(scene, "nearest_people") else None
    c = _culture(scene.world, people)
    if c is None:
        return None
    n = max(1, round((2, 4, 7, 11, 16, 24)[items.RARITIES.index(rarity)] * (0.8 + 0.4 * r.random()) / rate(c)))
    return {"kind": "money", "rarity": rarity, "people": c.index, "n": n, "label": money(c, n), "key": f"money:{source}:{scene.state.turn}"}


def recap_credits(st) -> int:
    """Credits for the money brought back to the ship: its traders pay little for foreign coin."""
    return sum(purse(st).values()) // 12
