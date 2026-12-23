"""M43 matter that behaves like matter (Carlo, 2026-12-23: "'you must scratch it -> you need something hard and sharp' is too
shallow: a hard sharp thing may be tiny, or the right size but far too heavy; to make it you may have to melt something down or
put pieces together into a tool that makes sense; a plant may feed you but sting, so you cannot take it bare-handed. More realism").

Every material now has a **body** (`body`): its form (a spine, a shard, a stick, a sheet, a lump, a plate, a liquid, a
fibre...), how big a piece is (`SIZES`: a speck to a slab) and what it weighs. Its qualities say what it is; its body says
what it can do.

A quest's need is a **job** (`job_of`, read from what the need is for: dig, cut, carve, pry, cover, seal, float, span, ring,
burn...). A job asks things of the body (`JOBS`): a tool's head is hand-sized, not a splinter and not a slab, and it needs
something to hold it by; a cover needs a sheet, not a handful of leaves; a hull needs bulk. `unfit(item, job)` says why a thing
that has the right qualities still will not do ("the claws are hard and sharp, but no longer than a finger: you would only prick
the stone with them"), and `prep.choices` leaves it out; the quest sheet says it once (`advice`) with what would make it do.

What turns a thing into one that will do is **work** (`crafts`, offered by `crafting.possible`):
- *Haft* a head on a handle with a binding: a hard sharp piece + a stick or a long bone + cord, sinew or glue → a pick, an
  adze, a chisel (`HAFTED`), a tool with a grip, hand-sized.
- *Forge* what is too big or too heavy (a plate of metal, a shell) at a forge: a town's smithy (metal age or more) or a
  hearth with something to work the bellows... here: a town of metal or more, or a fire with fuel that burns hot (flammable
  7+): it comes out as a head, small and light.
- *Break* what is brittle and too big on a hard stone: two smaller shards.
- *Weave* or *tan* already make sheets (cloth, leather: crafting.py), so a cover can be made from leaves and fibre.

Gathering (`guard`): a plant may sting, prick, burn or gum the hands (from its texture and what its parts do). Bare hands are
hurt by it and get less; a blade in hand, or a hide or cloth wrapped round the hands (`wraps`), or a body grown with hard
skin or thick hide (needs.py), takes it safely (`cycle.gather`).
"""

from __future__ import annotations

import hashlib

from . import features, marks

SIZES = ["a speck", "fingernail-sized", "finger-long", "hand-sized", "forearm-long", "as big as a body"]
#        0          1                    2               3            4               5

# form, size, weight of one piece (kg): by the last word of what a part is called
PARTS = {
    # plants (flora.PARTS)
    "leaves": ("leaf", 2, 0.02), "stems": ("stick", 4, 0.3), "tips": ("sprig", 2, 0.01), "roots": ("lump", 3, 0.2),
    "spines": ("spine", 1, 0.005), "caps": ("lump", 3, 0.1), "pods": ("pod", 2, 0.05), "fronds": ("leaf", 4, 0.1),
    "seed-heads": ("grain", 1, 0.01), "husks": ("shell", 2, 0.02), "veins": ("fibre", 2, 0.01), "edges": ("leaf", 2, 0.01),
    "faces": ("shard", 3, 0.4),
    # beasts (materials.BODY_PARTS, COAT_PARTS)
    "belly-plates": ("plate", 4, 3.0), "bones": ("stick", 4, 1.0), "hide": ("sheet", 5, 4.0), "glide-skin": ("sheet", 4, 0.6),
    "sinew": ("fibre", 4, 0.1), "membrane": ("sheet", 4, 0.3), "gas-bladder": ("bag", 4, 0.3), "lung-sac": ("bag", 4, 0.5),
    "nose-cartilage": ("lump", 3, 0.2), "eye-lenses": ("bead", 2, 0.05), "feelers": ("fibre", 3, 0.05), "fat": ("lump", 3, 1.0),
    "neck-hide": ("sheet", 4, 2.0), "shell": ("plate", 4, 2.5), "dome-shell": ("plate", 5, 6.0), "tail-fat": ("lump", 3, 1.5),
    "claws": ("claw", 2, 0.05), "scales": ("chip", 1, 0.01), "plates": ("plate", 4, 2.0), "fins": ("sheet", 3, 0.2),
    "snout": ("lump", 3, 0.5), "jelly": ("goo", 0, 0.3), "glow-gland": ("lump", 2, 0.1), "chitin": ("chip", 2, 0.03),
    "teeth": ("tooth", 1, 0.01), "crest": ("fibre", 3, 0.1), "horns": ("horn", 4, 1.2), "horn": ("horn", 4, 1.2),
    "bladder": ("bag", 4, 0.3), "gas-sac": ("bag", 4, 0.2), "eyes": ("bead", 2, 0.05), "blubber": ("lump", 4, 3.0),
    "quills": ("spine", 2, 0.01), "bark-hide": ("sheet", 4, 2.5), "gas-bags": ("bag", 4, 0.3), "membranes": ("sheet", 4, 0.3),
    "down": ("fibre", 2, 0.05), "skin": ("sheet", 4, 1.0), "coat": ("sheet", 4, 1.5), "crust": ("chip", 1, 0.05),
    "hair": ("fibre", 2, 0.02), "wax": ("lump", 2, 0.2), "organs": ("lump", 2, 0.1), "moss": ("sheet", 3, 0.2),
    "fur": ("sheet", 4, 1.0), "feathers": ("fibre", 2, 0.02), "bristles": ("spine", 2, 0.01), "slime": ("goo", 0, 0.2),
    "panels": ("shard", 3, 0.4), "meat": ("lump", 4, 3.0), "works": ("lump", 3, 2.0), "spines.": ("spine", 1, 0.005),
    # the Ancients (materials.ANCIENT)
    "wire": ("fibre", 4, 0.3), "shard": ("shard", 3, 1.5), "glass": ("sheet", 4, 2.0), "cell": ("lump", 3, 2.0),
    "metal": ("plate", 5, 9.0), "grease": ("goo", 0, 0.5),
    # what markets sell (questgen.CRAFT_GIVES, tech.CRAFTS)
    "beads": ("bead", 2, 0.01), "cloth": ("sheet", 4, 0.4), "bone": ("stick", 3, 0.3), "tea": ("grain", 0, 0.1),
    "tools": ("tool", 3, 1.0), "roots": ("lump", 3, 0.2), "mats": ("sheet", 4, 0.8), "knives": ("tool", 2, 0.2),
    "blades": ("tool", 3, 0.4), "nets": ("fibre", 4, 0.6), "pots": ("shell", 3, 1.0), "rope": ("fibre", 4, 0.5),
    # made things (crafting.PROCESSES names)
    "cord": ("fibre", 4, 0.1), "cloth": ("sheet", 4, 0.4), "essence": ("liquid", 0, 0.1), "brew": ("liquid", 0, 0.4),
    "powder": ("grain", 0, 0.05),
}
GRIP = {"horn", "stick", "tool"}  # forms you can take in the hand and put your weight behind
EDGE = {"claw", "tooth", "spine", "chip", "shard", "horn", "plate", "shell", "tool", "head"}  # forms that can bite into things

JOBS = {  # job: (words that call for it, what it asks of the body)
    "tool": (("dig", "cut", "carve", "scratch", "scrape", "chip", "pry", "prise", "break", "hack", "chop", "split", "cut away",
              "lever", "hew", "notch", "mine", "clear"), {"edge": True, "min": 3, "max": 4, "kg": 3.0, "grip": True}),
    "cover": (("cover", "patch", "wrap", "line", "roof", "shelter", "shield", "sail", "screen", "blanket", "shade", "mend the sail"),
              {"sheet": True, "min": 4}),
    "seal": (("seal", "plug", "caulk", "stop", "glue", "fix the leak"), {"seal": True}),
    "float": (("float", "raft", "buoy", "carry across", "lift"), {"min": 4, "bulk": 3}),
    "span": (("span", "bridge", "brace", "prop", "beam", "shore up"), {"min": 4, "grip": False, "stick": True}),
    "ring": (("ring the", "recast", "toll", "drum", "chime", "bell"), {"min": 3}),
    "lens": (("lens", "focus", "see far", "magnify"), {"min": 2, "max": 3, "bead": True}),
}


def on() -> bool:
    return features.enabled("matter")


def _h(*parts) -> float:
    return int(hashlib.sha256(repr(parts).encode()).hexdigest()[:8], 16) / 0xFFFFFFFF


def body(item: dict) -> dict:
    """The body of a thing you carry: form, size (index into SIZES), kg a piece. Kept on the item once worked out."""
    if "body" in item:
        return item["body"]
    name = marks.plain(item.get("name", ""))
    made = item.get("made", "")
    form, size, kg = "lump", 3, 0.3
    for w in reversed(name.split()):
        for key in (w, w.rstrip("s") + "s", w.split("-")[-1]):
            if key in PARTS:
                form, size, kg = PARTS[key]
                break
        else:
            continue
        break
    else:  # a name we do not know: a made thing with an edge is taken as a tool
        if item.get("props", {}).get("sharp", 0) >= 5 and item.get("props", {}).get("hard", 0) >= 5:
            form, size, kg = "tool", 3, 1.0
    if name.startswith("cord of"):
        form, size, kg = PARTS["cord"]
    elif name.startswith("cloth of") or made == "woven into cloth":
        form, size, kg = PARTS["cloth"]
    elif name.startswith("tanned"):
        form, size = "sheet", 4
    elif name.startswith("essence of") or name.endswith(" brew"):
        form, size, kg = "liquid", 0, 0.2
    elif name.startswith("powdered"):
        form, size, kg = "grain", 0, 0.05
    p = item.get("props", {})
    if form == "stick" and p.get("dense", 0) >= 6:
        kg *= 2.5
    if form in ("plate", "lump", "shard") and p.get("dense", 0) >= 6:
        kg *= 2
    jitter = _h(item.get("mat", name), "size")
    if size not in (0, 5) and jitter > 0.82:
        size += 1
        kg *= 2.2
    elif size > 1 and jitter < 0.12:
        size -= 1
        kg /= 2.2
    out = {"form": form, "size": size, "kg": round(kg, 2)}
    item["body"] = out
    return out


def words(item: dict) -> str:
    """What a thing is like to hold, for its card: "hand-sized shards, about 1.5 kg each"."""
    b = body(item)
    kg = b["kg"]
    weight = f"{round(kg * 1000)} g" if kg < 1 else f"{kg:g} kg"
    return f"{SIZES[b['size']]} {b['form']}{'' if b['form'].endswith(('s', 'goo', 'liquid', 'grain')) else 's'}, about {weight} a piece"


# --- jobs ---------------------------------------------------------------------------------------------------------------
def job_of(text: str, reqs=()) -> str:
    """What a need is for, read from its words (the need's text and purpose) and, failing that, its qualities."""
    t = marks.plain(text).lower()
    for job, (calls, _ask) in JOBS.items():
        if any(f" {w}" in f" {t}" for w in calls):
            if job == "tool" and not any(p in ("sharp", "hard") for p, _n in reqs):
                continue
            return job
    keys = {p for p, _n in reqs}
    if {"sharp", "hard"} <= keys:
        return "tool"
    if "waterproof" in keys and "sticky" not in keys:
        return "cover"
    if "buoyant" in keys:
        return "float"
    return ""


def unfit(item: dict, job: str) -> str:
    """Why a thing with the right qualities still will not do this job ("" if it will)."""
    if not job or not on():
        return ""
    ask = JOBS[job][1]
    b = body(item)
    name = marks.plain(item.get("name", "it"))
    form, size, kg = b["form"], b["size"], b["kg"]
    big = SIZES[size]
    if job == "tool":
        if form in ("liquid", "goo", "grain", "fibre", "sheet", "leaf", "bag"):
            return f"the {name} have no edge to work with: they bend or crumble"
        if form not in EDGE:
            return f"the {name} are the wrong shape to bite into anything"
        if size < ask["min"] and form != "tool":
            return f"the {name} are hard and sharp, but {big}: you would only prick at it with them. Set a bigger piece on a haft"
        if kg > ask["kg"]:
            return (f"the {name} weigh about {kg:g} kg a piece: far too heavy to swing. They would have to be forged or "
                    "broken down to a head first")
        if size > ask["max"]:
            return f"the {name} are {big}: too big to work with. Break or forge it down to a head first"
        if form not in GRIP:
            return f"the {name} have an edge but nothing to hold them by: set one on a haft first"
        return ""
    if job == "cover":
        if form not in ("sheet", "leaf") or size < ask["min"]:
            return f"the {name} are {big} {form}s: a handful of them will not cover it. Weave or tan them into a sheet first"
        return ""
    if job == "seal":
        if form not in ("goo", "liquid", "lump", "grain", "sheet", "fibre") and not item.get("props", {}).get("sticky"):
            return f"the {name} are solid pieces: they will not close a gap. Something that flows or binds would"
        return ""
    if job == "float":
        if size < ask["min"] and form != "bag":
            return f"the {name} are {big}: far too little of it to bear any weight up"
        return ""
    if job == "span":
        if form not in ("stick", "plate", "horn", "sheet") or size < ask["min"]:
            return f"the {name} are {big} {form}s: nothing that could bear a load across a gap"
        return ""
    if job == "ring":
        if size < ask["min"]:
            return f"the {name} are {big}: they would only click, not ring"
        return ""
    if job == "lens":
        if form not in ("bead", "shard", "sheet"):
            return f"the {name} are not clear pieces you could look through"
        return ""
    return ""


# --- work: making a thing that will do ----------------------------------------------------------------------------------
HAFTED = {"dig": "pick", "cut": "adze", "carve": "chisel", "pry": "pry-bar"}


def _hot(scene) -> str:
    """Where metal or shell could be worked hot: a town's forge from the metal age on, or a fire fed with hot fuel."""
    from . import crafting

    lm = scene.world.landmarks.get(tuple(scene.pos))
    if lm is not None and lm.kind == "town" and scene.world.cultures:
        idx = lm.peoples[0] if lm.peoples else lm.culture
        c = scene.world.cultures[idx] if idx is not None else None
        if c is not None and getattr(c, "tech", 0) >= 1:
            return f"the smithy of {lm.name}"
    if crafting.fire_here(scene) and any(i.get("props", {}).get("flammable", 0) >= 7 for i in scene.state.inventory
                                        if i.get("id") == "material"):
        return "a fire fed with something that burns fierce and hot"
    return ""


def crafts(scene) -> list:
    """The work that makes a thing fit a job: haft, forge, break (crafting.Craft each)."""
    from . import crafting

    if not on():
        return []
    st = scene.state
    pool = crafting.mats(st.inventory)
    out = []
    p = crafting._p
    heads = [m for m in pool if p(m, "hard") >= 5 and (p(m, "sharp") >= 4 or "carved" in m.get("made", ""))
             and body(m)["form"] in EDGE - {"tool"} and 2 <= body(m)["size"] <= 3 and body(m)["kg"] <= 2.5]
    hafts = [m for m in pool if body(m)["form"] in ("stick", "horn") and body(m)["size"] >= 3 and p(m, "hard") + p(m, "fibrous") >= 4]
    binds = [m for m in pool if (body(m)["form"] == "fibre" and p(m, "fibrous") + p(m, "elastic") >= 6) or p(m, "sticky") >= 5]
    for h in heads[:1]:
        stick = next((s for s in hafts if s is not h), None)
        tie = next((t for t in binds if t is not h and t is not stick), None)
        if stick is None or tie is None:
            continue

        def result(d, h=h, stick=stick):
            props = {k: v for k, v in h["props"].items() if k in ("hard", "sharp", "dense", "brittle", "conductive")}
            props["hard"] = max(props.get("hard", 0), p(stick, "hard")) + (d == 4)
            props["sharp"] = props.get("sharp", 4) + (d >= 3)
            name = f"pick of {marks.plain(h['name'])} on a {marks.plain(stick['name'])} haft"
            return {"id": "material", "mat": f"made:haft:{h.get('mat', h['name'])}", "name": name, "props": crafting._clean(props),
                    "rarity": crafting._rarity([h, stick], d), "uses": 1, "made": "hafted into a tool",
                    "body": {"form": "tool", "size": 3, "kg": round(min(3.0, body(h)["kg"] + body(stick)["kg"]), 2)}}

        test = result(3)
        use = scene.saga.use_of(test) if getattr(scene, "saga", None) is not None else ""
        out.append(crafting.Craft(f"Haft the {marks.plain(h['name'])} on the {marks.plain(stick['name'])}, bound with the "
                                  f"{marks.plain(tie['name'])}", "Craft", 4, [h, stick, tie], result, "process", "haft", use))
    hot = _hot(scene)
    heavy = [m for m in pool if p(m, "hard") >= 5 and (body(m)["kg"] > 2.5 or body(m)["size"] >= 4) and body(m)["form"] in ("plate", "shell", "shard", "lump")]
    if hot:
        for m in heavy[:1]:
            def result(d, m=m):
                props = {k: v for k, v in m["props"].items() if k in ("hard", "dense", "conductive", "magnetic", "resonant")}
                props["hard"] = props.get("hard", 5) + (d == 4)
                props["sharp"] = 5 + (d >= 3) + (d == 4)
                return {"id": "material", "mat": f"made:forge:{m.get('mat', m['name'])}", "name": f"head forged from {marks.plain(m['name'])}",
                        "props": crafting._clean(props), "rarity": crafting._rarity([m], d), "uses": 1, "made": "forged to a head",
                        "body": {"form": "head", "size": 3, "kg": 1.0}}

            out.append(crafting.Craft(f"Forge the {marks.plain(m['name'])} down to a head, at {hot}", "Vigor", 5, [m], result,
                                      "process", "forge", ""))
    stone = next((m for m in pool if p(m, "hard") >= 5 and body(m)["form"] in ("lump", "plate", "shell")), None)
    brittle = [m for m in pool if p(m, "brittle") >= 4 and body(m)["size"] >= 4 and m is not stone]
    for m in brittle[:1]:
        if stone is None:
            break

        def result(d, m=m):
            return {"id": "material", "mat": f"made:break:{m.get('mat', m['name'])}", "name": f"shards of {marks.plain(m['name'])}",
                    "props": crafting._clean(dict(m["props"]) | {"sharp": max(4, m["props"].get("sharp", 0)) + (d >= 3)}),
                    "rarity": crafting._rarity([m], d), "uses": 2, "made": "broken into shards",
                    "body": {"form": "shard", "size": 3 if d >= 3 else 2, "kg": round(max(0.2, body(m)["kg"] / 4), 2)}}

        out.append(crafting.Craft(f"Break the {marks.plain(m['name'])} on the {marks.plain(stone['name'])}", "Calm", 2, [m], result,
                                  "process", "break", "", with_=[stone]))
    return out


# --- gathering by hand -----------------------------------------------------------------------------------------------------
GUARDS = {  # what a plant does to bare hands: (what it is, how it hurts)
    "prick": ("its spines", "The spines go deep into your palms; you drop half of what you took."),
    "sting": ("its sting", "It stings like fire; your hands swell and you lose your grip on most of it."),
    "burn": ("its sap", "The sap eats at your skin; you scrub your hands raw in the dirt."),
    "cut": ("its edges", "The edges are like glass: they open your fingers to the bone."),
    "gum": ("its gum", "It gums your fingers together; you tear more than you pick."),
}


def guard(plant, mat_props: dict) -> str:
    """How a plant fights being picked by bare hands ("" if it does not)."""
    trait = getattr(plant, "trait", "")
    tex = getattr(plant, "texture", "")
    part = trait.split()[1] if len(trait.split()) > 1 else ""
    if part == "spines" or "prick" in trait or "barb" in trait:
        return "prick"
    if "sting" in trait or "burn" in trait or mat_props.get("numbing", 0) >= 5:
        return "sting"
    if mat_props.get("corrosive", 0) >= 4:
        return "burn"
    if tex == "glassy" and mat_props.get("sharp", 0) >= 4:
        return "cut"
    if tex in ("slick", "rubbery") and mat_props.get("sticky", 0) >= 6:
        return "gum"
    return ""


def wraps(state) -> dict | None:
    """Something to wrap your hands in: a hide, cloth, leather, a soft sheet."""
    for m in state.inventory:
        if m.get("id") != "material":
            continue
        b = body(m)
        if b["form"] == "sheet" and b["size"] >= 3 and (m["props"].get("soft", 0) + m["props"].get("insulating", 0)
                                                        + m["props"].get("waterproof", 0) >= 5):
            return m
    return None


def tough_hands(state) -> bool:
    mods = (state.home or {}).get("mods", []) if hasattr(state, "home") else []
    return "skin" in mods or "hide" in mods
