"""M38 loot that makes sense (Carlo, 2026-12-23: "every loot seems random, it does not even depend on the SOLVE";
`docs/gameplay-rehaul.md`, section E).

No find just for reaching a place. What you get comes from what you did, and how well you did it says how much and how
good:

- a beast you bring down gives its parts (meat, hide, bone: `finds.build` keeps a creature's find to them);
- a plant you gather gives that plant: its part, and when it went well some of it to eat (`cycle.gather`);
- a ruin gives the scrap of the rooms you reached, richer the deeper you went (`depths`);
- people give what they have: their tools, their money, what they know;
- every other SOLVE (a ford, a storm, a beast on the way) gives nothing but getting through it, unless you did it
  well where there was something to have (`after_solve`).

The degree is the amount (`count`: a neutral outcome shows you 2 things to choose from, a success 3, an epic success 4)
and the quality (the rarity shift, as before). Rarity comes from the risk (a larger beast, a deeper room, a harder
step), never from the distance from the lander (`far`).
"""

from __future__ import annotations

from . import features

HAS_THINGS = ("wild", "food", "ruin", "people", "landing")  # SOLVEs about something there is to have


def on() -> bool:
    return features.enabled("spoils")


def count(degree: int | None, perception: int = 0) -> int | None:
    """How many things a find shows: by how well you did (None: the old rule)."""
    if degree is None or not on():
        return None
    return max(1, min(4, degree)) + (perception >= 2)


def far(dist: float) -> float:
    """How much the distance from the lander makes a find rarer: not at all under spoils."""
    return 0.0 if on() else dist


def after_solve(enc, option, degree: int) -> bool:
    """Whether a SOLVE with no loot of its own ends in a find."""
    if not on():
        return True
    if option.idle or getattr(enc, "yields", False):
        return False
    return degree >= 3 and (bool(enc.source) or enc.kind in HAS_THINGS)


def kinds(source: str, table: dict) -> dict:
    """What a find of this source can hold: only what that source has."""
    if not on():
        return table
    if source.endswith("_creature"):
        return {"food": 3, "material": 4}
    if source == "ruin":
        return {k: v for k, v in table.items() if k in ("tool", "material", "discovery")}
    if source == "lander":
        return table
    if source in ("village", "traveller"):
        return {k: v for k, v in table.items() if k != "food" or source == "traveller"}
    return {k: v for k, v in table.items() if k in ("food", "material", "discovery")}  # the land: what grows here
