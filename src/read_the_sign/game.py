"""The main game loop: describe, list actions, read the choice, advance.

What is described and which actions exist comes from the current Scene
(branch by abstraction: the placeholder scene and the world scene share
this loop). Input and output are injected so tests can drive the loop.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from . import marks, rng
from .save import save_run
from .state import RunState

Write = Callable[[str], None]
UI = {"hud": False}  # True while the HUD (hud.py) runs: menus move to keys (P, J, B), the quest to the journal


@dataclass
class Action:
    label: str  # prose: may carry marks (marks.py), the HUD colours them
    run: Callable[[], Scene | None]

    @property
    def plain(self) -> str:
        """The label as it reads."""
        return marks.plain(self.label)


class Scene(ABC):
    """One mode of play: it describes the situation and offers actions."""

    def __init__(self, state: RunState, write: Write) -> None:
        self.state = state
        self.write = marks.plain_writer(write)  # only a writer that asks for marks (the HUD) sees them

    def header(self) -> str | None:
        return None

    @abstractmethod
    def describe(self) -> str: ...

    @abstractmethod
    def actions(self) -> list[Action]: ...


PLACEHOLDER_SIGHTS = [
    "a weathered signpost leaning into the wind",
    "a ridge of pale stone to the north",
    "the glint of a river far below",
    "smoke rising from somewhere beyond the trees",
    "a trail of three-toed prints in the dust",
    "a ruined arch covered in unfamiliar letters",
]


class PlaceholderScene(Scene):
    """The M0 scene, kept while the `world` flag is off."""

    def header(self) -> str | None:
        return f"[Turn {self.state.turn}]"

    def describe(self) -> str:
        r = rng.stream(self.state.event_seed, "describe", str(self.state.turn), str(self.state.rerolls_used))
        seen = r.sample(PLACEHOLDER_SIGHTS, k=2)
        return f"You stand on unknown ground. You notice {seen[0]} and {seen[1]}."

    def actions(self) -> list[Action]:
        return [Action("Walk on", self._walk), Action("Look around again", self._look)]

    def _walk(self) -> None:
        self.state.turn += 1
        self.state.rerolls_used = 0
        self.state.log.append("walked")

    def _look(self) -> None:
        self.state.rerolls_used += 1
        self.state.log.append("looked")


class Game:
    def __init__(
        self,
        state: RunState,
        save_path: Path,
        read: Callable[[str], str] = input,
        write: Write = print,
        scene: Scene | None = None,
        after_run: Callable[[RunState], Scene] | None = None,
    ) -> None:
        self.state = state
        self.after_run = after_run
        self.save_path = save_path
        self.read = read
        self.write = marks.plain_writer(write)
        self.scene = scene or PlaceholderScene(state, write)
        self.running = True

    def describe(self) -> str:
        return self.scene.describe()

    def _save(self) -> None:
        save_run(self.state, self.save_path)
        self.write("Saved.")

    def _quit(self) -> None:
        save_run(self.state, self.save_path)
        self.write("Saved. Until the next planet.")
        self.running = False

    def all_actions(self) -> list[Action]:
        if not getattr(self.scene, "in_run", True):
            return self.scene.actions()
        return self.scene.actions() + [Action("Save", self._save), Action("Save and quit", self._quit)]

    def step(self) -> None:
        self.write("")
        header = self.scene.header()
        if header:
            self.write(header)
        self.write(self.scene.describe())
        options = self.all_actions()
        for i, action in enumerate(options, 1):
            self.write(f"  {i}. {action.label}")
        try:
            choice = self.read("> ").strip()
        except EOFError:
            self._quit()
            return
        if not (choice.isdigit() and 1 <= int(choice) <= len(options)):
            self.write(f"Choose a number from 1 to {len(options)}.")
            return
        self.choose(options[int(choice) - 1])

    def choose(self, action: Action) -> None:
        """Run a chosen action and move the game on (shared by this text loop and the HUD)."""
        next_scene = action.run()
        if next_scene is not None:
            self.scene = next_scene
            if getattr(next_scene, "state", None) is not None:
                self.state = next_scene.state
        if getattr(self.scene, "quit", False):
            self.running = False
            return
        st = self.state
        if st is not None and st.overflow and not st.over and getattr(self.scene, "in_run", True):
            from .pack import SwapScene  # something you chose has no room: choose what to leave before going on

            if not isinstance(self.scene, SwapScene):
                self.scene = SwapScene(st, self.write, self.scene)
        if getattr(self.scene, "in_run", True) and self.state is not None and not self.state.over:
            save_run(self.state, self.save_path)  # autosave after every action: a crash loses nothing, tools see the run live
        if getattr(self.scene, "in_run", True) and self.state is not None and self.state.over:
            save_run(self.state, self.save_path)
            self.write(marks.block("alert", "Your journey on this planet is over."))
            if self.after_run is None:
                self.running = False
            else:
                self.scene = self.after_run(self.state)

    def run(self) -> None:
        self.write("READ THE SIGN")
        if getattr(self.scene, "in_run", True) and self.state is not None:
            self.write(f"Planet seed {self.state.build_seed}, event seed {self.state.event_seed}.")
        while self.running:
            self.step()
