# Read the Sign

A text-based sci-fantasy roguelite RPG for your terminal.

You are a space explorer. Every run you land on a planet, new or already
visited, and you never see its map: you only read what your character
perceives. Every description is a roll on your stats, your luck and the
state of the world.

## Status

Milestone M2, a living world. On top of the M1 slice (generated island,
peoples, perception rolls, reroll and back):

- descriptions come from a small grammar that groups what you see and
  orders it from near to far;
- time passes hour by hour, with night, dawn, dusk and weather that
  shorten your sight; you sleep until dawn;
- ten generated species roam their biomes; you can observe them to learn
  their name and nature, approach, or fight;
- fights are turn-based: strike, guard or flee;
- one village per planet, with signposts pointing to it, villagers who
  tell you where ruins are, and an inn;
- rewards (a fight won, a ruin searched, the village reached) offer cards
  with six rarities, as in Birds vs Bats; you can reroll an offer a few
  times per run.

M3 adds the story: a quest graph generated from the planet and the run.
Find the village, hear of the Ancients from the elder, recover fragments
of a key from three ruins or from the guardian of the farthest one, read
the standing stone with two fragments, and climb to the spire at the
highest point of the planet, where you decide what to do with the
signal. The ending and your build give your avatar a title (Herald the
Unseen, Keeper Beastbane...). The village also gives side quests. Steps
open in tiers, and anything you did before a step opened still counts.

M4 adds the ship. You start aboard: set course for a new planet or return
to one you visited, grow a new avatar or wear one you used before. Avatars
keep their titles, and every word of a title is +1 to a stat when they
land (Keeper the Unseen lands with +2 Stealth). They also keep their
standing with each planet's village. Planets remember: the ending of a
visit decides the story of the next one (wake the signal and silver
hunters walk the planet; silence it and the village mourns), and the
ship's log shows how much of each planet you have explored. Saves live in
`~/.read-the-sign/saves/` (`profile.json` and the landing in progress).

Planets now have a past. Three peoples, each with its own language, settle
the land over three centuries: villages grow into towns, wars burn some of
them, and what is left is ruins with a story you can dig up. Roads link the
living settlements, signposts name them, and caravans, pilgrims and
messengers travel the roads with news and rumours. Ask in town about the
old days to hear the chronicle. Seasons turn every ten days and change the
weather (flag `civ`).

M5 makes planets alien and survival real. Each planet has its own star
system (up to three suns on their own cycles, so one can set while another
rises and the light never quite repeats), moons, day and year length,
tilt-driven seasons, gravity and air that weigh on your body, its own kind
of weather, and alien plants and animals in every description (flag
`alien`). Your new body is weaker for the first days; food and energy run
down, so you forage (some plants are poison until you learn better), fish,
hunt, and find a place to sleep (flag `survival`). Places, people and
creatures give rolled loot: tools such as a blade, a rope or a lantern, food,
and knowledge such as old stories, gossip and plant lore, each only once.
Stat cards now come only from quest steps (flag `loot`). Every settlement
says which people built it and who lives there now, how they dress and
build, and walking the streets shows their ways (flag `peoples`).

## Run it

Python 3.11 or newer.

```sh
pip install -e ".[dev]"
read-the-sign                     # aboard the ship
read-the-sign --seed 123          # land straight on a given planet (build seed)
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
