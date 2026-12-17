"""Staying alive: food, energy and getting used to a new body.

Food and energy run from 0 to 10 and drain as the hours pass. Sleeping
drains food more slowly and gives energy back, more in a bed than on the
ground. A new avatar is not yet at home in its body: for the first days on
a planet its stats are lower, and they come back as it adapts.
"""

from __future__ import annotations

from .character import Character
from .state import RunState

FULL = 10
FOOD_HOURS = 4  # one point of food every this many waking hours
ENERGY_HOURS = 3
LIFESPAN = 60  # days (of 24 hours) a body lasts on a planet before it fades for good (Carlo)
# Stat penalty while adapting, by day on the planet (day 1 = index 0).
ADAPT = [{"Vigor": -2, "Agility": -2, "Perception": -1}, {"Vigor": -1, "Agility": -1, "Perception": -1},
         {"Agility": -1}]
HUNGRY = {"Vigor": -1}
STARVING = {"Vigor": -2, "Agility": -1, "Perception": -1}
TIRED = {"Agility": -1, "Perception": -1}
EXHAUSTED = {"Agility": -2, "Perception": -2, "Attention": -2}


def day(turn: int) -> int:
    """Days as the body counts them: 24 hours, whatever the planet's suns do."""
    return turn // 24 + 1


def causes(state: RunState, adapt_days: int = len(ADAPT)) -> list[tuple[str, dict[str, int]]]:
    """What the body takes away right now, and why: ("new body", {...}), ("hungry", {...}), ("tired", {...})."""
    out: list[tuple[str, dict[str, int]]] = []
    d = day(state.turn) - 1
    if d < adapt_days:
        out.append(("new body", ADAPT[min(d, len(ADAPT) - 1)]))
    if state.food <= 3:
        out.append(("starving", STARVING) if state.food <= 0 else ("hungry", HUNGRY))
    if state.energy <= 3:
        out.append(("exhausted", EXHAUSTED) if state.energy <= 0 else ("tired", TIRED))
    return out


def penalties(state: RunState, adapt_days: int = len(ADAPT)) -> dict[str, int]:
    out: dict[str, int] = {}
    for _why, table in causes(state, adapt_days):
        for s, v in table.items():
            out[s] = out.get(s, 0) + v
    return out


def effective(state: RunState, adapt_days: int = len(ADAPT)) -> Character:
    """The character as it is right now, with what the body and the hunger take away."""
    assert state.character is not None
    c = Character.from_dict(state.character)
    for s, v in penalties(state, adapt_days).items():
        c.stats[s] = max(1, c.stats[s] + v)
    return c


def energy_hours(state: RunState) -> int:
    """Waking hours per point of energy: tireless bodies last longer."""
    endurance = (state.character or {}).get("stats", {}).get("Endurance", 3)
    return max(1, ENERGY_HOURS + (endurance - 3) // 2)


def days_left(state: RunState) -> int:
    return max(0, LIFESPAN - state.turn // 24)


def drain(state: RunState, hours: int, sleeping: bool = False) -> list[str]:
    """Let hours pass; returns what the body says about it."""
    out = []
    before_food, before_energy = state.food, state.energy
    state.hunger_clock += hours if not sleeping else hours // 2
    lost = state.hunger_clock // FOOD_HOURS
    state.hunger_clock %= FOOD_HOURS
    starving = max(0, lost - state.food)  # food points you no longer have come out of your health
    state.food = max(0, state.food - lost)
    state.hp -= starving
    if not sleeping:
        per = energy_hours(state)  # tireless bodies last an hour longer per point, frail ones less
        state.tired_clock += hours
        lost = state.tired_clock // per
        state.tired_clock %= per
        state.energy = max(0, state.energy - lost)
    if state.food <= 0 and before_food > 0:
        out.append("You are starving. Your strength is going.")
    elif state.food <= 3 < before_food:
        out.append("Your stomach growls. You need to eat soon.")
    if state.energy <= 0 and before_energy > 0:
        out.append("You are exhausted. Every step is an effort.")
    elif state.energy <= 3 < before_energy:
        out.append("You are getting tired.")
    return out


def words(state: RunState) -> str:
    food = "starving" if state.food <= 0 else "hungry" if state.food <= 3 else "fed"
    energy = "exhausted" if state.energy <= 0 else "tired" if state.energy <= 3 else "rested"
    return f"{food}, {energy}"


def current(state: RunState) -> Character:
    """The character the rules should use: with adaptation and hunger when the survival flag is on."""
    from . import features

    if not features.enabled("survival"):
        assert state.character is not None
        return Character.from_dict(state.character)
    from . import clock

    planet = clock._planet
    c = effective(state, adapt_days(state))
    if planet is not None:
        if planet.gravity > 1.25:
            c.stats["Agility"] = max(1, c.stats["Agility"] - 1)
        elif planet.gravity < 0.75:
            c.stats["Agility"] += 1
    return c


def adapt_days(state: RunState) -> int:
    """How long the body takes to settle: longer under strange gravity or air, short on a planet you know."""
    from . import clock

    if state.reputation > 0:
        return 1
    planet = clock._planet
    if planet is not None and (abs(planet.gravity - 1) > 0.35 or planet.air != "normal"):
        return len(ADAPT) + 1
    return len(ADAPT)
