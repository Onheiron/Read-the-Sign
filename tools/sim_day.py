"""Watch the living world (M42): simulate a site for some days, then tell hours at a town and along a road.

    python tools/sim_day.py SYSTEM:PLANET:SITE EVENT_SEED [DAYS] [TOWN_INDEX]
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from read_the_sign import clock
from read_the_sign.codex import Codex
from read_the_sign.fauna import generate_species
from read_the_sign.flora import generate_flora
from read_the_sign.marks import plain
from read_the_sign.sim.engine import Sim
from read_the_sign.sim.names import Names
from read_the_sign.sim.tell import Teller
from read_the_sign.state import RunState
from read_the_sign.system import seeds, world_for


def main() -> None:
    site, ev = sys.argv[1], int(sys.argv[2])
    days = int(sys.argv[3]) if len(sys.argv) > 3 else 12
    b, s = seeds(site)
    st = RunState(build_seed=b, site=s, event_seed=ev)
    w = world_for(st)
    clock.use_planet(w.planet, clock.year_offset(ev))
    flora = generate_flora(w)
    sim = Sim(w, generate_species(w), flora, ev)
    teller = Teller(sim, Names(sim, Codex(st, w, flora)))
    towns = sorted(sim.towns.values(), key=lambda t: -len(sim._townsfolk(t)))
    town = towns[int(sys.argv[4]) % len(towns)] if len(sys.argv) > 4 else towns[0]
    named = [p for p in sim._townsfolk(town) if p.named]
    teller.known.update(p.id for p in named[:3])
    sight = [(town.pos[0] + dx, town.pos[1] + dy) for dx in range(-3, 4) for dy in range(-3, 4)]
    sim.run(sim.t + 24 * 2)
    total = distinct = 0
    for day in range(days):
        for hour in (7, 12, 18, 23):
            while clock.moment(sim.t).hour != hour % clock.moment(sim.t).length:
                sim.hour()
            m = clock.moment(sim.t)
            lines = teller.here(town.pos, sight)
            if lines:
                print(f"\n-- day {m.day}, {m.period} ({sim.season}) in {town.name} --")
                for line in lines:
                    print("  " + plain(line))
                total += len(lines)
        if day % 3 == 2:  # ask someone what is going on
            folk = [p for p in sim._townsfolk(town) if tuple(p.pos) == tuple(town.pos) and p.age > 15]
            if folk:
                p = max(folk, key=lambda q: (len(q.beliefs), q.id))
                said = teller.news(p, town)
                if said:
                    print(f"\n  You ask {plain(teller.who(p))} what is new.")
                    for line in said:
                        print(f"  \"{plain(line)}\"")
        sim.run(sim.t + 24 - clock.moment(sim.t).hour)
    distinct = len(teller.told)
    kinds = {}
    for e in sim.events:
        kinds[e.kind] = kinds.get(e.kind, 0) + 1
    print(f"\n{total} sentences, {distinct} distinct; events kept: {kinds}")
    for t in towns:
        print(f"  {t.name}: {len(sim._townsfolk(t))} people, granary {round(t.granary)}, troubles {[k for k, _ in sim.troubles(t)]}")


if __name__ == "__main__":
    main()
