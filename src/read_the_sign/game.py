"""The main game loop: describe, list actions, read the choice, advance.

Input and output are injected so tests can drive the loop with a script.
The description here is a placeholder until the world and perception
systems arrive (milestone M1).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from . import rng
from .save import save_run
from .state import RunState

PLACEHOLDER_SIGHTS = [
    "a weathered signpost leaning into the wind",
    "a ridge of pale stone to the north",
    "the glint of a river far below",
    "smoke rising from somewhere beyond the trees",
    "a trail of three-toed prints in the dust",
    "a ruined arch covered in unfamiliar letters",
]


@dataclass
class Action:
    key: str
    label: str


class Game:
    def __init__(
        self,
        state: RunState,
        save_path: Path,
        read: Callable[[str], str] = input,
        write: Callable[[str], None] = print,
    ) -> None:
        self.state = state
        self.save_path = save_path
        self.read = read
        self.write = write
        self.running = True

    def describe(self) -> str:
        """A placeholder roll: which sights are noticed depends on the event seed, turn and rerolls."""
        r = rng.stream(self.state.event_seed, "describe", str(self.state.turn), str(self.state.rerolls_used))
        seen = r.sample(PLACEHOLDER_SIGHTS, k=2)
        return f"You stand on unknown ground. You notice {seen[0]} and {seen[1]}."

    def actions(self) -> list[Action]:
        return [
            Action("1", "Walk on"),
            Action("2", "Look around again"),
            Action("3", "Save"),
            Action("4", "Save and quit"),
        ]

    def step(self) -> None:
        self.write("")
        self.write(f"[Turn {self.state.turn}]")
        self.write(self.describe())
        options = self.actions()
        for action in options:
            self.write(f"  {action.key}. {action.label}")
        try:
            choice = self.read("> ").strip()
        except EOFError:
            choice = "4"
        self.handle(choice, options)

    def handle(self, choice: str, options: list[Action]) -> None:
        if choice == "1":
            self.state.turn += 1
            self.state.rerolls_used = 0
            self.state.log.append("walked")
        elif choice == "2":
            self.state.rerolls_used += 1
            self.state.log.append("looked")
        elif choice == "3":
            save_run(self.state, self.save_path)
            self.write("Saved.")
        elif choice == "4":
            save_run(self.state, self.save_path)
            self.write("Saved. Until the next planet.")
            self.running = False
        else:
            valid = ", ".join(a.key for a in options)
            self.write(f"Choose one of: {valid}.")

    def run(self) -> None:
        self.write("READ THE SIGN")
        self.write(f"Planet seed {self.state.build_seed}, event seed {self.state.event_seed}.")
        while self.running:
            self.step()
