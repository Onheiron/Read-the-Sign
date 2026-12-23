"""The saved state of a run.

A planet has two seeds: the build seed (geography, languages, history),
fixed for that planet, and the event seed, new for every run, which drives
the story of that visit. The planet itself is rebuilt from its seed, so
only what the run changed is saved here.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class RunState:
    build_seed: int
    event_seed: int
    site: list[int] = field(default_factory=list)  # [system seed, planet, site] of the star system (M11), [] for a lone island
    turn: int = 0
    rerolls_used: int = 0
    log: list[str] = field(default_factory=list)
    # World scene (feature flag "world")
    character: dict[str, Any] | None = None
    pos: list[int] | None = None
    attention: int = 0
    rolls: list[dict[str, Any]] = field(default_factory=list)  # descriptions rolled at this spot
    roll_ptr: int = 0  # which of them is shown (back moves it)
    roll_count: int = 0  # every roll gets its own random stream
    journal: list[str] = field(default_factory=list)
    # Life (feature flag "life"): health, creatures around, cards
    hp: int = -1  # -1 means full health, set when the world scene starts
    creatures: list[dict[str, Any]] = field(default_factory=list)
    travellers: list[dict[str, Any]] = field(default_factory=list)
    known_species: list[str] = field(default_factory=list)
    offer_rerolls: int = 3
    claimed: list[str] = field(default_factory=list)  # rewards already given
    over: bool = False
    # Story (feature flag "story")
    quest_done: list[str] = field(default_factory=list)
    quest_events: list[str] = field(default_factory=list)  # "trigger|target" already happened
    pending_rewards: list[list[str]] = field(default_factory=list)  # [source, key]
    qg_solved: list[int] = field(default_factory=list)  # questgen WHATs solved
    qg_closed: list[int] = field(default_factory=list)  # questgen HOWs failed, closed for good
    map_walked: list[int] = field(default_factory=list)  # tiles walked (y*W+x): the ways you know
    map_seen: list[int] = field(default_factory=list)  # tiles seen from where you stood
    saga_closed: list[int] = field(default_factory=list)
    saga_closed_ways: list[str] = field(default_factory=list)  # "node:way" tried and failed
    blocked: list[str] = field(default_factory=list)  # "x,y" slopes you could not climb: routes go round them
    pace: str = "walk"  # how you go on the current trip (cycle.PACES)
    last_path: list[list[int]] = field(default_factory=list)  # the last way walked, for the map
    legs: list[dict] = field(default_factory=list)  # ways you measured or were told: {"a", "b", "hours", "how"} (mind.py)
    unsure: int = 0  # how many tiles you may be off from where you think you are (0: you know where you are)
    last_sure: str = ""  # the last place you knew for certain
    quest_notes: list[str] = field(default_factory=list)  # what the quest told you along the way (the journal's Quest)
    titles: list[dict] = field(default_factory=list)  # the avatar's title tags (titles.Title)
    earned: dict = field(default_factory=dict)  # the title earned this run, if any
    settled: dict = field(default_factory=dict)  # the quest's problem, once mended or lost: {"key", "news"}
    unlocks: list[str] = field(default_factory=list)  # ship upgrades bought with credits
    planet_done: list[str] = field(default_factory=list)  # problem keys mended or lost on this planet before
    planet_news: list[str] = field(default_factory=list)  # what earlier runs changed here
    saga_cleared: list[int] = field(default_factory=list)
    companion: str = ""  # the species of a beast that follows you (ecology.py: fed what it eats)
    mount: str = ""  # M21: the species of the beast you ride (transport.py)
    ride: int = 0  # how well you ride, 0-3
    money: dict[str, int] = field(default_factory=dict)  # M22: people index -> units of their money (economy.py)
    sold: dict[str, int] = field(default_factory=dict)  # "town|thing" -> how many you sold there (the price falls)
    haggle: dict[str, float] = field(default_factory=dict)  # "town:day" -> how haggling went (prices lean by it)
    vehicle: dict = field(default_factory=dict)  # M21: what you drive: id, name, kind, fuel_need, speed, fuel
    home: dict = field(default_factory=dict)  # M31: what the body was grown for (needs.home_of)
    needs: list = field(default_factory=list)  # M31: what this world asks of it that its home did not (needs.check)
    lander: list = field(default_factory=list)  # where the lander stands: it charges your gear
    locker: int = 0  # M32: meals left in the lander's locker
    exposure: dict = field(default_factory=dict)  # need -> hours toward the next health lost with nothing for it
    told_exposure: list = field(default_factory=list)
    boat: dict = field(default_factory=dict)  # M29: your boat: id, name, speed, sails, at (where it is moored), level
    drive: int = 0  # how well you drive, 0-3
    saga_root: int = 0  # the goal was reached at the root of the trouble: 1 + the index of the cause (causes.py)
    deeds: list[str] = field(default_factory=list)  # what you did, as deeds.py counts it: "kind" or "kind:people:Name"
    standing: dict[str, int] = field(default_factory=dict)  # people index -> how they take you (deeds.py)
    ill_until: int = 0  # a long fever: the turn it lets go of you (deeds.py)
    sim: dict = field(default_factory=dict)  # M42: what the narrator of the living world already told (sim/play.py)
    follower: dict = field(default_factory=dict)  # M44: someone of the living world walking with you (sim/play.py)
    folk_names: dict = field(default_factory=dict)  # M45: folk.py id -> who holds that place now (sim/years.heirs)
    folk_known: dict = field(default_factory=dict)  # M47: what you saw and were told of the folk and towns (sim/known.py)
    twist: dict = field(default_factory=dict)  # M23: the quest's clock, charge and target, as this run has them (twists.py)
    earned_more: list[dict] = field(default_factory=list)  # titles earned by deeds this run (titles.Title)
    planet_push: list[str] = field(default_factory=list)  # problems that grew from what was left undone (deeds.ESCALATE)
    site_changes: list[dict] = field(default_factory=list)  # what earlier landings left on the land here (changes.py)
    pressure_told: int = 0  # how many times you heard the trouble grow (changes.grows)
    depths: dict[str, int] = field(default_factory=dict)  # ruin "x,y" -> the deepest room you reached under it (depths.py)
    below: dict = field(default_factory=dict)  # where you are under a ruin now: {"ruin": "x,y", "room": i, "lost": bool}
    food_hours: int = 0  # M19: hours per food point when the body was grown for a world with nothing to eat (0 = survival.FOOD_HOURS)
    ending: str | None = None
    title: str | None = None
    # Ship (feature flag "ship"): who is wearing which avatar, what the planet remembers
    avatar_id: str | None = None
    reputation: int = 0  # the avatar's standing on this planet when the run began
    planet_history: list[str] = field(default_factory=list)  # endings of earlier runs here
    # Loot (feature flag "loot"): what you carry and what you have learned
    inventory: list[dict[str, Any]] = field(default_factory=list)
    overflow: list[dict[str, Any]] = field(default_factory=list)  # what you chose but had no room for: keep or leave
    knowledge: list[str] = field(default_factory=list)  # keys of stories, gossip and lore already learned
    codex: dict[str, Any] = field(default_factory=dict)  # the encyclopedia: key -> {"title", "notes"}
    pending_finds: list[list] = field(default_factory=list)  # [source, key, rarity, intro, (degree: M38)]
    shown_roll: int = -1  # the last view described in full
    sky_seen: str = ""  # the last sky described, so it is only told again when it changes
    # Survival (feature flag "survival")
    food: int = 10
    energy: int = 10
    hunger_clock: int = 0
    tired_clock: int = 0

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> RunState:
        return cls(
            build_seed=int(data["build_seed"]),
            event_seed=int(data["event_seed"]),
            site=[int(x) for x in data.get("site", [])],
            turn=int(data.get("turn", 0)),
            rerolls_used=int(data.get("rerolls_used", 0)),
            log=list(data.get("log", [])),
            character=data.get("character"),
            pos=list(data["pos"]) if data.get("pos") else None,
            attention=int(data.get("attention", 0)),
            rolls=list(data.get("rolls", [])),
            roll_ptr=int(data.get("roll_ptr", 0)),
            roll_count=int(data.get("roll_count", 0)),
            journal=list(data.get("journal", [])),
            hp=int(data.get("hp", -1)),
            creatures=list(data.get("creatures", [])),
            travellers=list(data.get("travellers", [])),
            known_species=list(data.get("known_species", [])),
            offer_rerolls=int(data.get("offer_rerolls", 3)),
            claimed=list(data.get("claimed", [])),
            over=bool(data.get("over", False)),
            quest_done=list(data.get("quest_done", [])),
            quest_events=list(data.get("quest_events", [])),
            pending_rewards=[list(p) for p in data.get("pending_rewards", [])],
            qg_solved=[int(x) for x in data.get("qg_solved", [])],
            qg_closed=[int(x) for x in data.get("qg_closed", [])],
            map_walked=[int(x) for x in data.get("map_walked", [])],
            map_seen=[int(x) for x in data.get("map_seen", [])],
            saga_closed=[int(x) for x in data.get("saga_closed", [])],
            saga_closed_ways=[str(x) for x in data.get("saga_closed_ways", [])],
            blocked=[str(x) for x in data.get("blocked", [])],
            pace=str(data.get("pace", "walk")),
            last_path=[list(map(int, t)) for t in data.get("last_path", [])],
            legs=[dict(x) for x in data.get("legs", [])],
            unsure=int(data.get("unsure", 0)),
            last_sure=str(data.get("last_sure", "")),
            quest_notes=[str(x) for x in data.get("quest_notes", [])],
            titles=[dict(x) for x in data.get("titles", [])],
            earned=dict(data.get("earned", {})),
            twist=dict(data.get("twist", {})),
            sim=dict(data.get("sim", {})),
            follower=dict(data.get("follower", {})),
            folk_names=dict(data.get("folk_names", {})),
            folk_known=dict(data.get("folk_known", {})),
            settled=dict(data.get("settled", {})),
            unlocks=[str(x) for x in data.get("unlocks", [])],
            planet_done=[str(x) for x in data.get("planet_done", [])],
            planet_news=[str(x) for x in data.get("planet_news", [])],
            saga_cleared=[int(x) for x in data.get("saga_cleared", [])],
            saga_root=int(data.get("saga_root", 0)),
            companion=str(data.get("companion", "")),
            mount=str(data.get("mount", "")),
            ride=int(data.get("ride", 0)),
            vehicle=dict(data.get("vehicle", {})),
            boat=dict(data.get("boat", {})),
            home=dict(data.get("home", {})), needs=list(data.get("needs", [])), lander=list(data.get("lander", [])),
            locker=int(data.get("locker", 0)),
            exposure=dict(data.get("exposure", {})), told_exposure=list(data.get("told_exposure", [])),
            money={str(k): int(v) for k, v in data.get("money", {}).items()},
            sold={str(k): int(v) for k, v in data.get("sold", {}).items()},
            haggle={str(k): float(v) for k, v in data.get("haggle", {}).items()},
            drive=int(data.get("drive", 0)),
            deeds=[str(x) for x in data.get("deeds", [])],
            standing={str(k): int(v) for k, v in data.get("standing", {}).items()},
            ill_until=int(data.get("ill_until", 0)),
            earned_more=[dict(x) for x in data.get("earned_more", [])],
            planet_push=[str(x) for x in data.get("planet_push", [])],
            site_changes=[dict(x) for x in data.get("site_changes", [])],
            pressure_told=int(data.get("pressure_told", 0)),
            depths={str(k): int(v) for k, v in data.get("depths", {}).items()},
            below=dict(data.get("below", {})),
            food_hours=int(data.get("food_hours", 0)),
            ending=data.get("ending"),
            title=data.get("title"),
            avatar_id=data.get("avatar_id"),
            reputation=int(data.get("reputation", 0)),
            planet_history=list(data.get("planet_history", [])),
            inventory=[dict(i) for i in data.get("inventory", [])],
            knowledge=list(data.get("knowledge", [])),
            codex=dict(data.get("codex", {})),
            sky_seen=str(data.get("sky_seen", "")),
            shown_roll=int(data.get("shown_roll", -1)),
            pending_finds=[list(p) for p in data.get("pending_finds", [])],
            food=int(data.get("food", 10)),
            energy=int(data.get("energy", 10)),
            hunger_clock=int(data.get("hunger_clock", 0)),
            tired_clock=int(data.get("tired_clock", 0)),
        )
