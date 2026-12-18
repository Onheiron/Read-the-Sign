# Read the Sign: context for Claude

Read this first. It holds what the owner (Carlo, GitHub `Onheiron`) decided,
how the code is laid out, where the game stands and what he complained about
last. Keep it up to date when something important changes.

## How Carlo works

- He writes in Italian; answer in Italian, short and plain. Game text is English only.
- **Trunk-based**: commit and push straight to `main`. No feature branches, no PRs.
  Unfinished work goes behind feature flags; big changes use branch by abstraction.
- **Releases** = pushing a version tag on `main` (none pushed yet; never tag without his OK).
- Propose a new milestone before building it and wait for his OK. Fixes he asks for: just do them.
- Verify facts instead of guessing (e.g. read Birds vs Bats docs before copying a mechanic). Don't waste tokens.
- He often has no PC: play the game with the scripted agent (`tools/playtest_agent.py`) and send him a
  transcript. **Use fresh random seeds every time**: he noticed the same seeds and phrases over and over.
- Do not make Carlo wait for lint and tests (2026-12-17; he repeated it angrily on 2026-12-18: never run the full suite or lint before pushing): push, and GitHub Actions runs `ruff check --line-length 130 src tests`
  and `pytest -q` on Python 3.11 and 3.13. Check the run afterwards (`gh api repos/Onheiron/Read-the-Sign/actions/runs?per_page=1`)
  and fix it if it is red. Run a single test file locally only when you need it to work something out.

## The game (Carlo's vision)

A text roguelite for the terminal, sci-fantasy. You are a space explorer with a ship; each run is a
landing on a planet. You never see the map: everything you know comes from descriptions that are
*rolls* on your position, line of sight, stats, luck and the world's state. Actions are generated from
what was described. Everything is procedural (no LLM): terrain, biomes, climate, rivers, suns, flora,
fauna, peoples, languages, names, history, towns, roads, signs, the story.

Decisions so far:
- Python, no runtime dependencies. Turn-based, menu actions; combat too.
- Ship hub: pick a new planet or replay one (same build seed, new event seed); grow a new avatar or wear
  an old one. Avatars persist, keep their reputation per planet, and earn permanent upgrades from how a
  run ended (title words give stats, e.g. "Keeper the Unseen" lands with +2 Stealth). Past runs' events
  persist on a planet and shape the next story. Each planet has a finite pool of things to do.
- Upgrades follow Birds vs Bats (https://github.com/Onheiron/PY-birds-vs-bats, `docs/cards.md`):
  6 rarities, effects ×1/1.6/2.4/3.5/5/7, guaranteed card of the reward's rarity, others from the
  OTHER_SLOTS table, rerolls and skips. Stat cards now come **only from quest steps**.
- **Loot**: every place reached (once a day), ruin searched, creature killed, people met opens a *find*: it tells
  you what you found, 3 things (4 with Perception mod ≥ 2, +1 with the workshop's "Second look") among tools, supplies,
  food and discoveries, rarity from the place's tier + distance from landing + Luck; you take one or nothing
  (Carlo, 2026-12-18: no rerolls, no counted skips).
- **Turn rhythm**: choose a move → open the find of the new place → read the new place and its moves.
  Moves are short (≤ 2 tiles) and concise ("Walk to the village", "Reach the hills", "Enter the od
  trees"), every action shows its cost in hours. Compass directions belong in descriptions, not labels.
  No standing "forage here": staying put means searching (1h + 1 attention), which also opens a find.
- **Names on sight** (Carlo, 2026-12-16, replaces "described once, then named"): you know what things are called the
  moment you see them; descriptions only name them, the encyclopedia keeps their looks, traits and other peoples' names
  (`Codex.ref` registers a plant on sight, `WorldScene.know_species` an animal; combat uses the same name). Sky,
  season and air are told only when they change; an unchanged view says "nothing has changed".
- Suns follow real geometry: day and night from rotation and the main sun; a close companion rises and
  sets just ahead of/behind it; a far companion drifts round the clock once a year and can light the
  night. Tilt changes day length and seasons.
- Survival: food and energy drain with time (food 1 per 4h awake, energy 1 per 3h since the cycle's longer hours; rough ground and
  heavy gravity tire more); hunger and tiredness lower stats (Carlo, 2026-12-17: a body lands with its stats whole, no days of adapting).
- Generated words go through a blocklist (`lang.py`) after a race came out as "Pedo".

## Code map (`src/read_the_sign/`)

| Module | What it does |
|---|---|
| `features.py` | Feature flags. All on now: world, narration2, time, life, story, ship, civ, loot, survival, peoples, alien, arcs, questgen, cycle, saga, landing, system. Override with `--features` or `READ_THE_SIGN_FEATURES` (`name` on, `-name` off). |
| `rng.py`, `noise.py`, `lang.py` | Named deterministic random streams (sha256), value noise, procedural languages + word filter. Words read like words (Carlo, 2026-12-18, after "Fuqouou", "Eiei", "Oqoq"): `_join` puts a consonant between two vowels of syllables in a row and never says a syllable twice running; `well_formed` refuses three vowels in a row, a doubled a/i/u/y and a piece said twice ("eiei"); names have at least 4 letters. |
| `system.py` | M11 star system (flag `system`): made once from `Profile.system_seed` at the first start (old lone-island records are dropped, living avatars stay). Stars (`alien.make_stars`), 7 planets about ×1.33 apart with the mild ones in the middle; light → kind (`KINDS`: scorched, desert, jungle, temperate, ocean, tundra, frozen; at most two alike), size → gravity, air, moons; orbit → year. Each `Body` has `peoples` (2-4, the same at every site: `planet_cultures`), a `surface` (64×22 globe: height, warmth by latitude, wetness, biome incl. ice) and `sites` (3-5, far apart and of unlike climates: lat, heat, wet, `shape` island/archipelago/coast/inland/highland, 1-3 peoples, a unique name). `world_for(state)` builds `World(build_seed, site)`; `RunState.site` = [system, planet, site]; `Site.event_seed(visits)` = the adventure of the next landing there. Tools take a site as `SYSTEM:PLANET:SITE` (`seeds`). |
| `genesis.py` | M17 the deep past (flag `system`): `make(seed, colour, age, warmth, size, gravity, moons, tilt)` simulates a planet from its star (mass from colour, lifetime, age) through formation (iron/rock/ice; a molten core gives a field, `shield`), outgassing, escape by gravity and heat, stripping without a field, the carbonate cycle, runaway greenhouse, freeze-out, to its solvent (`SOLVENTS`: water, ammonia, methane/ethane, sulphuric acid, nitrogen, molten sulphur; seas that freeze or boil off afterwards are gone) and gases (`GASES`: sky colour, smell). Life by solvent (`CHEMISTRY`) in `STAGES` (none → mats → ... → minds), eras of cause and effect (`Era`, seen from orbit, in rock or by folk), great dyings, `pressures` (heavy, thin, dark, acid, oxygen...) and `Lineage`s (kins) whose answers shape the animals (`fauna._evolved`: size, temper, body, home, activity) and plants (`plant_look`). `kind` (`KINDS`: garden, ocean, jungle, desert, tundra, frozen, hothouse, methane, ammonia, sulphur, barren, dust, frost, iceball), `climate(g)` for the globe, `sky_of`/`smell_of`/`sea_of`/`weather_of` for `alien.make_planet(past=)`. A system is kept only with ≥ `system.PEOPLED`=2 planets with minds (retries `Body.attempt`); lifeless worlds are scanned (their past told from orbit) but have no sites. Fossils are finds (`finds._past`: rock eras where rock shows or at ruins, folk eras from people, bones of dead kins) and fill the encyclopedia's Deep past topic; the Now tab gives thermometer °C (`climate.real`) and what the air is made of. |
| `tech.py` | M18 how far peoples have come: `civilise` (called by `genesis.make`, the last eras of the past, seen by folk) climbs `LEVELS` stone, metal, steam, lightning, signal, beyond by the minds' age and the planet's means (fire needs O₂ ≥ 0.1, else the *growth* path breeds its tools; ores need rock or volcanoes; engines need old buried life), and may fall (`FALLS`: smog, war, engines, plague, left, flare); `Genesis.tech/peak/path/fall`. `levels` gives each people its own (`Culture.tech/peak/path`); `ways` their homes (`HOMES`, `FALLEN_HOMES`), dress, crafts (`CRAFTS`, merged into `questgen.CRAFT_GIVES`/`HOME_VALUES`); `JOBS`/`DOES` name the folk's trades (`folk.Person.job`: engineer, doctor...; old islands unchanged), `TOOLS` what a market sells (`cycle.trade`: "Bargain for a ...", an item keeps its `name`), `STREETS` a line in their towns, `age`/`works`/`summary` for the peoples' entry, explain, creation and the scan. Quest troubles of an age (questgen, weight 4-5): `smog` (level ≥ 2), `reactor` (≥ 3, or the old power-house of a fallen people), `rogue` thinking engine (≥ 4 or peak ≥ 4), `warmachine` (peak ≥ 3 after a war); new knowledge "the makers' words"; causes `c_smog`... in `causes.py`; title Machinist; ESCALATE, GROWS, emptied. Ruins of engine planets have more machine rooms (`depths.plan`). |
| `moods.py` | M18 the mood of a site from its world (`of(world)`: engines → steampunk/scifi, dim sky, old star, a plague or engines' revolt → horror, burned towns and fallen peoples → dark, big hunters → gore; else wonder): `line` (a sentence now and then in the view: `grammar.describe(mood=)`), its own event on the way (`EVENTS`: watcher, carcass, engine, drone, press; `cycle.Events`), `WEIGHT` on others, heavy wounds and death told its way (`cycle.wound`), `FEEL` in the scan (`ship.Scan.ages/feel`). |
| `world.py` | 64×64 region: altitude, climate, biomes, rivers, landmarks; `_civilise` adds settlements, roads, signposts; `world.planet` (alien). With a `site` (M11): its name, its planet, its peoples (`civ.site_cultures`), its shape (`_terrain`: island, archipelago, coast, highland, inland) and its warmth and wetness (`_climate`); its warmth is the site's at the sea's level less 0.6 per height above the usual lowland; `lowland(..., rich)` adds glacier, savanna, badlands, mangrove (only in site worlds, so the old islands are unchanged; every biome table knows them, `test_system` checks it); flora and fauna are the planet's pools (`flora._generate(planet, every biome, 2)`, `fauna._species` 24) filtered to the site's land. |
| `civ.py` | Three peoples (language, race, homes, dress, customs, craft), 300 years of history (founding, growth, wars, conquests, migrations → mixed towns), roads (A*). |
| `hud.py`, `hud_panels.py`, `ui/` | M10 HUD (flag `hud`, only in a real terminal; `__main__.use_hud`): a fixed frame redrawn on every key (M opens or closes the Map from anywhere; `ui/term.py` raw keys + alternate screen after Birds vs Bats, `ui/frame.py` styled cells, ANSI or HTML). Top (`Hud._header`): the phase as a badge and the page title in capitals (where you are, what you face), ⧗ days left, a line of time · season · warmth · weather · suns/moons and gauges (health, food, energy, attention, light) from `hud_env.header`; middle: the text, top left with room round it (`hud.PAD`), laid out by `hud_text.layout` from its block lines (`marks.block`: a trip as a timeline ◆ ├─ time · ╰─ ●/▲, a roll as a coloured badge EPIC FAILURE..EPIC SUCCESS (styles B0..B4) with its outcome under a bar ▌, alerts ▲ such as a full pack, being lost, the run over), the rest as prose; bottom: choices (↑↓, Enter, digits). What a choice writes is cut into pages by `== PHASE ==` lines ("Continue"). P pause (save, save and quit, beam up, settings, erase all saves = full reset with a confirm: `save.erase_all`), J journal (Tab/Shift+Tab or ←→ change tab; Now = `hud_env.now_rows`: light (gauge, suns and moons up, next dawn/dusk) and sight, warmth and how it feels, pressure, humidity, wind, gravity, air, the day as a bar, the year's seasons with how long this one lasts and when the next comes, days left, and what all that does to you (`Env.effects`); Map = `hud_map.py` (M opens it too): the island in ASCII, 2 characters a tile, only what you walked (bright) or saw (dim), roads, rivers, the places you know, camps, your lander, quest steps you know where to find (!), slopes you could not climb, the last way underlined; you as @, or a patch when `unsure`; a cursor moved with the arrows (C back to you, Enter = `place_detail`), a line on the tile under it, a legend column (L) with the places you only heard of; Encyclopedia = `hud_codex.py`: topics (Plants, Animals, Peoples, Places, Sky and air, Materials) that close with Enter, a key to each topic's symbols, one row per entry with a symbols column (safe/poison/untried, layer, yields known; danger, size, day/night; ...), its name in its kind's colour and where it lives on the right; Enter opens an entry in place, + / - open or close all; Quest = a sheet from `hud_panels.quest_rows`: goal and stake, a bar of steps done, the 7 stages step by step, the way as a tree (steps taken on the spine, the others told at each fork as left aside or lost, the open steps with `Node.about`, where and the ways lost, the steps beyond only counted), word along the way; Avatar = a laid-out sheet from `hud_panels.avatar_rows`: condition gauges, the 18 stats in five groups with a bar each, what hunger and tiredness take away for now (`survival.causes`), titles, ways you know; Log), B backpack (`hud_panels.Backpack`: gauges for gear and food bag, the things by kind with an icon and their rarity in its colour R0..R5, a card of the chosen one beside the list: `item_card`; Enter = eat/use/throw away), E explain (every marked word of an explained kind; `>word<`, Enter shows `hud_panels.explain(ws, kind, key)`). The text is always coloured by the kind of its marks (`ui/frame.KIND_STYLE`, Carlo: easier to read): plants/materials green,
animals magenta, peoples cyan, places/rivers/land words yellow, suns/moons bold yellow, directions bold blue, times bold. `ui/frame.wrap` lays marked text out in `Line`s (a name cut over two lines stays one word), `Frame.line` draws them, `fit` cuts one line. `game.UI["hud"]` moves pack/encyclopedia/journal off the CHOOSE list and the quest's clues into the journal (`state.quest_notes`, "✦ Journal updated (J)"). `game.Game.choose` is shared by both loops; the text loop stays for the bot and the tests. `tools/hud_shot.py B E OUT keys... @` saves screens as text and HTML (screenshots with Playwright). |
| `hud_codex.py` | The journal's Encyclopedia (see the HUD row): `entries(ws)` by topic, `CodexView`. Places lists every place you know (✓ been there, ◌ seen or shown the way, ? only heard of: which way and its name, nothing of the land; `place_detail` says no more). |
| `hud_env.py` | The journal's Now tab and the HUD header: `Env(ws)` (light, warmth, humidity, pressure, wind, gravity, season, sight), `now_rows`, `header`. |
| `hud_map.py` | The journal's Map (see the HUD row): `cell` (glyph, style of a tile as you know it; a place is drawn once you saw its tile or know where it is), `cursor_text`, `MapView`. Map styles in `ui/frame.MAP_STYLES`. |
| `marks.py` | Marked text (Carlo, 2026-12-17: "a solid highlighting engine, not patches"): the words of the prose that stand for something carry a mark where they are written (private-use characters: kind + key + text). Generated names are `marks.Name` (a str: plain as data, marked inside f-strings): landmarks/settlements (`place`, key "x,y"), peoples (`Culture.name`, key = index), rivers, suns and moons (`sky`), materials and plant food (`items.name`). Lines that say what they are: `marks.block(kind, text, arg)` (trip/step/rest/arrive/stop, roll, alert); `marks.plain`/`spans` read them as they always read (`FORMAT`). Changes to your body are `marks.change(what, n)` (kinds gain/loss): a badge in the HUD (icon as in the header: ♥ ◒ ϟ ◉, green or red), "(-3 health)" everywhere else; a SOLVE never writes them in its text: `EncounterScene._pick` keeps a ledger and `cycle.tell_changes` writes one line of badges after the outcome (before the fall if you die), `wound` outside a SOLVE writes its own. Phrases made on the spot use `marks.tag` (plants `Codex.ref`/`plant_ref`, animals `_creature_name`, land nouns in `grammar._noun`/`short_name`, times in `mind.say`/`_span`, directions via `World.bearing` and `marks.direction`; `World.direction_to` stays data). What you learnt of a thing follows its name wherever the HUD writes it (Carlo, 2026-12-18): `marks.known` (set by `Hud.draw` to `WorldScene.known_mark`) adds ✓/✗ after a plant known safe or poison when the text is laid out (`marks.spans`), so old lines show it too. Rules: data never holds marks (keys, item names, codex titles, legs, seeds: `rng.derive_seed`, `queue_find`, `Codex.add`, `add_item` plain at the sink; a name in a key is `{name!s}`); prose kept for the journal may. Only the HUD's writer takes marks (`marks.wants`); every other writer, the bot (`Action.plain`), tools and the inspector get plain text. Use `marks.cap`/`uncap`/`lower`/`plural` on prose, never slice a marked string. |
| `mind.py` | M9 mental map (flag `mind`): guessed times (walked = exact, seen = judged by eye with Perception, unseen = taken as open land), legs measured per trip (`state.legs`, journal "Ways you know"), lost bearings under trees/at night/in fog (`state.unsure` vs Instinct, found again on a road, a known place or a walked way; unsure tiles are not learnt as walked), places noted on the way (`noted:x,y`) and signs read in passing (road time). |
| `climate.py` | Warmth and light at a tile and hour (frost, plants answering to light, the status line's feel); `height`, `humidity`, `pressure` (atm, from the planet's air and altitude), `wind` (force 0-7 and where from, fixed per weather block and region). |
| `alien.py` | Planet: suns (`primary`/`close`/`wide`), moons, day/year length, tilt, gravity, air, sky, weather, scanner summary. |
| `clock.py` | Turn = 1 hour. Moment/period/season/weather; follows the planet via `clock.use_planet` (module global). |
| `flora.py` | 38 plants per planet in layers (canopy, ground, shrub, rock, water), patchy by noise; traits = part × doing. |
| `fauna.py` | Species (alien body plans when `alien`), spawning by biome and time. |
| `codex.py` | Encyclopedia + landscape text: names in the avatar's language, first-look descriptions, land nouns from flora. |
| `perception.py` | Line of sight, facts per sector, the perception roll. |
| `grammar.py` / `narration.py` | Facts → prose (v2 grammar / v1 fallback); settlement descriptions. |
| `scenes.py` | `WorldScene` (the main loop: actions, moves, arrival, finds queue, talk, streets, inn, ruins), creation, ending. |
| `finds.py` | Finds (eggs): tiers, option building, `FindScene`. |
| `items.py`, `pack.py` | Hands (M14): `HELD` tools (blade, buckler, lantern, spyglass, vessel) take one of two hands (`hold`, `put_away`, `in_hand`, `free_hands`; the item dict carries `held`); `bonus` counts such a tool only while it is held or a hand is free to take it up (a fight takes up blade and buckler by itself: `life.CombatScene`); worn and packed tools need none. What a tool in hand lets you do (`cycle.held_verbs`): survey the land through a spyglass from high ground (notes far places), light your way under a ruin (`depths.light`), collect a plant's sap in a vessel (an essence), cut plants clean with a blade (`gather`); a snare in the pack: set it where small beasts graze. New tools: sealed vessel, fire kit (fire anywhere, warmer and safer sleeping out), lodestone needle (less lost: `Events`, `mind.drift`). Pack/backpack: Hold / Put away, "✋ in hand", hands on the Avatar sheet. Tools/supplies with rarity, pack and food bag, eating, knowledge as loot (talk). A full pack: what you chose (a find, a SOLVE's gain: `add_item` with ask on) waits in `state.overflow` and `Game.choose` puts `pack.SwapScene` first (leave it, or take it and leave something you carry); what you pick up in passing (ask off) is just left. |
| `survival.py` | Food, energy, adaptation, effective stats. |
| `life.py` | Combat, card rewards (`CardOfferScene`). `cards.py`: the card table. A fight is read (Carlo, 2026-12-18, "fix combat"): Strike [Agility], Guard [Calm], Drive it off [Courage, Presence; easier on small, skittish, hurt beasts; no meat, no find], Try to flee [Agility, Stealth; easier from beasts not out to kill, each failed try +15%], each with its odds; a beast that is not aggressive may break off when badly hurt (`MORALE`); an alert when you are below 40% health. Large beasts hit 2-6. In the cycle a hunt's epic failure (`cycle.hunt`, starving's hunt) is `cycle.turned_on`: the quarry attacks and the fight decides, no one-line death. Simulated sensible player: 0% deaths with small beasts, 1-5% medium, 4-15% large. |
| `quest.py` | Quest graph: arcs, steps, endings. First visits (flag `arcs`) pick signal, feud (two peoples and a town burned in the generated history) or beast (a hunter's lair); a signal ending leads to hunters/mourning. `Story.spire` is where the ending plays, `Story.stage` its name. |
| `questgen.py` | M6 quest engine (in the game with flag `questgen`, via `questplay.py`): one quest per run. The goal is a *problem* the planet produced (poisoned well from a toxic plant near a town, a beast raiding a town, feud from history, dark/flooded Ancient ruin, bridge down on a road, winter in a cold town, famine, fever, cracked bell, rebuilding a burned town). Each problem lists fixes = verb + stat check + needs; needs become WHATs solved by generic rules: `have` material properties (gather a plant, take an animal part, trade a people's craft, bind two materials), `trust`, `know` (tongue, Ancient word, safe food), `lair`, `past` a beast, `cross` a river / `range` / `journey` only on the real walking path and once per quest. Failed HOW = closed; same WHAT = one node; need leading back up = dilemma. `tools/quest_test.py` writes 10 quests to `quest-tests/`. |
| `materials.py` | What plants and animals yield: materials with 30 properties (sticky, fibrous, hard, sharp, buoyant, waterproof, flammable, glowing, resonant, scented, toxic, healing, nutritious, warm, cold, soft, absorbent, elastic; M14: conductive, magnetic, fermentable, corrosive, brittle, dense, oily, pigmented, bitter, sweet, insulating, numbing; at most 5 per material), values 1–9, plus the Ancients' scrap in ruins (`ANCIENT`: wire, lodestone, glass, cells, metal, grease; ruin finds give it, quests know where), from plant traits/texture and animal body/coat. Used by questgen as recipe ingredients, and as loot: finds offer materials (from the beast killed or the plants of the tile), gathering a quest plant packs it, and a material in the pack solves the quest's "Get something" WHATs (`Play.check_pack`). |
| `questplay.py` | Plays the questgen graph in a run: save keeps `qg_solved` (WHATs) and `qg_closed` (HOWs). A HOW is offered as an action ("… [Stat, odds] (2h)") when its needs are solved and you stand at its place (or anywhere if it has none); fail = closed (with every HOW of the same text and place). Goal solved → ending `mended` (title Mender); goal with no way left → ending `failed`. Goals list shows ready HOWs with distance and direction. |
| `cycle.py` | M7 run rhythm (flag `cycle`): MOVE, SOLVE, LOOT, CHOOSE. `place_fauna` gives every species fixed homes (herds/dens) at build time, `herd_pos` roams them near home, `awake` by period. `route` = quickest walk (A*, roads fast). `WorldScene._journey` walks the whole path hour by hour, draining food/energy as it goes (`_predrained` so `_body` does not count it twice) and eating automatically when hungry (`pack.auto_eat`: only food known safe, the biggest meal that fits, else the smallest), stops when energy or food runs out with an interruption encounter (`starving`: taste unknown food with a Perception check, forage, hunt; `exhausted`: sleep here, look for shelter, drink a tonic), notes herds and plants seen for the arrival recap, and `Events.roll` may stop it with an encounter (beast awake near the way, river ford, robbers, travellers, trap, lost, weather, sickness, something off the path; each kind once a day). `EncounterScene`: options = stat (+ bonus from tools/materials/knowledge), d20 + 2*stat + bonus - 16 gives 5 degrees (epic failure to epic success); outcomes change hp/food/energy/time/items and queue finds with a rarity shift. Time runs slower in the cycle (Carlo: longer hours make food matter): 2h per open tile (road 1.2, forest 2.8, mountain 6), ordinary actions 3h (`ACT_HOURS`), quest actions 4h. Arrival encounters: village greeting, stone riddle (a word in a people's tongue: "Call their word to mind" is the Memory roll and the roll decides which word you say; saying a word you pick is no roll, "(you have heard it)" if you have been among them). A roll's degree must always match what happened (Carlo, 2026-12-18). `_far_moves`: walk to known places and "Set out to ..." quest places. Mental map (Carlo's navigation request): tiles walked (`map_walked`, time ×0.7) or seen (`map_seen`, ×0.9) are faster and safer than unknown ones (×1.25, more chance to get lost); `route` follows the known ways, so walking a way again is quicker ("by the way you know"); signposts teach the road to their town; walking boots (tool) cut time. |
| `saga.py` | The run's quest as the tree it really is (flag `saga`, needs `cycle`; Carlo, 2026-12-18, after "no thread, I don't know why I go there": the 21 steps in 7 stages are gone). `generate` builds it from the questgen graph: the goal, its ways (HOWs, at most `WAYS`=2 + "Try it anyway", harder by 4), what each way needs first (steps: trust, lore, a lair, a crossing...; or a material: "Find something sticky and tough-fibred", done by carrying anything that fits, `check_pack`), down to `DEPTH`=3; one step per kind of thing; no fillers. `Node`: text, `about` (one sentence), pos, `depth`, ways, `serves` (which ways need it), `purpose`. `Way`: stat, `dc` (11+2·questgen dc, +2 for the goal; `difficulty` easy/fair/hard/very hard), needs. Playing (`SagaPlay`): causes (M12) are steps too (`Saga.causes`, `Node.cause`, `learn`); a cause's ways each have their own place (`Way.pos`, `places`, `way_here`; only once the link before is known); a way at the root (`Way.root`) reads "A way at the root of it, once you know why" until its cause is known (`hidden`, `way_label`); each cause known is +1 to the goal's other ways ("you know why"); winning at the root (`state.saga_root`) says "it will not come back", keeps it in the planet's news and settles `also` (`settled["also"]` → `record.done`); winning on the symptom says the cause is still there. The journal's Quest tab has a "Why" section (known ✓, the next question ? with its ways). A way can be tried when its needs are done (`ready`); any failure closes it (an epic one hurts); a step with every way closed is lost and so is every way needing it (`_dead`); `critical` = failing it leaves no way to the goal (shown "⚠ critical" / "minor" on every try in `cycle.challenge` and in the journal); `lost` = the goal is dead. A step done says what it opens ("Now you can ..."), gives a find, and a card at depth 1-3 (`REWARD`). The journal's Quest tab (`hud_panels.quest_rows`) is the plan as a tree: every way with its stat, difficulty and stake, every step with where it is and ✓ ○ ◌ ✗. |
| `causes.py` | M12 why things are wrong (Carlo, 2026-12-18: "more why and what, super deep"): every problem kind has rules (`Chains.c_<kind>`) that build its chain of causes from the planet (a toxic plant at the spring ← the grazers that cropped it gone ← a hunter on their grounds; a beast's prey overhunted by a people for their craft; a fire in the chronicle that was really a granary fire or revenge for an older burning; a smith who cracked the bell to sell a new one; a trader who took a piece of the Ancients' machine...). A `Link`: question, answer, which role knows it (`sees`), where its signs are (`look`, `stat`, `pos`), its `knower` (folk), optionally a `fix` = a way at the root, and `also` (other problems it settles). Those who do not know believe a rumour (`RUMOURS` by family) and send you to who knows (`belief`). In questgen each link is a WHAT ("cause", i) with "Ask <name>" and "look" HOWs (link i needs i-1), and each fix a goal HOW with `root=i+1`. |
| `ecology.py` | M13 living nature (Carlo, 2026-12-18): `Ecology(world, species, flora)` (cached by `of`) is the web: hunters eat up to 3 non-aggressive beasts of their lands no bigger than them, grazers 2 plants of their biomes (`Ways.eats`/`eaten_by`); each beast has a breeding season, tracks (by body), a call (by size), marks of its ground (by temper); some herds go away for a season (`away_season`, `away_home`: `Herd.away`/`season`, `cycle.herd_ground`, `herd_pos(..., season)`). Each plant has a `Year` (blooms, fruits, dies back in winter) and `uses` from its material (`USES`: medicine, dye, poison for blades, bait, fibre, fuel, timber, rite). In play: sightings say "in bloom"/"in fruit"/"died back" (codex "Seen ... in ..."), a died-back plant cannot be gathered, fruit +2 nutritious, bloom +2 scented; `WorldScene._signs` reads tracks and grounds (`signs:<sid>`, `den:<sid>` + the den noted on the map; a lair step is done by knowing the den, +2 on lair/past steps), the empty ground of a herd away, calls at dawn/dusk; breeding beasts guard their young (beast events). Hunting: poisoned edge (toxic ≥ 6) +2, known signs +1, bait (scented ≥ 5) +2. Folk teach (`cycle.teach`): healer/keeper the uses of plants (`uses:<pid>`), hunter/herder/ferryman signs, calls, where herds go. Taming (`cycle.tame`, Empathy/Calm, feeding a beast what it eats from the pack): `state.companion`; small = fewer beast events, medium = less lost, large = slower ways ×0.85; it leaves when you starve; shown on the Avatar sheet. Nature out of balance makes quests: `swarm` (a small beast whose hunter was hunted out) and `migration` (herds kept from their way), with causes in `causes.py`. |
| `crafting.py` | M14 hands and materials (Carlo, 2026-12-18): work read from what materials ARE, never from named ingredients. `PROCESSES` turn one or two materials into another (`made`): twist (fibrous → cord), weave (two fibrous → cloth), bind (sticky + anything), cook (nutritious, needs a fire: boils toxic ≤ 4 out → food, still poison above), distil "Boil down" (fire + a vessel in hand: the strongest liquid quality ×1.5), ferment, tan (a beast's hide + bitter/corrosive/toxic), grind (on a hard stone, kept), carve (a blade in hand). `MAKES` turn materials into tools: one material that has it all or two between them (`cover`), e.g. blade = sharp 6 + hard 5, lamp = glowing 5 or flammable 5 + oily 4, lodestone needle = magnetic 6. A fire is a village, a town, a camp or a fire kit (`fire_here`). `possible(scene)` lists what can be done now, what the quest could use first (`saga.use_of` of the result); `cycle.work` is the SOLVE "Work on what you carry" (always offered when something can be made; up to 6 kinds of work; epic failure ruins the materials and cuts you). `could_become` feeds the backpack card. Made materials keep `made` (what work made them). |
| `deeds.py` | M15 situations and consequences (Carlo, 2026-12-18). Deeds (`state.deeds`, `did`): slew (large, tame), hunted, tamed, fled, ate_poison, epic_survived, made/made_tool/brewed, helped/robbed/honoured/offended/convinced/lied/condemned a people, caught_thief, night (a day walked at night), slept_out, dream, fever, talked. At the end of a run (`ship.record_run`) they give at most two titles (`DEEDS` → `earned`; "Thief of the Ihyab", "Slayer of X"; told after the recap). Standing (`state.standing`, people → -3..3, `shift`): adds to rolls with that people (`people_bonus` in `EncounterScene.titled`); below 0 a town of theirs holds a `trial` on arrival (convince [Presence], make amends with a gift, lie [Tongues], slip away [Stealth]; condemned = `banned:<town>`: no rest, no market); above 0 no greeting test. It stays with the body per planet (`Avatar.standing`) and the site keeps what your ship did (`PlanetRecord.standing`). What the site keeps (`settle_site`): mended → its people +1 (+1 more at the root); failed → -1 and the problem grows (`ESCALATE`: well → fever, beast → nest, swarm/drought/... → famine...) into `PlanetRecord.push`, which `questgen.generate(push=)` takes first; the news tells it. Situations: `stranger` (event: heal [Empathy, salve/healing], guide [Instinct], rob [Stealth], walk on), `thief` (event near towns: follow [Agility], shout [Presence], let go), `ceremony` (a people's rite in a town on some days: join [Empathy], do as shown [Memory, if you talked to them], watch), `trial`, `dream` (after sleeping out: hold on [Memory] / follow [Instinct] → which way a quest place lies, or a place you did not know, or a clear head), `fever` (a failed sickness: `state.ill_until` 2-4 days, `survival.FEVERISH`; a salve or a healer cures it). |
| `changes.py` | M16 a world that changes (Carlo, 2026-12-18). What a site keeps on its land (`record` after a run, in `PlanetRecord.changes`; `RunState.site_changes`; `apply(world, changes)` in `system.world_for`, `ship.scan_of` and `AvatarScene`, before folk, herds or quests are drawn): a town left to famine or fever empties into a ruin (`emptied`), a feud lost to war burns the nearest town of either people (`burned`), their people move to a town nearby; a marsh held back is `drained` to fields, one let be is `mired`; a bridge left down stays down (`unbridged`: the road fords the river); a fallen town rebuilt is a village again (`rebuilt`); a beast or swarm stopped is `cleared` from round its town (its prey +2 there), one let be breeds (`grown`: a new brood; `changes.herds` from `cycle.place_fauna`). The news tells each (`tell`). During a run the trouble grows (`pressure`: +1 every `DAYS`=8 days, up to 3) on the goal's ways (`SagaPlay.dc`), told as "Word on the road" in the journal (`grows`, `GROWS` by problem kind, `state.pressure_told`) and in the challenge text. |
| `depths.py` | M16 under the ruins: `plan(world, lm, trouble)` = the rooms (the Ancients' 3-6 + a vault, a fallen town's 1-2 cellars + its store; a ruin whose quest trouble is flooded/dark/machine is mostly that). Each room is a SOLVE chained from the last (`entry`, `room`): go on [stair Agility + rope, dark Perception, flooded Endurance + buoyant, machine Intellect + conductive, collapse Calm, maze Instinct], search it (finds richer with depth), climb back up. `light`: a lantern, a glowing thing, a poor flame, or nothing (-3); an epic failure in the dark loses you (`lost`: draught [Smell], retrace [Memory], sense [Instinct], else 12h wandering out). The vault teaches the Ancient word (`ancient-word`, done a quest step that needs it) and is where a trouble under the ruin is met (`trouble_node`: "Go down under X: find what calls..."). `state.depths` keeps how deep you got ("Go straight back down"); `state.below` is where you are now, and the journal's Map then shows the way down (`map_rows`: rooms reached by kind, @ you, ? beyond or lost) instead of the land. Offered at every ruin by `cycle.place_encounter`. |
| `folk.py` | M12 persons: every village/town has an elder plus roles by its land (ferryman by a river, trader on a road, healer, hunter/herder, keeper and smith in towns), a name in their tongue, a temper and a want (a property). `everyone`, `at(pos)`, `knower(sees, pos, people, reach)`. Marked as kind "folk" (cyan); the encyclopedia's Folk topic lists those you spoke to (`cycle.meet`). Talking (`cycle._talk_to`, inside "Talk to the villagers"): the knower of a cause tells it (`SagaPlay.learn`), others give their belief and show you the way to the knower's town. The quest is brought by a named person (`SagaPlay.asker`); a trust step names the people's elder. |
| `hud_ship.py` | The ship's screens in the HUD: also `AvatarScene` (the site as scanned + who goes down, with the chosen avatar's stats) and `CreationScene` (the cradle: peoples, then bodies; `hud_panels.stat_rows` shared with the journal) draw themselves; `system_map` (the star, dotted orbits, planets where they are after `Profile.days`, the chosen one marked), `surface_map` (a planet's globe with its sites as numbers), cards. A scene with `hud_draw(f, x, y, w, h, chosen)` and `hud_top()` draws its own text area and header rows 2-3 (`Hud._drawn`); what was just written shows above it (`Page.said`). |
| `ship.py`, `profile.py` | Ship hub. With flag `system`: `ShipScene` is the bridge (system map + planet list + card; "Set course for X"), `PlanetScene` the scan from orbit (surface map + sites: climate, shape, land, peoples, the stake of its next adventure from questgen: `scan`), then `AvatarScene(ship, site.seed, site)`; records are per site (`PlanetRecord.planet` = `Body.ref`), reputation per planet (`planet_key`). Also avatars (`tags` = earned titles), planet records (`done` problem keys, `news` told at the next landing), credits (`recap` after every run) and the workshop (`UNLOCKS`: rations, scanner, rerolls, medbay, stabilisers, applied by `scenes._apply_unlocks`). |
| `titles.py` | Titles as tags (M8; M15: 41 tags, 29 earned by deeds, 6 dark in `BAD`: Thief, Liar, Runner, Butcher, Oathbreaker, Outcast; a dark title helps where it fits but costs -1 with any people of its planet, -2 with the people wronged): `TAGS` = word, stats, kinds of SOLVE, what it helps with. `bonus()` helps a little anywhere it fits, more if both stat and kind fit, more on the planet where it was earned, most with the people who gave it. `EncounterScene` adds it to every roll ("as Healer of X"); `Encounter.kind`/`people` say what a SOLVE is about. |
| `character.py`, `races.py` | 18 stats on a scale of 1-5 (very little .. a great deal), all summing to 54 (~251 billion avatars). `roll_stats` moves points from middling, leaning on the race's tendencies (`Race.modifiers`: +2,+1,+1,-1,-1); `describe_body`/`looks()` tell the body from its stats, `sheet()` in words. Races are built from their tendencies (shape, covering, a feature showing their best gift), so the text matches the numbers. Creation offers three rolled bodies. |
| `game.py`, `save.py`, `state.py` | Game loop and Scene API, saves, `RunState` (everything a run saves). |
| `inspector.py` + `inspector.html` | Dev tool: local web server (stdlib) with JSON APIs (`/api/snapshot`, `/api/translate`, `/api/sky`) and a page showing everything generated for a run. All logic stays in Python; the page only draws. |

Tests in `tests/` (240). Tests that check old behaviour pin flags off in a fixture (e.g. `test_life.py`
uses the card flow, `test_grammar.py` the plain Earth tables).

## Playtesting

`tools/playtest_agent.py BUILD_SEED EVENT_SEED MAX_STEPS` plays a run with a crude goal-seeking bot
and prints the transcript plus the encyclopedia at the end. Example with random seeds:

```sh
python tools/playtest_agent.py $((RANDOM%9000)) $((RANDOM%9000)) 4000 > /tmp/run.txt
```

To see everything about a run (map, player, plants/animals with names in every language, languages and a
translator, peoples, history, sky at any hour, quest): `python -m read_the_sign.inspector /tmp/playtest_agent.json`
(or no argument for the ship's current run, or `--seed N`) and open http://127.0.0.1:8765. It rereads the save on
every request.

Transcripts sent to Carlo live in the project files (`playtests/`). Last result: the bot finishes the
story on about 3 planets out of 8; it dies of poison, hunger or fights it should flee. Balance has not
been tuned for a human player yet.

## Where we are (2026-12-16)

Milestones M0–M5 are on `main`:
- M1 world + perception rolls, M2 time/weather/fauna/combat/cards, M3 quest graph and endings,
  M4 ship hub, persistent avatars/planets, peoples/history/towns/roads/travellers/seasons,
  M5 alien planets, survival, loot, peoples' ways, encyclopedia, finds, roguelite rhythm.

M6 (approved): the quest engine. Carlo's rules: the whole graph is generated at landing; one big quest per run,
no side quests; every HOW is a check that can fail, you go on while alternatives remain, else the run is lost;
the only ending is completing the graph (where you start, e.g. siding with X or Y, is just a different entry).
Done: `questgen.py` (data-driven: problems + materials as recipes, after Carlo found the first version repetitive and full of river/mountain lines) + `materials.py` + `tools/quest_test.py`. Wired into the game (flag `questgen`, replaces `quest.py` arcs; old-story tests pin `-questgen`) and shown in the inspector (Quest tab = graph with status, map marks places of open HOWs). Smart simulated player wins ~68%; the bot won 2 of 8 (dies a lot of other causes).

M7 (approved 2026-12-16): the cycle MOVE (whole trip, events per hour), SOLVE (encounters, 5 degrees), LOOT (finds from
place + event + degree), CHOOSE (the rolled view + far moves). Carlo: only events that need solving stop you, sightings go in
the arrival recap; combat stays as it is for now. First version on `main` behind flag `cycle` (on); quest acts now all have
places (trade in towns, peace at a town, lairs), so quests cannot be won from the landing site. Bot: about 4-5 wins of 8.

Carlo (2026-12-16): quests as 21 events, small/big/critical x 7, directional graph; losing is part of a roguelite.
Carlo (2026-12-16, angry after a transcript): in the cycle EVERY choice is a place to go ("Go to ...", "Walk to ...");
gathering, binding, talking, searching, hunting are SOLVE at the place you reach, never menu actions; loot and knowledge
come only from what the description named (no undescribed plants, no tools in the wild, no "way to a ruin" from a bush).
Done: CHOOSE = `_go_moves` (next saga events by place, places in sight, places you know) + pack/encyclopedia/journal;
on full arrival the description is printed, then `cycle.place_encounter` (saga event / village greeting / town: news,
streets, inn / ruin or stone / wild: gather from the named plants, hunt a named animal), then the find, then CHOOSE.
Every saga node has a place (`saga._somewhere`), never on the spot of the level before. Finds in the cycle use
`described_plants()`; tools/places/stories only from people (village, traveller, ruin).
Carlo (2026-12-16, "dispersive, disconnected"): no "small/big/critical event" in labels (how would you know?); show the
phases (`== MOVE ==`, `== SOLVE ==`, `== LOOT ==`, `== CHOOSE ==` headers); more focus and progression. Done: CHOOSE shows
GOAL + step N of 21 with a progress bar + "Lead:" lines (what, what for = `Node.purpose`, where), moves are just
"Go to X"; a gathering step packs its material (`Node.mat`) "you will need it to ..."; on open land you stop only to feed
yourself (wild SOLVE when food <= 6). Bot: no deaths, runs end at failed hard tests (levels 2-11).
Carlo (2026-12-16): "LOOT must ALWAYS be there", the first cycle too. Done: the landing is a whole cycle (flag `landing`:
MOVE = the descent, SOLVE = `cycle.landing` setting the lander down, LOOT = the lander's stores); `EncounterScene._pick`
queues a find after every SOLVE that did not give one (rarity shifted by the degree, poorer for walking away:
`Option.idle`), and every MOVE ends in a SOLVE (`wild_encounter` always: look the place over / gather / hunt).
`tests/conftest.py` turns `landing` off for tests that start on the ground.
Carlo (2026-12-16): story found, not told (no "Lead:"), and SOLVE in two steps. Done: on arrival `cycle.place_encounter` is step 1, "What do you do here?": always food (`Look for food`) and sleep (camp, or the inn in towns), the quest's problem if one is here, and a roll of 2 (3 with Perception mod >= 2) of what the place offers: gather a named plant (packs a material with its properties), hunt a named animal, talk, market (a people's craft as material), search a ruin, study a stone, build from your materials (rope, lamp, snare, bedroll, salve). Step 2 is the chosen challenge with its stat roll (`cycle.challenge` for quest problems); the outcome feeds LOOT and CHOOSE. Village greeting and stone riddle stay first-time SOLVEs. Bot: 1-2 wins in 6; quest clues from questgen can still read oddly ("Find where X sleeps, to bring them a gift").
Carlo (2026-12-16): "everything always ends well, an epic failure sleeping out should be able to kill you". Done: every SOLVE with an outcome is a roll (the landing's autopilot is Luck; sleeping in the open is Stealth, +2 under cover, -3 per hunter nearby). `cycle.epic(scene, heavy)` is what an epic failure costs: heavy (landing, river, robbers, storm, fever, a night found by a hunter, a ruin wall, a critical quest step) = half of max health or more, so it kills you if you were already hurt; light (gathering, foraging, building, small/big quest steps) = a fifth or more. `cycle.wound` takes health and ends the run at 0; `EncounterScene._pick` checks death after every SOLVE. Bot (rests when hurt before tests): 3 of 8 reached step 20, one died at step 21.
M8 (approved 2026-12-16, Carlo: fixed-sum stats; rewards = titles as tags that help by planet and context, plus credits
counted after the run, never inside the story). Done: 18 stats (Vigor, Endurance, Agility, Stealth, Perception, Hearing, Smell,
Instinct, Intellect, Memory, Tongues, Craft, Presence, Empathy, Courage, Calm, Luck, Attention), checks spread over them
(Endurance also slows tiredness); 25 problem kinds in `questgen.problems` (well, fever, beast, nest, cold, famine, drought, marsh,
course, herd, last, eclipse, bell, tongue, exile, slide, bridge, flooded, dark, machine, map, feud, wedding, rebuild, tomb), each
with `stake` (told at landing), `win`/`lose` (told at `== THE END ==`), `tag`/`place`/`people` (the title). A settled problem is kept
in the planet record and never comes up again; its outcome is told at the next landing. Bot: about 1 win in 8, most die at hard
tests (epic failures in weak stats).
Carlo (2026-12-16): "It failed" says nothing; and no "Stay here": after a SOLVE you leave. Done: a failed quest step says what you tried and what happened (`saga.FAIL_TEXT`/`EPIC_TEXT` by stat). A failure is a setback: the way stays open and the problem moves to another place nearby of the same kind (same biome, further along the same river; `saga_moved`), towns/ruins/peoples/the goal stay put (come back another day). An epic failure closes that way for good and hurts. CHOOSE never offers to stay: every choice is a move (`_go_moves` lists quest places not on your tile).
Navigation knowledge (asked): first version done (mental map, see `cycle.py`); saga levels lean toward the last events but are
not forced close. Bot after the place-only cycle: no wins in 6, best level 16; runs end by failed events or hunger.

Carlo (2026-12-16): starving kills. Safe food is eaten on the way by itself; the `Starving` SOLVE comes only at food 0 (unknown
food in the pack counts: you may taste it); if that SOLVE gets you no food you die there (`cycle.starving` `or_die`; desperate
foraging eats what it finds). Villages, towns and camps on the road (`World.camps`, only in grassland/forest/beach/hills, ≥ 6 tiles
apart) feed you and let you sleep as you pass when hungry or tired, once a day (`WorldScene._wayside`). Bot: runs end in 9-60 days.

Carlo (2026-12-16, "why do I need the eyeless thing to dig a well?"): a material need is a step of its own, solved by anything
that fits. The saga drops WHATs that only served a material (a beast's lair for its hide) and makes the "have" WHAT a step with no
place: "Find something hard and sharp, to dig a new well upstream. Word is that you could take the chitin of a ...; anything like it
will do." (`saga.need_text`, `_sources`). `SagaPlay.check_pack` (at every CHOOSE) clears it the moment the pack covers it and says so;
it also points out once anything you carry that a way ahead could use. Finds label materials "- could help to ..." (`use_of`); a beast
whose body a step needs is always offered as a hunt ("its body could help ...", `SagaPlay.wanted`) and its find gives that part.

Carlo (2026-12-16): no silent "you slip back" loops, sleep is automatic, a body has 60 days. Done: steep ground that the
`_step_ok` roll refuses is a SOLVE (`cycle.slope`: climb [Agility, rope] or look for a way round [Perception]); a slope you could
not climb goes in `state.blocked` and routes go round it (`tile_factor` ×30). Sleep (`WorldScene._wayside`, `_sleep_out`): a
village at the end of the way rests you in full; a camp or village on the way rests you just enough for the rest of the way if
it ends in a village, not at all if the way or the next known rest spot is within reach, else in full (1 energy per hour, eat
when you wake); spent far from any rest you sleep where you are (cover, bedroll) and the hours asleep may bring `cycle.woken`
(more with hunters about). `cycle.exhausted` is no longer used in the journey. `survival.LIFESPAN` = 60 days of 24h, shown as
"N days left"; at 0 the run ends `faded` and the avatar is `lost` for good (`Profile`/ship lists skip it). CHOOSE has "Call the
ship to beam you up" (`BeamScene`): ending `recalled`, the avatar keeps its base stats and titles, the run gives nothing (no
credits, no record of what was done). Winning brings the avatar back with its new title. Carlo (2026-12-17): death loses the
avatar for good too (`Profile.lose`); the stats of every lost body stay in `Profile.lost_bodies` (`body_signature`) and
`CreationScene(forbidden=...)` rerolls any body that matches, so nothing with the same stats ever comes back.

Carlo (2026-12-17): how you go. A move in CHOOSE opens `PaceScene` ("How do you go to X?"): `cycle.PACES` rush (×0.7 time,
tires half as much again, no sightings, more `lost`/`stumble`), walk, stroll (×1.3, eats safe plants it passes, rests at every rest
spot and sleeps out at energy 3), forage (×1.4, as stroll + takes one of every plant it passes into the food bag, eats from the bag
only what it has two of or what grows here; more `stumble`, `sap`, `sickness`), hunt (stops to hunt any non-aggressive creature
near the way: `WorldScene._quarry`), crawl (×1.8, every event ×0.25). `Events.roll(..., pace)` weights by `PACE_EVENTS`; new
events `stumble` (a bad step) and `sap` (poison from plants). `state.pace` keeps the choice. Trip text tells walking from resting
hours ("15 hours (6 on foot, 9 resting)"). Materials needed carry their reason ("Wind has sanded the signs flat; you need
something soft to take a rubbing"): in the clue of a material step and on the spot (`cycle.challenge` lists the reasons of ways you
cannot try yet); other steps no longer say "Word is that something soft would help". A plant whose material a step needs is always
offered as "Gather X: they could help ...". With a full pack you just leave what you find (Carlo: no question, no
interruption); a satchel always fits.
Carlo (2026-12-17): a trip is told as an event log, one line per tile in order ("  6h  Northwest, along the road through the forest
(1.2h). You eat ...; You see ..."), sleeps and wayside rests on their own timed lines, and a last line "You reach X" or "You stop: ..."
with the totals (`WorldScene._journey`, `_step_words`). `state.last_path` keeps the last way walked; `_go_moves` fills
`scene.routes`; the inspector map draws the last way (solid red) and the ways from here (dashed, numbered). Map scale: 1 pixel =
1 tile; no metres in the code, only hours per tile (road 1.2, open 2, forest 2.8, mountain 6): about 6 km, island about 380 km.
Carlo (2026-12-17, after a transcript): log lines carry the exact time into the trip (h:mm) and each step's span ("1h 30m");
why a trip stops agrees ("robbers stop you", "you lose your way": `scenes._stops`). SOLVE never offers sleep, the inn or a camp:
villages/towns/camps feed and rest you by themselves (`_wayside`) and you sleep out when spent; "Look for food" only in the wild
when hungry. No Earth fish on alien worlds: a river find gives the planet's water plant. Rivers are named in moves and on arrival.
Saga clues say the whole chain up to the goal ("Why: that would let you clean the poisoned well of X (cause); then you could ...,
to ...": `saga.generate.chain_of`). `climate.py`: warmth (°C from the world's climate map incl. altitude, season by tilt, sun
up/down, cloud, wet) and light (suns up, far sun at night, weather); frost only below 0, plants open/half-open/fold/curl/hang
limp by light and warmth (told when it changes); the status line shows how warm it feels.

M9 (approved 2026-12-17, Carlo: "the character cannot know where things are unless seen, read on a sign or told; times are
estimates from a stat until walked; walking builds segments; in a wood you may not know where you come out"). Done: `mind.py`;
CHOOSE and the pace menu say "about 6h" unless every tile was walked and you know where you are; the trip's last line says what
you had thought; legs go in the journal; "You are not sure where you are: ..., the last place you were sure of was X" in CHOOSE;
the `Lost` event sets `unsure`; the inspector map circles where you might be.

M10 (approved 2026-12-17, Carlo: "an interface like Birds vs Bats, not a flood of text"): the HUD above. First version done;
Carlo has seen screenshots only. Not done yet: combining materials from the backpack, holding a tool, settings (sound/video).

Carlo (2026-12-17, "places out of nowhere"): what is in sight is always seen (land of every kind, relief, water, roads,
rivers, places: `perception.TERRAIN`, line of sight shaded by heights and woods); the roll only decides what more you notice
(the detail, e.g. "Climb the mountains [they look covered in X]"). CHOOSE (`WorldScene._go_moves`): "Go back to X" first
(`state.last_path[0]`, always), quest places only once you know where they are (`located`: seen, walked, noted, a sign, or shown
the way), everything in sight, places you know, and a short walk in each of the 8 directions; every move starts with its arrow
(`ARROWS`), one move per arrow and destination. CHOOSE also has "⟲ Look around again" (1h, 1 attention; `WorldScene._look_again`): a new roll joined to what you saw, so the longer you stay the more you notice, and where there is nothing more you only spend the hour. On a road (Carlo, 2026-12-18) there is also "Follow the road <way>" for each way it runs on (`World.road_ahead` on
`World.road_ways`, the roads as built): the arrow is the road's next tile, you walk the road itself as far as you see it, to a
place on it or a fork; it is not "go that way", a road may turn before what you saw there. Knowing that a place exists and which way is not knowing where it is:
`heard:x,y:ox,oy` (`mind.hear`/`heard_from`), told by the lander's scanner at landing and by those you help after each quest
step (`tell_steps`), and by the lander's charts as loot (find source `lander`: tools and charts, no food, no materials, no
"way to"); the journal (Quest, Places) says "somewhere to the north; you do not know where". "The way to X" (people, signs) is
`gossip` and lets you go there.
Carlo (2026-12-17, "where did the thuogou vines come from?"): a move names only what the description told. CHOOSE heads for
the facts of the roll that was described (`current()`, never all facts in range); for each of the 8 arrows with no move yet it
heads for the nearest told fact that way, by the name it was told; a way told nothing of is "Walk on that way" (2 tiles, "the land
to the southwest"; 1 tile where water starts after it). Carlo (2026-12-17, "it stopped offering north"): every arrow with land
within 2 tiles has a move; a told fact fills an arrow only if it lies under that arrow too (a view sector is wider than an arrow). The description groups land by the plant it is told as (`grammar.group_facts(name_of)`, `Codex.land_name`), so
"X to the north and the west" is true of both, and "more X" only for the very land you stand in.

M11 (approved 2026-12-18, Carlo: "generate the whole system at once, 7 planets with moons; choose the planet from the
system screen; the ship scans it for adventures and peoples; several sites per planet with their own biomes, climates,
flora, fauna and peoples, few peoples met in different ways; back to the ship after every run; a real map of the system and of
the planet"). Done so far: `system.py`, site worlds, planet pools of plants and animals, bridge and scan screens with maps,
records per site and reputation per planet, four new biomes (glacier, savanna, badlands, mangrove) in every table (map glyphs
* ; = $, prose, nouns, travel hours, weather, cover, quests, finds, inspector), and the memory of a site: `PlanetRecord.charted`/`places` keep what landings saw and reached (not when
recalled); the next landing there starts with them as seen tiles and noted places, and `AvatarScene.memory` tells, in the
saga's "Since the last landing here", who came before and how it ended, what changed (`news`), word from the planet's other
sites and the charts.

M12 (approved 2026-12-18, Carlo: "parti con M12" after the inventory and the plan M12 causes + folk, M13 living nature, M14 hands
and materials, M15 situations and consequences): causes.py and folk.py, above. Bot: a run found the cause from the keeper of a
nearby town and won at the root.

M13 (approved 2026-12-18, "Parti con M13"): `ecology.py` above; 27 problem kinds with `swarm` and `migration`. Walking hours
no longer carry the ×30 of a slope you could not climb (`WorldScene.walk_factor` = hours walked, `tile_factor` = route cost):
a bot once spent 162h on one mountain tile.

M14 (approved 2026-12-18, "Parti con M14"): `crafting.py`, hands, 30 properties, the Ancients' scrap; quests now also ask for
numbing, insulating, fermentable, sweet, dense, conductive and pigmented things (fever, cold, famine, swarm, bell, machine,
wedding, map stone).

M15 (approved 2026-12-18, "Parti con M15"): `deeds.py` above. Not done of the plan: lost underground, hostages, sieges;
the site's land itself does not change yet (a drained marsh, a burned town): consequences are standing, news and the
problem that grows.

M16 (approved 2026-12-18, "Parti con M16"): `changes.py` and `depths.py` above. The lantern's old "search the dark corners"
held verb is now the light you go down by. Left out: hostages, sieges; caravans that remember you; balancing.

M17 (approved 2026-12-18, "Parti con M17"): `genesis.py` above; the system is generated anew (avatars stay, old site memories are lost). Proposed next: M18 civilisations with tech levels and moods (steampunk, horror, sci-fi...), M19 lifeless worlds and their mysteries (dead civilisations, strange phenomena, non-standard life). Bot on an acid world and a garden world: both starved carrying food they never tasted.

M18 (approved 2026-12-18, "Parti con M18"): `tech.py` and `moods.py` above. About half the quests on sites of steam or more come from their age. Next proposed: M19 lifeless worlds and mysteries.

Open points and likely next steps (ask Carlo before starting a milestone):
- Check the new rhythm and the finds feel right to Carlo (he has not answered yet).
- History lines ("Year 25: settlers from X founded Y") are still raw chronicle text.
- First release tag (offered, no answer).
- Carlo was angry that every story was "collect the key fragments": first visits used to be always `signal`.
  More arcs are welcome; keep them rooted in what the planet generated (history, peoples, fauna).
- Plant names: a people's word for a plant differs between what your avatar calls it (`Codex.word`, stream
  `codex/<id>/<i>`) and what locals of the same people tell you (`pack._local_name`, stream `codex/<id>`). Seen in the
  inspector; not fixed yet.
