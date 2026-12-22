"""M33: a voyage across a star system on one profile, by a crude bot: crossings and their events, traders, derelicts
and moons, the exchange. Landings are left out (tools/playtest_agent.py plays those).

    python tools/voyage_agent.py SYSTEM_SEED BOT_SEED STEPS
"""

import pathlib
import random
import sys
import tempfile

from read_the_sign import marks, space
from read_the_sign.character import STATS
from read_the_sign.profile import Avatar, Profile
from read_the_sign.ship import PlanetScene, ShipScene, ShopScene

seed, bot, steps = int(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3])
r = random.Random(bot)
d = pathlib.Path(tempfile.mkdtemp())
p = Profile(system_seed=seed, credits=20)
p.gear.update({"psuit": 1, "cell": 3})
for i, name in enumerate(("Keeper", "Wanderer")):
    p.avatars.append(Avatar(f"a{i + 1}", name, "ship-born", {s: 3 for s in STATS}))
out: list[str] = []
ship = ShipScene(p, d / "p.json", d / "r.json", out.append)
scene = ship
for _ in range(steps):
    out.append("")
    out.append(marks.plain(scene.header()))
    out.append(marks.plain(scene.describe()))
    acts = scene.actions()
    labels = [marks.plain(a.label) for a in acts]
    for i, label in enumerate(labels):
        out.append(f"  {i + 1}. {label}")
    if isinstance(scene, ShipScene):
        pick = next((i for i, l in enumerate(labels) if l.startswith("Visit the galactic") and (p.fuel < 40 or p.hull < 5) and p.credits >= 3), None)
        if pick is None:
            pick = r.choice([i for i, l in enumerate(labels) if l.startswith("Set course") and "in orbit" not in l])
    elif isinstance(scene, ShopScene):
        pick = next((i for i, l in enumerate(labels) if l.startswith("Go to the yard")), len(labels) - 1)
    elif isinstance(scene, PlanetScene):
        moons = [i for i, l in enumerate(labels) if "down to the moon" in l]
        pick = r.choice(moons) if moons and r.random() < 0.5 else labels.index("Back to the bridge")
    elif isinstance(scene, space.TraderScene):
        pick = next((i for i, l in enumerate(labels) if l.startswith(("Fill", "Mend", "Sell"))), len(labels) - 1)
    elif isinstance(scene, space.ExpeditionScene):
        go = [i for i, l in enumerate(labels) if l.startswith("Go on")]
        pick = go[0] if go and scene.hp > scene.hp_max // 2 else next((i for i, l in enumerate(labels) if l.startswith("Change a cell")), labels.index("Come back to the ship") if "Come back to the ship" in labels else 0) if not go else labels.index("Come back to the ship")
    else:
        rated = [i for i, l in enumerate(labels) if "good odds" in l or "sure" in l]
        board = [i for i, l in enumerate(labels) if "to board it" in l]
        pick = (board or rated or [r.randrange(len(labels))])[0] if r.random() < 0.8 else r.randrange(len(labels))
    out.append(f"> {pick + 1}")
    nxt = acts[pick].run()
    scene = nxt if nxt is not None else scene
    if all(a.lost for a in p.avatars):
        out.append("Every body is lost.")
        break
print("\n".join(out))
print(f"DONE epoch day {int(p.days)}, credits {p.credits}, fuel {p.fuel}, hull {p.hull}, relics {len(p.relics)}, "
      f"rival {p.rival}, lost {[a.name for a in p.avatars if a.lost]}")
