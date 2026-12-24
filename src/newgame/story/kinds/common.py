"""What every kind of trouble may ask: finding someone, gathering a plant, hunting, a favour,
and the one fact shared by many: where a herd beds down."""

from __future__ import annotations

import math

from ...core.known import Known, Source
from ..quest import Dnf, Quest, Step, carried
from ..registry import Fact, Rule, deed, fact, rule

GROUND_REACH = 12       # a hunter knows the grounds this many tiles round their town
BEAST_LOOKS = ("name", "size", "legs", "cover", "feature", "active")


def used(world, item: object, q: Quest) -> bool:
    """A thing you got and already gave or used for this quest counts as got."""
    return any(e.roles.get("item") == item and e.data.get("quest") == q.id for e in world.deeds)


def spot(known: Known, sid: str, xy: tuple[int, int], what: str, of: str, said: Source) -> str:
    known.learn(sid, "kind", "spot", said)
    known.learn(sid, "type", what, said)
    known.learn(sid, "of", of, said)
    known.learn(sid, "x", int(xy[0]), said)
    known.learn(sid, "y", int(xy[1]), said)
    return sid


def learn_place(world, known: Known, place: str, said: Source) -> None:
    for attr in ("name", "type", "x", "y", "size", "height", "seen_by"):
        known.learn(place, attr, world.store.get(place, attr), said)
    known.learn(place, "kind", "place", said)


@rule
class Meet(Rule):
    name = "meet"
    says = ("person",)

    def cast(self, b, args, after: Dnf) -> Dnf:
        return b.meet(str(b.role(args[0])), after)

    def done(self, world, known, q, s: Step) -> bool:
        return bool(known.get(s.roles["person"], "met"))


@rule
class Gather(Rule):
    """A plant gathered where it grows (made by ``have_thing``)."""
    name = "gather"
    says = ("amount",)

    def done(self, world, known, q, s: Step) -> bool:
        return carried(world, s.roles["plant"]) >= int(s.roles.get("amount", 1)) or used(world, s.roles["plant"], q)

    def problems(self, v, s: Step) -> list[str]:
        out = grows_at(v, s)
        if v.world.store.get(s.roles["plant"], "kind") != "plant":
            out.append("not a plant")
        return out

    def shown(self, world, known, s: Step, role: str, value) -> bool | None:
        if role not in ("plant", "spot"):
            return None
        plant = s.roles["plant"]
        return bool(known.get(plant, "heals") or known.get(plant, "food") or known.knows(f"spot:{plant}", "x")
                    or any(known.get(p, "want") == plant for p in known.of_kind("person")))


def grows_at(v, s: Step) -> list[str]:
    x, y = s.roles["spot"]
    life = v.world.life
    out = []
    if not life.grows[life.plants.index(s.roles["plant"]), y, x]:
        out.append("the plant does not grow at its spot")
    if not v.walk(x, y):
        out.append("the plant's spot cannot be walked to")
    return out


@rule
class Hunt(Rule):
    name = "hunt"
    says = ("herd",)

    def done(self, world, known, q, s: Step) -> bool:
        item = s.roles["item"]
        return carried(world, item) >= 1 or used(world, item, q)


class Give(Rule):
    """Giving someone something: done when you did."""
    says = ("to", "favour", "amount")
    well_to = True          # the one given to must be well

    def done(self, world, known, q, s: Step) -> bool:
        return deed(world, "gave", item=s.roles["item"], to=s.roles["to"])

    def shown(self, world, known, s: Step, role: str, value) -> bool | None:
        # a healing plant you know only once you know what it heals
        if role == "item" and world.store.get(value, "heals"):
            return bool(known.get(value, "heals"))
        return None

    def problems(self, v, s: Step) -> list[str]:
        to = s.roles["to"]
        return v.person(to, grown=False, well=self.well_to) if str(to).startswith("person:") else []


@rule
class GiveWant(Give):
    """What someone values, for a favour or to soften them."""
    name = "give want"

    def cast(self, b, args, after: Dnf) -> Dnf:
        p = b.role(args[0])
        return b.step("give", {"item": b.role(f"want_{args[0]}"), "to": p}, b.town_of(p), after, rule=self.name)

    def problems(self, v, s: Step) -> list[str]:
        out = super().problems(v, s)
        if s.roles.get("favour") and v.world.store.get(s.roles["to"], "want") != s.roles["item"]:
            out.append("a favour for something they do not want")
        return out


@rule
class HaveWant(Rule):
    name = "have want"

    def cast(self, b, args, after: Dnf) -> Dnf:
        return b.have_thing(b.role(f"want_{args[0]}"), after)


class Persuade(Rule):
    """Asking someone to do something: done when they agreed."""
    what = ""
    says = ("person", "what", "to", "a", "b", "meals")

    def roles(self, b) -> dict[str, object]:
        return {}

    def first(self, b, pid: str, after: Dnf) -> Dnf:
        from ..quest import TRUE, and_
        return and_(b.meet(pid, TRUE), after)

    def cast(self, b, args, after: Dnf) -> Dnf:
        from ...data.quests import PERSUADE
        stat, dc = PERSUADE[self.what]
        pid = b.role(args[0])
        roles: dict[str, object] = {"person": pid, "what": self.what, "to": b.trouble.town, **self.roles(b)}
        return b.step("persuade", roles, b.town_of(pid), self.first(b, pid, after), stat, dc, rule=self.name)

    def done(self, world, known, q, s: Step) -> bool:
        return deed(world, "persuaded", person=s.roles["person"], what=s.roles["what"])

    def shown(self, world, known, s: Step, role: str, value) -> bool | None:
        # the town they would act from: only once you know it as such, or have been among them
        return bool(known.get(value, "plenty") or known.get(value, "met")) if role == "from" else None


@fact
class Ground(Fact):
    """Where a herd beds down: a hunter or a herder knows the grounds near their town."""
    name = "ground"
    cast_roles = ("beast", "game", "prey")

    def knows(self, world, pid: str, about) -> bool:
        from ...data.quests import KNOWERS
        st = world.store
        town = st.get(pid, "town")
        far = math.hypot(st.get(about, "home_x") - st.get(town, "x"), st.get(about, "home_y") - st.get(town, "y"))
        return st.get(pid, "trade") in KNOWERS["ground"] and far <= GROUND_REACH

    def known(self, world, known, q, about, roles) -> bool:
        return known.knows(about, "ground")

    def candidates(self, b, about, more) -> list[str]:
        from ...data.quests import KNOWERS
        return b.knowers(KNOWERS["ground"], exclude=tuple(b.trouble.roles.values()), fact="ground", about=about)

    def teach(self, world, known, q, pid, value, said) -> list[str]:
        st = world.store
        sid = st.get(value, "species")
        for attr in BEAST_LOOKS:
            known.learn(sid, attr, st.get(sid, attr), said)
        known.learn(value, "species", sid, said)
        known.learn(sid, "diet", st.get(sid, "diet"), said)
        known.learn(sid, "eats", st.get(sid, "eats"), said)
        for prey in st.get(sid, "eats"):
            if str(prey).startswith("species:"):
                known.learn(prey, "name", st.get(prey, "name"), said)
        ground = (st.get(value, "home_x"), st.get(value, "home_y"))
        known.learn(value, "ground", ground, said)
        return [spot(known, f"spot:{value}", ground, "herd", value, said)]
