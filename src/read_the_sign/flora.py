"""Procedural flora: a few dozen plants per planet, growing in patches.

Each plant belongs to a layer (the canopy of woods, the ground cover, the
shrubs of dry land, the lichens of rock, the plants of the water), grows in
some biomes, and is common in some regions and absent from others: two
woods of the same planet can be made of different trees. Each has a look,
one thing you notice when you first see it close, and whether it feeds you
or makes you sick. You only know which by eating it, or by being told.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

from . import rng
from .noise import value_noise

# (form, the word for its kind once you know its name)
FORMS = {
    "canopy": [("stalk-trees", "trees"), ("umbrella fungi", "fungi"), ("crystal spires", "spires"), ("coral towers", "towers"),
               ("bladder-palms", "palms"), ("fan-trees", "trees"), ("rib-trees", "trees"), ("spiral trunks", "trees"),
               ("giant glass reeds", "reeds"), ("pillar-sponges", "sponges"), ("web-trees", "trees"), ("bell-trees", "trees"),
               ("lantern-trees", "trees"), ("knot-pines", "pines")],
    "ground": [("filaments", "grass"), ("moss-tufts", "moss"), ("bead-grass", "grass"), ("ribbon-weed", "weed"),
               ("jelly-moss", "moss"), ("wire-grass", "grass"), ("feather-reeds", "reeds"), ("star-clover", "clover"),
               ("bubble-moss", "moss"), ("hair-grass", "grass"), ("scale-weed", "weed"), ("cup-flowers", "flowers"),
               ("thread-vines", "vines"), ("button-fungi", "fungi")],
    "shrub": [("thorn-balls", "bushes"), ("stone-flowers", "flowers"), ("salt-bushes", "bushes"), ("whip-cacti", "cacti"),
              ("husk-bushes", "bushes"), ("pod-shrubs", "shrubs"), ("claw-bushes", "bushes"), ("bottle-plants", "plants")],
    "rock": [("lichen plates", "lichen"), ("rock-blisters", "lichen"), ("frost-ferns", "ferns"), ("crust-moss", "moss"),
             ("glass-lichen", "lichen"), ("vein-moss", "moss")],
    "water": [("bladder-reeds", "reeds"), ("float-pads", "pads"), ("stilt-roots", "roots"), ("drift-weed", "weed")],
}
COUNTS = {"canopy": 10, "ground": 12, "shrub": 7, "rock": 5, "water": 4}
LAYER_BIOMES = {
    "canopy": ["forest", "jungle", "taiga", "mangrove", "savanna"],
    "ground": ["grassland", "tundra", "swamp", "hills", "forest", "jungle", "taiga", "savanna"],
    "shrub": ["desert", "beach", "hills", "tundra", "grassland", "savanna", "badlands"],
    "rock": ["mountain", "peak", "hills", "badlands", "glacier"],
    "water": ["swamp", "mangrove"],
}
TEXTURES = ["glassy", "waxy", "velvety", "brittle", "rubbery", "spongy", "scaled", "hairy", "slick", "papery", "knobbled"]
COLOURS = ["violet", "rust-red", "bone-white", "teal", "amber", "black", "silver", "indigo", "ochre", "pale green",
           "scarlet", "blue", "grey-green", "gold", "copper", "pink"]
# A plant's one striking trait is built from a part and what it does, so no two plants of a planet share one.
PARTS = ["leaves", "stems", "tips", "roots", "spines", "caps", "pods", "fronds", "seed-heads", "husks", "veins", "edges"]
DOINGS = ["glow faintly in the shade", "curl away from your hand", "hum when the wind drops", "smell of hot metal",
          "leak a bright, sticky sap", "turn slowly to follow you", "click softly against each other", "are warm to the touch",
          "shed a glittering dust", "pulse slowly, as if breathing", "change colour as you pass", "are cold as ice",
          "chime when they knock together", "crawl with tiny six-legged things", "split open to show seeds like eyes",
          "steam faintly in the cold", "rattle like dry bones", "ooze a sweet-smelling resin", "shiver at loud sounds",
          "are sticky with something that tastes of salt", "spark when you brush them", "fold up flat at your shadow",
          "drip a slow, silver water", "whistle in the wind", "are covered in fine, stinging hairs", "taste of pepper on the air"]
PATCH_CELL = 9


@dataclass(frozen=True)
class Plant:
    id: str
    index: int
    layer: str
    form: str
    kind: str  # the word for what it is once named: trees, moss, grass ...
    texture: str
    colour: str
    trait: str
    biomes: tuple[str, ...]
    edible: bool
    food: int  # food points when eaten
    harm: int  # health lost if it is poison

    def look(self) -> str:
        return f"{self.texture} {self.colour} {self.form}"

    def short(self) -> str:
        return f"{self.colour} {self.form}"


@lru_cache(maxsize=8)
def _generate(seed: int, biomes: tuple[str, ...], scale: int = 1, look: tuple = ()) -> tuple[Plant, ...]:
    """`look` (genesis.plant_look): the colours a planet's plants wear against their star, the forms its gravity, air
    and chemistry favour, the textures of their stuff. Most plants follow it; a few do not."""
    r = rng.stream(seed, "flora2")
    colours, liked, textures = look or ((), (), ())
    out: list[Plant] = []
    traits = [f"their {part} {doing}" for part in PARTS for doing in DOINGS]
    r.shuffle(traits)
    for layer, n in COUNTS.items():
        n *= scale
        options = [b for b in LAYER_BIOMES[layer] if b in biomes] or LAYER_BIOMES[layer][:1]
        forms = r.sample(FORMS[layer], k=min(n, len(FORMS[layer])))
        if liked:  # the forms its world favours come first
            forms.sort(key=lambda f: f[0] not in liked)
        for i in range(n):
            form, kind = forms[i % len(forms)]
            edible = r.random() < 0.6
            out.append(Plant(
                id=f"p{len(out)}", index=len(out), layer=layer, form=form, kind=kind,
                texture=r.choice(textures) if textures and r.random() < 0.6 else r.choice(TEXTURES),
                colour=r.choice(colours) if colours and r.random() < 0.75 else r.choice(COLOURS), trait=traits[len(out)],
                biomes=tuple(r.sample(options, k=min(len(options), r.randint(1, 3)))),
                edible=edible, food=r.randint(3, 5), harm=0 if edible else r.randint(2, 5),
            ))
    return tuple(out)


def generate_flora(world) -> list[Plant]:
    """The plants of a world. On a site of the star system: those of its planet that grow in the site's land (the
    planet's plants are twice as many as an island's, spread over every land; two sites alike share many)."""
    biomes = tuple(sorted({b for row in world.biome for b in row}))
    site = getattr(world, "site", None)
    if site is None:
        return list(_generate(world.seed, biomes))
    every = tuple(sorted({b for bs in LAYER_BIOMES.values() for b in bs}))
    past = site.body.genesis
    if not site.peoples and past.life < 4:  # a dead world (M19): nothing grows; crystals may, as if they lived
        return [p for p in _crystals(site.body.seed, every) if set(p.biomes) & set(biomes)] if past.strange == "crystal" else []
    from .genesis import plant_look

    look = plant_look(site.body.genesis)
    look = tuple(tuple(x) for x in look) if look else ()
    return [p for p in _generate(site.body.seed, every, 2, look) if set(p.biomes) & set(biomes)]


CRYSTALS = {"canopy": [("crystal spires", "spires"), ("glass trees", "trees"), ("salt pillars", "pillars")],
            "ground": [("needle-beds", "needles"), ("crystal frost", "frost"), ("glass moss", "moss"), ("bead-crystals", "crystals")],
            "shrub": [("geode clusters", "geodes"), ("quartz bushes", "bushes"), ("splinter-fans", "fans")],
            "rock": [("crystal crusts", "crusts"), ("rime-lattices", "lattices")], "water": [("salt rafts", "rafts")]}
CRYSTAL_TRAITS = ["chime when the wind moves them", "grow a hair's breadth while you watch", "glow when the suns go down",
                  "split along clean lines when touched", "hum in the heat of the day", "leave seeds of themselves in your boot-prints",
                  "turn slowly to face the light", "crack and mend in the cold of the night", "are warm inside, cold outside",
                  "ring like a bell when struck", "bleed a bright salt when broken", "carry a spark from tip to tip"]


CRYSTAL_FORMS = frozenset(f for forms in CRYSTALS.values() for f, _k in forms)


def is_crystal(p: Plant) -> bool:
    """M19: a crystal that grows on a dead world: no seasons, no flowers, no fruit."""
    return p.form in CRYSTAL_FORMS


@lru_cache(maxsize=4)
def _crystals(seed: int, biomes: tuple[str, ...]) -> tuple[Plant, ...]:
    """M19: crystals that grow and seed on a dead world. Nothing in them feeds you; their edges cut."""
    r = rng.stream(seed, "crystals")
    out: list[Plant] = []
    for layer, forms in CRYSTALS.items():
        options = [b for b in LAYER_BIOMES[layer] if b in biomes] or LAYER_BIOMES[layer][:1]
        for form, kind in forms:
            out.append(Plant(f"p{len(out)}", len(out), layer, form, kind, r.choice(["glassy", "brittle", "scaled", "knobbled"]),
                             r.choice(COLOURS), f"their {r.choice(['tips', 'edges', 'veins', 'faces'])} {r.choice(CRYSTAL_TRAITS)}",
                             tuple(r.sample(options, k=min(len(options), r.randint(1, 3)))), False, 0, r.randint(1, 3)))
    return tuple(out)


@lru_cache(maxsize=4)
def _patches(seed: int, indices: tuple[int, ...], width: int, height: int) -> dict:
    return {i: value_noise(seed, f"flora{i}", width, height, PATCH_CELL) for i in indices}


def dominant(world, flora: list[Plant], tile: tuple[int, int], layer: str, rank: int = 0) -> Plant | None:
    """The plant of a layer that covers a tile (rank 1 = the next most common)."""
    x, y = tile
    biome = world.biome_at(x, y)
    fits = [p for p in flora if p.layer == layer and biome in p.biomes]
    if not fits:
        return None
    patches = _patches(world.seed, tuple(p.index for p in flora), world.width, world.height)
    fits.sort(key=lambda p: -patches[p.index][y][x])
    return fits[rank] if rank < len(fits) else None


def growing(world, flora: list[Plant], tile: tuple[int, int]) -> list[Plant]:
    """The plants you can find on a tile: the main ones of each layer."""
    out = []
    for layer in COUNTS:
        for rank in (0, 1):
            p = dominant(world, flora, tile, layer, rank)
            if p and p not in out:
                out.append(p)
    return out
