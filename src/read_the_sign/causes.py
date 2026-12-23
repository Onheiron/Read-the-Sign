"""Why things are wrong (M12, Carlo: "more why and what, super deep"). A quest's problem is the last link of a chain of
causes the planet produced: a poisoned well because a toxic plant grows at its spring, because the grazers that kept it
down are gone, because a hunter took to their grounds. Every link is made of what the world really holds (its plants
and beasts and where they live, its rivers, its history, its folk) and can be found out: asked of the one person whose
role sees that part of the world (folk.py), or seen for yourself where its signs are.

A link may also be acted on: a way *at the root* of the problem. It needs the link known first, settles the problem
for good, and may settle other problems with it (a fallen bridge that starved a town). Mending only the symptom still
wins, but the cause stays, and the planet remembers that. Those who do not know a link believe something, often wrong.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from . import fluids, folk, inquiry, marks, people, perils, strange, timing, twists, works
from .questgen import CRAFT_GIVES, Act, Facts, Fix, Need, have
from .sim import history as sim_history

plural = marks.plural


@dataclass
class Link:
    question: str  # what you would want to know: "What has fouled the well of X?"
    text: str  # the answer, as you learn it
    sees: str  # what part of the world it is (folk.ROLES): who would know it
    look: str  # how to see it yourself: "Follow the water up to its spring"
    stat: str  # the stat for looking
    pos: tuple[int, int] | None  # where its signs are
    fix: Fix | None = None  # a way at the root
    also: list[tuple] = field(default_factory=list)  # other problems the root way settles too
    knower: folk.Person | None = None
    short: str = ""  # the cause in a few words, for the ending: "the vines at the spring"


# What those who do not know believe instead, by the kind of trouble.
RUMOURS = {
    "water": ["the {Q} cursed the water when they were last here", "the dead under the well are thirsty", "it is the sky ship: it came, and the water went bad",
              "it is a punishment: the town has been proud"],
    "sick": ["it is old age, and nothing will help", "someone of the {Q} wished it on them", "the sickness rides the wind from the ruins"],
    "beast": ["the beast is a ghost of the burned towns", "the {Q} drive it our way", "it has always been so, and always will"],
    "cold": ["the winters get worse because the young forget the old rites", "the far sun is dying"],
    "hunger": ["the {Q} hoard the grain", "the land is tired", "the harvest was cursed at the last moons' crossing"],
    "water-land": ["the river is angry", "the ground is sinking back to where it came from"],
    "old": ["the Ancients are waking, and nothing can be done", "the sky ship woke it", "it is the dead, talking"],
    "feud": ["the {Q} have always been liars and burners", "there is nothing to know: they burned it, and that is all"],
    "ways": ["the young do not care any more", "the {Q} want us gone"],
    "road": ["the hill moved because the {Q} dug under it", "nothing holds anything up any more"],
    "works": ["it is the price of the good life", "the {Q} foul our air to ruin our trade", "it is the weather, and it will pass"],
    "engine": ["it has gone mad, as engines do", "the {Q} have taken it over", "the old ones built it wrong, and it shows now"],
    "war": ["it is the ghost of the last war", "the {Q} keep it walking", "it guards something under the ruins"],
    "bell": ["the frost cracked it, as frost does", "the {Q} cursed it at the last market", "it is old, and bells die too"],
}
FAMILY = {"well": "water", "drought": "water", "fever": "sick", "herd": "sick", "beast": "beast", "nest": "beast", "last": "beast",
          "cold": "cold", "famine": "hunger", "course": "water-land", "marsh": "water-land", "flooded": "old", "dark": "old",
          "machine": "old", "map": "old", "eclipse": "old", "feud": "feud", "wedding": "feud", "rebuild": "feud", "tomb": "feud",
          "exile": "ways", "tongue": "ways", "bell": "bell", "swarm": "hunger", "migration": "hunger", "bridge": "road", "slide": "road",
          "smog": "works", "reactor": "works", "rogue": "engine", "warmachine": "war",
          "ore": "old", "lights": "old", "time": "old", "ice": "old", "message": "old", "works": "old", "cloud": "old", "crystal": "old"}


FAMILY.update(perils.FAMILY)
FAMILY.update(sim_history.FAMILY)  # M46: the stories of the years
FAMILY.update(twists.FAMILY)  # M23
FAMILY.update(inquiry.FAMILY)  # M24
FAMILY.update(works.FAMILY)  # M25
FAMILY.update(timing.FAMILY)  # M26
FAMILY.update(people.FAMILY)  # M27
FAMILY.update(strange.FAMILY)  # M28
FAMILY.update(fluids.FAMILY)  # M29


def plant(pl) -> str:
    return marks.tag("plant", pl.id, pl.short())


def beast(sp, many: bool = False) -> str:
    return marks.tag("animal", sp.id, plural(sp.short()) if many else sp.short())


class Chains:
    """Builds the chain of one problem from the facts of the planet."""

    def __init__(self, f: Facts, probs: list, r, lair) -> None:
        self.f, self.w, self.r, self.lair = f, f.world, r, lair
        self.keys = {pr.key for pr in probs}
        self.by_town = {}
        for pr in probs:
            self.by_town.setdefault(pr.place, []).append(pr)

    # -- what the land holds --
    def town(self, name: str):
        return next((t for t in self.f.towns if str(t.name) == str(name)), None)

    def settlement(self, name: str):
        return next((s for s in self.w.settlements if str(s.name) == str(name)), None)

    def grazers(self, biomes) -> list:
        return [s for s in self.f.species if s.temperament != "aggressive" and set(s.biomes) & set(biomes)]

    def hunters_of(self, sp) -> list:
        return [h for h in self.f.hunters if h.id != sp.id and set(h.biomes) & set(sp.biomes)]

    def spot(self, pl, near) -> tuple[int, int] | None:
        tiles = self.f.where.get(pl.id) or []
        return min(tiles, key=lambda t: (math.dist(t, near), t)) if tiles else None

    def plant_with(self, prop: str, near, n: int = 5):
        best = []
        for m in self.f.materials:
            if m.kind == "plant" and m.props.get(prop, 0) >= n:
                pl = next(p for p in self.f.flora if p.id == m.source)
                pos = self.spot(pl, near)
                if pos is not None:
                    best.append((math.dist(pos, near), pl.id, pl, pos))
        best.sort(key=lambda x: x[:2])
        return (best[0][2], best[0][3]) if best else (None, None)

    def material_of(self, sp):
        return next((m for m in self.f.materials if m.source == sp.id and not m.id.endswith(":meat")), None)

    def upstream(self, pos, steps: int = 4):
        """A river tile some way above the nearest one to pos, and the river."""
        tiles = [(math.dist(p, pos), p, rv) for p, rv in self.w.river_at.items()]
        if not tiles:
            return None, None
        _d, p, rv = min(tiles, key=lambda x: (x[0], x[1]))
        i = rv.path.index(p) if p in rv.path else 0
        return rv.path[max(0, i - steps)], rv

    def war_of(self, people: int):
        """The last burning in which this people was on either side: (burned settlement)."""
        fires = [s for s in self.w.settlements if s.fallen is not None and s.fallen_to is not None and people in (s.culture, s.fallen_to)]
        return max(fires, key=lambda s: s.fallen) if fires else None

    def other(self, p: int) -> int:
        n = len(self.f.peoples)
        return (p + 1) % n if n else p

    def P(self, p) -> str:
        return self.f.name(p) if p is not None and self.f.peoples else "locals"

    def person(self, sees: str, pos, people=None) -> folk.Person | None:
        return folk.knower(self.w, sees, pos, people, self.f.reach)

    # -- the chain --
    def chain(self, pr) -> list[Link]:
        rule = getattr(self, "c_" + pr.key[0], None)
        if rule is None and pr.key[0] in perils.CHAINS:  # Carlo's perils (perils.py)
            rule = lambda pr: perils.CHAINS[pr.key[0]](self, pr)
        links = [lk for lk in (rule(pr) if rule else []) if lk is not None]
        for lk in links:
            if lk.pos is not None and lk.pos not in self.f.reach:  # the signs are where you can walk to
                lk.pos = min(self.f.reach, key=lambda t: (math.dist(t, lk.pos), t))
            if lk.fix is not None and lk.fix.act.pos is not None and lk.fix.act.pos not in self.f.reach:
                lk.fix.act.pos = min(self.f.reach, key=lambda t: (math.dist(t, lk.fix.act.pos), t))
            if lk.knower is not None and lk.knower.pos not in self.f.reach:
                lk.knower = None
            pos = lk.pos or self.f.town_pos(pr.people or 0) or self.w.start
            lk.knower = lk.knower or self.person(lk.sees, pos, pr.people)
            lk.also = [k for k in lk.also if k in self.keys and k != pr.key]
        return links

    def c_well(self, pr):
        t = self.town(pr.key[1])
        toxic = [pl for pl in self.f.plants_near(t.pos, 3) if not pl.edible] if t else []
        if not toxic:
            return []
        pl = toxic[0]
        pos = self.spot(pl, t.pos)
        P = self.P(pr.people)
        first = Link(f"What has fouled the well of {t.name}?",
                     f"The {plant(pl)} grow thick where the water that feeds the well comes up, and their rot runs into it.",
                     "plants", "Follow the water up to where it rises", "Smell", pos,
                     Fix(f"Root the {plant(pl)} out where the water rises", "Vigor", Act("burn", f"the {pl.short()}", pos),
                         [Need("They grow back from the root unless the root burns.", have(("flammable", 5)))]),
                     short=f"the {plant(pl)} at the spring")
        out = [first]
        eaters = self.grazers(pl.biomes)
        if eaters:
            g = eaters[0]
            hunters = self.hunters_of(g)
            if hunters:
                h = hunters[0]
                why = f"since a {beast(h)} took to hunting their grounds, they keep away, and the {plant(pl)} have run wild"
                fix = Fix(f"Drive the {beast(h)} off the grounds of the {beast(g, True)}", "Courage", Act("scare", h.short(), self.lair(h)),
                          [Need(f"You must find where the {h.short()} lies up.", ("lair", h.id)),
                           Need("It will not run from anything less than a great noise.", have(("resonant", 5)))])
                also = [("beast", h.id, str(t.name))]
            else:
                m = self.material_of(g)
                why = (f"the {P} have hunted them for their {m.name.split()[-1]} for years, and the {plant(pl)} have run wild" if m
                       else f"they have moved away, and the {plant(pl)} have run wild")
                fix = Fix(f"Lead the {beast(g, True)} back to graze where the water rises", "Instinct", Act("lead", g.short(), pos),
                          [Need(f"You must find where the {g.short()} herds shelter now.", ("lair", g.id))])
                also = [("last", g.id)]
            out.append(Link(f"Why do the {plant(pl)} grow so thick there now?",
                            f"Herds of {beast(g, True)} used to crop them short; {why}.", "beasts",
                            f"Look for the old grounds of the {beast(g, True)}", "Instinct", self.lair(g) or pos, fix, also,
                            short=f"the {beast(g, True)} gone from the spring"))
        return out

    def c_drought(self, pr):
        t = self.town(pr.key[1])
        fire = self.war_of(pr.people) if pr.people is not None else None
        if t is None or fire is None:
            return []
        return [Link(f"Why does {t.name} have nothing stored against the dry season?",
                     f"The {self.P(pr.people)} kept great cisterns for the far sun's coming, but they were broken in the burning of {fire.name} "
                     f"in year {fire.fallen}, and nobody has mended them since.", "history",
                     f"Look for the old cisterns of {t.name}", "Perception", t.pos,
                     Fix(f"Mend the old cisterns of {t.name}", "Craft", Act("seal", "the cisterns", t.pos),
                         [Need("The cracks want a seal that keeps water in and sticks.", have(("waterproof", 5), ("sticky", 4)))]),
                     short="the broken cisterns")]

    def c_fever(self, pr):
        t = self.town(pr.key[1])
        toxic = [pl for pl in self.f.plants_near(t.pos, 4) if not pl.edible] if t else []
        if not toxic:
            return []
        pl = toxic[0]
        safe = [p for p in self.f.plants_near(t.pos, 6) if p.edible and p.layer == pl.layer]
        like = f"the {plant(safe[0])} that grow beside them" if safe else "the safe greens"
        P = self.P(pr.people)
        out = [Link(f"What is the fever of the elder of {t.name}?",
                    f"It is no fever: the elder ate {plant(pl)}, gathered by mistake for {like}.", "plants",
                    "Look at what the elder last ate", "Smell", t.pos,
                    Fix(f"Purge the {plant(pl)} out of the elder", "Intellect", Act("bring", "a purge", t.pos),
                        [Need("A purge is a little poison against a great one.", have(("toxic", 4)))]), short=f"the {plant(pl)}")]
        out.append(Link(f"How did the {plant(pl)} get into the elder's food?",
                        f"The young of the {P} gather now, and nobody taught them to tell the {plant(pl)} from {like}: the old gatherer died last winter.",
                        "history", f"Watch the young of {t.name} gathering", "Perception", self.spot(pl, t.pos) or t.pos,
                        Fix(f"Teach the young of {t.name} to tell the {plant(pl)} apart", "Presence", Act("talk", "the young", t.pos),
                            [Need("You must be sure of the plants yourself.", ("know", "safe food"))]), short="the untaught gatherers"))
        return out

    def c_herd(self, pr):
        t = self.town(pr.key[1])
        if t is None:
            return []
        toxic = [pl for pl in self.f.plants_near(t.pos, 5) if not pl.edible and pl.layer in ("ground", "shrub")]
        if not toxic:
            return []
        pl = toxic[0]
        pos = self.spot(pl, t.pos)
        out = [Link(f"What makes the herds of {t.name} sick?", f"The herds graze where {plant(pl)} have spread into the pasture; a little each day poisons them.",
                    "herds", "Walk the pastures and look at what they eat", "Perception", pos,
                    Fix(f"Fence the herds off the {plant(pl)}", "Craft", Act("build", "a fence", pos),
                        [Need("A fence needs hard posts and lashings.", have(("hard", 5), ("fibrous", 4)))]), short=f"the {plant(pl)} in the pasture")]
        Q = self.other(pr.people or 0)
        qt = self.f.towns_of(Q)
        if qt and Q != pr.people:
            out.append(Link(f"Why do the herds of {t.name} graze there at all?",
                            f"The good pastures belong to the {self.P(Q)} of {qt[0].name} since the last quarrel; the herds of {t.name} make do with the bad ones.",
                            "herds", "Ask along the old grazing paths", "Instinct", qt[0].pos,
                            Fix(f"Win back the old pastures from the {self.P(Q)}", "Presence", Act("talk", f"the {self.P(Q)}", qt[0].pos),
                                [Need(f"The {self.P(Q)} must trust you first.", ("trust", Q))]), short="the lost pastures"))
        return out

    def c_beast(self, pr):
        sp = next((s for s in self.f.species if s.id == pr.key[1]), None)
        t = self.town(pr.key[2])
        if sp is None or t is None:
            return []
        prey = [g for g in self.grazers(sp.biomes) if g.id != sp.id]
        if prey:
            g = prey[0]
            m = self.material_of(g)
            first = Link(f"Why does the {beast(sp)} come for the herds of {t.name}?",
                         f"The {beast(g, True)} it used to hunt have grown scarce in the {' and the '.join(sp.biomes[:2])}; hungry, it comes for the herds.",
                         "beasts", "Read the old kills out in the wild", "Perception", self.lair(g) or self.lair(sp),
                         Fix(f"Leave kills for the {beast(sp)} out where it used to hunt", "Instinct", Act("lure", sp.short(), self.lair(sp)),
                             [Need(f"You must know where the {sp.short()} lies up.", ("lair", sp.id)),
                              Need("A kill left out must smell strong enough to draw it.", have(("scented", 4)))]),
                         short=f"the {beast(sp)}'s lost prey")
            P = self.P(pr.people)
            why = f"for their {m.name.split()[-1]}" if m else "for meat"
            second = Link(f"Why are the {beast(g, True)} so few?", f"The {P} of {t.name} have hunted them {why}, more each year as the town grew.",
                          "beasts", f"Count the {beast(g, True)} at their grounds", "Instinct", self.lair(g),
                          Fix(f"Make the {P} spare the {beast(g, True)}", "Presence", Act("talk", str(t.name), t.pos),
                              [Need(f"The {P} must trust you first.", ("trust", pr.people or 0))]), [("last", g.id)],
                          short=f"the {beast(g, True)} overhunted")
            return [first, second]
        s = self.settlement(t.name)
        if s is None or not s.founded:
            return []
        return [Link(f"Why does the {beast(sp)} keep to {t.name}?",
                     f"{t.name} was founded in year {s.founded} on the {beast(sp)}'s old grounds, and the {beast(sp, True)} never gave them up.",
                     "history", "Look for the old dens around the town", "Perception", self.lair(sp) or t.pos,
                     Fix(f"Give the {beast(sp)} back a ground of its own", "Instinct", Act("lead", sp.short(), self.lair(sp)),
                         [Need(f"You must know where the {sp.short()} lies up.", ("lair", sp.id))]), short="the old grounds")]

    def c_nest(self, pr):
        sp = next((s for s in self.f.species if s.id == pr.key[1]), None)
        t = self.town(pr.key[2])
        s = self.settlement(t.name) if t else None
        if sp is None or s is None:
            return []
        return [Link(f"Why did the {beast(sp, True)} nest under {t.name}?",
                     f"The cellars under {t.name} were left empty after the town shrank; warm, dark and quiet, they are a den the {beast(sp, True)} could not pass by.",
                     "history", "Go round the empty houses and look for the way in", "Hearing", t.pos,
                     Fix("Fill the empty cellars so nothing can den there", "Endurance", Act("seal", "the cellars", t.pos),
                         [Need("You need something hard to fill them with.", have(("hard", 5)))]), short="the empty cellars")]

    def c_last(self, pr):
        g = next((s for s in self.f.species if s.id == pr.key[1]), None)
        if g is None:
            return []
        m = self.material_of(g)
        p = pr.people or 0
        c = self.f.peoples[p] if self.f.peoples else None
        t = (self.f.towns_of(p) or self.f.towns or [None])[0]
        if m is None or c is None or t is None:
            return []
        part = m.name.split()[-1]
        shared = [k for k in CRAFT_GIVES.get(c.craft, []) if k in m.props]
        if shared:
            prop = shared[0]
            return [Link(f"Why are the {beast(g, True)} hunted so hard?",
                         f"The {c.name} need their {part} for their {c.craft}: nothing else they know is as {prop}.",
                         "craft", f"Watch the {c.name} make their {c.craft}", "Craft", t.pos,
                         Fix(f"Show the {c.name} something else as {prop} for their {c.craft}", "Craft", Act("bring", "another material", t.pos),
                             [Need(f"It must be as {prop} as what they take from the {g.short()}.", have((prop, 5)))]), short="the craft that needs them")]
        worth = self.f.values(p)
        return [Link(f"Why are the {beast(g, True)} hunted so hard?",
                     f"The {c.name} trade their {part} far and wide: nothing else they have fetches as much at market.",
                     "roads", f"Watch what the {c.name} sell at market", "Perception", t.pos,
                     Fix(f"Find the {c.name} something else worth trading", "Presence", Act("trade", "another good", t.pos),
                         [Need(f"It must be worth as much: the {c.name} prize what is {worth}.", have((worth, 5)))]), short="the trade in their bodies")]

    def c_cold(self, pr):
        t = self.town(pr.key[1])
        s = self.settlement(t.name) if t else None
        if s is None:
            return []
        pl, pos = self.plant_with("flammable", t.pos, 6)
        fix = (Fix(f"Show the {self.P(pr.people)} where the {plant(pl)} grow", "Instinct", Act("lead", "the woodcutters", pos))
               if pl is not None else None)
        return [Link(f"Why can {t.name} not keep warm?",
                     f"The woods round {t.name} were cut down as the town grew, from year {s.founded} on; now the {self.P(pr.people)} burn dung, and too little of it."
                     + (f" Nobody has thought of the {plant(pl)} further out: they burn long." if pl is not None else ""),
                     "craft", f"Look at the stumps on the land round {t.name}", "Perception", t.pos, fix, short="the woods cut down")]

    def c_famine(self, pr):
        t = self.town(pr.key[1])
        if t is None:
            return []
        for k in self.keys:  # another trouble starving it
            if k[0] == "bridge":
                b = [q for q in next(rv for rv in self.w.rivers if rv.name == k[1]).path if q in self.w.roads]
                if b and t.pos in self.f.cost and math.dist(b[0], t.pos) <= 16:
                    return [Link(f"Why are the stores of {t.name} empty?",
                                 f"Grain came to {t.name} by the road over the {k[1]}; since the bridge fell, no cart has come.", "roads",
                                 "Walk the road out to the river", "Perception", b[0],
                                 Fix(f"Get the carts over the {k[1]} again", "Craft", Act("build", "the bridge", b[0]),
                                     [Need("Beams must be hard, lashings strong.", have(("hard", 5), ("fibrous", 5)))]), [k], short="the fallen bridge")]
            if k[0] == "beast" and k[2] == str(t.name):
                sp = next((s for s in self.f.species if s.id == k[1]), None)
                if sp is not None:
                    return [Link(f"Why are the stores of {t.name} empty?",
                                 f"The {beast(sp)} has taken so many of the herds that the {self.P(pr.people)} ate their winter stores to live.",
                                 "herds", "Count the empty pens", "Perception", t.pos, None, [k], short=f"the {beast(sp)}")]
        pests = [s for s in self.grazers(self.f.near(t.pos, 4)) if s.size == "small"]
        crops = [p for p in self.f.plants_near(t.pos, 4) if p.edible]
        if pests and crops:
            sp, pl = pests[0], crops[0]
            return [Link(f"Why did the harvest of {t.name} fail?", f"Swarms of {beast(sp, True)} ate the {plant(pl)} the {self.P(pr.people)} grow, in the field, before the harvest.",
                         "herds", "Look over the stripped fields", "Perception", self.spot(pl, t.pos) or t.pos,
                         Fix(f"Ring the fields of {t.name} with snares", "Craft", Act("trap", sp.short(), t.pos),
                             [Need("Snares want a cord that holds.", have(("fibrous", 5)))]), short=f"the {beast(sp, True)}")]
        return []

    def c_course(self, pr):
        t = self.town(pr.key[1])
        if t is None:
            return []
        up, rv = self.upstream(t.pos, 5)
        if up is None:
            return []
        pl, _pos = self.plant_with("fibrous", up, 5)
        out = [Link(f"Why did the river leave {t.name}?", f"A slide came down into the {rv.name} upstream and pushed it out of its bed.", "water",
                    f"Walk up the {rv.name} to where it turned", "Perception", up,
                    Fix(f"Clear the slide out of the {rv.name}", "Vigor", Act("dig", "the slide", up),
                        [Need("The rocks want a hard tool.", have(("hard", 6)))]), short="the slide upstream")]
        if pl is not None:
            out.append(Link("Why did the slope come down?", f"The slopes above the {rv.name} were stripped bare; nothing held them when the rain came.",
                            "water", "Look at the bare slopes", "Perception", up,
                            Fix(f"Plant {plant(pl)} on the bare slope to hold it", "Craft", Act("plant", pl.short(), up),
                                [Need("Young shoots need something that keeps the wet in.", have(("absorbent", 4)))]),
                            [("slide", str(t.name))], short="the bare slopes"))
        return out

    def c_marsh(self, pr):
        t = self.town(pr.key[1])
        if t is None:
            return []
        water = [p for p in self.f.flora if p.layer == "water" and self.spot(p, t.pos)]
        if not water:
            return []
        pl = water[0]
        pos = self.spot(pl, t.pos)
        return [Link(f"Why does the marsh grow towards {t.name}?", f"The {plant(pl)} have choked the stream that drained the marsh; the water has nowhere to go but up.",
                     "water", "Follow the marsh to where it should drain", "Perception", pos,
                     Fix(f"Cut the outflow free of the {plant(pl)}", "Agility", Act("dig", "the outflow", pos),
                         [Need("The stems are tough: you need an edge.", have(("sharp", 5)))]), short=f"the {plant(pl)} in the outflow")]

    def c_slide(self, pr):
        t = self.town(pr.key[1])
        if t is None:
            return []
        pl, _pos = self.plant_with("fibrous", t.pos, 5)
        return [Link(f"Why did the hill come down on the road to {t.name}?",
                     f"The slopes above the road were cut bare for the timber of {t.name}, and nothing held them in the rains.",
                     "roads", "Look at the slope above the slide", "Perception", t.pos,
                     Fix(f"Plant {plant(pl)} on the bare slope", "Craft", Act("plant", pl.short(), t.pos)) if pl is not None else None,
                     short="the bare slopes")]

    def c_bridge(self, pr):
        rv = next((x for x in self.w.rivers if x.name == pr.key[1]), None)
        if rv is None:
            return []
        b = next((q for q in rv.path if q in self.w.roads), rv.path[len(rv.path) // 2])
        up = rv.path[max(0, rv.path.index(b) - 5)] if b in rv.path else b
        return [Link(f"What brought the bridge over the {rv.name} down?",
                     f"Driftwood jammed upstream in the {rv.name} and held back the spring flood; when the jam broke, the water took the bridge.",
                     "water", f"Walk up the {rv.name} and look at its banks", "Perception", up,
                     Fix("Clear the jam upstream before the next flood", "Vigor", Act("dig", "the jam", up),
                         [Need("You need a blade to cut the tangle loose.", have(("sharp", 5)))]), short="the jam upstream")]

    def c_bell(self, pr):
        t = self.town(pr.key[1])
        if t is None:
            return []
        smiths = [p for p in folk.at(self.w, t.pos) if p.role in ("smith", "trader")]
        if not smiths:
            return []
        cul = smiths[0]
        return [Link(f"How did the bell of {t.name} crack?",
                     f"Not in the frost: {cul.name}, the {cul.job}, struck it in the night, to sell {t.name} a new one.", "history",
                     "Look at the crack closely", "Perception", t.pos,
                     Fix(f"Shame {cul.name} into recasting the bell", "Presence", Act("talk", str(cul.name), t.pos),
                         [Need(f"Nobody in {t.name} will believe a stranger against one of their own.", ("trust", pr.people or 0))]),
                     knower=next((p for p in folk.at(self.w, t.pos) if p.role == "keeper" and p is not cul), None),
                     short=f"{cul.name}'s greed")]

    def c_exile(self, pr):
        t = self.town(pr.key[1])
        if t is None:
            return []
        here = [p for p in folk.at(self.w, t.pos) if p.role != "elder"]
        if not here:
            return []
        guilty = here[-1]
        return [Link(f"What did the exile of {t.name} do?",
                     f"Nothing: it was {guilty.name}, the {guilty.job}, who broke the shrine of {t.name}, and let the exile take the blame.",
                     "history", f"Look at the broken shrine of {t.name}", "Intellect", t.pos,
                     Fix("Bring the truth before the whole town", "Presence", Act("talk", str(t.name), t.pos),
                         [Need(f"The {self.P(pr.people)} must trust you over one of their own.", ("trust", pr.people or 0))]),
                     short=f"{guilty.name}'s lie")]

    def c_tongue(self, pr):
        p = pr.key[1]
        q = self.other(p)
        own, other = self.f.towns_of(p), self.f.towns_of(q)
        if not own or not other or p == q:
            return []
        return [Link(f"Why do the young of the {self.P(p)} speak the {self.P(q)} tongue?",
                     f"Every market worth the walk is in {other[0].name}, a town of the {self.P(q)}; the young go there to trade, and come back speaking it.",
                     "roads", f"Listen to the young of {own[0].name} on the way to market", "Hearing", own[0].pos,
                     Fix(f"Bring a market back to {own[0].name}", "Presence", Act("trade", "a market", own[0].pos),
                         [Need("Traders will come only for something worth the walk.", have((self.f.values(q), 5)))]), short="the far market")]

    def _fire_truth(self, a: int, b: int, pr):
        fires = [s for s in self.w.settlements if s.fallen is not None and {s.culture, s.fallen_to} == {a, b}]
        if not fires:
            return []
        fire = max(fires, key=lambda s: s.fallen)
        burners, burned = self.P(fire.fallen_to), self.P(fire.culture)
        earlier = [s for s in fires if s.fallen < fire.fallen and s.fallen_to == fire.culture]
        if earlier:
            e = earlier[-1]
            text = (f"The {burners} burned {fire.name} in year {fire.fallen}, but they did not start it: in year {e.fallen} the {burned} had burned {e.name}, "
                    f"and the {burned} have never said so to their young.")
            fix = Fix(f"Have the {burned} own the burning of {e.name}", "Empathy", Act("talk", f"the {burned}", self.f.town_pos(fire.culture)),
                      [Need(f"The {burned} will not hear it from a stranger.", ("trust", fire.culture))])
            short = f"the old burning of {e.name}"
        else:
            text = (f"Nobody burned {fire.name}: the fire began in its granary in a dry summer, the year the {burners} came to trade. "
                    f"The {burned} blamed the strangers, and fought them.")
            fix = Fix(f"Show both peoples the old granary of {fire.name}", "Presence", Act("search", str(fire.name), fire.pos),
                      [Need(f"The {burners} must trust you enough to come.", ("trust", fire.fallen_to))])
            short = f"the granary fire of {fire.name}"
        return [Link(f"What really happened at {fire.name}?", text, "history", f"Search the ashes of {fire.name}", "Intellect", fire.pos, fix,
                     [k for k in self.keys if k[0] in ("feud", "wedding") and set(k[1:]) == {a, b}], short=short)]

    def c_feud(self, pr):
        return self._fire_truth(pr.key[1], pr.key[2], pr)

    def c_wedding(self, pr):
        return self._fire_truth(pr.key[1], pr.key[2], pr)

    def c_rebuild(self, pr):
        s = self.settlement(pr.key[1])
        if s is None:
            return []
        tomb = ("tomb", str(s.name))
        return [Link(f"Why have the {self.P(s.culture)} never rebuilt {s.name}?",
                     f"Nobody builds where the dead lie unburied: the dead of {s.name} were never laid to rest after year {s.fallen}.", "history",
                     f"Walk the ruins of {s.name}", "Perception", s.pos,
                     Fix(f"Lay the dead of {s.name} to rest first", "Calm", Act("tend", "the dead", s.pos),
                         [Need("The rites need something sweet-smelling.", have(("scented", 5)))]), [tomb], short="the unburied dead")]

    def c_tomb(self, pr):
        s = self.settlement(pr.key[1])
        if s is None:
            return []
        diggers = [h for h in self.f.hunters if set(h.biomes) & self.f.near(s.pos, 3)]
        if diggers:
            h = diggers[0]
            return [Link(f"Who broke the tombs of {s.name}?", f"No robber: a {beast(h)} digs into the soft graves at night, after the bones.",
                         "beasts", "Look at the marks on the broken tombs", "Perception", s.pos,
                         Fix(f"Keep the {beast(h)} from the tombs for good", "Courage", Act("scare", h.short(), s.pos),
                             [Need(f"You must know where the {h.short()} comes from.", ("lair", h.id))]), short=f"the {beast(h)}")]
        q = s.fallen_to if s.fallen_to is not None else self.other(s.culture)
        return [Link(f"Who broke the tombs of {s.name}?", f"Young {self.P(q)} broke them, looking for the {self.f.peoples[s.culture].craft} buried with the dead.",
                     "history", "Look at what is missing from the tombs", "Intellect", s.pos,
                     Fix(f"Make the {self.P(q)} give back what they took", "Presence", Act("talk", f"the {self.P(q)}", self.f.town_pos(q)),
                         [Need(f"The {self.P(q)} must trust you first.", ("trust", q))]), short="the robbers")]

    def c_flooded(self, pr):
        rn = next((x for x in self.f.ancient if str(x.name) == str(pr.key[1])), None)
        if rn is None:
            return []
        up, rv = self.upstream(rn.pos, 2)
        if up is None:
            return []
        return [Link(f"How did the water get into {rn.name}?", f"The bank of the {rv.name} gave way above the ruin, and the river has run into the halls ever since.",
                     "water", f"Walk the bank of the {rv.name} above the ruin", "Perception", up,
                     Fix(f"Wall off the breach in the bank of the {rv.name}", "Craft", Act("build", "a wall", up),
                         [Need("The wall must be hard and keep water out.", have(("hard", 5), ("waterproof", 4)))]), short="the broken bank")]

    def c_machine(self, pr):
        rn = next((x for x in self.f.ancient if str(x.name) == str(pr.key[1])), None)
        if rn is None or not self.f.towns:
            return []
        t = self.f.nearest(self.f.towns, rn.pos)
        thieves = [p for p in folk.at(self.w, t.pos) if p.role in ("trader", "smith")] or folk.at(self.w, t.pos)
        if not thieves:
            return []
        th = thieves[0]
        return [Link(f"What woke the machine under {rn.name}?",
                     f"{th.name}, the {th.job} of {t.name}, took a glowing piece out of it to sell; it has been trying to mend itself ever since.",
                     "roads", "Look for what is missing in the machine", "Intellect", rn.pos,
                     Fix(f"Buy the piece back from {th.name} and set it back", "Presence", Act("trade", "the piece", t.pos),
                         [Need(f"{th.name} will not give it up for nothing: they want something {th.want}.", have((th.want, 5)))]),
                     short="the stolen piece")]

    # -- M18: the troubles of a people's age --
    def _fall(self):
        past = getattr(self.w.planet, "genesis", None) if self.w.planet is not None else None
        return next((e for e in past.eras if e.kind == "fall"), None) if past is not None else None

    def _folk(self, t, *roles):
        here = folk.at(self.w, t.pos)
        return next((p for r in roles for p in here if p.role == r), here[0] if here else None)

    def c_smog(self, pr):
        t = self.town(pr.key[1])
        if t is None:
            return []
        p = pr.people if pr.people is not None else 0
        pl, pos = self.plant_with("toxic", t.pos, 4)
        out = []
        if pl is not None:
            out.append(Link(f"What poisons the air of {t.name}?",
                            f"The works of {t.name} burn {plant(pl)}, because they grow everywhere and cost nothing: it is their smoke that poisons, not the fire.",
                            "craft", f"Watch what goes into the fires of {t.name}", "Smell", t.pos,
                            Fix(f"Dig out the {plant(pl)} the works feed on, so they must burn something else", "Endurance", Act("dig", f"the {pl.short()}", pos),
                                [Need("Their roots go deep: you need a hard, sharp tool.", have(("hard", 5), ("sharp", 4)))]),
                            short=f"the {plant(pl)} in the fires"))
        if len(self.f.peoples) >= 2:
            q = self.other(p)
            craft = self.f.peoples[p].craft
            road = self.f.road_near(t.pos) or t.pos
            out.append(Link(f"Why do the works of {t.name} never stop?",
                            f"The {self.P(q)} buy all the {craft} that {t.name} can make, and pay by the cartload: the fires burn day and night to keep up.",
                            "roads", f"Count the carts on the road out of {t.name}", "Perception", road,
                            Fix(f"Get the {self.P(q)} to buy less {craft}, and pay more for it", "Presence", Act("trade", "a fairer price", self.f.town_pos(q)),
                                [Need(f"The {self.P(q)} bargain only with friends.", ("trust", q))]),
                            short=f"the trade with the {self.P(q)}"))
        return out

    def c_reactor(self, pr):
        t = self.town(pr.key[1])
        if t is None:
            return []
        p = pr.people if pr.people is not None else 0
        c = self.f.peoples[p]
        fall = self._fall()
        if c.peak > c.tech:
            what = fall.title.lower() if fall is not None else "the fall of the old world"
            return [Link(f"Why does the power-house of {t.name} leak?",
                         f"Nobody has known how to tend it since {what}: its cooling channels have silted up, and the core runs hot.",
                         "history", "Look at the cooling channels of the power-house", "Intellect", t.pos,
                         Fix("Clear the silted cooling channels", "Endurance", Act("dig", "the channels", t.pos),
                             [Need("The silt has set like stone: you need a hard, sharp tool.", have(("hard", 6), ("sharp", 4)))]),
                         short="the silted channels")]
        eng = self._folk(t, "smith", "trader")
        if eng is None:
            return []
        return [Link(f"Why does the power-house of {t.name} leak?",
                     f"{eng.name}, the {eng.job} who tends it, cut the cooling to run it harder and sell the power on; it has been cracking ever since.",
                     "craft", "Look at the cooling channels of the power-house", "Intellect", t.pos,
                     Fix(f"Make {eng.name} open the cooling again", "Presence", Act("talk", eng.name, t.pos),
                         [Need(f"{eng.name} will not lose the money for nothing: they want something {eng.want}.", have((eng.want, 5)))]),
                     short="the cooling cut to sell the power")]

    def c_rogue(self, pr):
        t = self.town(pr.key[1])
        if t is None:
            return []
        p = pr.people if pr.people is not None else 0
        fall = self._fall()
        if fall is not None and self.w.planet.genesis.fall == "engines":
            why = f"It is one of the engines of {fall.title.lower()}: it was never told the revolt was over, and it still counts its makers as enemies."
        else:
            why = f"It was told to keep {t.name} safe, and it has worked out that the {self.P(p)} are what endangers {t.name} most."
        return [Link(f"Why has the engine of {t.name} turned on the {self.P(p)}?", why, "lore",
                     f"Read what it writes to itself on the walls of {t.name}", "Intellect", t.pos,
                     Fix("Rewrite the order it was given", "Intellect", Act("mend", "its order", t.pos),
                         [Need("Its order is kept in its lines: you need something that carries a current, and something that rings true.",
                               have(("conductive", 6), ("resonant", 4)))]),
                     short="the order it was given")]

    def c_warmachine(self, pr):
        t = self.town(pr.key[1])
        if t is None:
            return []
        p = pr.people if pr.people is not None else 0
        fire, fall = self.war_of(p), self._fall()
        if fall is not None and self.w.planet.genesis.fall == "war":
            why = f"It is left from {fall.title.lower()}: its masters died, and nobody ever told it the war was over."
        elif fire is not None:
            why = f"It was set loose in the burning of {fire.name}, in year {fire.fallen}: its masters died, and nobody ever told it the war was over."
        else:
            return []
        ruin = self.f.nearest(self.f.ancient, t.pos) if self.f.ancient else None
        post = ruin.pos if ruin is not None else t.pos
        where = f"in {ruin.name}" if ruin is not None else "in the old works"
        return [Link(f"Who left the war engine walking near {t.name}?", why, "history",
                     "Find where it goes back to at night", "Instinct", post,
                     Fix(f"Find its masters' post {where} and send the end of the war from there", "Memory", Act("read", "the masters' post", post),
                         [Need("The old post is deep and dark: you need a light.", have(("glowing", 4))),
                          Need("It answers only to its makers' words.", ("know", "the makers' words"))]),
                     short="a war nobody ended")]

    # -- M19: why a dead world is as it is (mysteries.py); nobody is left to ask: you see for yourself --
    def _ruin(self, name):
        return next((x for x in self.f.ancient + self.f.stones if str(x.name) == str(name)), None)

    def c_ore(self, pr):
        gone = getattr(self.w, "gone", None)
        lm = self._ruin(pr.key[1])
        if gone is not None and self.f.ancient:
            rn = self.f.ancient[0]
            return [Link(f"Why is there {pr.key[0] and 'it'} here at all?",
                         f"The {gone.name} mined it here; their workings still run under {rn.name}, and some of what they dug never left.",
                         "history", f"Look for the {gone.name} workings in {rn.name}", "Perception", rn.pos,
                         Fix(f"Take what the {gone.name} had already dug, from their stores under {rn.name}", "Courage", Act("search", rn.name, rn.pos),
                             [Need("Their stores are deep and dark: you need a light.", have(("glowing", 4)))]),
                         short="their old workings")]
        pos = lm.pos if lm is not None else None
        return [Link("Why is there any of it here?", "A stone from the sky struck here long ago; what it carried is still in the rock round the crater.",
                     "history", "Read the rocks round the old crater", "Intellect", pos, None, short="a stone from the sky")]

    def c_lights(self, pr):
        lm = self._ruin(pr.key[1])
        return [Link("What are the lights?", "They gather where the field brings the star's wind down into the air; each knot of them holds itself "
                     "together by its own charge, and comes back to where it was first struck.", "history",
                     "Watch where the lights come down to the ground", "Perception", lm.pos if lm else None, None, short="the star's wind")]

    def c_time(self, pr):
        rn = self._ruin(pr.key[1])
        gone = getattr(self.w, "gone", None)
        if rn is None or gone is None:
            return []
        return [Link(f"What makes time drift at {rn.name}?",
                     f"An engine of the {gone.name} still turns under {rn.name}: it was built to hold something still, and it holds time a little with it.",
                     "history", f"Follow the hum down under {rn.name}", "Hearing", rn.pos,
                     Fix(f"Go down to the engine under {rn.name} and turn it off", "Courage", Act("mend", "the engine", rn.pos),
                         [Need("Its controls are in their signs.", ("know", "the Ancient word"))]), short="an engine that holds things still")]

    def c_ice(self, pr):
        lm = self._ruin(pr.key[1])
        return [Link("What sings under the ice?", "Far down there is water still, kept liquid by the heat of the core; something moves in it, "
                     "and the ice carries its voice.", "history", "Lay your ear to the ice where it is thinnest", "Hearing", lm.pos if lm else None,
                     None, short="a sea under the ice")]

    def c_message(self, pr):
        gone = getattr(self.w, "gone", None)
        g = self.w.planet.genesis
        death = next((e for e in g.eras if e.kind == "death"), None)
        if gone is None or death is None:
            return []
        rn = self._ruin(pr.key[1])
        return [Link(f"Why did the {gone.name} leave a message", f"They knew their world was dying: {marks.lower(death.text)} "
                     "They wrote down who they had been, for whoever came after.", "history",
                     f"Read the walls round the message in {rn.name}" if rn else "Read the walls", "Intellect", rn.pos if rn else None,
                     None, short="a world they knew was dying")]

    def c_works(self, pr):
        rn = self._ruin(pr.key[1])
        gone = getattr(self.w, "gone", None)
        if rn is None or gone is None:
            return []
        return [Link("Why do the machines go on?", f"Their last order was to build shelter for the {gone.name} until every one of them was safe. "
                     "None of them is left to be safe.", "history", f"Read the orders on the works of {rn.name}", "Intellect", rn.pos,
                     Fix("Show them that the last of their makers is dead", "Empathy", Act("talk", "the machines", rn.pos),
                         [Need("They answer only in their makers' signs.", ("know", "the Ancient word"))]), short="an order nobody can finish")]

    def c_cloud(self, pr):
        lm = self._ruin(pr.key[1])
        return [Link("What is the cloud?", "Patterns of charge in the deep air, older than the rocks under it; it has been thinking about the same "
                     "thing for a very long time, and it has noticed you.", "history", "Watch the flickers until you see them repeat", "Calm",
                     lm.pos if lm else None, None, short="a thought in the air")]

    def c_crystal(self, pr):
        lm = self._ruin(pr.key[1])
        return [Link("What makes the crystals grow?", "Heat comes up through the rock; the crystals grow along it, split, and their pieces "
                     "start again wherever they fall: nothing else in them is alive.", "history", "Trace where the warm ground runs", "Instinct",
                     lm.pos if lm else None, None, short="the heat in the rock")]

    def c_dark(self, pr):
        rn = next((x for x in self.f.ancient if str(x.name) == str(pr.key[1])), None)
        if rn is None:
            return []
        p = pr.people if pr.people is not None else 0
        return [Link(f"Why do the peoples keep away from {rn.name}?",
                     f"The {self.P(p)} sealed its lower door long ago, after the calling first began; their songs say the door opens to a word, not a hand.",
                     "lore", f"Look at the seal on the lower door of {rn.name}", "Intellect", rn.pos, None, short="the sealed door")]

    def c_map(self, pr):
        st = next((x for x in self.f.stones if str(x.name) == str(pr.key[1])), None)
        if st is None or not self.f.towns:
            return []
        t = self.f.nearest(self.f.towns, st.pos)
        p = pr.people or 0
        return [Link(f"Was the worn half of {st.name} ever copied?",
                     f"Yes: a keeper of the {self.P(p)} copied it onto a hide before it wore away, and the hide is still kept in {t.name}.",
                     "lore", f"Look for old rubbings on {st.name}", "Perception", st.pos,
                     Fix(f"Read the old copy kept in {t.name}", "Intellect", Act("read", "the hide", t.pos),
                         [Need(f"The {self.P(p)} show it only to friends.", ("trust", p))]), short="the old copy")]

    def c_eclipse(self, pr):
        t = self.town(pr.key[1])
        if t is None:
            return []
        p = pr.people or 0
        return [Link(f"What happened at {t.name} the last time the moons ate the sun?",
                     f"The keepers of the {self.P(p)} sang the eclipse song and lit the town, and nobody ran; then the last keeper died without teaching it.",
                     "lore", "Look for the old lamp-stands round the square", "Perception", t.pos,
                     Fix("Sing them the eclipse song again", "Presence", Act("talk", str(t.name), t.pos),
                         [Need("The song is in their old tongue.", ("know", f"tongue:{p}"))]), short="the forgotten song")]


    def c_swarm(self, pr):
        sp = next((s for s in self.f.species if s.id == pr.key[1]), None)
        t = self.town(pr.key[2])
        if sp is None or t is None:
            return []
        hunters = [h for h in self.f.species if h.id in self.f.eco.ways[sp.id].eaten_by]
        if not hunters:
            return []
        h = hunters[0]
        m = self.material_of(h)
        P = self.P(pr.people)
        why = f"the {P} have hunted them for their {m.name.split()[-1]}" if m else f"the {P} have hunted them out"
        return [Link(f"Why are there so many {beast(sp, True)} this year?",
                     f"The {beast(h, True)} that kept them down have grown few: {why}, and nothing else eats the {beast(sp, True)}.",
                     "beasts", f"Look for the old grounds of the {beast(h, True)}", "Instinct", self.lair(h) or t.pos,
                     Fix(f"Make the {P} spare the {beast(h, True)}", "Presence", Act("talk", str(t.name), t.pos),
                         [Need(f"The {P} must trust you first.", ("trust", pr.people or 0))]), short=f"the {beast(h, True)} hunted out")]

    def c_migration(self, pr):
        sp = next((s for s in self.f.species if s.id == pr.key[1]), None)
        t = self.town(pr.key[2])
        herd = next((h for h in self.f.herds if h.species == pr.key[1] and h.away is not None), None)
        if sp is None or t is None or herd is None:
            return []
        mid = ((herd.home[0] + herd.away[0]) // 2, (herd.home[1] + herd.away[1]) // 2)
        hunters = [h for h in self.f.hunters if ("animal", sp.id) in self.f.eco.ways[h.id].eats]
        if hunters:
            h = hunters[0]
            return [Link(f"Why have the {beast(sp, True)} not come back?",
                         f"A {beast(h)} has made its lair on the way the {beast(sp, True)} walk between their grounds; the herds will not pass it.",
                         "herds", "Walk the herds' way and read what is on it", "Perception", mid,
                         Fix(f"Drive the {beast(h)} off the herds' way", "Courage", Act("scare", h.short(), mid),
                             [Need(f"You must find where the {h.short()} lies up.", ("lair", h.id)),
                              Need("It will not run from anything less than a great noise.", have(("resonant", 5)))]),
                         [("beast", h.id, str(t.name))], short=f"the {beast(h)} on the herds' way")]
        road = next((q for q in self.w.roads if math.dist(q, mid) <= 4), None)
        if road is None:
            return []
        return [Link(f"Why have the {beast(sp, True)} not come back?",
                     f"The road cuts across the way the {beast(sp, True)} walk between their grounds; the carts frighten them, and they will not cross.",
                     "herds", "Walk the herds' way and read what is on it", "Perception", road,
                     Fix("Show the herds a way round the road", "Instinct", Act("lead", sp.short(), road),
                         [Need(f"You must find where the {sp.short()} are now.", ("lair", sp.id))]), short="the road across their way")]


def chain(f: Facts, pr, probs: list, r, lair) -> list[Link]:
    return Chains(f, probs, r, lair).chain(pr)


def belief(world, person: folk.Person, pr, links: list[Link], r, who: folk.Person | None = None) -> str:
    """What a person says when asked about the problem: the link they know, else what they believe, and who would know
    (`who`: the one to send you to, by default whoever knows the first link)."""
    known = [lk for lk in links if lk.knower is not None and lk.knower.id == person.id]
    if known:
        return known[0].text
    fam = FAMILY.get(pr.key[0], "ways")
    n = len(world.cultures)
    q = world.cultures[(person.people + 1) % n].name if n else "strangers"
    options = RUMOURS[fam]
    said = options[(r.randrange(len(options)) + int(person.id.rsplit(":", 1)[-1])) % len(options)].format(Q=q)  # neighbours differ
    who = who or next((lk.knower for lk in links if lk.knower is not None), None)
    ask = f" If anyone knows better, it is {who.label()}." if who is not None and who.id != person.id else ""
    return f"\"{marks.cap(said)}.\"{ask}"
