"""The tale of a run (Carlo, 2026-12-22: "send me the narrative version of each"; then "put it in the game, but do not
show it every time: in the ship's log you can read them").

While you play, everything the game writes and every choice you make goes, as plain text, into a log beside the save
(`Recorder`: `tee` on every scene's writer, `Game.choose` adds the page and the choice). When a run ends `finish` turns
it into a tale and the ship keeps it (`Profile.tales`, read from the bridge: `ship.LogScene`); `tell` also reads a
playtest transcript (`tools/chronicle.py`).

The tale keeps what happened and drops the machinery: no menus, no rolls, no gauges, no hours. Who went down and where,
what was asked of them, the days as they went (the places reached, what stopped them on the way, what they did and how
it went, the quest's steps), and how it ended. Routine (a quiet meal found, a plant looked over, a find taken) is left
out unless it mattered to the quest.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from pathlib import Path

from . import marks

PHASE = re.compile(r"^== ([A-Z ]+) ==$")
STATUS = re.compile(r"^\[Day (\d+), hour \d+ of \d+, ([a-z]+), [^|]*\| ([^|]+) \| Health (\d+)/(\d+)")
CARD = re.compile(r"^[A-Z][\w\-' ]+ \((?:common|uncommon|rare|epic|legendary|mythic)\): ")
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
    line = re.sub(r"\s*\(\+\d+; [^)]*\)", "", line)  # (+2; 4h, very hard, minor)
    line = re.sub(r"\s*\(\d+\+ on the d20\)", "", line)  # the number a roll needed is the menu's
    line = re.sub(r"\s*\((?:-\d+ health|sure)\)", "", line)
    line = line.replace(" Choose what you become:", "")
    line = re.sub(r" \((\d+) health\)", "", line)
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
        self.trip: list = []
        self.header = ""
        self.been: set[str] = set()

    def para(self, text: str) -> None:
        text = text.strip()
        if text and self.header and not text.startswith("— Day"):
            self.out.append(self.header)
            self.header = ""
        if text.startswith("— Day"):  # a day is told only if something happened in it
            self.header = text
            return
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

    at_step = ""  # the quest step the last ★ was about

    def solve(self, block: list[str]) -> None:
        title = next((ln[1:-1] for ln in block if ln.startswith("[") and ln.endswith("]") and not ln.startswith("[Day")), "")
        if not title or title in SKIP_TITLES:
            if title == "Landing":
                said = [ln for ln in block if not ln.startswith(("[", ">", "(")) and not OPTION.match(ln)]
                self.para(_sentences(said[-1:]))
            return
        # the choices are read in order: each "> N" picks from the options listed just before it
        menus: list[dict] = []
        cur: dict = {}
        picks: list[str] = []
        for ln in block:
            if (m := OPTION.match(ln)):
                cur[m.group(1)] = m.group(2)
            elif ln.startswith("> "):
                picks.append(cur.get(ln[2:].strip(), ""))
                menus.append(cur)
                cur = {}
        opts = menus[0] if menus else cur
        pick = picks[0] if picks else ""
        if pick in ("Save", "Save and quit"):
            return
        roll = next((m for ln in block if (m := ROLL.match(ln))), None)
        after = []
        seen_pick, n = False, 0
        for ln in block:
            if ln.startswith("> "):
                if seen_pick and n < len(picks):  # a later choice in the same scene: a price paid, a card taken
                    later = _clean(picks[n])
                    if later and not CARD.match(picks[n]) and not later.startswith(("Save", "Reroll", "Take nothing", "Leave")):
                        after.append(f"You chose to {later[0].lower() + later[1:]}.")
                seen_pick = True
                n += 1
                continue
            if seen_pick and not OPTION.match(ln) and not ROLL.match(ln) and not ln.startswith("["):
                after.append(ln)
        intro = [ln for ln in block[1:] if not ln.startswith(("[", ">")) and not OPTION.match(ln) and not ROLL.match(ln)]
        intro = intro[: intro.index(after[0])] if after and after[0] in intro else intro
        intro = [re.sub(r"\s*(?:Not yet|Elsewhere): .*$", "", ln) for ln in intro if ln != "What do you do here?"]  # what cannot be tried here is the menu's business
        if pick.startswith(("Gather ", "Look the place over", "Test the", "Leave it for now", "Leave them be")) and not \
                any(w in " ".join(after) for w in ("could help", "Now you can", "done", "poison", "bites")):
            return
        said = " ".join(after)
        if pick.startswith("Test the") or title.startswith("Testing the") or (title == "Work on what you carry" and "You make" not in said) or \
                (intro[:1] and intro[0].startswith("In your sleep") and "You wake sure" not in said):
            return
        mattered = any(w in said for w in ("could help", "Now you can", "poison", "bites", "badly", "You make", "shows you how"))
        if intro[:1] and intro[0].startswith(ROUTINE) and not mattered:
            return
        quest = "critical" in " ".join(opts.values()) or "minor" in " ".join(opts.values()) or title.startswith("Your goal")
        head = _sentences(intro[:2]) if not pick or quest or len(intro) <= 2 else _sentences(intro[:1])
        self.flush_trip()  # the way here is told first
        if quest:  # a quest step is told by its name, once while you stay at it
            name = title.removeprefix("Your goal: ")
            head = "" if name == self.at_step else name + ("" if name.endswith(("?", ".", "!")) else ".")
            if title.startswith("Your goal") and name != self.at_step:
                head += " " + _sentences([ln for ln in intro[:2] if "much worse" in ln or "worse than" in ln][:1])
            self.at_step = name
        did = _clean(pick)
        did = did[0].lower() + did[1:] if did else ""
        how = ""
        if roll:
            how = {"epic failure": " It went as badly as it could.", "failure": " It did not work.",
                   "epic success": " It went better than anyone could have hoped."}.get(roll.group(2), "")
        tale = f"{head} {'You chose to ' + did + '.' if did and not did.startswith(('take it', 'leave')) else ''}{how} {_sentences(after)}"
        tale = re.sub(r"\s{2,}", " ", tale)
        if quest:
            tale = "★ " + tale.strip()
        self.flush_trip()
        self.para(tale)

    def move(self, block: list[str]) -> None:
        dest = next((re.sub(r" \(\w+\)\.?$", "", ln.removeprefix("You set out for ")) for ln in block if ln.startswith("You set out for")), "")
        events: list[str] = []
        for ln in block:
            m = re.match(r"^\s+\d+:\d+\s+(.*)$", ln)
            if not m:
                if ln.startswith(("The lander", "A ", "New goal")) and not dest:
                    events.append(ln)
                continue
            body = m.group(1)
            if body.startswith(("You reach", "You stop")):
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
            notes = " ".join(events).lower()
            self.trip.append((dest, notes))

    def flush_trip(self) -> None:
        """The day's walking in one line: the places you made for by name, and what the way was like."""
        if not self.trip:
            return
        self.at_step = ""  # you left: a step met again is named again
        named: list[str] = []
        for dest, _ in self.trip:
            if (dest[:1].isupper() or dest.startswith(("the stone", "the ruin", "the town", "the village", "your lander", "the signpost"))) \
                    and dest not in named:
                named.append(dest)
        wild = len(named) < len(self.trip)
        notes = " ".join(n for _, n in self.trip)
        said = [f"back to {n}" if n in self.been else n for n in named]
        self.been.update(named)
        if said and not said[0].startswith("back to "):
            said[0] = "on to " + said[0]
        to = (" " + ", ".join(said[:-1]) + (" and " if len(said) > 1 else "") + said[-1]) if said else ""
        line = f"You went{to or ' on'}{', and through the wild between' if wild and named else ' through the wild' if wild else ''}."
        extra = []
        if "you lose" in notes or "no longer sure" in notes:
            extra.append("Somewhere along it you lost your bearings.")
        if "lie down" in notes:
            extra.append("You slept where you dropped.")
        if "starving" in notes:
            extra.append("Hunger went with you.")
        if "carries you" in notes or "rides" in notes:
            extra.append("Your mount carried you.")
        if "train" in notes or "ferry" in notes or "caravan" in notes:
            extra.append("Part of it you rode with others.")
        self.para(" ".join([line] + extra))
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
                    asked, since = [], False
                    for ln in block:  # what the ship heard of the site since the last landing is told too (M45)
                        since = ln.startswith("Since the last landing here") or (since and ln.startswith("  "))
                        if since or not ln.startswith(("GOAL", "  ", "The lander's scanner", "New goal", "⧗")):
                            asked.append(ln.strip())
                    self.para(_sentences(asked))
                else:
                    self.move(block)
            elif phase == "SOLVE":
                self.solve(block)
            elif phase == "THE END":
                self.end(block)
        self.flush_trip()
        return "\n\n".join(self.out)


def tell(text: str) -> str:
    """A transcript (or a run's log) as a tale."""
    return Teller(text).tell()


# --- the run's log ------------------------------------------------------------------------------
CAP = 40000  # lines held before they are written out (a scene driven with no game round it)
BUFFER: list[str] = []  # what was written since the last choice


def tee(write: Callable[[str], None]) -> Callable[[str], None]:
    """A writer that also keeps, as plain text, what it writes for the run's log."""
    if getattr(write, "teed", False):
        return write

    def out(text: str) -> None:
        write(text)
        BUFFER.extend(marks.plain(str(text)).split("\n"))
        del BUFFER[:-CAP]

    out.teed = True  # type: ignore[attr-defined]
    out.plain = getattr(write, "plain", False)  # type: ignore[attr-defined]
    if marks.wants(write):
        out.marks = True  # type: ignore[attr-defined]
    return out


def log_path(save_path: Path) -> Path:
    return save_path.with_name(save_path.stem + ".tale.log")


def page(header: str | None, text: str, labels: list[str], chosen: int) -> None:
    """The page a choice was made on, as the text loop would have written it, and the choice."""
    BUFFER.append("")
    if header:
        BUFFER.extend(marks.plain(header).split("\n"))
    BUFFER.extend(marks.plain(text).split("\n"))
    BUFFER.extend(f"  {i}. {marks.plain(lb)}" for i, lb in enumerate(labels, 1))
    BUFFER.append(f"> {chosen}")


def flush(save_path: Path | None) -> None:
    """Write what was kept to the run's log beside the save."""
    if save_path is None or not BUFFER:
        BUFFER.clear()
        return
    try:
        with log_path(save_path).open("a", encoding="utf-8") as f:
            f.write("\n".join(BUFFER) + "\n")
    except OSError:
        pass
    BUFFER.clear()


def finish(save_path: Path) -> str:
    """The run is over: its log told as a tale, and the log cleared for the next one."""
    flush(save_path)
    path = log_path(save_path)
    if not path.exists():
        return ""
    text = path.read_text(encoding="utf-8")
    path.unlink()
    return tell(text)
