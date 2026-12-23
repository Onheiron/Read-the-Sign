"""M37 requirements and preparation (Carlo, 2026-12-23: "every SOLVE is a slot machine; you can succeed without even the
basic requirements"; the plan in `docs/gameplay-rehaul.md`, sections C and D).

**Requirements are hard.** No "Try it anyway" (`saga.generate` keeps it only for a great work, whose missing parts make
it worse). A thing a way needs is not "done" because something that fits rode in your pack: you choose what to use when
you try (`choices`), how well it fits is a bonus (`fit`), and it is used up when the way works (`spend`).

**A failure bars a way, it does not end it.** An ordinary failure bars the way until something has changed: you bring
a better thing, you prepare, someone helps (`block`, `barred`: a way is open again once what you bring beats what you
brought). Only an epic failure closes it for good.

**You prepare before you try.** At a step you can spend hours or goodwill for a bonus that lasts until you try
(`options`, `bonus`): look it over and work out how it is best done, ask the folk how they would go about it, call on
a people's goodwill. Every try says the exact number it needs on the d20 (`need`).

**A failure can be pushed through, at a price.** When a try fails (not an epic failure), you may pay to get through
after all: health, or money (`bargain`).
"""

from __future__ import annotations

from . import features, marks

PREPS = {  # kind: label, hours, bonus
    "study": ("Look it over and work out how it is best done", 3, 2),
    "ask": ("Ask the folk here how they would go about it", 2, 2),
    "goodwill": ("Call on the goodwill of the {P} (it costs you some of it)", 1, 3),
}


def on() -> bool:
    return features.enabled("prep")


def need(stat: int, bonus: int) -> int:
    """The number the d20 must show to get through (degree 2 or better)."""
    from .cycle import DC

    return max(1, DC - 1 - 2 * stat - bonus)


# --- what you use ------------------------------------------------------------------------------------
def fit(mats: list[dict], reqs) -> int:
    """How well things meet a need: +1 when they just do, up to +4 when they are much more than enough."""
    margin = min(max(m["props"].get(p, 0) for m in mats) - n for p, n in reqs)
    return 1 + min(3, max(0, margin) // 2)


MUCH, MUCH_WORDS = 3, "a lot of it"  # a need that says it wants a lot of it: so many helpings of one kind


def choices(inventory: list[dict], reqs, much: int = 1, job: str = "") -> list[list[dict]]:
    """What in your pack could meet a need: each thing that does alone, else pairs; the best first, at most three.
    A need for a lot of something takes `much` helpings of one kind, never a handful. M43: a thing whose body will not do
    the job (`matter.unfit`: too small, too heavy, no grip, no sheet) is left out, however good its qualities."""
    from . import matter

    mats = [i for i in inventory if i.get("id") == "material" and not matter.unfit(i, job)]
    alone = [[m] for m in mats if all(m["props"].get(p, 0) >= n for p, n in reqs)]
    if much > 1:
        kinds: dict = {}
        for (m,) in alone:
            kinds.setdefault(m["name"], []).append(m)
        out = [ms[:much] for ms in kinds.values() if len(ms) >= much]
        out.sort(key=lambda ms: -fit(ms, reqs))
        return out[:3]
    out = alone
    if not out and len(reqs) == 2:
        a = [m for m in mats if m["props"].get(reqs[0][0], 0) >= reqs[0][1]]
        b = [m for m in mats if m["props"].get(reqs[1][0], 0) >= reqs[1][1]]
        out = [[x, y] for x in a for y in b if x is not y]
    out.sort(key=lambda ms: -fit(ms, reqs))
    seen, kept = set(), []
    for ms in out:
        key = tuple(m["name"] for m in ms)
        if key not in seen:
            seen.add(key)
            kept.append(ms)
    return kept[:3]


def names(mats: list[dict]) -> str:
    if len(mats) > 1 and len({m["name"] for m in mats}) == 1:  # so many helpings of one kind
        return f"{len(mats)} {mats[0]['name']}"
    return " and the ".join(m["name"] for m in mats)


def spend(state, mats: list[dict]) -> None:
    for m in mats:
        for i, it in enumerate(state.inventory):
            if it is m:
                del state.inventory[i]
                break


# --- barred ways ----------------------------------------------------------------------------------------
def _key(nid: int, i: int) -> str:
    return f"barred:{nid}:{i}:"


def block(state, nid: int, i: int, bonus: int) -> None:
    state.knowledge[:] = [k for k in state.knowledge if not k.startswith(_key(nid, i))]
    state.knowledge.append(f"{_key(nid, i)}{bonus}")


def barred(state, nid: int, i: int) -> int | None:
    """The bonus you had when this way failed, or None if it is not barred."""
    head = _key(nid, i)
    for k in state.knowledge:
        if k.startswith(head):
            return int(k[len(head):])
    return None


def unbar(state, nid: int, i: int) -> None:
    state.knowledge[:] = [k for k in state.knowledge if not k.startswith(_key(nid, i))]


# --- preparing --------------------------------------------------------------------------------------------
def bonus(state, nid: int) -> int:
    return sum(PREPS[k.split(":")[2]][2] for k in state.knowledge if k.startswith(f"prep:{nid}:"))


def clear(state, nid: int) -> None:
    state.knowledge[:] = [k for k in state.knowledge if not k.startswith(f"prep:{nid}:")]


def options(scene, node) -> list:
    """The ways to prepare for a step here, each once until you try."""
    from . import deeds
    from .cycle import EncounterScene, Option, challenge

    st = scene.state
    out = []
    lm = scene.world.landmarks.get(tuple(scene.pos))
    idx = scene.nearest_people(scene.pos) if hasattr(scene, "nearest_people") else None
    for kind, (label, hours, plus) in PREPS.items():
        if f"prep:{node.id}:{kind}" in st.knowledge:
            continue
        if kind == "ask" and (lm is None or lm.kind not in ("village", "town")):
            continue
        if kind == "goodwill":
            if idx is None or deeds.standing(st, idx) < 1:
                continue
            label = label.format(P=scene.world.cultures[idx].name)

        def run(_d: int, kind=kind, hours=hours, plus=plus, idx=idx):
            st.turn += hours
            st.knowledge.append(f"prep:{node.id}:{kind}")
            if kind == "goodwill" and idx is not None:
                deeds.shift(st, idx, -1)
            scene.write(f"You are better placed now: +{plus} when you try.")
            return EncounterScene(st, scene.write, scene, challenge(scene, node))

        out.append(Option(f"Prepare: {label} ({hours}h, +{plus})", None, run))
    return out


# --- a price to push a failure through --------------------------------------------------------------------
def bargain(scene, play, node, i: int, settle):
    """A try has failed: pay to get through after all, or let it go (`settle(d)` resolves the try with that degree)."""
    from . import economy
    from .cycle import Encounter, EncounterScene, Option

    st = scene.state
    cost = max(2, scene.character.hp_max // 4)
    opts = []
    if st.hp > cost + 1:
        def body(_d: int):
            st.hp -= cost
            scene.write(f"You push through it with everything you have, and it costs you: you are hurt ({cost} health).")
            return settle(2)

        opts.append(Option(f"Push through, whatever it costs your body (-{cost} health)", None, body))
    idx = scene.nearest_people(scene.pos) if hasattr(scene, "nearest_people") else None
    if idx is not None:
        c = scene.world.cultures[idx]
        price = 6 + 3 * node.depth
        if economy.can_pay(scene.world, st, c, price):
            def pay(_d: int):
                economy.spend(scene.world, st, c, price)
                scene.write("Money opens what the try could not.")
                return settle(2)

            opts.append(Option(f"Pay what it takes ({marks.plain(economy.money(c, price))})", None, pay))
    if not opts:
        return None
    from . import forward

    helper = forward._helper(scene, node) if forward.on() else None
    if helper is not None:  # M40: someone saw it, and could show you how
        town = scene.world.landmarks.get(tuple(helper.pos))
        opts.append(Option(f"Let it go: {helper.name} saw it, and could show you how in {town.name if town else 'their town'}",
                           None, lambda _d: settle(1)))
    else:
        opts.append(Option("Let it go: the way is barred until something changes", None, lambda _d: settle(1)))
    enc = Encounter("It is slipping away", "It has not worked, but it is not lost yet. You could still get it through, at a price.",
                    opts, kind="")
    return EncounterScene(st, scene.write, scene, enc)
