"""Actions: the one way anything is done.

An Action offers Choices from what the player knows (a View, never the world) and performs
a chosen one on the game, writing Events and returning Beats: what happened, as data, for
the narrator to tell. A Choice's key is plain data, so a run is saved as its keys.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, Protocol

if TYPE_CHECKING:
    from .known import Known


@dataclass(frozen=True)
class View:
    """All an offer or the narrator may read: what you know, and the hour."""
    known: Known
    hour: float

    @property
    def here(self) -> tuple[int, int]:
        return self.known.get("you", "x"), self.known.get("you", "y")


@dataclass(frozen=True)
class Choice:
    key: tuple[Any, ...]
    label: str
    group: str
    hours: float | None = None
    rank: float = 0.0
    glyph: str = ""
    stat: str = ""
    odds: float | None = None


@dataclass
class Beat:
    """Something that happened, for the narrator: a concept and what it is about."""
    concept: str
    about: dict[str, Any] = field(default_factory=dict)


class Action(Protocol):
    name: str

    def offer(self, view: View) -> list[Choice]: ...

    def perform(self, game: Any, choice: Choice) -> list[Beat]: ...


ACTIONS: dict[str, Action] = {}


def action(cls: type) -> type:
    """Register an Action class (one instance per game)."""
    inst = cls()
    if inst.name in ACTIONS:
        raise ValueError(f"two actions named {inst.name!r}")
    ACTIONS[inst.name] = inst
    return cls
