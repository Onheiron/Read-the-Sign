# Read the Sign, rewritten: design

Status: draft for Carlo's review (2026-12-24). Nothing below is built yet.
The old game in `src/read_the_sign/` stays playable until the new one does everything it should; then it goes.

## 1. Why rewrite

The analysis of 2026-12-23 found the same faults in every layer. Each principle below answers one of them.

| What went wrong | Where it showed |
|---|---|
| **Two or three truths for one thing.** | folk.py persons and sim persons; standing per people and opinion per person; quests from the land (questgen), from the sim (sim/quests) and from the years (sim/history). |
| **What you know was never one thing.** | `claimed`, `knowledge`, `heard:`, `noted:`, `located`, the codex, `folk_known`, the mind map: eight ad hoc stores of the same idea. |
| **The text could say what the player could not know.** | Places out of nowhere, plants never described, "learn the tongue" told to a body of that people. |
| **Content was code.** | 10 `town()` generators of 100-155 lines each; 49 `.update()` merges of the same five tables across modules. |
| **Each feature was patched onto the last.** | 492 imports inside functions; `scenes.py` and `cycle.py` hold 5,400 lines between them; 25 flags, all on; hunger fixed 5 times. |
| **Quests were not checked as a whole.** | Six-link chains unrelated to the goal; "barter only, never coin" with a paid way offered. |
| **Randomness without pacing.** | Events rolled per tile; the same phrases every run. |
| **The bot was the only player.** | Balance tuned to a script, and measures too noisy to trust. |

## 2. What the big ones do (and what we take)

- **Caves of Qud** (Grinblat & Bucklew 2017, [paper](https://pcgworkshop.com/archive/grinblat2017subverting.pdf), [talk](https://gdcvault.com/play/1025379/Procedurally-Generating-History-in-Caves)).
  - History is *accounts*, not a simulation. An event is picked first, then *rationalised* from the state of the entities involved. If no cause exists, it invents one and writes it into the state.
  - Every event writes a "gospel" through a replacement grammar.
  - Places and items named in history become real sites and objects.
  - They list "conflicting gospels from each side" as future work: we already have that (tales.py), and we keep it.
  - **Take:** history = events with roles, rationalised and told from a perspective; history makes things on the map.
- **Doran & Parberry 2011** ([paper](https://ianparberry.com/pubs/pcg2011.pdf)): 750 quests from 4 MMORPGs share one structure.
  - An NPC *motivation* (9: knowledge, comfort, reputation, serenity, protection, conquest, wealth, ability, equipment) picks a *strategy* (2-7 each). A strategy is a sequence of *actions*.
  - Non-terminals expand recursively: `<get> ::= ε | <steal> | <goto> gather | <goto> <get> <goto> <subquest> exchange`; `<learn> ::= ε | ...`.
  - The ε rules are chosen when **the player already has or knows it**. Their Prolog generator backtracks when an expansion is impossible.
  - **Take:** quests come from a real person's need. The grammar expands against what the player *knows and has*. The atomic actions are the same verbs the player always has.
- **Dormans / Unexplored** (Boris the Brave on [Unexplored](https://www.boristhebrave.com/2021/04/10/dungeon-generation-in-unexplored/), [graph rewriting](https://www.boristhebrave.com/2021/04/02/graph-rewriting/), [lock and key](https://www.boristhebrave.com/2021/02/27/lock-and-key-dungeons/)).
  - First an abstract *mission graph* of locks and keys, grown by rewrite rules: cycles of two routes, "move the key back", "move the lock forward".
  - Placeholders ("obstacle", "clue") are resolved late, from theme and role.
  - Key→lock edges stay attached while nodes move, so the level stays completable. At runtime "Pray for help" reads the graph to tell a stuck player what blocks them.
  - **Take:** a quest is a lock/key graph built abstractly first and cast onto the world second. A validator proves it can be finished. The journal reads the same graph.
- **Valve's rule databases** (Ruskin, GDC 2012; [summary](https://www.blog.radiator.debacle.us/2012/07/rule-databases-for-contextual-narrative.html), [Response Rules](https://developer.valvesoftware.com/wiki/Response_Rules)).
  - Every line is a rule with criteria over a query of facts about the moment. The most specific match wins, and general fallbacks always exist.
  - Lines write memory facts back ("said this already").
  - **Take:** one narrator for everything (views, talk, sightings, trips). Writers add a rule; they never touch code.
- **Storylets** (Emily Short: [beyond branching](https://emshort.blog/2016/04/12/beyond-branching-quality-based-and-salience-based-narrative-structures/), [storylets](https://emshort.blog/2019/11/29/storylets-you-want-them/), [pacing](https://emshort.blog/2020/01/21/pacing-storylet-structures/); Kreminski & Wardrip-Fruin, "Sketching a Map of the Storylets Design Space", ICIDS 2018).
  - Content = preconditions + body + effects.
  - Known failures: too many options at once (Fallen London had to rank them and highlight the important ones), and slow starts.
  - Pacing is designed as a chart of open "wheels" and tight runs.
  - **Take:** encounters are storylets. The menu is ranked and capped.
- **Felt** (Kreminski, Dickinson, Wardrip-Fruin, "Felt: A Simple Story Sifter", ICIDS 2019).
  - Events are entities in a database. *Sifting patterns* are queries with roles ("?host showed hospitality to ?guest, then harmed them, and the guest never left in between").
  - Actions = pattern + weight + event. Reflection actions make *intent tokens*; external actions consume them.
  - The paper names Qud's biographies as sifting.
  - **Take:** troubles are *recognised* in the sim's event log by patterns, not authored by separate generators. "Intent" links a cause to many possible deeds.
- **Wildermyth** ([events](https://wildermyth.com/wiki/Event), [inputs and outputs](https://wildermyth.com/wiki/Story_Inputs_and_Outputs)).
  - An event declares *roles*, cast from the party by traits, the most iconic role first, with thresholds; a bad cast skips the event.
  - Outcomes write *history lines* and *hooks* that later events query.
  - Every event seen in a campaign is ¼ as likely in the next.
  - **Take:** casting by role with thresholds. Decay across runs, kept in the profile: the "same phrases every time" fix.
- **RimWorld storytellers** ([wiki](https://rimworldwiki.com/wiki/AI_Storytellers)).
  - A *director* separate from the content: what can happen (weighted categories) vs when (on/off windows, minimum spacing, a pity timer).
  - Threat scales with the colony; difficulty is a separate knob.
  - **Take:** a director paces the trip's events instead of a roll per tile.
- **Nystrom** ([Component](https://gameprogrammingpatterns.com/component.html), [Type Object](https://gameprogrammingpatterns.com/type-object.html), [turn-based loop](https://journal.stuffwithstuff.com/2014/07/15/a-turn-based-game-loop/)).
  - Entities hold parts; breeds live in data with a parent.
  - Every act is an `Action` object, the same for the hero and for monsters. `perform()` can fail without costing the turn, or return an alternate action.
  - The engine knows nothing of the UI.
  - **Take:** all of it.
- **Dwarf Fortress** shows the price of the other road: deep simulation of all of history. We simulate only the *present* (the sim, which works and is fast) and *rationalise* the past, as Qud does.

## 3. The principles

1. **One truth.** The world is one store of entities and facts. Nothing is kept twice: a person is one entity, with a name, a trade, kin and opinions.
2. **Two stores: World and Known.**
   - The player has a separate store, *Known*. Every fact in it carries its source and date: seen on day 4, told by Aru on day 6, read on a sign, the scan from orbit, a rumour that may be false.
   - **The screen is drawn only from Known.** The narrator, the menu, the map, the journal and the encyclopedia cannot read World.
   - The rule that has been broken a hundred times ("you know only what you saw or were told") becomes a property of the code: a module that draws has no handle on World.
3. **Everything that happens is an Event.**
   - World state = generation(seed) + replay(event log).
   - The sim, the player, history and the director all write the same kind of Event: verb, roles, place, hour, cause.
   - Saving is: seed + log + Known. Event sourcing removes the pickles, the "acts" replay and the save fields.
4. **Generation is layered and one-way.** Cosmos → planet (chemistry, climate) → life (species, ecology) → peoples (culture, tongue, tech) → history (rationalised events) → the present (the sim's first day). Each layer reads only the ones before it. Each has its own named rng stream, so adding to one layer never changes another.
5. **One way to act.**
   - An `Action` has: who, verb, roles (target, tool, place), preconditions (a query), cost in hours, resolution (no roll, or a roll of a stat with position and effect), and effects (Events).
   - The player and the sim's people use the same verbs. The menu is the player's actions whose preconditions hold *in Known*, ranked and capped (§5).
   - Quests add no verbs. A step is done when its condition is true in the world, however you made it so.
6. **Quests from needs, built as graphs, proven before play.**
   - A real person's need (Parberry's motivations, read from the sim) → a strategy → a grammar expanded against Known and the pack (ε when you already know or have it).
   - Lock/key structure, with alternative routes as cycles.
   - Cast onto real people, places and things (Wildermyth roles with thresholds).
   - A **validator** (reachability over the graph) runs on every generated quest: it can be finished; every lock has a key you can reach first; no step asks for what the world says you already are.
   - The journal and "what blocks me" read the same graph.
7. **Troubles are recognised, not authored.** What is wrong in a town is a sifting pattern over the sim's state and log: hunger, a fever, a beast, a feud, an outlaw, a theft, an heir disputed. New kinds of trouble = new patterns plus the strategies that answer them, in data.
   - **A kind is declared once.** Everything a kind of trouble is lives in its own two modules: `story/kinds/<kind>.py` (how it is found, who it is cast with, its goal, the facts it asks for and who truly knows them, the rules its steps come from and when each is done) and `play/kinds/<kind>.py` (how its steps are said, the deeds only it has, what giving and agreeing mean for it). The engines (quest builder, validator, progress, talk, journal) ask the registries and never name a kind: a test fails if they compare with a kind's, a fact's or a rule's name. The old game's 30 `if kind == ...` branches across five files were the mush this rule keeps out.
8. **One narrator.**
   - A rule database: a query of the moment from Known, then the most specific rule, then a replacement grammar.
   - "Told already" is kept as memory facts.
   - Perspectives: whoever tells history tells it their way (Qud gospels, our tales).
9. **A director paces it.** The trip's encounters, the weather that matters and the arrival of news are drawn by a director with an intensity curve, minimum spacing and a pity timer. Decay across runs is kept in the profile.
10. **Content is data, checked at load.** Actions, strategies, patterns, rules, species parts and materials are declared as plain Python data (no dependencies) in registries. Every entry is validated when the game starts (fields, references, a test generation). Adding content never means editing an engine.
11. **The engine has no I/O.** `Game.step(action) -> Outcome`. The HUD, the text loop, the bot and the tests are front ends. No feature flags: the new game grows slice by slice, and what is not built does not exist.
12. **Small modules, imports one way.** core ← gen ← sim ← story ← narrate ← front. No import inside a function. Typed dataclasses for every saved thing. No `getattr` on scenes.

## 4. The layers

```
newgame/
  core/      rng streams, store (entities, facts, lookups), Known (+ its map), events + effects, actions, rolls
  gen/       cosmos and sky, land (terrain, water, climate, kinds of land), places, life, tongues, peoples, history, folk
  sense/     perception: what the world shows you goes into Known (sight now; hearing, being told later)
  play/      the actions: walk, look, wait, talk, quests, ruins, the old days; the body; ways across the land; the director
             steps (your quests as Known has them; the tables kinds fill: words, topics, titles, gifts)
             kinds/<kind>  what a kind adds to play
  narrate/   the rule database, the grammar, the view told from Known
  data/      the content: words and the rules' lines
  front/     text loop, map from Known, bot (later the HUD)
  sim/       the living world on numpy rows: needs, work, food, fever, talk, trips, beasts
  story/     troubles read from the sim and the past, quests built from them, the validator, tellings
             registry (Kind, Fact, Rule: what a kind, a thing to learn and a step are)
             kinds/<kind>  one kind of trouble, whole
  world.py   the world of a site, changed only by events;  game.py  the game the front ends see
```

**The store.**
- Entities have an id and a kind (person, town, people, species, plant, item, place, river, event).
- Facts are `(entity, attribute, value)`, with indexes by attribute and by value.
- Queries are small Python functions over indexes. No Datalog engine: we need it fast and readable more than general.
- Known is a second store of the same shape. Each fact in it carries `(source, day, sure)`.

**Perception and telling.**
- Seeing copies facts from World into Known: what lies in sight, and a roll for detail.
- Telling copies facts from someone's beliefs into Known. A person's beliefs are a third store per person, small, filled by the sim, wrong when rumour made them wrong.
- This one mechanism replaces mind.py, the codex, heard/noted/located, tales learnt, `folk_known` and clue knowledge.

**The sim.** Kept as an idea, rebuilt on the store:
- people choose Actions by need;
- what they do is Events;
- beliefs travel by talk, as today;
- opinions of you are facts about a person.

## 5. The player's turn

1. **The view.** The narrator gets a query: where you are; what is new in Known since the last view; the time and the sky if they changed; who is here; the director's beat. It writes the most specific lines, never one told before.
2. **The menu.**
   - The candidate actions are those whose preconditions hold in Known.
   - They are ranked: the quest's next keys first, then what is new, what is urgent (hunger, wounds), then the rest. Grouped and capped at about 9, with "more…".
   - Every action shows its cost in hours and, if it is rolled, its odds.
3. **The resolution.**
   - No roll where nothing is at stake.
   - Otherwise d20 + stat against a difficulty, with position (controlled, risky, desperate) and effect, as M40 found.
   - The outcome is Events. Those Events update World, then Known (you see what you did), then the sim answers.
4. **Time passes:** the sim runs the hours the action took; the director may interrupt a trip with a beat.

## 6. What we keep from the old game

- **Ideas:** you never see the map; names on sight; real sky geometry; chemistry → biology → peoples; the scout epoch; rebirth bodies; tales from both sides; failing forward; position and effect; finds that come from what you did; the HUD's look; the chronicle; the planner bot.
- **Code, as reference only.** Nothing is imported from `read_the_sign`. Good algorithms (noise, rng streams, sky geometry, genesis) are rewritten into the new layers where they fit, read line by line, not copied blind.

## 7. Building it, slice by slice

Every slice ends playable from the text loop, played by the bot *and* by Carlo, before the next one starts.

| Slice | What | Done when |
|---|---|---|
| **S0 core** | store, Known, events + log + replay, Action pipeline, rolls, registry + validator, rule narrator, text loop; a tiny hand-written valley with 2 hamlets and 6 people | save = seed + log + Known; reload gives the same world; nothing on screen comes from outside Known (a test checks every line) |
| **S1 land** | planet, climate, terrain, rivers, sky; perception into Known; walking, trips, the map from Known | walk a site, read it, nothing out of nowhere |
| **S2 life and folk** | species, plants, ecology; towns, persons, kin; the sim on the store; talk carries beliefs | a town lives for 40 days in under a second; rumours change as they travel |
| **S3 quests** | patterns → troubles → motives → strategies → grammar → mission graph → casting → validator; journal from the graph | 1,000 generated quests pass the validator; Carlo finds none that contradicts itself |
| **S4 past and peoples** | peoples, tongues, tech, rationalised history, tales by perspective, ruins and relics from history; the director (moved from S3: it paces the trip's events, and trips have none yet) | history makes things you can find, told differently by each side |
| **S5 body and ship** | survival, gear, bodies, the ship hub, the system, the epoch, many landings | the old game's loop, whole |
| **S6 HUD** | the HUD redrawn on Known | replaces the old game; the old code is deleted |

## 8. Decisions (Carlo, 2026-12-24)

1. Python, with whatever libraries solve a hard problem well (numpy is in: the land, sight).
2. Start from nothing: no old saves or avatars are kept.
3. S0 and S1 together, on a real generated site.
4. What comes back from the old game is chosen together: Claude suggests, Carlo decides.
5. The package is `newgame/` (`src/newgame`), run with `python -m newgame` or `read-the-sign-new`.

## 9. Where it stands

S0 and S1 are in (`src/newgame`, tests in `tests/ng`):
- **core:** rng streams, the store, Known with sources and its map, Events and effects, Actions and Choices, rolls.
- **gen:** the planet and sky, the land (height, priority-flood drainage, lakes held by rain, rivers, climate with rain shadow, 16 kinds of land), places (peaks, lakes, springs, river forks and mouths, falls, caves).
- **sense:** sight with the planet's curve, woods that hide, light, weather and Perception.
- **play:** walking hour by hour on the way you know, planned again as you learn; looking; waiting and sleeping.
- **narrate:** rules (most specific wins, never the same line twice while another is fresh), grammar, the view told only from what was learnt, one word for each kind of land.
- **front:** the text loop, the map from Known, the bot.

A save is the seed and the choices; loading plays them again. A test checks that the layers import one way (what draws never reaches the world).

S2 is in:
- **gen/tongue:** a tongue's sounds and words that read as words (no three vowels, no stammer, no blocked or plain English word).
- **gen/life:** 24 plants from forms (leaves coloured by the star), beasts from bodies, sizes and diets, the food web (grazers eat the plants of their land, hunters the beasts no bigger than them), herds with homes.
- **gen/folk:** towns on good land by water, roads laid by the quickest way, houses of kin (couples, children, old parents), trades by what the land round allows, an elder for each town.
- **sim/engine:** every person as a row of numbers (hunger, tiredness, health, fever, where, what they do), every hour in a few numpy steps: work by trade and season, meals from the house then the granary, fever that spreads in houses, births, old age, herds that breed and are hunted, beasts that strike when hungry, thieves at night, quarrels, traders who carry food and news between towns and stay a day. What happens is an Event; who saw it believes a Tale; at dusk folk tell what they heard, and each mouth may change it (a count grows, a name is forgotten, the day slips, a quarrel becomes a fight, "someone" becomes the one the teller dislikes). Forty days of a site take about 0.4 s.
- **play:** sight sees plants close by, herds that are awake, the folk of a town and who is about; walking into a town tells you its name and makes you news; "Talk to" someone teaches their name, trade and house, and their version of the news, kept in Known as told by them; a second version says how it differs.

S3 is in:
- **story/troubles:** patterns read what is wrong in each town from the sim: a granary under 4 days (hunger), a sick person (fever), a beast that struck near it (beast), a theft nobody saw with the thief alive (theft), two of different houses who hate each other (feud). Each has a giver, someone it hurts, with a motive.
- **story/quest:** strategies are data (`data/quests.py`: hunger by plenty or by the hunt, fever by the cure or the healer, a beast slain or led away, a theft by witnesses or made good, a feud talked out or judged). The grammar expands what a way needs (`<learn F>`, `<have I>`) into steps, with nothing to do for what you know or carry already; casting picks real folk by thresholds (alive, grown, hale, within reach); a knower may want a favour first (what they value). A quest is a graph of steps whose needs are alternatives of steps (DNF); steps cast for an alternative that came to nothing are pruned.
- **story/truth** (now each fact's `knows` in story/kinds): one answer to who knows what (a healer the cure, a trader or elder where there is food to spare, a hunter or herder the grounds near their town), read by the casting, the validator and the talk, so a knower never says "I do not know".
- **story/validate:** every step can open, no rings, every step serves a way, nothing already done, every person, town, herd and plant spot real and reachable, the knowers truly know, clues point to one person only, a donor has the food and a herd the meat. `tools/ng_quests.py 30`: 1108 quests (698 distinct) on 30 sites, no problem (a test asks for 1,000).
- **story/progress:** a step is done in the world's terms: Known facts for what you learnt, the pack for what you carry, the deeds for what you did, the sim's events for what others did; a goal is measured in the sim (the granary holds 6 days, the sick are well, the beast is gone or far, the two think no ill of each other); lost when the sick or a party dies.
- **play/quest, play/deeds:** ask a town what troubles it (the one it hurts gives you the quest, others name them), ask for someone by name (out at work, asleep, away), ask what a step needs (a favour first, a roll for the hard ones), gather, hunt, face or lure a beast, give (food to a granary, a cure to the sick, a gift), persuade (send food, come and heal, make peace, judge), tell the hunters where game grazes, name a thief. Every deed is an Event the sim answers (food sent along the road, a healer who comes, a herd driven off). A step tells you only what you were told or know (the thief's name, the cure, the donor stay hidden until found out); what you learn fills the steps in. After every choice you see which steps are done and what that opens.
- **front/journal:** `j` in the text loop: your troubles, what you did, what you can do now and where, what each step waits on, all from Known.
- The bot takes troubles on and follows the steps: 7 runs of 700 choices, 18 quests mended of 22 taken.


S4 is in:
- **gen/peoples, gen/history:** 2-4 peoples a site (none on a land with no good spot), each with its tongue, looks, dress, greeting, burial, sacred kind of place, craft (by the land round its first town) and level (stone, bronze, iron: only with the ore and the wood, and big enough towns). A history of 220-360 years, a turn of 6 years at a time, on the site's real spots: each turn a deed is drawn from what the state allows (found, grow, learn, make a great thing, migrate, leave, make peace, war), with weights per kind and a cause read from the state (an old burning to avenge, a relic held by the others, land, hunger), or a refused bride written first. A war is repulsed, takes the town (maybe renamed) or burns it; relics are carried off or lost under the ash; peace and victories raise standing stones. Before them, the ones before: 1-2 ruins of a gone people, with what they left. `write` puts it all in the store: ruins (burned, left, old) with their finds, deepest last; towns with their founding, older names and mix; stones with their deed; relics where they are; every deed as an entity `past:*`; how each people feels about each other. History never reads set order (a test builds a site in two processes with other hash seeds) and ends at the present.
- **gen/folk:** towns are the history's living towns, their people's; each house is of one people (mixed towns by their shares), names in its people's tongue.
- **sim:** each person has a people; in a mixed town an old wrong between their peoples can start a quarrel.
- **story/tellings:** who knows a deed (their own people's deeds, the old ones all of them and the young only what is in living memory; their own town's; the great wars of the land) and how their side tells it: the doers with their reason, their leader and few dead; those it was done to as a wrong, the doers' reason as an excuse, their dead doubled and the town by its old name; a third people only that it happened. Time as folk reckon it (in their own youth, their grandparents' day, N generations ago); a carving by its makers' own count of years.
- **play/olddays:** "Ask X about the old days" (the oldest about, 2h, once a day): the deed they would tell first (of the ruin whose things you show them, of this place, their own people's, wars first), kept in Known as their telling, not sure; when another side told it otherwise you are told so. The translator learns a tongue by hearing it (every talk, every telling, a trader met on the road); at 3 it reads a people's carvings (standing stones, the stone over a ruin's gate) in full, with less a Tongues roll gives the gist, a tongue never heard is only marks.
- **play/past:** searching a ruin (Perception, harder each time) finds what lies there, the shallow things first or what you were told lies there; a thing of a craft you have seen tells you who lived there (a guess, until someone says).
- **story (past quests):** a relic of a living people kept by another or lost under a ruin is asked home by their first town's elder: learn where (the holders see it in their hall, the makers' old ones know the deed that carried it off), then dig it out of the ruin, ask the holders' elder to give it back (Presence) or take it unseen (Stealth); give it to the one who asked. An old wrong (a town burned or taken within 120 years, still felt) is told by an old one of the wronged: hear the doers' telling too (and the wronged's, if the asker's is not enough), then the doers' elder owns it (Presence) or you cut a stone of mourning where it was done (Craft). Done in the world's terms: the relic lies in their town, the two peoples feel better of each other (the sim's feelings change too). Truth, the validator (the relic lies where the step says, the asker is of its makers, the elder of the doers), progress, lines and rumours for all of it.
- **play/director:** what happens on the road is read from the world (a trader of the sim on the way, a herd crossing, a bold hunter that has your scent and stops you an hour, the walls of a ruin by the way); the director only says when: 4 walking hours between two moments, 10 after a danger, a third as many on a way you walked before, a pity timer at 12 hours, the same herd or person not twice in two days.
- **play/route:** a cost grid of every step from every tile you know (numpy), one search to every place you could walk to (the walk menu was the slowest thing in the game: a bot run is 4x faster).
- No quest is given in a town you cannot walk to. Someone who said nothing can be done is not asked again for six days.
- Bot: 6 fresh sites of 1100 choices: past quests taken and mended (a great drum asked back from the elder who kept it, carried home), old days asked, carvings read, 15-35 road moments a run.

The kernel (2026-12-24, before S5):
- The seven kinds were spread over truth, lore, progress, validate, the quest builder and a 1145-line play/quest. Now each is two modules (story/kinds, play/kinds) on three registries: **Kind** (find, cast, goal, lost, what the asker tells), **Fact** (who truly knows it, who you would ask, what they answer and teach; an ask rule and a learn rule come with it), **Rule** (a grammar symbol: how its steps are cast, when one is done, what of it you can see, what can be wrong with it). The engines are generic: the builder looks up `verb object` in RULES, the validator runs each rule's and kind's checks on a `Check` that knows reach, progress asks the rule, the talk asks the fact.
- Proof: 375 quests on 8 sites at 3 dates and 3 starts are step for step those of the old code; five bot runs of 700 choices tell the same text line for line (one line better: a gift step whose thing you do not know yet is "give X something they value", it said "the cure").

