"""M14 hands and materials (Carlo, 2026-12-18: "combine the materials in the pack: bind, cook, distil, weave, tan; the
recipes come from the properties, not a fixed list; tools are held in hand and change what you can do").

Two kinds of work, both read from what the materials ARE (their 30 properties, `materials.PROPS`), never from a list
of named ingredients:

- a *process* turns one or two materials into another (`PROCESSES`): twist anything fibrous into cord, weave two into
  cloth, bind with anything sticky, cook what feeds (over a fire: it boils the poison out), boil a thing down to its
  strongest quality (a fire and a vessel in hand), leave what ferments to brew, tan a hide with something bitter or
  corrosive, grind what is brittle on a stone, carve what is hard (a blade in hand). What comes out has the qualities
  of what went in, changed by the work: a twisted cord is tougher and stretchier, an essence stronger and narrower.
- a *make* turns materials into a tool (`MAKES`): a blade from anything sharp and hard, a lamp from anything glowing,
  or oily and quick to burn, a lodestone needle from anything magnetic...; one material that has it all, or two
  that have it between them.

The work is a SOLVE at the place you reach ("Work on what you carry", `cycle.place_encounter`); `possible` lists what
your pack, your hands and the place allow (a fire: a village, a town, a camp, or a fire kit), what your quest
could use first.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass, field

from . import items, marks
from .cards import RARITIES

FOODLIKE = ("nutritious", "fermentable", "sweet")
LIQUID = ("healing", "toxic", "scented", "flammable", "sweet", "bitter", "numbing", "corrosive", "glowing", "oily",
          "pigmented", "warm", "cold", "sticky")


def mats(inventory: list[dict]) -> list[dict]:
    return [i for i in inventory if i["id"] == "material"]


def _p(it: dict, prop: str) -> int:
    return it["props"].get(prop, 0)


def _clean(props: dict[str, int]) -> dict[str, int]:
    out = {p: max(1, min(9, v)) for p, v in props.items() if v > 0}
    return dict(sorted(out.items(), key=lambda kv: -kv[1])[:5])


def _merge(a: dict, b: dict) -> dict[str, int]:
    out = dict(a["props"])
    for p, v in b["props"].items():
        out[p] = max(out.get(p, 0), v)
    return out


def _drop(props: dict[str, int], *gone: str) -> dict[str, int]:
    return {p: v for p, v in props.items() if p not in gone}


def _up(props: dict[str, int], prop: str, n: int, floor: int = 0) -> None:
    props[prop] = max(props.get(prop, 0), floor) + n


# --- processes ---------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Process:
    id: str
    label: str  # "Twist the {a} into cord", with {a} and {b}
    name: str  # what comes out, with {a} and {b}
    stat: str
    hours: int
    takes: tuple  # what each input must be: a tuple of (property, at least) of which ANY will do
    make: Callable[[dict, dict | None], dict[str, int]]
    fire: bool = False
    hand: str = ""  # a tool that must be in your hand
    keeps: bool = False  # the second input is a tool for the work (a stone), not used up
    says: str = ""  # what the work is, for the card of a material ("twisted into cord")


def _twist(a, _b):
    out = _drop(a["props"], *FOODLIKE, "scented")
    _up(out, "fibrous", 2)
    _up(out, "elastic", 1, 2)
    return out


def _weave(a, b):
    out = _drop(_merge(a, b), *FOODLIKE, "sharp")
    _up(out, "fibrous", 1)
    _up(out, "insulating", 2, 2)
    _up(out, "soft", 1, 2)
    return out


def _bind(a, b):
    out = _merge(b, a)
    out["sticky"] = 2
    if out.get("hard"):
        _up(out, "hard", 1)
    return out


def _distil(a, _b):
    best = sorted(((v, p) for p, v in a["props"].items() if p in LIQUID), reverse=True)
    out = {best[0][1]: math.ceil(best[0][0] * 1.5)}
    if len(best) > 1:
        out[best[1][1]] = best[1][0] - 1
    return out


def _ferment(a, _b):
    out = _drop(a["props"], "fermentable", "sweet", "toxic")
    _up(out, "warm", 3)
    _up(out, "healing", 2)
    _up(out, "bitter", 1)
    return out


def _tan(a, b):
    out = _drop(a["props"], "toxic", "corrosive", "scented", *FOODLIKE)
    _up(out, "waterproof", 2, 2)
    _up(out, "hard", 2)
    _up(out, "insulating", 1)
    return out


def _grind(a, _b):
    out = _drop(a["props"], "hard", "sharp", "brittle", "elastic", "dense")
    _up(out, "absorbent", 3)
    if a["props"].get("pigmented"):
        _up(out, "pigmented", 2)
    return out


def _carve(a, _b):
    out = _drop(a["props"], *FOODLIKE)
    _up(out, "sharp", 3)
    _up(out, "resonant", 1)
    return out


PROCESSES = [
    Process("twist", "Twist the {a} into cord", "cord of {a}", "Craft", 3, ((("fibrous", 4),),), _twist, says="twisted into cord"),
    Process("weave", "Weave the {a} and the {b} into cloth", "cloth of {a} and {b}", "Agility", 4,
            ((("fibrous", 3),), (("fibrous", 3),)), _weave, says="woven into cloth"),
    Process("bind", "Bind the {b} with the {a}", "{b} bound with {a}", "Craft", 3,
            ((("sticky", 5),), (("hard", 1), ("fibrous", 1), ("soft", 1), ("glowing", 1), ("resonant", 1), ("waterproof", 1),
                                ("buoyant", 1), ("dense", 1), ("conductive", 1), ("magnetic", 1))), _bind, says="a glue, to bind things"),
    Process("cook", "Cook the {a}", "cooked {a}", "Craft", 2, ((("nutritious", 2),),), lambda a, b: {}, fire=True, says="cooked to eat"),
    Process("distil", "Boil the {a} down", "essence of {a}", "Intellect", 4, (tuple((p, 4) for p in LIQUID),), _distil,
            fire=True, hand="vessel", says="boiled down to its strongest"),
    Process("ferment", "Leave the {a} to ferment", "{a} brew", "Smell", 6, ((("fermentable", 4),),), _ferment, says="brewed"),
    Process("tan", "Tan the {a} with the {b}", "tanned {a}", "Endurance", 5,
            ((("soft", 3), ("warm", 3), ("insulating", 3)), (("bitter", 4), ("corrosive", 4), ("toxic", 4))), _tan,
            says="tanned into leather"),
    Process("grind", "Grind the {a} on the {b}", "powdered {a}", "Endurance", 3,
            ((("brittle", 3), ("pigmented", 4)), (("hard", 5),)), _grind, keeps=True, says="ground to a powder"),
    Process("carve", "Carve the {a}", "carved {a}", "Craft", 3, ((("hard", 4),),), _carve, hand="blade", says="carved to a point"),
]
BY_PROCESS = {p.id: p for p in PROCESSES}


# --- tools -----------------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Make:
    item: str
    label: str
    stat: str
    ways: tuple  # alternatives: each a tuple of (property, at least), met by one material or two between them
    fire: bool = False


MAKES = [
    Make("blade", "Shape a blade", "Craft", ((("sharp", 6), ("hard", 5)),)),
    Make("shield", "Make a buckler", "Craft", ((("hard", 6), ("fibrous", 4)), (("dense", 6), ("fibrous", 4)))),
    Make("rope", "Make a coil of rope", "Craft", ((("fibrous", 6),), (("fibrous", 5), ("elastic", 4)))),
    Make("lantern", "Make a lamp", "Craft", ((("glowing", 5),), (("flammable", 5), ("oily", 4)))),
    Make("spyglass", "Grind a lens for a spyglass", "Intellect", ((("brittle", 5), ("hard", 5)),)),
    Make("bedroll", "Make a bedroll", "Craft", ((("insulating", 5), ("soft", 3)), (("soft", 6),))),
    Make("satchel", "Sew a satchel", "Craft", ((("fibrous", 5), ("waterproof", 5)),)),
    Make("snare", "Make a snare", "Craft", ((("elastic", 4), ("fibrous", 4)), (("elastic", 6),))),
    Make("boots", "Make walking boots", "Craft", ((("waterproof", 5), ("hard", 4), ("soft", 3)),)),
    Make("salve", "Mix a salve", "Intellect", ((("healing", 6),), (("healing", 4), ("oily", 4)))),
    Make("tonic", "Brew a tonic", "Intellect", ((("warm", 5), ("bitter", 4)), (("healing", 4), ("warm", 4))), fire=True),
    Make("vessel", "Make a sealed vessel", "Craft", ((("hard", 5), ("waterproof", 5)),)),
    Make("firekit", "Make a fire kit", "Craft", ((("flammable", 6), ("hard", 5)), (("flammable", 5), ("conductive", 5)))),
    Make("compass", "Make a lodestone needle", "Intellect", ((("magnetic", 6),),)),
    # M29 (fluids.py): hulls for the liquid of this world, a float for its air
    Make("coracle", "Build a coracle", "Craft", ((("buoyant", 5), ("waterproof", 5)),)),
    Make("skiff", "Build an insulated skiff", "Craft", ((("buoyant", 5), ("insulating", 6)),)),
    Make("glasshull", "Build a glass hull", "Craft", ((("hard", 6), ("waterproof", 6), ("brittle", 3)),)),
    Make("float", "Sew a gas float", "Craft", ((("buoyant", 7), ("elastic", 4)),)),
]


def cover(pool: list[dict], reqs) -> list[dict] | None:
    """One material that meets every need, or two that meet them between them (the fewest, the least spent)."""
    def ok(ms):
        return all(any(_p(m, p) >= n for m in ms) for p, n in reqs)

    for m in sorted(pool, key=lambda m: sum(m["props"].values())):
        if ok([m]):
            return [m]
    for i, a in enumerate(pool):
        for b in pool[i + 1:]:
            if ok([a, b]):
                return [a, b]
    return None


def surplus(ms: list[dict], reqs) -> float:
    return sum(max(_p(m, p) for m in ms) - n for p, n in reqs) / max(1, len(reqs))


# --- what you could do now -----------------------------------------------------------------------------------------
@dataclass
class Craft:
    label: str
    stat: str
    hours: int
    used: list[dict]  # what the work uses up
    result: Callable[[int], dict]  # the thing made, by the degree of the roll
    kind: str  # process or tool
    key: str  # process id or item id
    use: str = ""  # what it could do for your quest
    bonus: int = 0
    why: str = ""
    with_: list[dict] = field(default_factory=list)  # tools of the work: a grinding stone


def fire_here(scene) -> str:
    """Where you could make a fire: "" if nowhere; else what it is."""
    lm = scene.world.landmarks.get(scene.pos)
    if lm is not None and lm.kind in ("village", "town"):
        return f"the hearths of {lm.name}"
    if tuple(scene.pos) in getattr(scene.world, "camps", ()):
        return "the fire of the camp"
    if any(i["id"] == "firekit" for i in scene.state.inventory):
        return "your fire kit"
    return ""


def _rarity(base: list[dict], d: int, extra: int = 0) -> str:
    top = max((RARITIES.index(m.get("rarity", "common")) for m in base if m.get("rarity") in RARITIES), default=0)
    return RARITIES[max(0, min(len(RARITIES) - 1, top + (d == 4) + extra - (d == 2)))]


def _name(text: str, a: dict, b: dict | None) -> str:
    return text.format(a=marks.plain(a["name"]), b=marks.plain(b["name"]) if b else "")


def _source_plant(a: dict) -> str:
    mat = a.get("mat", "")
    return mat[2:] if mat.startswith("m:") and mat.count(":") == 1 else ""


def made(process: Process, a: dict, b: dict | None, d: int) -> dict:
    """What a process makes of its materials at a degree of success."""
    if process.id == "cook":
        toxic = max(0, _p(a, "toxic") - 4)
        food = max(2, _p(a, "nutritious") // 2 + 2 + (_p(a, "sweet") >= 4) + (d == 4))
        out = {"id": "food", "name": _name(process.name, a, b), "food": food, "safe": toxic == 0, "uses": 1}
        if toxic and _source_plant(a):
            out["plant"] = _source_plant(a)  # still poison: eating it is eating the plant
        return out
    props = process.make(a, b)
    if d == 4 and props:
        top = max(props, key=props.get)
        props[top] += 1
    return {"id": "material", "mat": f"made:{process.id}:{a.get('mat', a['name'])}", "name": _name(process.name, a, b),
            "props": _clean(props), "rarity": _rarity([a] + ([b] if b else []), d), "uses": 1, "made": process.says}


def _hide(m: dict) -> bool:
    """A part of a beast (only hides are tanned): "m:<species>:<part>"."""
    mat = m.get("mat", "")
    return mat.startswith("m:") and mat.count(":") >= 2 and not mat.startswith("m:ancient")


def _fits(m: dict, any_of, process: Process | None = None, first: bool = True) -> bool:
    if process is not None and process.id == "tan" and first and not _hide(m):
        return False
    return any(_p(m, p) >= n for p, n in any_of)


def _best(cands: list[dict], any_of) -> dict:
    return max(cands, key=lambda m: (max(_p(m, p) for p, _n in any_of), m["name"]))


def possible(scene) -> list[Craft]:
    """Everything your hands could make now from what you carry, what your quest could use first, one way each."""
    st = scene.state
    pool = mats(st.inventory)
    fire = fire_here(scene)
    saga = getattr(scene, "saga", None)
    out: list[Craft] = []
    for pr in PROCESSES:
        if (pr.fire and not fire) or (pr.hand and not items.in_hand(st.inventory, pr.hand)):
            continue
        first = [m for m in pool if _fits(m, pr.takes[0], pr)]
        if not first:
            continue
        a = _best(first, pr.takes[0])
        b = None
        if len(pr.takes) > 1:
            second = [m for m in pool if m is not a and _fits(m, pr.takes[1])]
            if not second:
                continue
            b = _best(second, pr.takes[1])
        if pr.id == "cook" and _p(a, "nutritious") < 2:
            continue

        def result(d, pr=pr, a=a, b=b):
            return made(pr, a, b, d)

        used = [a] if pr.keeps or b is None else [a, b]
        test = result(3)
        use = saga.use_of(test) if saga is not None and test["id"] == "material" else ""
        bonus = items.bonus(st.inventory, "vessel") if pr.id == "distil" else 0
        out.append(Craft(_name(pr.label, a, b), pr.stat, pr.hours, used, result, "process", pr.id, use, bonus,
                         "your vessel" if bonus else "", [b] if pr.keeps and b else []))
    from . import fluids

    for mk in MAKES:
        if mk.fire and not fire:
            continue
        if mk.item in fluids.CARRIED and not fluids.fit(mk.item, scene.world):  # M29: a hull this liquid would eat, a float this air will not hold
            continue
        for reqs in mk.ways:
            ms = cover(pool, reqs)
            if ms is None:
                continue
            extra = 1 if surplus(ms, reqs) >= 2 else 0

            def result(d, mk=mk, ms=ms, extra=extra):
                return items.make(mk.item, _rarity(ms, d, extra))

            names = " and the ".join(marks.plain(m["name"]) for m in ms)
            out.append(Craft(f"{mk.label} from the {names}", mk.stat, 3 + len(ms), ms, result, "tool", mk.item))
            break
    from . import matter

    out += matter.crafts(scene)  # M43: haft, forge, break: making a thing whose body will do
    # what the quest could use, then tools you do not have, then the rest
    out.sort(key=lambda c: (not c.use, c.kind == "tool" and any(i["id"] == c.key for i in st.inventory), c.kind != "tool"))
    return out


def could_become(it: dict) -> list[str]:
    """For the card of a material: what work it could go into, from what it is."""
    out = []
    for pr in PROCESSES:
        if _fits(it, pr.takes[0], pr):
            out.append(pr.says)
    for mk in MAKES:
        if any(all(_p(it, p) >= n for p, n in reqs) for reqs in mk.ways):
            out.append(f"a {items.BY_ID[mk.item].name}")
        elif any(any(_p(it, p) >= n for p, n in reqs) and len(reqs) > 1 for reqs in mk.ways):
            out.append(f"part of a {items.BY_ID[mk.item].name}")
    return list(dict.fromkeys(out))
