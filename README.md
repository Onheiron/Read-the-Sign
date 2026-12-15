# Read the Sign

A text-based sci-fantasy roguelite RPG for your terminal.

You are a space explorer. Every run you land on a planet, new or already
visited, and you never see its map: you only read what your character
perceives. Every description is a roll on your stats, your luck and the
state of the world.

## Status

Milestone M0: the project skeleton. There is a game loop with a placeholder
description, seeds, saving and tests. The world, perception and story
systems come next.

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

## Seeds

A planet has a **build seed**, fixed for that planet (geography, languages,
history), and an **event seed**, new for every run (story and quests). Every
system draws from its own named stream (`read_the_sign.rng.stream`), so the
same seed always rebuilds the same world.
