# Read the Sign

A text roguelite for the terminal, in a sci-fantasy universe where everything is generated.

You are a scout with a ship. Every run you send a body down to a planet, and you never see that planet's map: you
know only what your body perceives. Every description is a roll on where you stand, what you can see, your stats,
your luck and the state of the world.

Nothing is written by hand and nothing uses an AI model. Rules make all of it from a seed:

- the star system and the deep past of each planet;
- the chemistry of its seas and air, its climate, rivers and biomes;
- the plants and the beasts, with senses fit to their sun;
- the peoples, their languages, their history and how far their tools have come;
- the towns, roads and money;
- the trouble that is waiting for you.

## Install and play

You need Python 3.11 or newer and a terminal of at least 100×32 characters. The game has no dependencies.

```sh
pip install .
```

```sh
read-the-sign
```

You start aboard your ship. Pick a planet on the system map, scan it from orbit, choose a site and the body that goes
down, and land. To play from a clone without installing:

```sh
PYTHONPATH=src python -m read_the_sign
```

Saves, the ship's log and your settings live in `~/.read-the-sign/saves/` (or in `READ_THE_SIGN_SAVE_DIR`).
Pause → *Erase all saves* starts everything anew.

## Keys

| Key | What it does |
|---|---|
| ↑ ↓, Enter, 1-9 | choose |
| E | explain a coloured word: a plant, a beast, a people, a place |
| J | journal: the land and the sky now, the map, the encyclopedia, the quest, your body, the log |
| M | the map |
| B | backpack: eat, use, hold, throw away |
| H | help: keys and symbols |
| P / Esc | pause: save, call the ship, settings |

The first time something comes up, a few lines beside the text tell you how to read it. You can turn them off in
Settings, together with the colours and the question asked before a choice that could kill you.

## A run

- **Move.** Every choice is a place to go. The hours are a guess until you have walked the way. Before you set out, the
  route card tells you the food the trip takes, the beds on the way and the dangers you know of.
- **Solve.** At a place you do something: gather, hunt, talk, trade, search a ruin, or take a step of your quest. A
  roll shows its stat, your odds and the number the d20 needs. A quest step also says what a failure costs
  (controlled, risky, desperate) and how much a success gets done.
- **Loot.** What you do well gives a find: take one thing or nothing.
- **The quest.** One trouble per run, rooted in the planet: a poisoned well, a feud from its history, a reactor going
  wrong, a god to fool. Its steps form a tree: what each way needs first, and why the trouble happened at all.
  Failing usually bars one way and brings in someone who can show you how. Only a few failures lose the quest.
- **The body.** It eats, tires and can be hurt. It has 60 days on the planet. When it dies it is lost for good. A
  body that wins comes back with a title, and its titles help it wherever they fit.
- **The planet remembers.** What you did, the standing you earned and the troubles you left all carry over to the
  next landing there.

## For developers

```sh
pip install -e ".[dev]" && pytest
```

- **Feature flags.** Work in progress lands on `main` behind flags in `src/read_the_sign/features.py`. Override them
  with `--features` or `READ_THE_SIGN_FEATURES`: `name` turns a flag on, `-name` turns it off.
- **Seeds.** A planet has a *build seed* that fixes its land, peoples and history, and an *event seed* that is new for
  every run and decides the story. Every system draws from its own named stream (`read_the_sign.rng`).
- **Tools** in `tools/`:
  - `playtest_agent.py` plays a run with a bot;
  - `balance.py` plays many runs and sums up how they ended;
  - `hud_play.py` plays through the HUD and saves its screens;
  - `chronicle.py` tells a transcript as a tale.
- **Inspector.** `read-the-sign-inspect` shows everything generated for a run in a browser.
- **Code map.** `CLAUDE.md` has it, with the history of every milestone.
