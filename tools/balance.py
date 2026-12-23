"""M35: measure how runs go (Carlo, 2026-12-22, "ok col bilanciamento").

python tools/balance.py N [STEPS] [JOBS] [OUT_DIR]

Plays N runs of tools/playtest_agent.py on sites of fresh random star systems (peopled sites only), JOBS at a time,
and sums them up: how they ended (won, failed, dead, faded, unfinished), on which day, how far the quest got, and
what killed the dead (the roll or the event just before the fall). Transcripts go to OUT_DIR (default a temp dir).
"""

from __future__ import annotations

import collections
import concurrent.futures as cf
import pathlib
import random
import os
import re
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))


def pick_site(r: random.Random) -> str:
    from read_the_sign.system import system

    while True:
        seed = r.randrange(1, 10**6)
        s = system(seed)
        bodies = [(i, b) for i, b in enumerate(s.bodies) if b.sites and b.peoples]
        if bodies:
            i, b = r.choice(bodies)
            return f"{seed}:{i}:{r.randrange(len(b.sites))}"


DEATH = re.compile(r"You fall and do not get up|Your journey on this planet is over|you die|You die", re.IGNORECASE)
ROLL = re.compile(r"\((\w+) roll -?\d+: ([a-z ]+)\)")


def cause(lines: list[str]) -> str:
    """What killed the body: the last roll before the end, with the scene it was in, or the last thing said."""
    end = max((i for i, ln in enumerate(lines) if DEATH.search(ln)), default=len(lines))
    before = lines[max(0, end - 40): end]
    text = " ".join(before).lower()
    if "starv" in text or "hunger" in text:
        kind = "hunger"
    elif "air" in text and ("gear" in text or "dies" in text or "breathe" in text):
        kind = "gear/air"
    elif "poison" in text:
        kind = "poison"
    elif any(w in text for w in ("strike", "claws", "bites", "jaws", "it lunges", "fight")):
        kind = "fight"
    else:
        kind = "other"
    rolls = [ROLL.search(ln) for ln in before]
    last = next((m for m in reversed(rolls) if m), None)
    how = f"{last.group(1)} {last.group(2)}" if last else "no roll"
    return f"{kind} ({how})"


def play(args) -> dict:
    site, event, steps, out = args
    path = out / f"run-{site.replace(':', '_')}-{event}.txt"
    save = out / f"save-{site.replace(':', '_')}-{event}.json"
    env = {"PLAYTEST_SAVE": str(save), "PYTHONPATH": str(ROOT / "src"), "PATH": "/usr/bin:/bin:/usr/local/bin",
           **{k: v for k, v in os.environ.items() if k.startswith(("PLAYTEST_RANDOM", "PLAYTEST_GEAR", "PLAYTEST_MODS", "READ_THE_SIGN"))}}
    try:
        res = subprocess.run([sys.executable, str(ROOT / "tools" / "playtest_agent.py"), site, str(event), str(steps)],
                             capture_output=True, text=True, timeout=900, env=env, check=False)
        text = res.stdout + res.stderr
    except subprocess.TimeoutExpired:
        text = "TIMEOUT"
    path.write_text(text)
    lines = text.splitlines()
    done = next((ln for ln in reversed(lines) if ln.startswith("DONE")), "")
    m = re.search(r"saga level (\d+) .* ending (\S+) title .* over (\S+) day (\d+)", done)
    crash = "Traceback" in text
    if not m:
        return {"site": site, "event": event, "end": "crash" if crash else "timeout", "day": 0, "level": 0, "file": str(path)}
    level, ending, over, day = int(m.group(1)), m.group(2), m.group(3) == "True", int(m.group(4))
    end = ("won" if ending == "mended" else "failed" if ending == "failed" else ending if ending in ("faded", "recalled")
           else "dead" if over else "unfinished")
    return {"site": site, "event": event, "end": end, "day": day, "level": level, "crash": crash, "file": str(path),
            "cause": cause(lines) if end == "dead" else ""}


def main() -> None:
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 20
    steps = int(sys.argv[2]) if len(sys.argv) > 2 else 3000
    jobs = int(sys.argv[3]) if len(sys.argv) > 3 else 6
    out = pathlib.Path(sys.argv[4]) if len(sys.argv) > 4 else pathlib.Path(tempfile.mkdtemp(prefix="balance-"))
    out.mkdir(parents=True, exist_ok=True)
    r = random.Random(int(os.environ["BALANCE_SEED"])) if os.environ.get("BALANCE_SEED") else random.Random()  # paired runs
    runs = [(pick_site(r), r.randrange(1, 10**6), steps, out) for _ in range(n)]
    with cf.ThreadPoolExecutor(jobs) as ex:
        results = list(ex.map(play, runs))
    ends = collections.Counter(x["end"] for x in results)
    print(f"{n} runs, {steps} steps each; transcripts in {out}")
    print("Endings: " + ", ".join(f"{k} {v}" for k, v in ends.most_common()))
    dead = [x for x in results if x["end"] == "dead"]
    if dead:
        days = sorted(x["day"] for x in dead)
        print(f"Dead on day: {days}  (median {days[len(days) // 2]}, within 10 days: {sum(d <= 10 for d in days)})")
        print("Killed by: " + ", ".join(f"{k} {v}" for k, v in collections.Counter(x["cause"] for x in dead).most_common()))
    levels = [x["level"] for x in results]
    print(f"Quest steps done: {sorted(levels)}  (mean {sum(levels) / max(1, len(levels)):.1f})")
    days = [x["day"] for x in results if x["end"] != "crash"]
    print(f"Days played: mean {sum(days) / max(1, len(days)):.1f}")
    for x in results:
        if x["end"] in ("crash", "timeout") or x.get("crash"):
            print(f"  {x['end'].upper()} {x['site']} {x['event']}: {x['file']}")


if __name__ == "__main__":
    main()
