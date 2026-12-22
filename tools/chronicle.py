"""The tale of a run, told from a playtest transcript (Carlo, 2026-12-22: "send me the narrative version of each").

python tools/chronicle.py TRANSCRIPT [OUT]

Keeps what happened and drops the machinery: no menus, no rolls, no gauges, no hours. Who went down and where,
what was asked of them, the days as they went (the places reached, what stopped them on the way, what they did and how
it went, the quest's steps), and how it ended. Routine (a quiet meal found, a plant looked over, a find taken) is left
out unless it mattered to the quest.
"""

from __future__ import annotations

import pathlib
import re
import sys

PHASE = re.compile(r"^== ([A-Z ]+) ==$")
STATUS = re.compile(r"^\[Day (\d+), hour \d+ of \d+, ([a-z]+), [^|]*\| ([^|]+) \| Health (\d+)/(\d+)")
OPTION = re.compile(r"^\s+(\d+)\. (.*)$")
ROLL = re.compile(r"^\((\w+) roll -?\d+: ([a-z ]+)\)$")
CHANGE = re.compile(r"\((?:[+-]\d+ [a-z]+(?:, [^)]*)?)\)")
SKIP_TITLES = {"Food", "Your pack is full", "Your food bag is full", "Landing"}
ROUTINE = ("You look the", "You look over what the place offers", "You take the", "You leave the", "You found:",
           "Keep it and leave", "Take one thing", "What do you do here?", "How do you go", "Around you, nothing has changed")
BORING = re.compile(r"^(The \w[\w -]*|Tos|[A-Z][a-z]+ [a-z]+)$")


def _clean(line: str) -> str:
    line = CHANGE.sub("", line)
    line = re.sub(r"\s*\[[A-Z][a-z]+(?:, [^\]]*)?\]", "", line)  # [Stat, odds]
    line = re.sub(r"\s*\((?:about )?\d+h[^)]*\)", "", line)  # (4h, easy, minor)
    line = re.sub(r"\s{2,}", " ", line)
    return line.strip()


def _sentences(lines: list[str]) -> str:
    out = " ".join(_clean(ln) for ln in lines if _clean(ln))
    return re.sub(r"\s+([.,;:])", r"\1", out)


class Teller:
    def __init__(self, text: str) -> None:
        self.lines = text.splitlines()
        self.out: list[str] = []
        self.day = 0
        self.who = ""
        self.trip: list[str] = []

    def para(self, text: str) -> None:
        text = text.strip()
        if text and (not self.out or self.out[-1] != text):
            self.out.append(text)

    # --- the parts ---
    def cradle(self, block: list[str]) -> None:
        picks = [ln for ln in block if ln.startswith("> ")]
        opts = {m.group(1): m.group(2) for ln in block if (m := OPTION.match(ln))}
        for p in picks:
            choice = opts.get(p[2:].strip(), "")
            if choice.startswith("Become one of the"):
                self.para(f"The cradle grew a body of the {choice.removeprefix('Become one of the ').strip()}.")
            elif ":" in choice and choice.split(":")[0].isalpha():
                name, what = choice.split(":", 1)
                self.who = name
                self.para(f"It was named {name}:{what}.")

    def solve(self, block: list[str]) -> None:
        title = next((ln[1:-1] for ln in block if ln.startswith("[") and ln.endswith("]") and not ln.startswith("[Day")), "")
        if not title or title in SKIP_TITLES:
            if title == "Landing":
                said = [ln for ln in block if not ln.startswith(("[", ">", "(")) and not OPTION.match(ln)]
                self.para(_sentences(said[-1:]))
            return
        opts = {m.group(1): m.group(2) for ln in block if (m := OPTION.match(ln))}
        pick = next((opts.get(ln[2:].strip(), "") for ln in block if ln.startswith("> ")), "")
        if pick in ("Save", "Save and quit"):
            return
        roll = next((m for ln in block if (m := ROLL.match(ln))), None)
        after = []
        seen_pick = False
        for ln in block:
            if ln.startswith("> "):
                seen_pick = True
                continue
            if seen_pick and not OPTION.match(ln) and not ROLL.match(ln) and not ln.startswith("["):
                after.append(ln)
        intro = [ln for ln in block[1:] if not ln.startswith(("[", ">")) and not OPTION.match(ln) and not ROLL.match(ln)]
        intro = intro[: intro.index(after[0])] if after and after[0] in intro else intro
        if pick.startswith(("Gather ", "Look the place over", "Test the", "Leave it for now", "Leave them be")) and not \
                any(w in " ".join(after) for w in ("could help", "Now you can", "done", "poison", "bites")):
            return
        mattered = any(w in " ".join(after) for w in ("could help", "Now you can", "poison", "bites", "badly", "You make"))
        if intro[:1] and intro[0].startswith(ROUTINE) and not mattered:
            return
        quest = "critical" in " ".join(opts.values()) or "minor" in " ".join(opts.values()) or title.startswith("Your goal")
        head = _sentences(intro[:2]) if not pick or quest or len(intro) <= 2 else _sentences(intro[:1])
        did = _clean(pick)
        did = did[0].lower() + did[1:] if did else ""
        how = ""
        if roll:
            how = {"epic failure": " It went as badly as it could.", "failure": " It did not work.",
                   "epic success": " It went better than anyone could have hoped."}.get(roll.group(2), "")
        tale = f"{head} {'You chose to ' + did + '.' if did and not did.startswith(('take it', 'leave')) else ''}{how} {_sentences(after)}"
        if quest:
            tale = "★ " + tale.strip()
        self.para(tale)

    def move(self, block: list[str]) -> None:
        dest = next((re.sub(r" \(\w+\)\.?$", "", ln.removeprefix("You set out for ")) for ln in block if ln.startswith("You set out for")), "")
        events: list[str] = []
        end = ""
        for ln in block:
            m = re.match(r"^\s+\d+:\d+\s+(.*)$", ln)
            if not m:
                if ln.startswith(("The lander", "A ", "New goal")) and not dest:
                    events.append(ln)
                continue
            body = m.group(1)
            if body.startswith(("You reach", "You stop")):
                end = re.sub(r"\. In all,.*$", ".", body)
                continue
            for bit in re.split(r"(?<=\.) ", re.sub(r"^[A-Z][a-z]+(?:east|west)?, [^.]*?\(\d+h? ?\d*m?\)\.?\s*", "", body)):
                if any(w in bit for w in ("You see", "You pick", "You eat", "Hungry, but", "hang limp", "From the")):
                    continue
                if bit.strip() and bit not in events:
                    events.append(bit.strip())
        if events and not dest:  # the descent
            self.para(_sentences(events))
            return
        if dest:
            notes = [e for e in events if any(w in e for w in ("lose", "know where", "starving", "exhausted", "Spent", "stop in",
                                                                "rides", "carries", "sleep", "slept", "train", "ferry", "wades",
                                                                "wade", "Word"))]
            self.trip.append(f"{dest}" + (f" ({_sentences(notes[:2]).rstrip('.').lower()})" if notes else ""))
            if end.startswith("You stop:"):
                self.flush_trip(stopped=end.removeprefix("You stop: ").rstrip("."))
            elif re.search(r"You reach (?!the land|the [a-z]+ (?:grass|moss|fungi|trees|weed|bushes|flowers|reeds|vines|shrubs|cacti))", end):
                self.flush_trip()

    def flush_trip(self, stopped: str = "") -> None:
        if not self.trip:
            return
        places = [t for t in self.trip if not t.startswith(("the land", "your lander"))] or self.trip
        way = "; then ".join(places[-4:])
        more = f" (and {len(places) - 4} more stretches)" if len(places) > 4 else ""
        self.para(f"You went on: {way}{more}." + (f" On the way {stopped}." if stopped else ""))
        self.trip = []

    def end(self, block: list[str]) -> None:
        self.flush_trip()
        said = [ln for ln in block if ln.strip() and not ln.startswith(("DONE", "===", "*"))]
        self.para("THE END. " + _sentences(said))

    def tell(self) -> str:
        blocks: list[tuple[str, list[str]]] = []
        phase, cur = "", []
        for ln in self.lines:
            m = PHASE.match(ln)
            if m:
                blocks.append((phase, cur))
                phase, cur = m.group(1), []
            elif ln.startswith(("=== Encyclopedia", "DONE")):
                blocks.append((phase, cur))
                phase, cur = "STOP", []
            else:
                cur.append(ln)
        blocks.append((phase, cur))
        title = ""
        for phase, block in blocks:
            for ln in block:
                st = STATUS.match(ln)
                if st and int(st.group(1)) != self.day:
                    self.flush_trip()
                    self.day = int(st.group(1))
                    self.para(f"— Day {self.day}, {st.group(2)} —")
                if ln.startswith("New goal: "):
                    title = ln.removeprefix("New goal: ")
                    self.para(f"The task: {title}")
                if ln.startswith("Word on the road"):
                    self.para(_sentences([ln]))
            if phase == "CRADLE":
                if not self.out:
                    where = next((ln[1:-1] for ln in block if ln.startswith("[Above")), "")
                    self.para(f"{where}.")
                self.cradle(block)
            elif phase == "MOVE":
                if any(ln.startswith("The lander drops") for ln in block):
                    asked = [ln for ln in block if not ln.startswith(("GOAL", "  ", "The lander's scanner", "New goal", "⧗"))]
                    self.para(_sentences(asked))
                else:
                    self.move(block)
            elif phase == "SOLVE":
                self.solve(block)
            elif phase == "THE END":
                self.end(block)
        self.flush_trip()
        return "\n\n".join(self.out)


def main() -> None:
    text = pathlib.Path(sys.argv[1]).read_text()
    tale = Teller(text).tell()
    if len(sys.argv) > 2:
        pathlib.Path(sys.argv[2]).write_text(tale + "\n")
    else:
        print(tale)


if __name__ == "__main__":
    main()
