"""A frame of character cells with a style each; drawn whole, every time (no scrolling text).

Styles: "" plain, "b" bold, "d" dim, "r" reversed (the selection), "t" title, "k" key hints, "w" a special word,
"x" a special word under the cursor, "g" good news (green), "a" a warning (amber).
"""

from __future__ import annotations

import html
import re
import textwrap

ANSI = {"": "\033[0m", "b": "\033[0;1m", "d": "\033[0;2m", "r": "\033[0;7m", "t": "\033[0;1;36m", "k": "\033[0;2;37m",
        "w": "\033[0;4;33m", "x": "\033[0;1;7;33m", "g": "\033[0;32m", "a": "\033[0;1;33m",
        # words of the text by kind (Carlo: highlighted to ease reading): plants, animals, peoples, places, directions, times
        "P": "\033[0;32m", "A": "\033[0;35m", "U": "\033[0;36m", "L": "\033[0;33m", "D": "\033[0;1;34m", "T": "\033[0;1m"}
CSS = {"b": "font-weight:bold", "d": "opacity:.6", "r": "background:#d8d8d8;color:#111", "t": "color:#5fd7d7;font-weight:bold",
       "k": "color:#888", "w": "color:#e5c07b;text-decoration:underline", "x": "background:#e5c07b;color:#111;font-weight:bold",
       "g": "color:#8fd18f", "a": "color:#e5c07b;font-weight:bold",
       "P": "color:#8fd18f", "A": "color:#d79be0", "U": "color:#6fd0d8", "L": "color:#e5c07b", "D": "color:#7fa8ff;font-weight:bold",
       "T": "font-weight:bold;color:#fff"}


class Frame:
    def __init__(self, width: int, height: int) -> None:
        self.w, self.h = width, height
        self.chars = [[" "] * width for _ in range(height)]
        self.styles = [[""] * width for _ in range(height)]

    def put(self, x: int, y: int, text: str, style: str = "") -> int:
        """Write text at (x, y), clipped to the frame; returns the column after it."""
        if not 0 <= y < self.h:
            return x
        for ch in text:
            if 0 <= x < self.w:
                self.chars[y][x], self.styles[y][x] = ch, style
            x += 1
        return x

    def fill(self, x: int, y: int, w: int, h: int, style: str = "") -> None:
        for yy in range(y, y + h):
            self.put(x, yy, " " * w, style)

    def box(self, x: int, y: int, w: int, h: int, title: str = "", style: str = "d") -> None:
        self.put(x, y, "╭" + "─" * (w - 2) + "╮", style)
        for yy in range(y + 1, y + h - 1):
            self.put(x, yy, "│", style)
            self.put(x + w - 1, yy, "│", style)
        self.put(x, y + h - 1, "╰" + "─" * (w - 2) + "╯", style)
        if title:
            self.put(x + 2, y, f" {title} ", "t")

    def rule(self, x: int, y: int, w: int, style: str = "d") -> None:
        self.put(x, y, "├" + "─" * (w - 2) + "┤", style)

    def ansi(self) -> str:
        out, cur = [], None
        for y in range(self.h):
            for x in range(self.w):
                s = self.styles[y][x]
                if s != cur:
                    out.append(ANSI.get(s, ANSI[""]))
                    cur = s
                out.append(self.chars[y][x])
            if y < self.h - 1:
                out.append("\033[0m\r\n")
                cur = None
        return "".join(out) + "\033[0m"

    def text(self) -> str:
        return "\n".join("".join(row).rstrip() for row in self.chars)

    def html(self) -> str:
        """The frame as an HTML page (for screenshots)."""
        rows = []
        for y in range(self.h):
            row, cur, buf = [], None, []
            for x in range(self.w):
                s = self.styles[y][x]
                if s != cur and buf:
                    row.append(_span(cur, "".join(buf)))
                    buf = []
                cur = s
                buf.append(self.chars[y][x])
            if buf:
                row.append(_span(cur, "".join(buf)))
            rows.append("".join(row))
        body = "\n".join(rows)
        return ("<!DOCTYPE html><html><head><meta charset='utf-8'><style>body{margin:0;background:#1b1d23}"
                "pre{margin:0;padding:12px;color:#d7d7d7;font:15px/1.25 'DejaVu Sans Mono',monospace}</style></head>"
                f"<body><pre>{body}</pre></body></html>")


def _span(style: str | None, text: str) -> str:
    t = html.escape(text)
    return f"<span style='{CSS[style]}'>{t}</span>" if style in CSS else t


def wrap(text: str, width: int) -> list[str]:
    """Paragraphs kept, long lines wrapped; an indented line (a log line, a list item) wraps under its own text."""
    out: list[str] = []
    for para in text.split("\n"):
        if not para.strip():
            out.append("")
            continue
        indent = len(para) - len(para.lstrip(" "))
        hang = 8 if re.match(r"\s+\d+:\d\d ", para) else 2 if indent else 0
        lines = textwrap.wrap(para.strip(), max(10, width - indent), subsequent_indent=" " * hang) or [""]
        out += [" " * indent + line for line in lines]
    return out
