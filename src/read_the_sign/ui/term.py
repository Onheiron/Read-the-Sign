"""The terminal: raw input, the alternate screen, key names (after Birds vs Bats' src/ui/terminal.py and keyboard.py).

Keys come back as names: UP, DOWN, LEFT, RIGHT, TAB, BACKTAB, ENTER, ESC, BACKSPACE, PGUP, PGDN, HOME, END, QUIT (Ctrl+C), or a
single printable character. Stdlib only: termios on Unix, msvcrt on Windows.
"""

from __future__ import annotations

import contextlib
import os
import shutil
import sys

if os.name == "nt":  # pragma: no cover - Windows only
    import msvcrt
else:
    import termios
    import tty

ENTER_SCREEN = "\033[?1049h\033[?25l\033[2J\033[H"
LEAVE_SCREEN = "\033[0m\033[?25h\033[?1049l"
ARROWS = {"A": "UP", "B": "DOWN", "C": "RIGHT", "D": "LEFT", "H": "HOME", "F": "END", "Z": "BACKTAB"}
TILDE = {"5": "PGUP", "6": "PGDN", "1": "HOME", "4": "END", "7": "HOME", "8": "END"}
CONTROL = {"\t": "TAB", "\r": "ENTER", "\n": "ENTER", "\x1b": "ESC", "\x7f": "BACKSPACE", "\x08": "BACKSPACE", "\x03": "QUIT", " ": "SPACE"}
WIN = {"H": "UP", "P": "DOWN", "M": "RIGHT", "K": "LEFT", "I": "PGUP", "Q": "PGDN", "G": "HOME", "O": "END"}


def parse(buffer: str) -> list[str]:
    """Raw input to key names, in typing order."""
    keys: list[str] = []
    i = 0
    while i < len(buffer):
        c = buffer[i]
        if c == "\x1b" and i + 2 < len(buffer) and buffer[i + 1] in "[O":
            code = buffer[i + 2]
            if code in ARROWS:
                keys.append(ARROWS[code])
                i += 3
                continue
            if code in TILDE and i + 3 < len(buffer) and buffer[i + 3] == "~":
                keys.append(TILDE[code])
                i += 4
                continue
        i += 1
        if c == "\r" and buffer[i:i + 1] == "\n":
            i += 1  # some terminals send Enter as CR LF: one key, not two
        if c in CONTROL:
            keys.append(CONTROL[c])
        elif c.isprintable():
            keys.append(c)
    return keys


class Terminal:
    """Raw mode on the alternate screen while the HUD runs; everything restored on exit."""

    def __init__(self) -> None:
        self.saved = None

    def __enter__(self) -> Terminal:  # noqa: PYI034
        with contextlib.suppress(AttributeError, ValueError):
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        if os.name == "nt":  # pragma: no cover
            _windows_ansi()
        elif sys.stdin.isatty():
            fd = sys.stdin.fileno()
            self.saved = termios.tcgetattr(fd)
            tty.setraw(fd)
        sys.stdout.write(ENTER_SCREEN)
        sys.stdout.flush()
        return self

    def __exit__(self, *exc) -> None:
        if self.saved is not None:
            termios.tcsetattr(sys.stdin.fileno(), termios.TCSADRAIN, self.saved)
        sys.stdout.write(LEAVE_SCREEN)
        sys.stdout.flush()

    @staticmethod
    def size() -> tuple[int, int]:
        try:
            s = os.get_terminal_size(sys.stdout.fileno())  # the real window, not COLUMNS/LINES left over in the environment
        except OSError:
            s = shutil.get_terminal_size((100, 32))
        return s.columns, s.lines  # never draw bigger than the window: the top would scroll away

    @staticmethod
    def show(text: str) -> None:
        sys.stdout.write("\033[?2026h\033[H" + text + "\033[?2026l")
        sys.stdout.flush()

    def keys(self) -> list[str]:
        """Wait for a key press; return every key that came with it."""
        if os.name == "nt":  # pragma: no cover
            c = msvcrt.getwch()
            if c in ("\x00", "\xe0"):
                return [WIN.get(msvcrt.getwch(), "")]
            return parse(c)
        fd = sys.stdin.fileno()
        data = os.read(fd, 64).decode("utf-8", errors="ignore")
        if data == "\x1b":  # a lone ESC, or the start of a sequence still coming
            import select

            while select.select([fd], [], [], 0.03)[0]:
                data += os.read(fd, 64).decode("utf-8", errors="ignore")
        return parse(data)


def _windows_ansi() -> None:  # pragma: no cover
    with contextlib.suppress(Exception):
        import ctypes

        k = ctypes.windll.kernel32
        h = k.GetStdHandle(-11)
        mode = ctypes.c_uint32()
        if k.GetConsoleMode(h, ctypes.byref(mode)):
            k.SetConsoleMode(h, mode.value | 0x0004)
