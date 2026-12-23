"""M45: the bot lands on the same site again and again; the site's living world goes on between landings.

Usage: python tools/return_agent.py SITE EVENT STEPS [LANDINGS] [GAP_DAYS] [OUT_DIR]
Each landing is tools/playtest_agent.py with a fresh event seed (EVENT + n); odd landings wear the same body ("bot"),
even ones a new one, so both being known and being a stranger come up. Transcripts go to OUT_DIR (default: a temp dir).
M47: SITE may be several sites of one planet, comma-separated (landing n goes to the n-th, round): word of a body goes
from one to the other. RETURN_BODY=same wears "bot" every time.
"""
import os
import pathlib
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
sites, event, steps = sys.argv[1].split(","), int(sys.argv[2]), sys.argv[3]
landings = int(sys.argv[4]) if len(sys.argv) > 4 else 3
gap = float(sys.argv[5]) if len(sys.argv) > 5 else 40
out = pathlib.Path(sys.argv[6]) if len(sys.argv) > 6 else pathlib.Path(tempfile.mkdtemp())
out.mkdir(parents=True, exist_ok=True)
keep = out / "sites"
keep.mkdir(exist_ok=True)
for f in keep.iterdir():
    f.unlink()
epoch = 0.0
for n in range(landings):
    body = "bot" if n % 2 == 0 or os.environ.get("RETURN_BODY") == "same" else f"bot{n}"
    site = sites[n % len(sites)]
    env = dict(os.environ, PLAYTEST_KEEP=f"{keep}:{epoch}:{body}", PLAYTEST_SAVE=f"return-{event}.json")
    res = subprocess.run([sys.executable, str(ROOT / "tools" / "playtest_agent.py"), site, str(event + n), steps],
                         capture_output=True, text=True, env=env, check=False)
    path = out / f"landing-{n + 1}.txt"
    path.write_text(res.stdout + res.stderr)
    days = next((line.split(" day ")[-1] for line in res.stdout.splitlines() if line.startswith("DONE")), "?")
    print(f"landing {n + 1} ({body}, {site}): {path}; days {days}; " + ("Traceback!" if "Traceback" in res.stderr else "ok"))
    try:
        epoch += float(days) + gap
    except ValueError:
        epoch += gap
