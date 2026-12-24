"""The kinds of the story, each declared once: troubles, facts, and the rules of the quest grammar.

Everything a kind of trouble, a kind of knowledge or a kind of step is lives in one class in its
own module (story/kinds/<kind>.py): how it is recognised in the sim, how its roles are cast,
when it is done, what the validator checks, who truly knows it and what they tell. The generic
machinery (the grammar, progress, the validator, the talk) only asks these classes; it never
names a kind. A test holds it to that.

- **Kind**: a trouble (hunger, fever, a relic far from home...): its pattern over the sim, the
  casting of its own roles (``cast_<role>`` methods), its goal and its losing, its own checks.
Each check of the validator gets a ``Check``: the world, Known, the quest and where you can walk.

- **Fact**: something someone can tell you (a cure, where a relic lies, a side of a quarrel):
  who truly knows it, what they answer, what you learn, and when you know it already.
- **Rule**: one symbol of the grammar (``give relic``, ``persuade return``, ``carve deed``):
  it casts its step from the quest's roles; the step keeps the rule's name, and the rule says
  when that step is done and what could be wrong with it.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ..core.known import Known, Source
    from .quest import Builder, Dnf, Quest, Step
    from .troubles import Trouble
    from .validate import Check

KINDS: dict[str, Kind] = {}
FACTS: dict[str, Fact] = {}
RULES: dict[str, Rule] = {}


def _register(table: dict, obj, what: str):
    if obj.name in table:
        raise ValueError(f"two {what} called {obj.name!r}")
    table[obj.name] = obj
    return obj


def kind(cls):
    _register(KINDS, cls(), "kinds of trouble")
    return cls


def fact(cls):
    f = _register(FACTS, cls(), "facts")
    RULES[f"ask {f.name}"] = AskRule(f)
    if f.learnable:
        RULES[f"learn {f.name}"] = LearnRule(f)
    return cls


def rule(cls):
    _register(RULES, cls(), "rules")
    return cls


# ------------------------------------------------------------------------------------------------ kinds
class Kind:
    name = ""
    told: tuple[str, ...] = ()      # roles of the trouble the one who asks names to you
    anywhere = False                # can be seen mended or lost away from its town
    topics: tuple[str, ...] = ()    # what you can ask about, before any step tells you

    def find(self, sim, t: int) -> list[Trouble]:
        """The troubles of this kind in town t now."""
        return []

    def goal(self, world, q: Quest) -> bool:
        raise NotImplementedError

    def lost(self, world, q: Quest) -> str:
        """Why it can no longer be mended ("" while it can)."""
        return ""

    def problems(self, v: Check) -> list[str]:
        """What could be wrong with the casting of a quest of this kind."""
        return []

    def tell(self, world, known: Known, q: Quest, said: Source) -> None:
        """What the one who asks tells you of it, beyond the roles they name."""


# ------------------------------------------------------------------------------------------------ facts
class Fact:
    name = ""
    favour = True           # a knower may want something of you first
    learnable = True        # a ``<learn NAME arg>`` rule is made for it

    def about(self, b: Builder, arg: str, more: tuple[str, ...]) -> object:
        """What, in the quest's roles, this fact is about."""
        return b.role(arg) if arg else None

    def knows(self, world, pid: str, about: object) -> bool:
        """The one truth of who knows it."""
        raise NotImplementedError

    def known(self, world, known: Known, q: Quest, about: object, roles: dict) -> bool:
        """You know it already, from anyone."""
        raise NotImplementedError

    cast_roles: tuple[str, ...] = ()    # roles of the quest it may be about, besides the steps that ask it

    def learn(self, b: Builder, args: list[str], after: Dnf) -> Dnf:
        """Nothing if you know it, else asking one of those who truly know it."""
        return b.learn(self.name, self.about(b, args[0] if args else "", tuple(args[1:])), after)

    def candidates(self, b: Builder, about: object, more: tuple[str, ...]) -> list[str]:
        """Whom the quest sends you to ask (two, when two know: two routes)."""
        from ..data.quests import KNOWERS
        return b.knowers(KNOWERS[self.name], fact=self.name, about=about)

    def answer(self, world, q: Quest, pid: str) -> object | None:
        """What this person would tell you of it for this quest (None: nothing)."""
        asked = [s.roles["about"] for s in q.steps.values() if s.rule == f"ask {self.name}"]
        for a in dict.fromkeys(asked + [q.cast.get(c) for c in self.cast_roles if q.cast.get(c)]):
            if self.knows(world, pid, a):
                return a
        return None

    def teach(self, world, known: Known, q: Quest, pid: str, value: object, said: Source) -> list[str]:
        """Copy what they told into Known; the entities you learnt of."""
        return []

    def problems(self, v: Check, s: Step) -> list[str]:
        return []

    def worth(self, known: Known, qid: str, pid: str) -> bool:
        """Worth asking this person, as far as you know."""
        return True


class AskRule:
    """The step of asking someone what they know: made for every fact."""

    def __init__(self, f: Fact) -> None:
        self.fact = f
        self.name = f"ask {f.name}"
        self.says = ("person", "fact")

    def done(self, world, known: Known, q: Quest, s: Step) -> bool:
        return self.fact.known(world, known, q, s.roles["about"], s.roles)

    def problems(self, v: Check, s: Step) -> list[str]:
        pid, about = s.roles["person"], s.roles["about"]
        out = [] if self.fact.knows(v.world, pid, about) else [f"{pid} is asked of {self.fact.name} but does not know it"]
        return out + self.fact.problems(v, s)

    def shown(self, world, known: Known, s: Step, role: str, value) -> bool | None:
        return False if role == "about" else None


class LearnRule:
    """``<learn NAME ...>``, as the fact says."""

    def __init__(self, f: Fact) -> None:
        self.fact = f
        self.name = f"learn {f.name}"

    def cast(self, b: Builder, args: list[str], after: Dnf) -> Dnf:
        return self.fact.learn(b, args, after)


# ------------------------------------------------------------------------------------------------ rules
class Rule:
    """One symbol of the grammar; the steps it makes carry its name."""
    name = ""
    says: tuple[str, ...] = ()      # roles of its step you are told when you learn of it

    def cast(self, b: Builder, args: list[str], after: Dnf) -> Dnf:
        raise NotImplementedError

    def done(self, world, known: Known, q: Quest, s: Step) -> bool:
        raise NotImplementedError

    well = True                     # the person of its step must be well

    def problems(self, v: Check, s: Step) -> list[str]:
        return []

    def shown(self, world, known: Known, s: Step, role: str, value) -> bool | None:
        """Whether you know this role of the step yet (None: you do once you know its name)."""
        return None


def deed(world, verb: str, **roles: object) -> bool:
    """Did you do this? The world keeps every deed of yours as an Event."""
    return any(e.verb == verb and all(e.roles.get(k) == v for k, v in roles.items()) for e in world.deeds)
