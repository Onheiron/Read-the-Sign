"""M42 the living world: what lives in it, as data that the engine changes hour by hour (engine.py).

Everything here is plain data (it saves as JSON): persons with a body, needs, a trade, a temper made of numbers, kin,
opinions of each other, beliefs (what they think is true, from whom, how old); households with their stores; towns
with a granary, fields, a herd and a market; herds of wild beasts that graze, breed, flee and are eaten; and the events
that happen to all of them, which the narrator (tell.py) reads.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field


@dataclass
class Belief:
    """Something a person thinks is true: `key` names the fact ("death:p12"), `data` what they think it was."""

    key: str
    data: dict
    t: int  # when it happened, as they think
    heard: int  # when they learnt it
    source: str = ""  # who told them ("" = they saw it)
    hops: int = 0  # how many mouths it passed through


@dataclass
class Person:
    id: str
    name: str
    sex: str  # f, m
    age: int
    people: int
    town: str  # the town they belong to (its key "x,y")
    house: str
    job: str  # farmer, herder, hunter, gatherer, crafter, trader, healer, elder, keeper, child, old
    pos: tuple[int, int]
    # temper, 0..1: how brave, greedy, kind, talkative, devout, quick to anger they are
    brave: float = 0.5
    greed: float = 0.5
    kind: float = 0.5
    talk: float = 0.5
    pious: float = 0.5
    anger: float = 0.5
    skill: float = 0.5
    # the body and its needs, 0..100 (hunger and fatigue grow; health falls)
    hunger: float = 20.0
    fatigue: float = 20.0
    health: float = 100.0
    sick: int = 0  # days of fever left; -1 = recovered (immune for a while)
    grief: int = 0  # days of mourning left
    alive: bool = True
    died: int = -1
    cause: str = ""
    # what they are doing now
    doing: str = "idle"
    what: dict = field(default_factory=dict)  # details of it (with whom, on what)
    busy: int = 0  # the hour they are free again
    path: list = field(default_factory=list)  # tiles still to walk
    dest: str = ""  # why they walk ("home", "trade:x,y", "hunt:h3"...)
    carry: dict = field(default_factory=dict)  # goods on them
    coin: int = 0
    opinion: dict = field(default_factory=dict)  # person id -> -100..100
    kin: dict = field(default_factory=dict)  # person id -> mother, father, child, partner, sibling
    beliefs: dict = field(default_factory=dict)  # key -> Belief as dict
    outlaw: bool = False
    named: bool = False  # one of the folk of folk.py (the quest knows them)
    folk_id: str = ""
    away: bool = False  # M44: walking with the stranger (play.py keeps them fed and hurt with you)


@dataclass
class House:
    id: str
    town: str
    members: list = field(default_factory=list)
    food: float = 0.0  # days of food for one
    goods: dict = field(default_factory=dict)


@dataclass
class Town:
    key: str  # "x,y"
    name: str
    kind: str  # village, town
    pos: tuple[int, int]
    people: int
    granary: float = 0.0  # days of food for one, shared
    fields: int = 0  # how many fields
    crop: str = ""  # what they grow (a plant of the land)
    growth: float = 0.0  # the fields' crop, 0..1 (harvested in autumn)
    herd: str = ""  # the herd the town keeps (a herd id)
    craft: str = ""
    market: dict = field(default_factory=dict)  # goods -> stock
    houses: list = field(default_factory=list)
    mood: float = 0.0  # -1 grim .. 1 glad
    sick_days: int = 0
    banned: list = field(default_factory=list)


@dataclass
class Herd:
    id: str
    species: str
    count: int
    pos: tuple[int, int]
    home: tuple[int, int]
    wild: bool = True
    owner: str = ""  # a town key, when kept
    hunger: float = 20.0
    fear: float = 0.0
    doing: str = "grazing"
    young: int = 0
    hunts: int = 0  # how often it was hunted lately (wariness)


@dataclass
class Event:
    t: int
    kind: str
    pos: tuple[int, int]
    who: list = field(default_factory=list)  # ids of persons or herds
    data: dict = field(default_factory=dict)
    weight: int = 1  # how much it matters: 1 everyday, 2 notable, 3 grave


def to_dict(x) -> dict:
    return asdict(x)
