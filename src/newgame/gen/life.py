"""Life: the plants and beasts of a site, where they grow and live, and what eats what.

Plants are made from a form (tree, reed, moss...), leaves coloured by the star's light and
what they bear; each grows in patches of its kinds of land. Beasts are made from a body
(legs, covering, a feature), a size and a diet; grazers and browsers eat the plants of
their land, hunters the beasts no bigger than them that share it, scavengers what is left.
Herds have homes: each is an entity in the world store, with how many there are.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from ..core.rng import stream
from ..core.store import Store
from ..data import life as D
from . import biomes as B
from .land import Land
from .noise import fbm
from .tongue import Namer

PLANTS = 24
SIZE_ORDER = ("small", "medium", "large")


@dataclass
class Life:
    plants: list[str]            # plant ids, in the order of ``grows``
    grows: np.ndarray            # [plant, y, x]: it grows there
    showy: np.ndarray            # [y, x, 2]: the two plants you notice on a tile, as indexes (-1: none)

    def on(self, x: int, y: int) -> list[str]:
        return [self.plants[i] for i in self.showy[y, x] if i >= 0]


def _plants(seed: int, land: Land, store: Store, star: str, name: Namer) -> Life:
    rng = stream(seed, "life", "plants")
    present = {B.BIOMES[b].name for b in np.unique(land.biome)}
    forms = [f for f, (_, biomes, *_r) in D.PLANT_FORMS.items() if present & set(biomes)]
    ids: list[str] = []
    masks = []
    weights = []
    n = land.w
    for i in range(PLANTS):
        form = forms[i % len(forms)] if i < len(forms) else rng.choice(forms)
        nouns, biomes, layer, bears = D.PLANT_FORMS[form]
        here = [b for b in biomes if b in present]
        chosen = tuple(rng.sample(here, min(len(here), rng.randint(1, 3))))
        fruit = rng.choice(bears)
        food = rng.choices(("good", "poison", "none"), weights=(5, 3, 2))[0]
        pid = store.new("plant", name=name(cap=False), form=form, noun=rng.choice(nouns), layer=layer, biomes=chosen,
                        leaf=rng.choice(D.LEAVES[form]), colour=rng.choice(D.LEAF_COLOUR[star]),
                        bloom=rng.choice(D.BLOOMS) if form not in ("grass", "moss", "reed") else "",
                        bears=fruit, food=food, fruits=rng.choice(("spring", "summer", "autumn")),
                        tall=layer == "canopy")
        codes = [B.CODE[b] for b in chosen]
        patch = fbm(n, n, seed, "life", "patch", i, scale=rng.uniform(5, 14), octaves=3)
        mask = np.isin(land.biome, codes) & (patch > rng.uniform(0.35, 0.6))
        ids.append(pid)
        masks.append(mask)
        weights.append((2.0 if layer == "canopy" else 1.0) + rng.random())
    grows = np.array(masks)
    _healers(seed, store, ids, grows)
    score = grows * np.array(weights)[:, None, None]
    order = np.argsort(-score, axis=0)[:2]
    top = np.take_along_axis(score, order, axis=0)
    showy = np.where(top > 0, order, -1).transpose(1, 2, 0).astype(np.int16)
    return Life(ids, grows, showy)


HEALING_FORMS = ("herb", "moss", "shrub", "reed", "succulent", "grass")


def _healers(seed: int, store: Store, ids: list[str], grows: np.ndarray) -> None:
    """Some plants that are no poison ease a fever; at least two, of those that grow here at all."""
    rng = stream(seed, "life", "heals")
    can = [i for i, p in enumerate(ids) if store.get(p, "form") in HEALING_FORMS and store.get(p, "food") != "poison"
           and grows[i].sum() >= 6]
    chosen = [i for i in can if rng.random() < 0.25]
    for i in rng.sample(can, len(can)):
        if len(chosen) >= 2:
            break
        if i not in chosen:
            chosen.append(i)
    for i, p in enumerate(ids):
        store.set(p, "heals", "fever" if i in chosen else "")


def _beasts(seed: int, land: Land, store: Store, life: Life, name: Namer) -> None:
    rng = stream(seed, "life", "beasts")
    present = {B.BIOMES[b].name for b in np.unique(land.biome)}
    counts = {B.BIOMES[b].name: int((land.biome == b).sum()) for b in np.unique(land.biome)}
    made: list[str] = []
    for diet, k in D.SPECIES.items():
        lands, _groups = D.DIETS[diet]
        for _ in range(k):
            size = rng.choice(SIZE_ORDER)
            if lands is None:
                prey = [s for s in made if store.get(s, "diet") in ("grazer", "browser")]
                pool = sorted({b for s in prey for b in store.get(s, "biomes")})
            else:
                pool = [b for b in lands if b in present and counts.get(b, 0) > 30]
            if not pool:
                continue
            biomes = tuple(rng.sample(pool, min(len(pool), rng.randint(2, 3))))
            sid = store.new("species", name=name(cap=False), diet=diet, size=size, legs=rng.choice(D.LEGS),
                            cover=rng.choice(D.COVER), feature=rng.choice(D.FEATURE), biomes=biomes,
                            temper=rng.choice(D.TEMPER[diet]), active=rng.choice(D.ACTIVE),
                            breeds=rng.choice(("spring", "summer", "autumn")), eats=())
            made.append(sid)
    # what eats what
    for sid in made:
        diet, size = store.get(sid, "diet"), store.get(sid, "size")
        mine = set(store.get(sid, "biomes"))
        if diet in ("grazer", "browser"):
            layers = ("ground", "shrub", "water") if diet == "grazer" else ("shrub", "canopy")
            food = [p for p in life.plants if store.get(p, "layer") in layers and mine & set(store.get(p, "biomes"))]
            eats = tuple(rng.sample(food, min(len(food), 3)))
        elif diet == "hunter":
            prey = [s for s in made if store.get(s, "diet") in ("grazer", "browser")
                    and SIZE_ORDER.index(store.get(s, "size")) <= SIZE_ORDER.index(size)
                    and mine & set(store.get(s, "biomes"))]
            eats = tuple(rng.sample(prey, min(len(prey), 3)))
        else:
            eats = ("carrion",)
        store.set(sid, "eats", eats)
    # herds, each with a home
    taken: list[tuple[int, int]] = []
    for sid in made:
        codes = [B.CODE[b] for b in store.get(sid, "biomes")]
        tiles = np.argwhere(np.isin(land.biome, codes) & (land.water == 0))
        if not len(tiles):
            continue
        size, diet = store.get(sid, "size"), store.get(sid, "diet")
        lo, hi = D.DIETS[diet][1][size]
        wanted = D.HERDS[size] if diet in ("grazer", "browser") else max(1, D.HERDS[size] // 2)
        order = rng.sample(range(len(tiles)), min(len(tiles), 400))
        for j in order:
            if wanted <= 0:
                break
            y, x = (int(v) for v in tiles[j])
            if any(max(abs(x - a), abs(y - b)) < 5 for a, b in taken):
                continue
            taken.append((x, y))
            store.new("herd", species=sid, x=x, y=y, home_x=x, home_y=y, count=rng.randint(lo, hi))
            wanted -= 1


def build(seed: int, land: Land, store: Store, star: str, name: Namer) -> Life:
    life = _plants(seed, land, store, star, name)
    _beasts(seed, land, store, life, name)
    return life


def awake(active: str, period: str) -> bool:
    return period in {"day": ("dawn", "day"), "night": ("dusk", "night"), "dusk": ("dawn", "dusk")}[active]
