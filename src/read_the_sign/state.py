"""The saved state of a run.

A planet has two seeds: the build seed (geography, languages, history),
fixed for that planet, and the event seed, new for every run, which drives
the story of that visit.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field


@dataclass
class RunState:
    build_seed: int
    event_seed: int
    turn: int = 0
    rerolls_used: int = 0
    log: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> RunState:
        return cls(
            build_seed=int(data["build_seed"]),
            event_seed=int(data["event_seed"]),
            turn=int(data.get("turn", 0)),
            rerolls_used=int(data.get("rerolls_used", 0)),
            log=list(data.get("log", [])),
        )
