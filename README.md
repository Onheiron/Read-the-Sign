# Read the Sign

A text-based sci-fantasy roguelite RPG for your terminal.

You are a space explorer. Every run you land on a planet, new or already
visited, and you never see its map: you only read what your character
perceives. Every description is a roll on your stats, your luck and the
state of the world.

## Status

Milestone M1, the vertical slice. You choose one of three generated peoples
and a name, then land on a generated island planet: hills, mountains,
rivers, forests, ruins, standing stones and signposts in the planet's own
language. Every description is a perception roll on line of sight,
distance, Perception and Luck. Looking around again (reroll) and recalling
the previous view (back) spend Attention, which comes back when you rest.
Actions come from what was described.

Next: day and night, weather, fauna, settlements, combat and cards (M2).

## Run it

Python 3.11 or newer.

```sh
pip install -e ".[dev]"
read-the-sign                     # a new planet
read-the-sign --seed 123          # a given planet (build seed)
read-the-sign --load path/to/save.json
pytest
```

Saves go to `~/.read-the-sign/saves/` unless `READ_THE_SIGN_SAVE_DIR` or
`--save` says otherwise.

## Feature flags

Work in progress lands on `main` behind flags in
`src/read_the_sign/features.py`. Override them with `--features` or the
`READ_THE_SIGN_FEATURES` variable: `world` turns a flag on, `-world` off.

## Seeds

A planet has a **build seed**, fixed for that planet (geography, languages,
history), and an **event seed**, new for every run (story and quests). Every
system draws from its own named stream (`read_the_sign.rng.stream`), so the
same seed always rebuilds the same world.
