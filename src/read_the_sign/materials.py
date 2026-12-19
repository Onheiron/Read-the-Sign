"""Materials: what plants and animals are made of, as properties with a strength from 1 to 9.

Every plant gives one material (the part its trait is about: leaves, pods, sap...),
every animal gives two or three (hide, bone, gland...). A material's properties come
from what the planet already generated (a plant's texture, its form, what its parts
do, whether it feeds or poisons; an animal's body and coat), plus a little noise from
the planet's seed. So "jelly-moss tips are sticky 6" is a fact of the planet, and a
recipe can ask for "sticky 5 and fibrous 4" and be met in different ways on
different worlds.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from . import rng
from .fauna import Species
from .flora import Plant

PROPS = ["sticky", "fibrous", "hard", "sharp", "buoyant", "waterproof", "flammable", "glowing", "resonant", "scented",
         "toxic", "healing", "nutritious", "warm", "cold", "soft", "absorbent", "elastic",
         # M14: what hands can work with (Carlo: "about 30 properties")
         "conductive", "magnetic", "fermentable", "corrosive", "brittle", "dense", "oily", "pigmented", "bitter", "sweet",
         "insulating", "numbing"]

TEXTURE = {"glassy": {"hard": 5, "sharp": 4, "brittle": 4}, "waxy": {"waterproof": 5, "flammable": 4, "oily": 4},
           "velvety": {"soft": 6, "insulating": 4}, "brittle": {"flammable": 3, "hard": 2, "brittle": 6},
           "rubbery": {"elastic": 6, "buoyant": 3, "insulating": 3}, "spongy": {"absorbent": 6, "buoyant": 4},
           "scaled": {"hard": 4, "waterproof": 4, "dense": 3}, "hairy": {"fibrous": 5, "warm": 3, "insulating": 5},
           "slick": {"waterproof": 5, "oily": 4}, "papery": {"flammable": 6, "buoyant": 2, "brittle": 3}, "knobbled": {"hard": 5, "dense": 5}}
KIND = {"trees": {"hard": 4, "buoyant": 3, "dense": 3}, "fungi": {"absorbent": 3, "fermentable": 5}, "spires": {"hard": 6, "resonant": 3, "conductive": 4},
        "towers": {"hard": 5, "dense": 5}, "palms": {"fibrous": 4, "buoyant": 4, "sweet": 4}, "reeds": {"buoyant": 5, "fibrous": 3},
        "sponges": {"absorbent": 6}, "pines": {"flammable": 5, "hard": 3, "oily": 4}, "grass": {"fibrous": 5, "fermentable": 2},
        "moss": {"soft": 4, "absorbent": 4, "insulating": 4}, "weed": {"fibrous": 3, "elastic": 3}, "clover": {"nutritious": 2, "sweet": 4},
        "flowers": {"scented": 5, "pigmented": 5, "sweet": 3}, "vines": {"fibrous": 5, "elastic": 4}, "bushes": {"flammable": 3, "bitter": 3},
        "cacti": {"sharp": 5, "bitter": 3}, "shrubs": {"fibrous": 3}, "plants": {"absorbent": 3},
        "lichen": {"healing": 2, "pigmented": 5, "bitter": 3}, "ferns": {"soft": 3}, "pads": {"buoyant": 6},
        "roots": {"fibrous": 4, "bitter": 4, "fermentable": 3}}
DOING = {"glow": {"glowing": 6}, "hum": {"resonant": 6}, "chime": {"resonant": 7}, "click": {"resonant": 4},
         "rattle": {"resonant": 4}, "whistle": {"resonant": 5}, "smell": {"scented": 6}, "sticky": {"sticky": 7},
         "sap": {"sticky": 6}, "resin": {"sticky": 5, "scented": 4, "flammable": 3}, "warm": {"warm": 6},
         "cold as ice": {"cold": 7}, "spark": {"flammable": 6}, "stinging": {"toxic": 5}, "dust": {"absorbent": 3},
         "steam": {"warm": 5}, "drip": {"healing": 3}, "salt": {"healing": 2, "nutritious": 2}, "pepper": {"scented": 5, "bitter": 4},
         "metal": {"conductive": 5, "magnetic": 3}, "follow you": {"magnetic": 6}, "change colour": {"pigmented": 7},
         "hairs": {"numbing": 5}, "sweet": {"sweet": 6}, "seeds like eyes": {"fermentable": 5}, "dry bones": {"brittle": 5}}
# Strong colours stain: dyes come from them.
COLOUR = {"rust-red": 5, "scarlet": 6, "indigo": 6, "violet": 5, "ochre": 5, "gold": 4, "blue": 4, "black": 4, "pink": 3}
# What an animal is made of: (part, properties) by words of its body and coat.
BODY_PARTS = {  # the evolved bodies first (genesis.ANSWERS, HOMES): what each anatomy is made of
              "low-slung": ("belly-plates", {"hard": 6, "dense": 6}), "thick-legged": ("leg bones", {"hard": 6, "dense": 7}),
              "squat": ("hide", {"hard": 4, "waterproof": 4, "insulating": 3}),
              "long-limbed": ("long bones", {"hard": 4, "elastic": 4}), "gliding": ("glide-skin", {"elastic": 6, "soft": 4}),
              "tall-necked": ("neck sinew", {"fibrous": 6, "elastic": 5}),
              "fan-winged": ("wing membrane", {"elastic": 6, "waterproof": 3}), "bladder-backed": ("gas-bladder", {"buoyant": 7, "elastic": 3}),
              "barrel-chested": ("lung-sac", {"elastic": 5, "buoyant": 4}), "slow-breathing": ("lung-sac", {"elastic": 5, "insulating": 3}),
              "broad-nostrilled": ("nose-cartilage", {"elastic": 4, "soft": 3}),
              "great-eyed": ("eye-lenses", {"hard": 3, "glowing": 3, "brittle": 5}), "feeler-crowned": ("feelers", {"resonant": 5, "elastic": 3}),
              "round-bodied": ("fat", {"oily": 6, "insulating": 6, "nutritious": 4}),
              "thick-necked": ("neck-hide", {"insulating": 5, "hard": 3}),
              "thin-limbed": ("sinew", {"fibrous": 5, "elastic": 5}),
              "shelled": ("shell", {"hard": 7, "dense": 5}), "dome-backed": ("dome-shell", {"hard": 7, "resonant": 5}),
              "fat-tailed": ("tail-fat", {"oily": 7, "nutritious": 5, "flammable": 4}), "burrowing": ("digging claws", {"sharp": 6, "hard": 5}),
              "long-legged": ("long bones", {"hard": 5, "dense": 3}), "glass-scaled": ("glass scales", {"sharp": 6, "hard": 5, "brittle": 5}),
              "plated": ("plates", {"hard": 7, "corrosive": 2}),
              "fast": ("sinew", {"fibrous": 5, "elastic": 6}),
              "finned": ("fins", {"elastic": 5, "waterproof": 5}), "four-legged": ("hide", {"soft": 4, "fibrous": 3}),
              "membrane-winged": ("wing membrane", {"elastic": 6, "waterproof": 4}), "spade-clawed": ("claws", {"sharp": 6, "hard": 5}),
              "blind-snouted": ("snout", {"hard": 4, "scented": 4}),
              "translucent": ("jelly", {"sticky": 5, "absorbent": 3, "numbing": 3}), "jelly-skinned": ("jelly", {"sticky": 6, "elastic": 3}),
              "spiral-shelled": ("shell", {"hard": 7, "resonant": 4, "dense": 5}), "glowing": ("glow-gland", {"glowing": 7, "conductive": 4}),
              "many-jointed": ("chitin", {"hard": 5, "sharp": 3, "brittle": 3}), "ring-mouthed": ("teeth", {"sharp": 7}),
              "stilt-legged": ("long bones", {"hard": 5, "elastic": 2, "dense": 4}), "fan-crested": ("crest", {"fibrous": 4, "scented": 3, "pigmented": 4}),
              "two-headed": ("horns", {"hard": 6, "sharp": 4, "dense": 4}), "tube-bodied": ("bladder", {"buoyant": 7, "waterproof": 4}),
              "floating": ("gas-sac", {"buoyant": 8}), "eyeless": ("feelers", {"resonant": 5, "conductive": 4}),
              "six-legged": ("hide", {"soft": 4, "warm": 4, "insulating": 3}), "long-necked": ("sinew", {"fibrous": 6, "elastic": 4}),
              "armoured": ("plates", {"hard": 7, "dense": 5}), "spiny": ("spines", {"sharp": 6, "toxic": 3, "numbing": 4}),
              "many-eyed": ("eyes", {"glowing": 3}), "long-tailed": ("tail sinew", {"elastic": 6}),
              "hunched": ("fat", {"flammable": 6, "warm": 3, "oily": 7}), "slender": ("sinew", {"fibrous": 5}), "horned": ("horn", {"hard": 6, "dense": 4})}
COAT_PARTS = {"blubber": ("blubber", {"oily": 7, "insulating": 6, "flammable": 4}),
              "quills": ("quills", {"sharp": 6, "insulating": 4}), "bark": ("bark-hide", {"hard": 5, "waterproof": 4}),
              "gas-bags": ("gas-bags", {"buoyant": 7}), "membranes": ("membranes", {"elastic": 6, "soft": 3}),
              "ribbed": ("ribbed hide", {"hard": 4, "elastic": 3}), "down": ("down", {"insulating": 7, "soft": 6}),
              "ridged": ("ridged skin", {"waterproof": 4, "elastic": 3}), "blood-vessels": ("crest", {"conductive": 3, "pigmented": 5}),
              "black shell": ("shell", {"hard": 7, "insulating": 3}), "waxy": ("wax", {"waterproof": 7, "oily": 4, "flammable": 3}),
              "salts": ("salt crust", {"corrosive": 4, "brittle": 5, "hard": 3}), "changes with": ("seasonal coat", {"insulating": 5, "soft": 5}),
              "hairs": ("fine hair", {"fibrous": 6, "soft": 5}),
              "glass": ("glass scales", {"sharp": 6, "hard": 4, "brittle": 4}), "colours": ("shifting skin", {"glowing": 4, "waterproof": 3, "pigmented": 6}),
              "chitin": ("chitin plates", {"hard": 6}), "feelers": ("feelers", {"resonant": 4}),
              "wet blue": ("slime", {"sticky": 6, "healing": 3, "corrosive": 4}), "bristles": ("bristles", {"sharp": 5, "fibrous": 3}),
              "lights": ("light organs", {"glowing": 7, "conductive": 3}), "moss": ("living moss", {"soft": 5, "healing": 4}),
              "spines": ("spines", {"sharp": 6}), "fur": ("fur", {"warm": 6, "soft": 4, "insulating": 6}), "hide": ("hide", {"waterproof": 4, "soft": 3}),
              "scales": ("scales", {"hard": 5, "waterproof": 4, "dense": 3}), "feathers": ("feathers", {"warm": 5, "buoyant": 3, "insulating": 5}),
              "plates": ("plates", {"hard": 7}), "skin": ("skin", {"waterproof": 4}),
              "wire": ("wire skin", {"conductive": 7, "elastic": 3}), "milky": ("glass panels", {"brittle": 6, "glowing": 3, "hard": 4})}


@dataclass(frozen=True)
class Material:
    id: str
    name: str  # "teal jelly-moss tips"
    source: str  # plant id or species id
    kind: str  # plant or animal
    props: dict[str, int] = field(default_factory=dict, hash=False, compare=False)

    def text(self) -> str:
        best = sorted(self.props.items(), key=lambda kv: -kv[1])
        return f"{self.name} ({', '.join(f'{p} {v}' for p, v in best)})"


def _add(props: dict[str, int], extra: dict[str, int]) -> None:
    for p, v in extra.items():
        props[p] = max(props.get(p, 0), v)


def _finish(props: dict[str, int], r) -> dict[str, int]:
    out = {}
    for p, v in props.items():
        out[p] = max(1, min(9, v + r.randint(-1, 2)))
    return dict(sorted(out.items(), key=lambda kv: -kv[1])[:5])


def _singular(word: str) -> str:
    if word.endswith(("ss", "us")):
        return word
    if word.endswith(("shes", "ches", "xes")):
        return word[:-2]
    if word.endswith("ies"):
        return word[:-3] + "y"
    return word.removesuffix("s")


def of_plant(seed: int, p: Plant) -> Material:
    r = rng.stream(seed, "material", p.id)
    props: dict[str, int] = {}
    _add(props, TEXTURE.get(p.texture, {}))
    _add(props, KIND.get(p.kind, {}))
    for word, extra in DOING.items():
        if word in p.trait:
            _add(props, extra)
    if p.colour in COLOUR:
        _add(props, {"pigmented": COLOUR[p.colour]})
    if p.edible:
        _add(props, {"nutritious": p.food + 1})
        if r.random() < 0.25:
            _add(props, {"healing": r.randint(3, 6)})
        if r.random() < 0.3:
            _add(props, {r.choice(["sweet", "fermentable"]): r.randint(3, 6)})
    else:
        _add(props, {"toxic": p.harm + 2, "bitter": 3})
        if p.harm >= 3 and r.random() < 0.4:
            _add(props, {"corrosive": r.randint(3, 6)})
    part = p.trait.split()[1]  # "their leaves glow ..." -> leaves
    plant = _singular(p.form.split()[-1])
    return Material(f"m:{p.id}", f"{p.colour} {plant} {part}", p.id, "plant", _finish(props, r))


def of_species(seed: int, s: Species) -> list[Material]:
    r = rng.stream(seed, "material", s.id)
    out = []
    for words, table in ((s.body, BODY_PARTS), (s.coat, COAT_PARTS)):
        for key, (part, props) in table.items():
            if key in words:
                out.append(Material(f"m:{s.id}:{part}", f"{s.body} {s.noun} {part}", s.id, "animal", _finish(dict(props), r)))
                break
    if getattr(s, "machine", False):  # M19: a machine gives parts, not meat
        out.append(Material(f"m:{s.id}:works", f"{s.noun}'s works", s.id, "animal", _finish({"conductive": 6, "hard": 4, "magnetic": 3}, r)))
    else:
        meat = {"nutritious": {"small": 3, "medium": 5, "large": 7}[s.size]}
        out.append(Material(f"m:{s.id}:meat", f"{s.body} {s.noun} meat", s.id, "animal", _finish(meat, r)))
    return out


# What the Ancients left in their ruins: things no plant or beast is made of.
ANCIENT = [("coil of Ancient wire", {"conductive": 8, "elastic": 3, "hard": 3}),
           ("lodestone shard", {"magnetic": 8, "dense": 6, "hard": 5}),
           ("pane of Ancient glass", {"hard": 5, "brittle": 6, "glowing": 2}),
           ("spent Ancient cell", {"conductive": 6, "corrosive": 5, "glowing": 4}),
           ("plate of Ancient metal", {"hard": 7, "dense": 7, "resonant": 5}),
           ("pot of Ancient grease", {"oily": 8, "waterproof": 5, "flammable": 4})]


def ancient(seed: int) -> list[Material]:
    r = rng.stream(seed, "material", "ancient")
    return [Material(f"m:ancient:{i}", name, "ancient", "ancient", _finish(dict(props), r)) for i, (name, props) in enumerate(ANCIENT)]


def planet_materials(seed: int, flora: list[Plant], species: list[Species]) -> list[Material]:
    out = [of_plant(seed, p) for p in flora]
    for s in species:
        if s.id != "machine":
            out += of_species(seed, s)
    return out
