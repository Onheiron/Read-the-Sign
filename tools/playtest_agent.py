"""A crude goal-seeking bot that plays one run and prints the transcript (for playtests).

Usage: python tools/playtest_agent.py BUILD_SEED EVENT_SEED MAX_STEPS
BUILD_SEED is a lone island's number, or a site of a star system as SYSTEM:PLANET:SITE.
Use fresh random seeds every time.
"""
import tempfile
import os, re, sys, random, pathlib, math; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))
from read_the_sign import inquiry, quest
from read_the_sign import mind as mind_mod
from read_the_sign.cycle import EncounterScene
from read_the_sign.finds import FindScene
from read_the_sign.game import Game
from read_the_sign.life import CardOfferScene, CombatScene
from read_the_sign.marks import plain as P
from read_the_sign.pack import PackScene, SwapScene
from read_the_sign.scenes import EndingScene, WorldScene, start_scene
from read_the_sign.state import RunState
from read_the_sign.system import seeds

_b, _site = seeds(sys.argv[1])
out=[]; st=RunState(build_seed=_b, site=_site, event_seed=int(sys.argv[2]), planet_history=sys.argv[4].split(",") if len(sys.argv)>4 else []); r=random.Random(int(sys.argv[2]))
steps=[0]; MAX=int(sys.argv[3]); tries={}
RANDOM=bool(os.environ.get("PLAYTEST_RANDOM"))
def read(_p):
    sc=g.scene; labels=[a.plain for a in g.all_actions()]; steps[0]+=1
    def has(k): return next((l for l in labels if l.startswith(k)), None)
    pick=None
    if steps[0]>MAX: pick="Save and quit"
    elif RANDOM:  # the baseline: a player who chooses at random (never saving, quitting or calling the ship)
        pick=r.choice([l for l in labels if l not in ("Save","Save and quit") and not l.startswith(("Call the ship","Close the pack"))] or labels)
    elif P(getattr(getattr(sc,"enc",None),"title","")) == "It is slipping away":  # M37: pay to push a failure through
        pick=(next((l for l in labels if "could show you how" in l),None) if __import__("read_the_sign.survival",fromlist=["x"]).days_left(st)>15 else None) or \
            (has("Push through") if st.hp>=0.6*sc.back.character.hp_max else None) or has("Pay what it takes") or has("Let it go")  # M40
    elif isinstance(sc,CardOfferScene) or isinstance(sc,EndingScene): pick=labels[0]
    elif isinstance(sc,SwapScene):  # M35: never drop what the quest needs; make room with something it does not
        spare=[l for l in labels if l.startswith("Take it, leave") and "quest could use" not in l and "salve" not in l]
        pick=spare[-1] if spare and "quest could use it" in P(sc.describe()) else labels[0]
    elif isinstance(sc,CombatScene):
        acts=[l for l in labels if l.startswith(("Strike","Drive it off","Try to flee"))]
        drive=next(l for l in acts if l.startswith("Drive"))
        pick = next(l for l in acts if l.startswith("Strike")) if st.hp >= sc.character.hp_max*0.5 else \
            drive if ("good" in drive or "sure" in drive) else next(l for l in acts if l.startswith("Try to flee"))
    elif isinstance(sc,WorldScene) and any("Go back to your lander" in l for l in labels): pick=next(l for l in labels if "Go back to your lander" in l)
    elif isinstance(sc,PackScene):
        recent=[x for o in out[-60:] for x in str(o).splitlines()]
        unsafe={l.split("  - ",1)[1].split(" (")[0] for l in recent if l.startswith("  - ") and "unknown" in l}
        safe=[l[8:] for l in labels if l.startswith("Eat the") and l[8:] not in unsafe]
        eat=[l for l in labels if l.startswith("Eat") and ("meat" in l or "rations" in l)] or [l for l in labels if l.startswith("Eat the") and l[8:] in safe]
        heal=has("Use the") if st.hp<0.5*g.scene.back.character.hp_max else None
        if st.energy<=2 and any("tonic" in l for l in labels): heal=next(l for l in labels if "tonic" in l and l.startswith("Use"))
        pick = (eat[0] if eat and st.food<=6 else None) or heal or "Close the pack"
    elif type(sc).__name__=="PaceScene" and not sc.way and tries.get(("look",sc.dest,st.turn),0)<1 and \
            (has("Look at the safer way") or (st.food<=5 and has("Look at the way by"))):
        tries[("look",sc.dest,st.turn)]=1; pick=has("Look at the safer way") or has("Look at the way by")  # M36
    elif type(sc).__name__=="PaceScene":
        hpmax=sc.back.character.hp_max
        safe_food=any(i["id"] in ("food","rations") and (i.get("safe") or i["id"]=="rations") for i in st.inventory)
        from read_the_sign import needs as _n
        if st.needs and _n.lasts(st) < 30: want="Walk"  # M32: the gear runs low: no time to crawl
        elif st.hp<0.5*hpmax: want="Crawl" if st.food>4 else "Stroll"  # M35: crawling while starving starves you
        elif st.food<=5 and not safe_food: want="Forage"
        else: want=r.choice(["Walk","Walk","Walk","Rush","Stroll","Hunt"])
        carried=[l for l in labels if l.startswith(("Ride your","Drive the","Take the","Join a caravan","Hire a cab","Fly ","Ride on","Sail your"))
                 and "nothing to pay" not in l and "dry" not in l]
        pick=carried[0] if carried and st.hp>=0.5*hpmax else next((l for l in labels if l.startswith(want)), next((l for l in labels if l.startswith("Walk")), labels[0]))
    elif isinstance(sc,FindScene):
        # a careful player: food known to be safe first; learning which food is safe when the bag holds unknown food
        nfood=sum(1 for i in st.inventory if i["id"] in ("food","rations"))
        unknown_food={i["name"].split(" of ",1)[-1] for i in st.inventory if i["id"]=="food" and not i.get("safe")}
        food=[l for l in labels if "Food:" in l and "unknown" not in l and nfood<6]
        learn=[l for l in labels if "safe to eat" in l and any(n in l for n in unknown_food)]
        helps=[l for l in labels if "could help" in l]
        pick = (helps[0] if helps else None) or (learn[0] if learn else None) or (food[0] if food and (st.food<=6 or nfood<3) else None) or \
            next((l for l in labels if "Food:" not in l and "Discovery: whether" not in l and not l.startswith("Save")), labels[0])
    elif isinstance(sc,EncounterScene):
        rank={"sure":0,"good odds":1,"even odds":2,"poor odds":3}
        _bare=lambda l: re.sub(r" \(\d+\+ on the d20\)$","",l)
        _need=lambda l: int(m.group(1)) if (m:=re.search(r"\((\d+)\+ on the d20\)$",l)) else 10
        rated=sorted((rank.get(_bare(l).rsplit(", ",1)[-1].rstrip("]"),9),l) for l in labels if _bare(l).endswith("]"))
        prep_first = bool(rated) and bool(has("Prepare:")) and _need(rated[0][1])>8 and P(sc.enc.text)!="What do you do here?"
        event = P(sc.enc.title).startswith("Step ")
        step1 = P(sc.enc.text) == "What do you do here?"
        goal_txt = P(sc.back.saga.saga.goal_text) if getattr(sc.back,"saga",None) else ""
        chal=[l for l in labels for n in (sc.back.saga.here(tuple(st.pos)) if getattr(sc.back,"saga",None) else []) if l==P(n.text)]
        paid=[l for l in labels if "no roll)" in l]
        choices=[l for l in labels if "(a choice:" in l]
        waits=[l for l in labels if l.startswith("Wait here until")]
        if P(sc.enc.title)=="A steep slope" and has("no roll") and st.hp<0.6*sc.back.character.hp_max: pick=has("no roll")  # M40: no climbing hurt
        elif step1 and any(l.startswith("Ask ") and " to show you how" in l for l in labels):
            pick=next(l for l in labels if l.startswith("Ask ") and " to show you how" in l)  # M40: who saw you fail shows you how
        elif prep_first: pick=has("Prepare:")  # M37: get ready before a hard try
        elif paid and not step1: pick=paid[0]
        elif waits and not step1 and not rated and st.food>4: pick=waits[0]  # M26: wait for the hour when nothing else can be tried  # M25: pay what a step costs when the purse holds it
        elif choices and not step1:  # M24: name who the clues point to, else one not cleared; else any side
            board=" ".join(inquiry.board(sc.back.saga)) if getattr(sc.back,"saga",None) else ""
            pointed=[l for l in choices if any(f"{n}: the trace points" in board for n in [l.split(",")[0].removeprefix("Accuse ")])]
            open_=[l for l in choices if not any(f"{n}: cleared" in board for n in [l.split(",")[0].removeprefix("Accuse ")])]
            if choices[0].startswith("Accuse") and not pointed and len(open_)>1 and has("Leave it for now") and tries.get("accuse-wait",0)<8:
                tries["accuse-wait"]=tries.get("accuse-wait",0)+1; pick=has("Leave it for now")  # M35: find the clues first
            elif choices[0].startswith("Accuse"):
                pick=(pointed or open_ or choices)[0]
            elif "What to put to them" in P(board):  # M27: terms, a way to meet them: what the clues point to, or what is not ruled out
                low=lambda l: l.split(" (a choice:")[0].lower()
                pick=next((l for l in choices if f"{low(l)}: the clues point" in P(board).lower()), None) or \
                    next((l for l in choices if f"{low(l)}: ruled out" not in P(board).lower()), choices[0])
            else:
                pick=r.choice(choices)
        elif getattr(getattr(sc,"enc",None),"title","")=="Starving" and st.hp<=2 and has("Taste the"):
            pick=has("Taste the")  # M46: no hours left to test or forage: eat what you carry and hope
        elif getattr(getattr(sc,"enc",None),"title","") in ("Hungry","Starving") and has("Test the") and tries.get(("test",has("Test the")),0)<2:
            tries[("test",has("Test the"))]=tries.get(("test",has("Test the")),0)+1; pick=has("Test the")
        elif step1:
            if has("Test the") and tries.get(("test",has("Test the")),0)<2: tries[("test",has("Test the"))]=tries.get(("test",has("Test the")),0)+1; pick=has("Test the")
            elif st.food<=5 and has("Look for food"): pick=has("Look for food")
            elif st.energy<=3 or (st.hp<0.9*sc.back.character.hp_max and tries.get(("heal",st.turn//12),0)<1):
                tries[("heal",st.turn//12)]=1; pick=has("Take a bed") or has("Make camp") or labels[0]
            elif has("Ask about the roads") and tries.get(("ask",tuple(st.pos)),0)<1:
                tries[("ask",tuple(st.pos))]=1; pick=has("Ask about the roads")  # M39: read the roads and the folk first
            elif has("Tend the sick") and tries.get(("tend",tuple(st.pos),st.turn//24),0)<1 and ("fever" in goal_txt or tries.get(("tend",tuple(st.pos)),0)<1):
                tries[("tend",tuple(st.pos),st.turn//24)]=1; tries[("tend",tuple(st.pos))]=1; pick=has("Tend the sick")  # M44: the living town's sick
            elif has("Give food to the granary") and ("Feed " in goal_txt and st.food>=6) and tries.get(("give",st.turn//24),0)<1:
                tries[("give",st.turn//24)]=1; pick=has("Give food to the granary")
            elif not st.follower and any("to walk with you" in l for l in labels) and tries.get(("follow",),0)<1:
                tries[("follow",)]=1; pick=next(l for l in labels if "to walk with you" in l)  # M44: someone who thinks well of you
            elif st.food<=1 and has("Steal food") and not any(l.startswith("Eat") for l in labels):
                pick=has("Steal food")
            elif os.environ.get("PLAYTEST_THIEF") and (has("Rob ") or has("Steal food") or has("Lift food")) and tries.get(("thief",st.turn//24),0)<1:
                tries[("thief",st.turn//24)]=1; pick=has("Rob ") or has("Steal food") or has("Lift food")  # M47: a body that takes
            elif has("Talk to the") and st.food>=3 and tries.get(("talk",tuple(st.pos),st.turn//48),0)<1:
                tries[("talk",tuple(st.pos),st.turn//48)]=1; pick=has("Talk to the")  # M47: meet the folk, every other day a town
            elif chal and tries.get(("chal",p0:=tuple(st.pos),st.turn//24),0)<len(chal):  # the quest's own steps here first, the questions first
                chal.sort(key=lambda l: not l.endswith("?")); k=tries.get(("chal",p0,st.turn//24),0)
                tries[("chal",p0,st.turn//24)]=k+1; pick=chal[k]
            elif any("could help" in l for l in labels): pick=next(l for l in labels if "could help" in l)
            elif has("Go down under") and tries.get(("down",tuple(st.pos)),0)<1: tries[("down",tuple(st.pos))]=1; pick=has("Go down under")
            elif has("Talk to the") and tries.get(("talk",tuple(st.pos)),0)<1: tries[("talk",tuple(st.pos))]=1; pick=has("Talk to the")
            else: pick=r.choice([l for l in labels if l not in ("Make camp and sleep","Look for food") and not l.startswith("Save")] or labels)
        elif event and has("Wait here"): pick=has("Wait here")
        elif st.food<=5 and (has("Look for food") or has("Gather from") or has("Hunt the") or has("Fish the")):
            pick=has("Look for food") or has("Gather from") or has("Hunt the") or has("Fish the")
        elif rated and (rated[0][0]<=2 or event): pick=rated[0][1]
        elif rated and P(sc.enc.title).startswith("Your goal") and (tries.get("goal-wait",0)>=4 or __import__("read_the_sign.survival",fromlist=["x"]).days_left(st)<12):
            pick=rated[0][1]  # M35: a player tries the goal at poor odds rather than let the body fade waiting
        elif rated and P(sc.enc.title).startswith("Your goal"):
            tries["goal-wait"]=tries.get("goal-wait",0)+1; pick=has("Leave it for now") or rated[0][1]
        elif st.energy<=3 and has("Take a bed"): pick=has("Take a bed")
        else: pick=next((l for l in labels if l.startswith(("Ask the","Walk the streets","Search the","Study","Walk on","Leave","Go down","Walk round","Just pass","Move on","Climb back"))), rated[0][1] if rated else labels[0])
    elif type(sc).__name__=="MarketScene":  # M22: buy food when it runs low, sell a thing when the pack is full, then leave
        food=[l for l in labels if l.startswith("Buy ") and " of the " in l and "food" not in l.lower()[:4]]
        sell=[l for l in labels if l.startswith("Sell your")]
        full=len(st.inventory)>=10
        if st.food<=12 and food and tries.get(("buy",st.turn),0)<1: tries[("buy",st.turn)]=1; pick=food[0]
        elif full and sell and tries.get(("sell",st.turn),0)<2: tries[("sell",st.turn)]=tries.get(("sell",st.turn),0)+1; pick=sell[-1]
        elif has("Haggle") and tries.get(("hag",st.turn//24),0)<1: tries[("hag",st.turn//24)]=1; pick=has("Haggle")
        else: pick=labels[0]
    elif not isinstance(sc,WorldScene): pick=labels[0]
    else:
        p=tuple(st.pos)
        packfood=any(i["id"] in ("food","rations") for i in st.inventory)
        if st.food<=4 and packfood and tries.get(("eat",st.turn),0)<1: tries[("eat",st.turn)]=1; pick=has("Open your pack")
        elif st.hp<0.4*sc.character.hp_max and any(i["id"]=="salve" for i in st.inventory) and tries.get(("heal",st.turn),0)<1: tries[("heal",st.turn)]=1; pick=has("Open your pack")
        elif st.food<=4 and not packfood and has("Fish") and tries.get(("fish",p),0)<3: tries[("fish",p)]=tries.get(("fish",p),0)+1; pick=has("Fish")
        elif st.food<=4 and not packfood and has("Forage") and tries.get(("forage",p),0)<3: tries[("forage",p)]=tries.get(("forage",p),0)+1; pick=has("Forage")
        elif st.energy<=2: pick=has("Sleep at the inn") or has("Sleep until dawn") or has("Lie down")
        if pick: i=labels.index(pick)+1; out.append(f"> {i}"); return str(i)
        if sc.cycle:
            bare=lambda l: l.lstrip("↑↗→↘↓↙←↖· ")  # moves start with the arrow of their direction
            nodes=[n for n in sc.saga.open_next() if n.pos]
            can=[n for n in nodes if any(sc.saga.ready(n,w,sc)[0] for i,w in enumerate(n.ways) if not sc.saga.way_closed(n,i))
                 or n.cause or n.clue]  # M36: places where something can be done now first
            ends={tuple(n.pos) for n in (can or nodes)}
            ev=[l for l in labels if any(bare(l).startswith(f"Go to {P(sc.place_label(n.pos))}") for n in (can or nodes))] or \
                [P(r_["label"]) for r_ in getattr(sc,"routes",[]) if tuple(r_["path"][-1]) in ends and P(r_["label"]) in labels]
            if not can and r.random()<0.6: ev=[]  # nothing can be done there yet: get what it needs first
            told=[n.pos for n in sc.saga.open_next() if n.pos and mind_mod.heard_from(st, n.pos) is not None]
            way=[l for l in labels if told and l[:1]==sc._arrow(told[0]) and not bare(l).startswith("Go back")]
            leads=[l for l in labels if bare(l).startswith("Go where you could")]
            marked=[l for l in labels if bare(l).startswith("Make for")]
            towns={P(str(lm.name)) for lm in sc.world.landmarks.values() if lm.kind in ("village","town")}
            rests=[l for l in labels if "your lander" in l or any(f" {t} " in l+" " or l.endswith(t) for t in towns)]
            rests=[l for l in rests if "(about" not in l or int(re.search(r"\(about (\d+)h",l).group(1) if re.search(r"\(about (\d+)h",l) else 99)<=20]
            hrs=lambda l: int(re.search(r"\(about (\d+)h",l).group(1)) if re.search(r"\(about (\d+)h",l) else (0 if "(about" not in l else 99)
            rests.sort(key=hrs)
            fed=any(i["id"]=="rations" or (i["id"]=="food" and i.get("safe")) for i in st.inventory)
            here_rest=sc.world.landmarks.get(tuple(st.pos)) is not None and sc.world.landmarks[tuple(st.pos)].kind in ("village","town")
            if st.food<=1 and not fed and rests and not here_rest:
                pick=rests[0]  # M46: starving with nothing safe to eat: the nearest table, before anything else
            elif st.hp<=0.5*sc.character.hp_max and rests and not any(sc.world.landmarks.get(p) and sc.world.landmarks[p].kind in ("village","town") for _ in [0]):
                pick=rests[0]  # M40: hurt, the bot makes for a bed before anything else
            elif ev and r.random()<0.85: pick=ev[0]
            elif leads and r.random()<0.8: pick=leads[0]  # M36: go where word says the thing you need is had
            elif way and r.random()<0.7: pick=r.choice(way)  # head the way you were told
            elif marked and r.random()<0.5: pick=marked[0]  # M36: see what the scan marked
            else:
                m=[l for l in labels if bare(l).startswith(("Go ","Walk","Reach","Enter","Climb","Wander","Strike out"))]
                pick=r.choice(m) if m else labels[0]
            i=labels.index(pick)+1; out.append(f"> {i}"); return str(i)
        if getattr(sc, "play", None) is not None:
            qa=[l for l in labels for hid in sc.play.here(p) if l.startswith(P(sc.play.q.hows[hid].text) + " [")]
            rank={"sure":0,"good odds":1,"even odds":2,"poor odds":3}
            qa.sort(key=lambda l: rank.get(l.split(", ")[-1].split("]")[0], 4))
            if qa: pick=qa[0]; i=labels.index(pick)+1; out.append(f"> {i}"); return str(i)
        for key in ("Ask about the old days","Talk to the","Greet","Talk to the villagers","Search the ruin","Examine","Read the signpost"):
            if has(key) and tries.get((key,p),0)<6: pick=has(key); tries[(key,p)]=tries.get((key,p),0)+1; break
        if not pick and st.hp<0.4*sc.character.hp_max: pick=has("Sleep") or has("Rest")
        if not pick and has("Follow the fragments"): pick=has("Follow the fragments")
        if not pick and r.random()<0.8:
            pick=has("Set out to")
        if not pick:
            m=[l for l in labels if l.startswith(("Walk to","Go to the")) and not l.startswith(("Go to the road","Go to the river"))
               and "by the way you know" not in l and tries.get(("go",l,p),0)<1]
            if m: pick=r.choice(m); tries[("go",pick,p)]=1
        if not pick and getattr(sc, "play", None) is not None:
            spots=[sc.play.q.hows[h].act.pos for h in sc.play.ready() if sc.play.q.hows[h].act.pos]
            if spots and r.random()<0.8:
                tx,ty=min(spots, key=lambda t: math.dist(t,p))
                best=min(sc._move_targets(sc.current()), key=lambda f: math.dist(f.pos,(tx,ty)), default=None)
                if best is not None and math.dist(best.pos,(tx,ty)) < math.dist(p,(tx,ty)):
                    m=[l for l in labels if l.startswith(P(sc._move_label(best)))]
                    if m: pick=m[0]
        if not pick and sc.story is not None:
            spawnpos={d["id"]:d["pos"] for d in sc.story.spawns}
            opens=[x for x in quest.open_steps(sc.story, st) if x.main and x.target and ("," in x.target or x.target in spawnpos)]
            if opens and r.random()<0.7:
                t=opens[0].target
                tx,ty=map(int,t.split(",")) if "," in t else spawnpos[t]
                best=min(sc._move_targets(sc.current()), key=lambda f: math.dist(f.pos,(tx,ty)), default=None)
                if best is not None and math.dist(best.pos,(tx,ty)) < math.dist(p,(tx,ty)):
                    m=[l for l in labels if l.startswith(P(sc._move_label(best)))]
                    if m: pick=m[0]
        if not pick and st.attention>1 and len(st.rolls)<2 and r.random()<0.5: pick=has("Search around")
        if not pick and st.attention==0: pick=has("Sleep") or has("Rest")
        if not pick:
            moves=[l for l in labels if l.startswith(("Head","Walk","Climb","Follow","Wander","Strike out","Go ","Reach","Enter"))]
            pick=r.choice(moves)
    i=labels.index(pick)+1; out.append(f"> {i}"); return str(i)
if os.environ.get("PLAYTEST_GEAR"):  # M31: a ship-born body with the ship's stores, as if worn from the ship
    from read_the_sign import needs
    from read_the_sign.system import world_for
    class _Stores: gear = {k: 1 for k in needs.GEAR} | {"cell": int(os.environ.get("PLAYTEST_GEAR"))}
    mods = [m for m in os.environ.get("PLAYTEST_MODS", "").split(",") if m]  # M32: rebirth modifiers
    out += needs.equip(st, dict(needs.STANDARD), world_for(st), _Stores(), mods)
else:
    from read_the_sign import needs
    st.locker = needs.LOCKER  # M32: the lander's locker
_save=pathlib.Path(tempfile.gettempdir()) / os.environ.get("PLAYTEST_SAVE", "playtest_agent.json")
_keep=os.environ.get("PLAYTEST_KEEP")  # M45: "DIR:EPOCH:AVATAR": the site's living world kept in DIR between landings
if _keep:
    from read_the_sign.fauna import generate_species
    from read_the_sign.flora import generate_flora
    from read_the_sign.sim import store
    from read_the_sign.system import world_for
    _dir, _epoch, st.avatar_id = _keep.rsplit(":", 2)
    store.folder = pathlib.Path(_dir)
    _w = world_for(st)
    st.planet_news = store.advance(st, _w, generate_species(_w), generate_flora(_w), float(_epoch), _save)
g=Game(st,_save,read=read,write=out.append,scene=start_scene(st,out.append))
g.run()
if _keep:
    store.keep_site(st, world_for(st), float(_epoch) + st.turn / 24)
    store.drop(_save)
print("\n".join(out))
print("DONE", "saga level", (max([0]+st.saga_cleared) and len(st.saga_cleared)), "closed", st.saga_closed, "ending", st.ending, "title", st.title, "over", st.over, "day", __import__("read_the_sign.clock",fromlist=['x']).moment(st.turn).day)
print("\n=== Encyclopedia at the end of the run ===")
for e in sorted((v for k,v in st.codex.items() if not k.startswith("_")), key=lambda e: e["title"]):
    print(P(f"* {e['title']}: " + " ".join(e["notes"])))
