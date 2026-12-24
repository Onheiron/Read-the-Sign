"""Events: everything that happens.

The world changes only by applying an Event. Each verb has one effect function,
registered with ``@effect("verb")``. The log is the history of the run.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class Event:
    verb: str
    hour: float
    actor: str = ""
    roles: dict[str, str] = field(default_factory=dict)
    data: dict[str, Any] = field(default_factory=dict)
    cause: int | None = None


EFFECTS: dict[str, Callable[[Any, Event], None]] = {}


def effect(verb: str) -> Callable[[Callable[[Any, Event], None]], Callable[[Any, Event], None]]:
    def register(fn: Callable[[Any, Event], None]) -> Callable[[Any, Event], None]:
        if verb in EFFECTS:
            raise ValueError(f"two effects for {verb!r}")
        EFFECTS[verb] = fn
        return fn
    return register


class Log:
    def __init__(self) -> None:
        self.events: list[Event] = []

    def __len__(self) -> int:
        return len(self.events)

    def add(self, event: Event) -> int:
        self.events.append(event)
        return len(self.events) - 1

    def last(self, verb: str, actor: str = "") -> Event | None:
        for event in reversed(self.events):
            if event.verb == verb and (not actor or event.actor == actor):
                return event
        return None
