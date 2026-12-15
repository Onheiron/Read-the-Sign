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
         "toxic", "healing", "nutritious", "warm", "cold", "soft", "absorbent", "elastic"]

TEXTURE = {"glassy": {"hard": 5, "sharp": 4}, "waxy": {"waterproof": 5, "flammable": 4}, "velvety": {"soft": 6},
           "brittle": {"flammable": 3, "hard": 2}, "rubbery": {"elastic": 6, "buoyant": 3}, "spongy": {"absorbent": 6, "buoyant": 4},
           "scaled": {"hard": 4, "waterproof": 4}, "hairy": {"fibrous": 5, "warm": 3}, "slick": {"waterproof": 5},
           "papery": {"flammable": 6, "buoyant": 2}, "knobbled": {"hard": 5}}
KIND = {"trees": {"hard": 4, "buoyant": 3}, "fungi": {"absorbent": 3}, "spires": {"hard": 6, "resonant": 3},
        "towers": {"hard": 5}, "palms": {"fibrous": 4, "buoyant": 4}, "reeds": {"buoyant": 5, "fibrous": 3},
        "sponges": {"absorbent": 6}, "pines": {"flammable": 5, "hard": 3}, "grass": {"fibrous": 5}, "moss": {"soft": 4, "absorbent": 4},
        "weed": {"fibrous": 3, "elastic": 3}, "clover": {"nutritious": 2}, "flowers": {"scented": 5}, "vines": {"fibrous": 5, "elastic": 4},
        "bushes": {"flammable": 3}, "cacti": {"sharp": 5}, "shrubs": {"fibrous": 3}, "plants": {"absorbent": 3},
        "lichen": {"healing": 2}, "ferns": {"soft": 3}, "pads": {"buoyant": 6}, "roots": {"fibrous": 4}}
DOING = {"glow": {"glowing": 6}, "hum": {"resonant": 6}, "chime": {"resonant": 7}, "click": {"resonant": 4},
         "rattle": {"resonant": 4}, "whistle": {"resonant": 5}, "smell": {"scented": 6}, "sticky": {"sticky": 7},
         "sap": {"sticky": 6}, "resin": {"sticky": 5, "scented": 4, "flammable": 3}, "warm": {"warm": 6},
         "cold as ice": {"cold": 7}, "spark": {"flammable": 6}, "stinging": {"toxic": 5}, "dust": {"absorbent": 3},
         "steam": {"warm": 5}, "drip": {"healing": 3}, "salt": {"healing": 2, "nutritious": 2}, "pepper": {"scented": 5}}
# What an animal is made of: (part, properties) by words of its body and coat.
BODY_PARTS = {"translucent": ("jelly", {"sticky": 5, "absorbent": 3}), "jelly-skinned": ("jelly", {"sticky": 6, "elastic": 3}),
              "spiral-shelled": ("shell", {"hard": 7, "resonant": 4}), "glowing": ("glow-gland", {"glowing": 7}),
              "many-jointed": ("chitin", {"hard": 5, "sharp": 3}), "ring-mouthed": ("teeth", {"sharp": 7}),
              "stilt-legged": ("long bones", {"hard": 5, "elastic": 2}), "fan-crested": ("crest", {"fibrous": 4, "scented": 3}),
              "two-headed": ("horns", {"hard": 6, "sharp": 4}), "tube-bodied": ("bladder", {"buoyant": 7, "waterproof": 4}),
              "floating": ("gas-sac", {"buoyant": 8}), "eyeless": ("feelers", {"resonant": 5}),
              "six-legged": ("hide", {"soft": 4, "warm": 4}), "long-necked": ("sinew", {"fibrous": 6, "elastic": 4}),
              "armoured": ("plates", {"hard": 7}), "spiny": ("spines", {"sharp": 6, "toxic": 3}),
              "many-eyed": ("eyes", {"glowing": 3}), "long-tailed": ("tail sinew", {"elastic": 6}),
              "hunched": ("fat", {"flammable": 6, "warm": 3}), "slender": ("sinew", {"fibrous": 5}), "horned": ("horn", {"hard": 6})}
COAT_PARTS = {"glass": ("glass scales", {"sharp": 6, "hard": 4}), "colours": ("shifting skin", {"glowing": 4, "waterproof": 3}),
              "chitin": ("chitin plates", {"hard": 6}), "feelers": ("feelers", {"resonant": 4}),
              "wet blue": ("slime", {"sticky": 6, "healing": 3}), "bristles": ("bristles", {"sharp": 5, "fibrous": 3}),
              "lights": ("light organs", {"glowing": 7}), "moss": ("living moss", {"soft": 5, "healing": 4}),
              "spines": ("spines", {"sharp": 6}), "fur": ("fur", {"warm": 6, "soft": 4}), "hide": ("hide", {"waterproof": 4, "soft": 3}),
              "scales": ("scales", {"hard": 5, "waterproof": 4}), "feathers": ("feathers", {"warm": 5, "buoyant": 3}),
              "plates": ("plates", {"hard": 7}), "skin": ("skin", {"waterproof": 4})}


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
    return dict(sorted(out.items(), key=lambda kv: -kv[1])[:4])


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
    if p.edible:
        _add(props, {"nutritious": p.food + 1})
        if r.random() < 0.25:
            _add(props, {"healing": r.randint(3, 6)})
    else:
        _add(props, {"toxic": p.harm + 2})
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
    meat = {"nutritious": {"small": 3, "medium": 5, "large": 7}[s.size]}
    out.append(Material(f"m:{s.id}:meat", f"{s.body} {s.noun} meat", s.id, "animal", _finish(meat, r)))
    return out


def planet_materials(seed: int, flora: list[Plant], species: list[Species]) -> list[Material]:
    out = [of_plant(seed, p) for p in flora]
    for s in species:
        if s.id != "machine":
            out += of_species(seed, s)
    return out
